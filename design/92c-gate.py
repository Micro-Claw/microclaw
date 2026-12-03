"""design/92 block 92c demo-machine gate: install, registration, update, quit.

Run with the INSTALLED slot's interpreter (the runbook resolves it from
active-slot.txt), because 92c is about what install.bat and the updater build.
Each phase prints one line per limb, PASS / FAIL / NOT EXERCISED / MEASURED, and
exits nonzero unless every scored limb passed. MEASURED is a number this gate
exists to record (R168's first start, R169's quit), not a pass.

  python design/92c-gate.py install  --out <dir>   # after install.bat, Desktop QUIT
  python design/92c-gate.py slot     --out <dir>   # which slot Desktop's servers run from
  python design/92c-gate.py quit     --out <dir>   # after quitting Desktop mid-timelapse
  python design/92c-gate.py stage    --out <dir> --expect staged|deferred
  python design/92c-gate.py removed  --out <dir>   # after `microclaw register-mcp --remove`
  python design/92c-gate.py cleanup  --out <dir>   # retract the gate's staged slot; zip

Process listings come from Win32_Process through PowerShell, never from the
product's own enumerator: the gate must not score `_slot_in_use` with itself.
`--home` and `--server` exist for the selftest only.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
_spec = importlib.util.spec_from_file_location("gate92b", HERE / "92b-gate.py")
gate92b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate92b)
gate92a = gate92b.gate92a
limb, RESULTS = gate92b.limb, gate92b.RESULTS
NOW = datetime.datetime.now(datetime.timezone.utc)
SERVER = "microclaw"


def home(args) -> Path:
    if args.home:
        return Path(args.home).resolve()
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "microclaw"


def active_slot(root: Path) -> str:
    return (root / "active-slot.txt").read_text(encoding="ascii").strip()


def sha256(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def processes() -> list[dict] | None:
    """Every process with an executable path, from Win32_Process. None = could not list."""
    if os.name != "nt":
        return None
    ps = ("Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,"
          "ExecutablePath,CommandLine | ConvertTo-Json -Compress")
    done = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True,
                          text=True, stdin=subprocess.DEVNULL, timeout=120)
    if done.returncode:
        return None
    rows = json.loads(done.stdout or "[]")
    return rows if isinstance(rows, list) else [rows]


def under(path: str | None, folder: Path) -> bool:
    return bool(path) and str(path).casefold().startswith(str(folder).casefold().rstrip("\\/") + os.sep)


def slot_processes(root: Path, rows: list[dict]) -> dict[str, list[dict]]:
    return {s: [r for r in rows if under(r.get("ExecutablePath"), root / f"env-{s}")] for s in "ab"}


def save(out: Path, name: str, value) -> None:
    (out / name).write_text(json.dumps(value, indent=2, default=str), encoding="utf-8")


def expected_entry(root: Path) -> dict:
    comspec = os.environ.get("ComSpec") or str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "cmd.exe")
    return {"command": comspec, "args": ["/d", "/c", str(root / "microclaw-mcp.cmd")]}


def desktop_entries() -> dict[str, dict | str]:
    found = {}
    for path in gate92a.desktop_config_paths():
        try:
            config = json.loads(path.read_text(encoding="utf-8-sig"))
            found[str(path)] = (config.get("mcpServers") or {}).get(SERVER, "absent")
        except FileNotFoundError:
            found[str(path)] = "no file"
        except ValueError as exc:
            found[str(path)] = f"invalid JSON: {exc}"
    return found


def claude_code_entry() -> tuple[str | None, str]:
    claude = shutil.which("claude")
    if not claude:
        return None, "claude not on PATH"
    done = subprocess.run([claude, "mcp", "get", SERVER], capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=60)
    return str(done.returncode), (done.stdout + done.stderr).strip()


def acquisition_files(root: Path, since: datetime.datetime) -> list[Path]:
    stamp = since.timestamp()
    return sorted(p for p in (root / "mcp").glob("*/*_microclaw_acquisitions.jsonl")
                  if p.stat().st_mtime >= stamp)


def records(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass
    return rows


# -- phases --------------------------------------------------------------------
def phase_install(args, out: Path, root: Path) -> None:
    launcher = root / "microclaw-mcp.cmd"
    shipped = REPO / "scripts" / "microclaw-mcp.cmd"
    same = sha256(launcher) is not None and sha256(launcher) == sha256(shipped)
    limb("I1 install.bat deployed microclaw-mcp.cmd (byte-identical to the branch)",
         "PASS" if same else "FAIL", f"{launcher} exists={launcher.is_file()}")

    want = expected_entry(root)
    entries = desktop_entries()
    save(out, "desktop-entries.json", entries)
    if not entries:
        limb("I2 Desktop config: microclaw registered in every location", "NOT EXERCISED",
             "no Claude Desktop config folder found")
    else:
        bad = {p: e for p, e in entries.items()
               if not (isinstance(e, dict) and e.get("command", "").casefold() == want["command"].casefold()
                       and [a.casefold() for a in e.get("args", [])] == [a.casefold() for a in want["args"]])}
        limb("I2 Desktop config: microclaw registered in every location", "FAIL" if bad else "PASS",
             f"{len(entries)} location(s); wrong: {bad}" if bad else f"{len(entries)} location(s): {want}")

    code, text = claude_code_entry()
    (out / "claude-code-entry.txt").write_text(text + "\n", encoding="utf-8")
    if code is None:
        limb("I3 Claude Code: microclaw registered (user scope)", "NOT EXERCISED", text)
    else:
        ok = code == "0" and "microclaw-mcp.cmd" in text
        limb("I3 Claude Code: microclaw registered (user scope)", "PASS" if ok else "FAIL",
             f"exit {code}: {text[:200]!r}")

    # Launch exactly what Desktop will launch, from Desktop's working directory.
    first = next((e for e in entries.values() if isinstance(e, dict)), want)
    cmd = args.server or [first["command"], *first.get("args", [])]
    os.environ.pop("MICROCLAW_FROM_SHORTCUT", None)
    system32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    cwd = Path.cwd()
    gate = gate92b.Gate(cmd, out, out)
    model = card = None
    try:
        os.chdir(system32 if system32.is_dir() else root)   # selftest: no System32
        t0 = time.monotonic()
        model = gate.peer("first", "92c-gate-model", ui=True)       # initialize() inside
        first_s = time.monotonic() - t0
        limb("I4 first start after install answers initialize (R168)", "MEASURED",
             f"{first_s:.1f} s from spawn to initialize reply; cmd={cmd}")
        names = [t["name"] for t in model.request("tools/list")["tools"]]
        if len(names) < 50:
            limb("I5 the registered command serves the full tool list", "FAIL",
                 f"{len(names)} tools; start says: {gate92b.text_of(model.call('microclaw_start'))[:200]!r}")
        else:
            limb("I5 the registered command serves the full tool list", "PASS", f"{len(names)} tools")
        t0 = time.monotonic()
        card = gate.peer("card", "claude-ai", ui=True)
        limb("I6 a second start, for comparison", "MEASURED", f"{time.monotonic() - t0:.1f} s")
    finally:
        os.chdir(cwd)

    rows = processes()
    if rows is None:
        limb("I7 the server runs from the active slot, under the launcher", "NOT EXERCISED",
             "could not list processes")
    else:
        slot = active_slot(root)
        kids = [r for r in rows if r.get("ParentProcessId") == model.proc.pid]
        save(out, "install-processes.json", slot_processes(root, rows))
        ok = any(under(r.get("ExecutablePath"), root / f"env-{slot}" / "Scripts") for r in kids)
        limb("I7 the server runs from the active slot, under the launcher", "PASS" if ok else "FAIL",
             f"active={slot}; launcher pid {model.proc.pid} children: "
             f"{[r.get('ExecutablePath') for r in kids]}")

    # R167: a relative path lands in the managed home, not in System32.
    name = f"block92c-r167-{NOW:%Y%m%d-%H%M%S}.txt"
    workspace = None
    try:
        from microclaw import config
        parsed = config.validate_safety_config(config.default_safety_config()).parsed
        workspace = parsed.constraints.workspace_dir if parsed is not None else None
    except Exception:
        pass
    if workspace and not args.server:
        limb("I8 a relative write lands in the managed home (R167)", "NOT EXERCISED",
             f"workspace_dir is set ({workspace}), so relative paths resolve there by design")
        name = None
    try:
        if name is None:
            raise StopIteration
        job, p, _ = gate.run(model, card, "write_text_file", {"path": name, "text": "92c gate R167\n"})
        if job:
            p = gate.until_done(model, job, 120)
        landed = root / name
        wrong = system32 / name
        limb("I8 a relative write lands in the managed home (R167)",
             "PASS" if landed.is_file() and not wrong.exists() else "FAIL",
             f"home has it={landed.is_file()}; System32 has it={wrong.exists()}; result={json.dumps(p)[:200]}")
        landed.unlink(missing_ok=True)
    except StopIteration:
        pass
    except Exception as exc:
        limb("I8 a relative write lands in the managed home (R167)", "FAIL", repr(exc))

    # R169's instrument: a stdin close must leave server_start then server_stdin_eof.
    model.proc.stdin.close()
    try:
        model.proc.wait(timeout=60)
    except subprocess.TimeoutExpired:
        pass
    time.sleep(1)
    found = []
    for path in acquisition_files(root, NOW):
        types = [r.get("type") for r in records(path)]
        if "server_start" in types and "server_stdin_eof" in types:
            found.append(path.name)
    limb("I9 a closed input is recorded in the diagnostics file (R169 control)",
         "PASS" if found else "FAIL", f"files with start+EOF since gate start: {found}")
    for peer in gate.peers:
        peer.close()
    bad = [(p.tag, line) for p in gate.peers for line in p.bad_lines]
    limb("I10 stdout carries only JSON-RPC through the launcher", "FAIL" if bad else "PASS",
         f"{bad[:3]!r}" if bad else f"{sum(p.n_lines for p in gate.peers)} lines")


def phase_slot(args, out: Path, root: Path) -> None:
    rows = processes()
    name = "S1 Desktop's microclaw servers all run from the active slot"
    if rows is None:
        limb(name, "NOT EXERCISED", "could not list processes")
        return
    slot = active_slot(root)
    mcp = [r for r in rows if under(r.get("ExecutablePath"), root)
           and " mcp" in (r.get("CommandLine") or "")]
    save(out, f"slot-{datetime.datetime.now():%H%M%S}.json", mcp)
    wrong = [r for r in mcp if not under(r.get("ExecutablePath"), root / f"env-{slot}")]
    if not mcp:
        limb(name, "NOT EXERCISED", "no microclaw mcp process: is Claude Desktop open?")
    else:
        limb(name, "FAIL" if wrong else "PASS",
             f"active={slot}; {len(mcp)} process(es); outside it: {[r.get('ExecutablePath') for r in wrong]}")


def phase_quit(args, out: Path, root: Path) -> None:
    since = NOW - datetime.timedelta(minutes=args.minutes)
    files = [p for p in acquisition_files(root, since)
             if any(r.get("type") == "acquisition_event_submission" for r in records(p))]
    rows = processes()
    left = [] if rows is None else [r for r in rows if under(r.get("ExecutablePath"), root)
                                    and " mcp" in (r.get("CommandLine") or "")]
    save(out, "quit-processes.json", left)
    if not files:
        limb("Q1 the quit run's diagnostics file", "NOT EXERCISED",
             f"no acquisition in the last {args.minutes} min under {root / 'mcp'}")
        return
    path = files[-1]
    shutil.copy2(path, out / path.name)
    rs = records(path)
    start = next((r for r in rs if r.get("type") == "server_start"), None)
    obs = [r for r in rs if r.get("type") in ("server_stdin_eof", "server_signal")]
    acq = [r for r in rs if str(r.get("type", "")).startswith("acquisition_")]
    last = acq[-1] if acq else {}
    limb("Q1 the quit run's diagnostics file has a server_start", "PASS" if start else "FAIL",
         f"{path.name}; start={start}")
    limb("Q2 what Desktop's quit delivered before the process ended (R169)", "MEASURED",
         f"EOF/signal records: {obs or 'none'}; last acquisition record: "
         f"{last.get('type')} frames={last.get('frames_accounted')} at {last.get('timestamp')}; "
         f"teardown recorded={any(r.get('type') == 'acquisition_teardown_completion' for r in acq)}; "
         f"microclaw mcp processes left: {len(left) if rows is not None else 'unknown'}")


def phase_stage(args, out: Path, root: Path) -> None:
    from microclaw import updates
    slot = active_slot(root)
    inactive = "b" if slot == "a" else "a"
    exe = root / f"env-{inactive}" / "Scripts" / "microclaw.exe"
    before = {"hash": sha256(exe), "mtime": exe.stat().st_mtime if exe.exists() else None}
    rows = processes()
    users = None if rows is None else slot_processes(root, rows)[inactive]
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True,
                          text=True, stdin=subprocess.DEVNULL).stdout.strip()
    state_file = root / updates.STATE_NAME
    state = updates.load_state(state_file) or {}
    cleared = state.pop("build_failed_commit", None)
    if cleared:
        updates.write_state(state, state_file)
    candidate = updates.Candidate(head, "92c gate", "clone", state.get("canonical_repo", updates.REPO))
    t0 = time.monotonic()
    error = None
    try:
        updates.stage_cached_candidate(candidate)
    except updates.UpdateError as exc:
        error = exc
    took = time.monotonic() - t0
    after_state = updates.load_state(state_file) or {}
    pending = (root / updates.PENDING_SLOT_NAME)
    pending_text = pending.read_text(encoding="ascii").strip() if pending.exists() else None
    after = {"hash": sha256(exe), "mtime": exe.stat().st_mtime if exe.exists() else None}
    report = {"active": slot, "inactive": inactive, "head": head, "processes_in_inactive": users,
              "error": f"{type(error).__name__}: {error}" if error else None, "seconds": round(took, 1),
              "staging": after_state.get("staging"), "build_failed_commit": after_state.get("build_failed_commit"),
              "pending": pending_text, "exe_before": before, "exe_after": after, "cleared_build_failure": cleared}
    save(out, f"stage-{args.expect}-{datetime.datetime.now():%H%M%S}.json", report)
    detail = (f"active={slot}; target env-{inactive}; users={len(users) if users is not None else '?'}; "
              f"{report['error'] or 'staged'} in {took:.0f} s; staging={report['staging']}; pending={pending_text}")
    if args.expect == "deferred":
        name = "U1 an update does not rebuild the slot Desktop is running from"
        if not users:
            limb(name, "NOT EXERCISED", "no process runs from the inactive slot; " + detail)
            return
        ok = (type(error).__name__ == "StagingDeferred" and after == before
              and report["build_failed_commit"] != head and pending_text is None
              and (report["staging"] or {}).get("status") == "deferred")
        limb(name, "PASS" if ok else "FAIL", detail)
    else:
        name = "U2 the update builds the slot nobody is running from"
        if users:
            limb(name, "NOT EXERCISED", "a process still runs from the inactive slot; " + detail)
            return
        ok = error is None and pending_text == inactive and after["hash"] is not None
        limb(name, "PASS" if ok else "FAIL", detail)


def phase_removed(args, out: Path, root: Path) -> None:
    entries = desktop_entries()
    save(out, "removed-desktop-entries.json", entries)
    if not entries:
        limb("R1 register-mcp --remove took microclaw out of every Desktop config", "NOT EXERCISED",
             "no Desktop config folder")
    else:
        left = {p: e for p, e in entries.items() if isinstance(e, dict)}
        limb("R1 register-mcp --remove took microclaw out of every Desktop config",
             "FAIL" if left else "PASS", f"still there: {left}" if left else f"{len(entries)} location(s)")
    code, text = claude_code_entry()
    if code is None:
        limb("R2 ... and out of Claude Code", "NOT EXERCISED", text)
    else:
        limb("R2 ... and out of Claude Code", "PASS" if code != "0" else "FAIL", f"get exit {code}")


def phase_cleanup(args, out: Path, root: Path) -> None:
    from microclaw import updates
    retracted = updates.retract_pending_slot(root)
    limb("C1 the gate's staged slot is retracted", "PASS",
         f"retracted slot {retracted}" if retracted else "nothing was pending")
    store = root / "mcp"
    if store.exists():
        shutil.copytree(store, out / "mcp-store", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("*.png", "*.tif"))


PHASES = {"install": phase_install, "slot": phase_slot, "quit": phase_quit,
          "stage": phase_stage, "removed": phase_removed, "cleanup": phase_cleanup}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=PHASES)
    ap.add_argument("--out", default="block92c-evidence")
    ap.add_argument("--expect", choices=("staged", "deferred"))
    ap.add_argument("--minutes", type=float, default=30, help="quit: how far back to look")
    ap.add_argument("--home", help="selftest only: the managed home")
    ap.add_argument("--server", nargs=argparse.REMAINDER, help="selftest only")
    args = ap.parse_args()
    if args.phase == "stage" and not args.expect:
        ap.error("stage needs --expect staged|deferred")
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    root = home(args)
    print(f"phase {args.phase}; home {root}; python {sys.executable}; evidence {out}\n", flush=True)
    try:
        PHASES[args.phase](args, out, root)
    except Exception as exc:
        limb(f"{args.phase} driver", "FAIL", repr(exc))
    with (out / "limbs.jsonl").open("a", encoding="utf-8") as f:
        for r in RESULTS:
            f.write(json.dumps({"phase": args.phase, "at": NOW.isoformat(), "limb": r}) + "\n")
    # A machine without Claude Code (I3, R2) or with a workspace_dir (I8) cannot
    # exercise that limb by design; the runbook says so. Every other NOT EXERCISED
    # means the gate's subject was missing and still fails the phase.
    optional = [r for r in RESULTS if r[1] == "NOT EXERCISED" and r[0].split()[0] in ("I3", "I8", "R2")]
    scored = [r for r in RESULTS if r[1] != "MEASURED" and r not in optional]
    failed = [r for r in scored if r[1] != "PASS"]
    print(f"\n{len(scored) - len(failed)} of {len(scored)} scored limbs passed"
          + (f"; not exercised on this machine by design: {[r[0].split()[0] for r in optional]}" if optional else ""))
    print(f"PHASE {args.phase.upper()} PASSED" if not failed else f"PHASE {args.phase.upper()}: NOT ALL PASSED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
