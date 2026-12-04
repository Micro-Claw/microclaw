"""Measure four MCP starts across two fresh Windows installs, then restore."""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import queue
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
_spec = importlib.util.spec_from_file_location("gate92c", HERE / "92c-gate.py")
gate92c = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate92c)
gate92a = gate92c.gate92a
sys.path.insert(0, str(REPO))
from microclaw.paths import desktop_dir

PREFLIGHT = {
    "P1": "no claude.exe process", "P2": "no process running from install tree",
    "P3": "installer can find uv", "P4": "safety config exists",
    "P5": "no outstanding gate or snapshot", "P6": "bridge TCP reachable",
    "P7": "cmd.exe pause returns with NUL stdin",
}
RUN = {
    **PREFLIGHT, "S1": "snapshot saved", "S2": "Claude Code snapshot",
    "S3": "previous install set aside", "M0": "measurement conditions",
}
for cycle in (1, 2):
    for suffix, label in {
        "A": "install tree absent", "B": "installer exit zero and duration",
        "C": "reviewed bounds preserved", "D": "MCP launcher present",
        "E": "cold initialize", "F": "cold full tools/list",
        "G": "cold gap", "H": "warm initialize", "I": "warm full tools/list",
        "J": "warm gap",
    }.items():
        RUN[f"C{cycle}{suffix}"] = f"cycle {cycle} {label}"

RESTORE = {
    "R1": "Desktop quit and install trees idle", "R2": "prior tree and active-slot restored",
    "R3": "Desktop configs restored and verified", "R4": "registration backups removed",
    "R5": "shortcut restored and verified", "R6": "Claude Code restored",
    "R7": "restored configs and update-state free of gate paths",
}
DESKTOP = {"D1": "Desktop MCP processes", "D2": "new server_start diagnostics"}
REVIEWED = b"Existing reviewed security bounds preserved"
DEADLINE = 600


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def json_write(path: Path, value) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as file:
        json.dump(value, file, indent=2)
        file.flush()
        os.fsync(file.fileno())
    temporary.replace(path)


def kill_tree(proc) -> None:
    if proc.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill.exe", "/pid", str(proc.pid), "/t", "/f"],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        if proc.poll() is None:
            proc.kill()
    proc.wait(timeout=30)


class TimedServer(gate92a.Server):
    """Reuse the 92a wire reader and protocol with Desktop's cwd and an stderr pipe."""

    def __init__(self, cmd, out, tag, cwd, env):
        self.lines = queue.Queue()
        self.bad_lines = []
        self.n_lines = 0
        self.next_id = 1
        self.stdout_log = (out / f"{tag}-stdout.jsonl").open("w", encoding="utf-8")
        try:
            self.stderr_log = (out / f"{tag}-stderr.log").open("w", encoding="utf-8")
            self.spawn = time.perf_counter()
            self.proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except BaseException:
            self.stdout_log.close()
            if hasattr(self, "stderr_log"):
                self.stderr_log.close()
            raise
        self.readers = [threading.Thread(target=read, daemon=True)
                        for read in (self._read, self.read_stderr)]
        for reader in self.readers:
            reader.start()

    def read_stderr(self):
        for raw in self.proc.stderr:
            elapsed = time.perf_counter() - self.spawn
            self.stderr_log.write(f"{elapsed:.6f}s {raw.decode('utf-8', 'replace').rstrip()}\n")
            self.stderr_log.flush()

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=30)
        finally:
            kill_tree(self.proc)
            for reader in self.readers:
                reader.join(timeout=10)
            if any(reader.is_alive() for reader in self.readers):
                raise RuntimeError("MCP stdout/stderr stayed open after shutdown")
            for file in (self.proc.stdout, self.proc.stderr, self.stdout_log, self.stderr_log):
                file.close()


class Gate:
    def __init__(self, args):
        self.args = args
        self.out = args.out.resolve()
        self.snapshot = self.out / "snapshot"
        self.manifest = self.snapshot / "manifest.json"
        if args.selftest:
            fixture = args.selftest.resolve()
            self.root = fixture / "local" / "microclaw"
            self.appdata = fixture / "roaming"
            self.shortcut = fixture / "desktop" / "Microclaw.lnk"
            os.environ.update(APPDATA=str(self.appdata), LOCALAPPDATA=str(self.root.parent))
            self.cwd = fixture / "system32"
        else:
            self.root = Path(os.environ["LOCALAPPDATA"]).resolve() / "microclaw"
            self.appdata = Path(os.environ["APPDATA"]).resolve()
            self.shortcut = desktop_dir() / "Microclaw.lnk"
            self.cwd = Path(r"C:\WINDOWS\system32")
        self.configs = gate92a.desktop_config_paths()
        self.marker = self.root.parent / "microclaw.92e-in-progress"
        for path in (self.out, *self.out.parents):
            if path == self.root or (path.parent == self.root.parent
                                    and path.name.casefold().startswith("microclaw.92e-")):
                raise ValueError("evidence must be outside the install and recovery trees")
        if self.out in (self.marker, *self.configs, self.shortcut):
            raise ValueError("evidence must be a separate directory")
        self.out.mkdir(parents=True, exist_ok=True)
        self.results = {}
        self.labels = RUN | RESTORE | DESKTOP

    def log(self, line):
        with (self.out / "gate.log").open("a", encoding="utf-8") as file:
            print(line, file=file)
        print(line, flush=True)

    def limb(self, key, status, detail=""):
        self.results[key] = status
        self.log(f"{status:14} {key} {self.labels[key]}  {detail}")

    def check(self, key, fn, status="PASS"):
        try:
            self.limb(key, status, fn() or "")
        except Exception as exc:
            self.limb(key, "FAIL", f"{type(exc).__name__}: {exc}")
            return False
        return True

    def finish(self, phase, labels, completed=True):
        for key in labels:
            if key not in self.results:
                self.limb(key, "NOT EXERCISED", "prerequisite did not complete")
        passed = completed and all(self.results[key] in ("PASS", "MEASURED", "INFO")
                     or (key in ("S2", "R6") and self.results[key] == "NOT EXERCISED")
                     for key in labels)
        self.log(f"PHASE {phase.upper()} {'PASSED' if passed else 'FAILED'}")
        return 0 if passed else 1

    def processes(self):
        if self.args.selftest:
            return []
        script = ("$ErrorActionPreference='Stop'; Get-CimInstance Win32_Process | "
                  "Select-Object Name,ProcessId,ParentProcessId,ExecutablePath,CommandLine | "
                  "ConvertTo-Json -Compress")
        result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                timeout=120, check=True)
        rows = json.loads(result.stdout)
        return rows if isinstance(rows, list) else [rows]

    @staticmethod
    def desktop_quit(rows):
        matches = [f"PID {row.get('ProcessId')} ExecutablePath={row.get('ExecutablePath')!r}"
                   for row in rows if (row.get("Name") or "").casefold() == "claude.exe"]
        if matches:
            raise RuntimeError("quit Desktop via the tray and close matching Claude CLI processes: "
                               + ", ".join(matches))

    @staticmethod
    def idle(rows, *trees):
        busy = [row["ProcessId"] for row in rows
                if any(gate92c.under(row.get("ExecutablePath"), tree) for tree in trees)]
        if busy:
            raise RuntimeError(f"install processes still running: {busy}")

    def find_uv(self):
        if self.args.selftest:
            return "selftest installer does not need uv"
        result = subprocess.run(["where.exe", "uv"], cwd=REPO, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=10)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.splitlines()[-1]
        fallback = Path(os.environ["USERPROFILE"]) / ".local" / "bin" / "uv.exe"
        if fallback.is_file():
            return str(fallback)
        raise RuntimeError("uv missing from PATH and installer fallback")

    def reviewed_file(self):
        path = self.appdata / "microclaw" / "safety_config.yaml"
        if not path.is_file():
            raise FileNotFoundError(path)
        return f"{path}; installer must confirm review"

    def outstanding(self):
        leftovers = [self.marker, *self.root.parent.glob("microclaw.92e-aside-*"),
                     *self.root.parent.glob("microclaw.92e-fresh*")]
        for path in leftovers:
            if path.exists():
                detail = path.read_text(encoding="utf-8") if path == self.marker else str(path)
                raise RuntimeError(f"outstanding recovery: {detail}")
        if self.snapshot.exists():
            raise RuntimeError(f"No run is outstanding. Delete {self.out} or choose another --out.")

    def bridge(self):
        if self.args.selftest:
            self.limb("P6", "INFO", "TCP probe bypassed; 92b fake supplies the rig")
            return True

        def connect():
            with socket.create_connection(("127.0.0.1", 4827), timeout=3):
                return "127.0.0.1:4827"

        return self.check("P6", connect)

    def pause_probe(self):
        if self.args.selftest:
            self.limb("P7", "INFO", "Windows pause probe bypassed in selftest")
            return True

        def probe():
            result = subprocess.run(
                ["cmd.exe", "/d", "/c", "pause >nul & echo 92e-pause-returned"],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5,
            )
            if result.returncode or "92e-pause-returned" not in result.stdout.splitlines():
                raise RuntimeError(f"pause probe exit {result.returncode}: {result.stdout} {result.stderr}")
            return "92e-pause-returned within 5 s"

        return self.check("P7", probe)

    def preflight(self):
        try:
            rows = self.processes()
        except Exception as exc:
            self.limb("P1", "FAIL", f"Win32_Process: {exc}")
            self.limb("P2", "NOT EXERCISED", "Win32_Process unavailable")
            process_ok = False
        else:
            process_ok = all([self.check("P1", lambda: self.desktop_quit(rows)),
                              self.check("P2", lambda: self.idle(rows, self.root))])
        checks = [self.check("P3", self.find_uv), self.check("P4", self.reviewed_file),
                  self.check("P5", self.outstanding), self.bridge(),
                  self.pause_probe()]
        return process_ok and all(checks)

    @staticmethod
    def code_get():
        claude = shutil.which("claude")
        if not claude:
            return None
        result = subprocess.run([claude, "mcp", "get", "microclaw"], stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, errors="replace", timeout=60)
        return dict(exit=result.returncode, stdout=result.stdout, stderr=result.stderr)

    @staticmethod
    def code_missing(entry):
        return entry["exit"] != 0 and "no mcp server found" in (
            entry["stdout"] + entry["stderr"]).casefold()

    @staticmethod
    def backups(path):
        pattern = re.compile(re.escape(path.name) + r"\.bak-\d{8}-\d{6}-\d{6}")
        return [p for p in path.parent.glob(path.name + ".bak-*") if pattern.fullmatch(p.name)]

    def take_snapshot(self):
        stamp = now().strftime("%Y%m%d-%H%M%S-%f")
        self.snapshot.mkdir()
        data = {
            "since_ns": time.time_ns(), "out": str(self.out), "root": str(self.root),
            "aside": str(self.root.with_name(f"microclaw.92e-aside-{stamp}")),
            "fresh1": str(self.root.with_name(f"microclaw.92e-fresh1-{stamp}")),
            "tree_inode": self.root.stat().st_ino if self.root.exists() else None,
            "active_slot_sha256": gate92c.sha256(self.root / "active-slot.txt"),
            "files": [],
        }
        code = self.code_get()
        data["code"] = code
        if code is None:
            self.limb("S2", "NOT EXERCISED", "claude not on PATH")
        elif code["exit"] == 0 or self.code_missing(code):
            self.limb("S2", "PASS", f"saved claude mcp get exit {code['exit']}")
        else:
            self.limb("S2", "FAIL", f"could not establish prior entry: {code}")
        for path in [*self.configs, self.shortcut]:
            is_config = path != self.shortcut
            backup = None
            try:
                original = path.read_bytes()
            except FileNotFoundError:
                digest = None
            else:
                backup = f"file-{len(data['files'])}"
                saved = self.snapshot / backup
                with saved.open("wb") as file:
                    file.write(original)
                    file.flush()
                    os.fsync(file.fileno())
                digest = gate92c.sha256(saved)
            data["files"].append(dict(path=str(path), backup=backup, sha256=digest,
                                      config=is_config, old_backups=[p.name for p in self.backups(path)]
                                      if is_config else []))
        json_write(self.manifest, data)
        return data

    def mark(self):
        # Publish a complete pointer exclusively, before touching production state.
        # The clone and LocalAppData may be on different volumes.
        with tempfile.NamedTemporaryFile(dir=self.marker.parent, delete=False,
                                         mode="w", encoding="utf-8") as file:
            pointer = Path(file.name)
            file.write(str(self.manifest))
            file.flush()
            os.fsync(file.fileno())
        try:
            os.link(pointer, self.marker)
        finally:
            pointer.unlink()

    def next_restore(self):
        self.log(f'Run & "{sys.executable}" "{Path(__file__).resolve()}" restore --out "{self.out}"')

    def install(self, cycle):
        prefix = f"C{cycle}"
        output = self.out / f"cycle-{cycle}-installer.log"
        env = os.environ.copy()
        env.pop("MICROCLAW_SRC", None)
        env.pop("PYTHONPROFILEIMPORTTIME", None)
        cmd = ([sys.executable, str(self.args.selftest.resolve() / "install.py")]
               if self.args.selftest else ["cmd.exe", "/d", "/c", "install.bat"])
        start = time.perf_counter()
        try:
            with output.open("wb") as file:
                proc = subprocess.Popen(cmd, cwd=REPO, env=env, stdin=subprocess.DEVNULL,
                                        stdout=file, stderr=subprocess.STDOUT)
                try:
                    code = proc.wait(timeout=DEADLINE)
                finally:
                    kill_tree(proc)
            self.limb(prefix + "B", "PASS" if code == 0 else "FAIL",
                      f"exit {code}; {time.perf_counter() - start:.6f} s; {output.name}")
        except Exception as exc:
            self.limb(prefix + "B", "FAIL", f"{time.perf_counter() - start:.6f} s; {exc}")
        def reviewed():
            if not output.is_file() or REVIEWED not in output.read_bytes():
                raise RuntimeError(f"missing installer line: {REVIEWED.decode()}")
            return REVIEWED.decode()

        self.check(prefix + "C", reviewed)
        launcher = self.root / "microclaw-mcp.cmd"
        self.limb(prefix + "D", "PASS" if launcher.is_file() else "FAIL", str(launcher))
        return all(self.results[prefix + suffix] == "PASS" for suffix in "BCD")

    def launch_command(self):
        entries = gate92c.desktop_entries()
        commands = []
        for path, entry in entries.items():
            if entry in ("absent", "no file"):
                continue
            if not isinstance(entry, dict):
                raise ValueError(f"{path}: {entry}")
            commands.append([entry["command"], *entry.get("args", [])])
        if commands:
            compared = commands
            if not self.args.selftest:
                compared = [[arg.casefold() for arg in command] for command in commands]
            if any(command != compared[0] for command in compared):
                raise ValueError("Desktop configs disagree on launch command")
            if not self.args.selftest:
                expected = gate92c.expected_entry(self.root)
                if compared[0] != [arg.casefold() for arg in [expected["command"], *expected["args"]]]:
                    raise ValueError("Desktop command does not match the freshly installed launcher")
            return commands[0]
        if self.args.selftest:
            raise ValueError("fake installer did not register a command")
        return ["cmd.exe", "/d", "/c", str(self.root / "microclaw-mcp.cmd")]

    def measure(self, cycle, warm):
        prefix = f"C{cycle}"
        init_id, list_id, gap_id = [prefix + suffix for suffix in ("HIJ" if warm else "EFG")]
        tag = f"cycle-{cycle}-{'warm' if warm else 'cold'}"
        profiled = cycle == 2 and not warm
        annotation = " (perturbed by import profiler)" if profiled else ""
        env = os.environ.copy()
        env.pop("MICROCLAW_FROM_SHORTCUT", None)
        env.pop("PYTHONPROFILEIMPORTTIME", None)
        if profiled:
            env["PYTHONPROFILEIMPORTTIME"] = "1"
        current = init_id
        try:
            cmd = self.launch_command()
            self.log(f"{tag}{annotation} cwd={self.cwd} argv={json.dumps(cmd)}")
            server = TimedServer(cmd, self.out, tag, self.cwd, env)
            try:
                deadline = server.spawn + DEADLINE
                server.request("initialize", {
                    "protocolVersion": gate92a.PROTOCOL, "capabilities": {},
                    "clientInfo": {"name": "92e-gate", "version": "1"},
                }, timeout=deadline - time.perf_counter())
                init = time.perf_counter() - server.spawn
                self.limb(init_id, "MEASURED", f"spawn to initialize {init:.6f} s{annotation}")
                current = list_id
                server.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
                # The product awaits startup before replying, so a short list is final.
                reply = server.request("tools/list", timeout=deadline - time.perf_counter())
                elapsed = time.perf_counter() - server.spawn
                count = len(reply["tools"])
                if count < 50:
                    try:
                        diagnosis = server.request("tools/call", {
                            "name": "microclaw_start", "arguments": {},
                        }, timeout=5)
                        detail = repr(gate92c.gate92b.text_of(diagnosis)[:300])
                    except Exception as exc:
                        detail = f"diagnostic unavailable ({type(exc).__name__}: {exc})"
                    self.limb(list_id, "FAIL", f"{count} tools at {elapsed:.6f} s from spawn"
                              f"{annotation}; microclaw_start says {detail}")
                    return False
                self.limb(list_id, "MEASURED",
                          f"spawn to full tools/list {elapsed:.6f} s; {count} tools{annotation}")
                self.limb(gap_id, "MEASURED", f"gap {elapsed - init:.6f} s{annotation}")
                return True
            finally:
                server.close()
        except Exception as exc:
            self.limb(current, "FAIL", f"{tag}: {exc}")
            return False

    def run(self):
        owned = False
        success = False
        try:
            if not self.preflight():
                return
            try:
                data = self.take_snapshot()
            except Exception as exc:
                self.limb("S1", "FAIL", str(exc))
                return
            self.limb("S1", "PASS", str(self.manifest))
            if self.results["S2"] == "FAIL":
                return
            self.mark()
            owned = True
            rows = self.processes()
            self.desktop_quit(rows)
            self.idle(rows, self.root)
            if data["tree_inode"] is not None:
                self.root.rename(data["aside"])
            self.limb("S3", "PASS", data["aside"] if data["tree_inode"] is not None
                      else "original install absent")
            self.limb("M0", "INFO", "new slot venv; uv cache warm (not cleared); installer "
                      "compiles bytecode and runs slot Python before MCP; Desktop quit")
            for cycle in (1, 2):
                if cycle == 2:
                    rows = self.processes()
                    self.desktop_quit(rows)
                    self.idle(rows, self.root)
                    self.root.rename(data["fresh1"])
                absent = not self.root.exists()
                self.limb(f"C{cycle}A", "PASS" if absent else "FAIL", str(self.root))
                if not absent or not self.install(cycle):
                    return
                cold = self.measure(cycle, warm=False)
                warm = self.measure(cycle, warm=True)
                if not (cold and warm):
                    return
            json_write(self.out / "run-ended.json", now().isoformat())
            success = True
        except (Exception, KeyboardInterrupt) as exc:
            self.log(f"RUN ERROR {type(exc).__name__}: {exc}")
            if owned and "S3" not in self.results:
                self.limb("S3", "FAIL", str(exc))
        finally:
            if owned and not success:
                self.log("Run failed. Restoring snapshot.")
                self.restore()
                if self.marker.exists():
                    self.next_restore()
        if success:
            self.log("Open Claude Desktop and make the G1 and G2 observations. Then run:")
            self.log(f'& "{sys.executable}" "{Path(__file__).resolve()}" desktop --out "{self.out}"')
            self.log("Quit Claude Desktop fully after collecting evidence.")
            self.next_restore()

    def restore_tree(self, data):
        aside, fresh1 = Path(data["aside"]), Path(data["fresh1"])
        inode = data["tree_inode"]
        if aside.exists():
            if inode is None or aside.stat().st_ino != inode:
                raise RuntimeError(f"unexpected tree at {aside}")
            if self.root.exists():
                shutil.rmtree(self.root)
            aside.rename(self.root)
        elif inode is None and self.root.exists():
            shutil.rmtree(self.root)
        elif inode is not None and (not self.root.exists() or self.root.stat().st_ino != inode):
            raise RuntimeError(f"cannot locate original tree at {aside} or {self.root}")
        if fresh1.exists():
            shutil.rmtree(fresh1)
        if gate92c.sha256(self.root / "active-slot.txt") != data["active_slot_sha256"]:
            raise RuntimeError("active-slot.txt differs from snapshot")
        return "prior tree and selector verified" if inode is not None else "prior tree absent"

    def restore_files(self, entries):
        failures = []
        for entry in entries:
            path = Path(entry["path"])
            try:
                if entry["backup"] is None:
                    path.unlink(missing_ok=True)
                else:
                    source = self.snapshot / entry["backup"]
                    if gate92c.sha256(source) != entry["sha256"]:
                        raise RuntimeError("saved bytes do not match manifest")
                    path.write_bytes(source.read_bytes())
                if gate92c.sha256(path) != entry["sha256"]:
                    raise RuntimeError("restored bytes do not match manifest")
            except Exception as exc:
                failures.append(f"{path}: {exc}")
        if failures:
            raise RuntimeError("; ".join(failures))
        return f"{len(entries)} file(s) verified by SHA-256 or absence"

    def restore_backups(self, entries, since_ns):
        def new_backups(entry):
            return [path for path in self.backups(Path(entry["path"]))
                    if path.name not in entry["old_backups"] and path.stat().st_mtime_ns >= since_ns]

        removed = 0
        failures = []
        for entry in entries:
            try:
                for path in new_backups(entry):
                    path.unlink()
                    removed += 1
                if new_backups(entry):
                    raise RuntimeError("new backups remain")
            except Exception as exc:
                failures.append(f"{entry['path']}: {exc}")
        if failures:
            raise RuntimeError("; ".join(failures))
        return f"{removed} new backup(s) deleted"

    def restore_code(self, saved, current):
        if current == saved:
            return "get output and exit unchanged"
        if saved is not None and current is not None and self.code_missing(saved):
            result = subprocess.run([shutil.which("claude"), "mcp", "remove", "microclaw", "-s", "user"],
                                    stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
            after = self.code_get()
            if after is not None and self.code_missing(after):
                return "entry absent again"
            raise RuntimeError(f"remove exit {result.returncode}: {result.stdout}{result.stderr}; after={after}")
        raise RuntimeError(f"restore Claude Code by hand, then retry. Saved get result: {saved}")

    def verify_paths(self, configs):
        out_name = str(self.out).casefold().replace("\\", "/")
        for path in [*(Path(entry["path"]) for entry in configs), self.root / "update-state.json"]:
            if path.is_file():
                raw = path.read_text(encoding="utf-8-sig", errors="replace").casefold()
                raw = raw.replace("\\\\", "/").replace("\\", "/")
                if out_name in raw or "92e-" in raw:
                    raise RuntimeError(f"gate path found in {path}")
        return "no evidence or 92e paths found"

    def restore(self):
        try:
            rows = self.processes()
            self.desktop_quit(rows)
            if not self.marker.exists():
                self.log("Nothing to restore.")
                return 0
            if Path(self.marker.read_text(encoding="utf-8")) != self.manifest:
                raise RuntimeError("outstanding snapshot is at " + self.marker.read_text(encoding="utf-8"))
            data = json.loads(self.manifest.read_text(encoding="utf-8"))
            if data["root"] != str(self.root) or data["out"] != str(self.out):
                raise RuntimeError("manifest does not match this install and evidence directory")
            self.idle(rows, self.root, Path(data["aside"]), Path(data["fresh1"]))
        except Exception as exc:
            self.limb("R1", "FAIL", str(exc))
            return self.finish("restore", RESTORE)

        self.limb("R1", "PASS")
        configs = [entry for entry in data["files"] if entry["config"]]
        shortcuts = [entry for entry in data["files"] if not entry["config"]]
        self.check("R2", lambda: self.restore_tree(data))
        self.check("R3", lambda: self.restore_files(configs))
        self.check("R4", lambda: self.restore_backups(configs, data["since_ns"]))
        self.check("R5", lambda: self.restore_files(shortcuts))
        try:
            current = self.code_get()
            if data["code"] is None and current is None:
                self.limb("R6", "NOT EXERCISED", "claude absent from PATH before and after")
            else:
                self.limb("R6", "PASS", self.restore_code(data["code"], current))
        except Exception as exc:
            self.limb("R6", "FAIL", str(exc))
        self.check("R7", lambda: self.verify_paths(configs))
        if all(self.results[key] == "PASS" or (key == "R6" and
               self.results[key] == "NOT EXERCISED") for key in RESTORE):
            try:
                self.marker.unlink()
            except OSError as exc:
                self.log(f"RESTORE ERROR could not clear recovery marker: {exc}")
                return self.finish("restore", RESTORE, completed=False)
        return self.finish("restore", RESTORE)

    def desktop(self):
        def processes():
            rows = [row for row in self.processes()
                    if gate92c.under(row.get("ExecutablePath"), self.root)
                    and re.search(r'\.exe"?\s+mcp(?:\s|$)', row.get("CommandLine") or "", re.I)]
            gate92c.save(self.out, "desktop-processes.json", rows)
            return f"{len(rows)} process(es)" if rows else ""

        def diagnostics():
            ended = json.loads((self.out / "run-ended.json").read_text(encoding="utf-8"))
            since = dt.datetime.fromisoformat(ended)
            found = []
            for path in gate92c.acquisition_files(self.root, since):
                for record in gate92c.records(path):
                    if record.get("type") == "server_start" and dt.datetime.fromisoformat(record["at"]) >= since:
                        found.append(dict(file=str(path), record=record))
            gate92c.save(self.out, "desktop-server-start.json", found)
            return f"{len(found)} record(s)" if found else ""

        for key, collect in (("D1", processes), ("D2", diagnostics)):
            try:
                detail = collect()
                self.limb(key, "PASS" if detail else "FAIL", detail or "none observed")
            except Exception as exc:
                self.limb(key, "FAIL", f"{type(exc).__name__}: {exc}")
        return self.finish("desktop", DESKTOP)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("run", "desktop", "restore"))
    parser.add_argument("--out", required=True, type=Path, help="evidence directory")
    parser.add_argument("--selftest", type=Path, help="fixture directory, for the Mac selftest only")
    args = parser.parse_args()
    if args.selftest and os.name == "nt":
        parser.error("--selftest requires a non-Windows fixture")
    if not args.selftest and os.name != "nt":
        parser.error("production gate requires Windows")
    gate = Gate(args)
    if args.phase == "run":
        gate.run()
        return gate.finish("run", RUN)
    return getattr(gate, args.phase)()


if __name__ == "__main__":
    sys.exit(main())
