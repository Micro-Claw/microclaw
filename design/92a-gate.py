"""design/92 block 92a demo-machine gate: `microclaw mcp` over a real pipe.

Stdlib only. It launches the server exactly as a host would, speaks JSON-RPC
line by line, and keeps **every** stdout line, so a stray print from MicroClaw,
pycromanager, Java or a child process is evidence, not a parse error lost in a
client library. Each limb reports PASS / FAIL / NOT EXERCISED on its own; the
exit code is nonzero if any limb did not pass.

  python design/92a-gate.py --out <dir>                    # automated limbs (L1-L9)
  python design/92a-gate.py --register | --unregister      # Claude Desktop entry

`--server` replaces the server command (the selftest points it at a fake rig).
"""

from __future__ import annotations

import argparse
import base64
import datetime
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

SERVER_NAME = "microclaw-92a"
PROTOCOL = "2025-06-18"
RESULTS: list[tuple[str, str, str]] = []


def limb(name: str, status: str, detail: str = "") -> None:
    RESULTS.append((name, status, detail))
    print(f"{status:14} {name}  {detail}", flush=True)


class Server:
    """One server process; every stdout line is kept and checked."""

    def __init__(self, cmd: list[str], out: Path, tag: str):
        self.stdout_log = (out / f"{tag}-stdout.jsonl").open("w", encoding="utf-8")
        self.stderr_path = out / f"{tag}-stderr.log"
        self.proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=self.stderr_path.open("wb"), bufsize=0,
        )
        self.lines: queue.Queue = queue.Queue()
        self.bad_lines: list[str] = []
        self.n_lines = 0
        self.next_id = 1
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        for raw in self.proc.stdout:
            text = raw.decode("utf-8", "replace").rstrip("\r\n")
            self.n_lines += 1
            self.stdout_log.write(text + "\n")
            self.stdout_log.flush()
            try:
                msg = json.loads(text)
                if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
                    raise ValueError("not JSON-RPC 2.0")
            except ValueError:
                self.bad_lines.append(text)
                continue
            self.lines.put(msg)
        self.lines.put(None)

    def send(self, msg: dict) -> None:
        self.proc.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def request(self, method: str, params: dict | None = None, timeout: float = 120) -> dict:
        rid = self.next_id
        self.next_id += 1
        self.send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
        deadline = time.monotonic() + timeout
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError(f"{method}: no reply in {timeout:.0f} s")
            msg = self.lines.get(timeout=left)
            if msg is None:
                raise RuntimeError(f"{method}: server closed stdout (exit {self.proc.poll()})")
            if msg.get("id") == rid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg["result"]
            # Notifications and server requests are logged in stdout-*.jsonl.

    def initialize(self) -> dict:
        result = self.request("initialize", {
            "protocolVersion": PROTOCOL, "capabilities": {},
            "clientInfo": {"name": "92a-gate", "version": "1"},
        })
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return result

    def call(self, name: str, arguments: dict | None = None, timeout: float = 120) -> dict:
        return self.request("tools/call", {"name": name, "arguments": arguments or {}}, timeout)

    def close(self) -> None:
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=20)
        except Exception:
            self.proc.kill()
        time.sleep(0.2)  # let the reader drain the last lines
        self.stdout_log.close()


def text_of(result: dict) -> str:
    return "\n".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")


def run_live(cmd: list[str], out: Path) -> None:
    srv = Server(cmd, out, "live")
    try:
        try:
            info = srv.initialize()
            limb("L1 handshake", "PASS", f"server {info.get('serverInfo')} protocol {info.get('protocolVersion')}")
        except Exception as exc:
            limb("L1 handshake", "FAIL", repr(exc))
            for name in ("L2 tools listed", "L3 microclaw_start", "L4 snap image",
                         "L5 confirmation declined"):
                limb(name, "NOT EXERCISED", "no handshake")
            return

        names: list[str] = []
        try:
            names = [t["name"] for t in srv.request("tools/list")["tools"]]
            ok = "microclaw_start" in names and len(names) > 50
            limb("L2 tools listed", "PASS" if ok else "FAIL", f"{len(names)} tools")
        except Exception as exc:
            limb("L2 tools listed", "FAIL", repr(exc))

        if names == ["microclaw_start"]:
            # Startup refused: the only useful thing left is to show why.
            diag = text_of(srv.call("microclaw_start"))
            (out / "live-start.txt").write_text(diag, encoding="utf-8")
            for name in ("L3 microclaw_start", "L4 snap image", "L5 confirmation declined"):
                limb(name, "NOT EXERCISED", "startup refused - see live-start.txt: " + diag[:160].replace("\n", " "))
            return

        try:
            t0 = time.perf_counter()
            start = text_of(srv.call("microclaw_start"))
            (out / "live-start.txt").write_text(start, encoding="utf-8")
            ok = "## Current system state" in start and len(start) > 20000
            limb("L3 microclaw_start", "PASS" if ok else "FAIL",
                 f"{len(start)} chars in {time.perf_counter() - t0:.1f} s")
        except Exception as exc:
            limb("L3 microclaw_start", "FAIL", repr(exc))

        try:
            res = srv.call("snap_and_analyze", {"return_thumbnail": True})
            images = [c for c in res.get("content", []) if c.get("type") == "image"]
            png = base64.b64decode(images[0]["data"]) if images else b""
            ok = bool(images) and images[0].get("mimeType") == "image/png" and png[:8] == b"\x89PNG\r\n\x1a\n"
            (out / "live-snap.png").write_bytes(png)
            limb("L4 snap image", "PASS" if ok else "FAIL",
                 f"{len(images)} image(s), {len(png)} PNG bytes; text: {text_of(res)[:120]}")
        except Exception as exc:
            limb("L4 snap image", "FAIL", repr(exc))

        try:
            key = "gate_92a_must_not_save"
            res = text_of(srv.call("save_knowledge", {
                "category": "samples", "key": key, "value": {"note": "92a gate"}}))
            payload = json.loads(res)
            after = text_of(srv.call("get_knowledge", {}))
            ok = "microclaw serve" in payload.get("confirmation", "") and key not in after
            limb("L5 confirmation declined", "PASS" if ok else "FAIL",
                 f"confirmation={payload.get('confirmation')!r}; key saved={key in after}")
        except Exception as exc:
            limb("L5 confirmation declined", "FAIL", repr(exc))
    finally:
        srv.close()
        report_stdout("L6 stdout is only JSON-RPC (live)", srv)


def run_refused(cmd: list[str], out: Path) -> None:
    missing = out / "no-such-bounds.yaml"
    # --safety-config is a top-level option: it goes before the subcommand.
    refused_cmd = cmd[:-1] + ["--safety-config", str(missing), cmd[-1]]
    srv = Server(refused_cmd, out, "refused")
    try:
        srv.initialize()
        names = [t["name"] for t in srv.request("tools/list")["tools"]]
        diag = text_of(srv.call("microclaw_start"))
        (out / "refused-start.txt").write_text(diag, encoding="utf-8")
        ok = names == ["microclaw_start"] and "No safety config" in diag and "microclaw serve" in diag
        limb("L7 refused config gives the setup diagnostic", "PASS" if ok else "FAIL",
             f"tools={names}; diagnostic: {diag[:160]!r}")
    except Exception as exc:
        limb("L7 refused config gives the setup diagnostic", "FAIL", repr(exc))
    finally:
        srv.close()
        report_stdout("L8 stdout is only JSON-RPC (refused)", srv)


def run_pair(cmd: list[str], out: Path) -> None:
    """Desktop starts two server processes ~1.5 s apart (probe 2): one serves
    the model, one serves the card. Both must start against the same rig."""
    servers = [Server(cmd, out, f"pair{i}") for i in (1, 2)]
    details, ok = [], True
    try:
        for i, srv in enumerate(servers, 1):
            try:
                srv.initialize()
                n = len(srv.request("tools/list")["tools"])
                start = text_of(srv.call("microclaw_start"))
                good = n > 50 and "## Current system state" in start
                details.append(f"server {i}: {n} tools, start {len(start)} chars")
                ok = ok and good
            except Exception as exc:
                details.append(f"server {i}: {exc!r}")
                ok = False
    finally:
        for srv in servers:
            srv.close()
    for i, srv in enumerate(servers, 1):
        if srv.bad_lines:
            details.append(f"server {i} stdout: {srv.bad_lines[:2]!r}")
            ok = False
    limb("L9 two servers side by side", "PASS" if ok else "FAIL", "; ".join(details))


def report_stdout(name: str, srv: Server) -> None:
    if srv.n_lines == 0:
        limb(name, "NOT EXERCISED", "no stdout at all")
    elif srv.bad_lines:
        limb(name, "FAIL", f"{len(srv.bad_lines)} of {srv.n_lines} lines: {srv.bad_lines[:3]!r}")
    else:
        limb(name, "PASS", f"{srv.n_lines} lines, all JSON-RPC")


# --- Claude Desktop registration (gate-only; 92c owns the real one) ----------

def desktop_config_paths() -> list[Path]:
    """Every Claude Desktop config location on this machine (design/92 probe)."""
    found = []
    appdata, local = os.environ.get("APPDATA"), os.environ.get("LOCALAPPDATA")
    if appdata and (Path(appdata) / "Claude").is_dir():
        found.append(Path(appdata) / "Claude" / "claude_desktop_config.json")
    if local and (Path(local) / "Packages").is_dir():
        for pkg in sorted((Path(local) / "Packages").glob("Claude_*")):
            if (pkg / "LocalCache" / "Roaming" / "Claude").is_dir():
                found.append(pkg / "LocalCache" / "Roaming" / "Claude" / "claude_desktop_config.json")
    if local and (Path(local) / "Claude-Data").is_dir():
        found += [d / "claude_desktop_config.json"
                  for d in sorted((Path(local) / "Claude-Data").glob("claude_*")) if d.is_dir()]
    return found


def register(cmd: list[str], remove: bool) -> int:
    paths = desktop_config_paths()
    if not paths:
        print("No Claude Desktop config folder found. Open Claude Desktop once, quit it, retry.")
        print("REGISTRATION FAILED")
        return 1
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    for path in paths:
        text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
        if text:
            path.with_name(path.name + f".bak-{stamp}").write_text(text, encoding="utf-8")
        config = json.loads(text) if text.strip() else {}
        servers = config.setdefault("mcpServers", {})
        if remove:
            servers.pop(SERVER_NAME, None)
        else:
            servers[SERVER_NAME] = {"command": cmd[0], "args": cmd[1:]}
        path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")  # no BOM
        print(f"{'removed from' if remove else 'written to'} {path}")
    if not remove:
        print("Server command: " + " ".join(cmd))
    print("UNREGISTERED" if remove else "REGISTERED")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="block92a-evidence")
    ap.add_argument("--register", action="store_true")
    ap.add_argument("--unregister", action="store_true")
    ap.add_argument("--server", nargs=argparse.REMAINDER,
                    help="server command; must end with the `mcp` subcommand")
    args = ap.parse_args()
    # Default: this interpreter, which the runbook requires to be the gate venv's.
    cmd = args.server or [sys.executable, "-m", "microclaw", "mcp"]
    if args.register or args.unregister:
        return register(cmd, remove=args.unregister)

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    print(f"server: {' '.join(cmd)}\nevidence: {out}\n", flush=True)
    run_live(cmd, out)
    run_refused(cmd, out)
    run_pair(cmd, out)
    (out / "limbs.json").write_text(json.dumps(RESULTS, indent=2), encoding="utf-8")
    failed = [r for r in RESULTS if r[1] != "PASS"]
    print(f"\n{len(RESULTS) - len(failed)} of {len(RESULTS)} limbs passed")
    print("BLOCK 92a AUTOMATED LIMBS PASSED" if not failed else "BLOCK 92a AUTOMATED LIMBS: NOT ALL PASSED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
