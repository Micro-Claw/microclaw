"""design/92 block 92f demo-machine gate: setup through Claude Desktop.

Three phases around the human steps in design/92f-gate.md. Each prints one line
per limb (PASS / FAIL / NOT EXERCISED / MEASURED) and exits nonzero unless every
scored limb passed.

  python design/92f-gate.py aside   --out <dir>   # Desktop QUIT: set %APPDATA%\\microclaw aside
  python design/92f-gate.py refused --out <dir>   # after the setup with no folder: nothing written anywhere
  python design/92f-gate.py check   --out <dir>   # after the Chat setup: where did the write land?
  python design/92f-gate.py restore --out <dir>   # Desktop QUIT: put the original folder back

The question this gate exists for besides the product's: Claude Desktop is an
MSIX package, and its own config lives under
%LOCALAPPDATA%\\Packages\\Claude_*\\LocalCache\\Roaming (92a's
desktop_config_paths). A server Desktop starts may have its %APPDATA% writes
redirected there. 92f is the first block whose Desktop-launched server CREATES
a file in %APPDATA%, so `check` looks for the file in both places.

Round 1 (2026-12-04) measured it: a folder new to the package is redirected; one
created outside the package first is not (design/70 R178). Round 2 has the
installer create the folder and the write refuse a package target, so `refused`
scores the refusal with the folder removed and `check` the write with it back.

`--appdata`, `--local` and `--server` exist for the selftest only.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
_spec = importlib.util.spec_from_file_location("gate92c", HERE / "92c-gate.py")
gate92c = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate92c)
gate92a = gate92c.gate92a
limb, RESULTS = gate92c.limb, gate92c.RESULTS
NOW = datetime.datetime.now(datetime.timezone.utc)
CONFIG = "safety_config.yaml"
ASIDE = "microclaw.92f-aside"
OUT_OF_BOUNDS_Z = 50000.0


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(folder: Path) -> dict[str, str]:
    return {str(p.relative_to(folder)): sha256(p) for p in sorted(folder.rglob("*")) if p.is_file()}


def package_copies(local: Path) -> list[Path]:
    return sorted((local / "Packages").glob(f"Claude_*/LocalCache/Roaming/microclaw/{CONFIG}"))


def package_folders(local: Path) -> list[Path]:
    """Any microclaw folder in Desktop's package, empty or not: round 2 must create none."""
    return sorted((local / "Packages").glob("Claude_*/LocalCache/Roaming/microclaw"))


def setup_decisions(out: Path, local: Path) -> list[dict]:
    since = (out / "aside-manifest.json").stat().st_mtime
    decisions = []
    for path in sorted((local / "microclaw" / "mcp").glob("*/*_microclaw_confirmations.jsonl")):
        if path.stat().st_mtime >= since:
            decisions += [r for r in gate92c.records(path) if r.get("kind") == "setup-security-config"]
    return decisions


def desktop_running(args) -> bool | None:
    if args.selftest:
        return False
    rows = gate92c.processes()
    if rows is None:
        return None
    return any((r.get("ExecutablePath") or "").casefold().endswith("\\claude.exe") for r in rows)


def require_desktop_quit(args, name: str) -> bool:
    running = desktop_running(args)
    if running is None:
        limb(name, "FAIL", "could not list processes")
    elif running:
        limb(name, "FAIL", "claude.exe is running: quit Claude Desktop from the tray icon")
    else:
        limb(name, "PASS")
    return running is False


# -- phases --------------------------------------------------------------------
def phase_aside(args, out: Path, appdata: Path, local: Path) -> None:
    live, aside = appdata / "microclaw", appdata / ASIDE
    if not require_desktop_quit(args, "A1 Claude Desktop is quit"):
        return
    if aside.exists():
        limb("A2 no earlier 92f gate is outstanding", "FAIL",
             f"{aside} exists: run `restore` first, or move it back by hand")
        return
    limb("A2 no earlier 92f gate is outstanding", "PASS")
    sys.path.insert(0, str(REPO))
    from microclaw import config

    result = config.validate_safety_config(live / CONFIG)
    if not result.can_start_live_validation:
        limb("A3 the original bounds are reviewed and valid", "FAIL",
             f"{result.classification}: the gate restores this file, so it must be good")
        return
    limb("A3 the original bounds are reviewed and valid", "PASS", str(live / CONFIG))
    stray = package_folders(local)
    limb("A4 no microclaw folder inside Desktop's package yet", "FAIL" if stray else "PASS",
         f"{[str(p) for p in stray]}: move them aside by hand first" if stray else "")
    if stray:
        return
    gate92c.save(out, "aside-manifest.json", {"folder": str(live), "files": manifest(live)})
    live.rename(aside)
    limb("A5 %APPDATA%\\microclaw set aside", "PASS" if not live.exists() else "FAIL", f"-> {aside}")


def server_cmd(args, local: Path) -> list[str]:
    if args.server:
        return args.server
    entry = gate92c.expected_entry(local / "microclaw")
    return [entry["command"], *entry["args"]]


def z_of(text: str) -> float | None:
    found = re.search(r'"z_um"\s*:\s*(-?[0-9.]+)', text)
    return float(found.group(1)) if found else None


def phase_refused(args, out: Path, appdata: Path, local: Path) -> None:
    folder = appdata / "microclaw"
    if not (appdata / ASIDE).exists():
        limb("F0 the gate set the original folder aside", "FAIL", "run `aside` first")
        return
    limb("F1 nothing was left at the real path", "FAIL" if folder.exists() else "PASS",
         f"{sorted(manifest(folder))} in {folder}" if folder.exists() else "")
    stray = package_folders(local)
    limb("F2 nothing was left in Desktop's package", "FAIL" if stray else "PASS",
         f"{[str(p) for p in stray]}" if stray else "")
    decisions = setup_decisions(out, local)
    gate92c.save(out, "refused-setup-decisions.json", decisions)
    approved = [r for r in decisions if r.get("decision") == "approved"]
    # Approval is what reaches the refusal: a declined or expired card proves nothing here.
    limb("F3 the refused write had been approved, by the card connection",
         "PASS" if len(approved) == 1 and approved[0].get("identity") == "claude-ai" else "NOT EXERCISED",
         f"{len(approved)} approved; decisions {[r.get('decision') for r in decisions]}")


def phase_check(args, out: Path, appdata: Path, local: Path) -> None:
    folder = appdata / "microclaw"
    real = folder / CONFIG
    aside = appdata / ASIDE
    if not aside.exists():
        limb("K0 the gate set the original folder aside", "FAIL", "run `aside` first")
        return
    stray = package_copies(local)
    gate92c.save(out, "check-locations.json", {
        "real": str(real), "real_exists": real.exists(),
        "real_folder_ctime": folder.stat().st_ctime if folder.exists() else None,
        "real_folder_files": sorted(manifest(folder)) if folder.exists() else None,
        "package_copies": [str(p) for p in stray],
    })
    limb("K1 the bounds are at the real %APPDATA%\\microclaw path", "PASS" if real.is_file() else "FAIL",
         str(real))
    folders = package_folders(local)
    limb("K2 nothing was redirected into Desktop's package", "FAIL" if folders else "PASS",
         f"{[str(p) for p in folders]}" if folders else "")
    source = real if real.is_file() else (stray[0] if stray else None)
    if source is None:
        limb("K3 the written bounds load through the real loader", "NOT EXERCISED", "no file anywhere")
    else:
        shutil.copy2(source, out / f"written-{CONFIG}")
        sys.path.insert(0, str(REPO))
        from microclaw import config

        result = config.validate_safety_config(source)
        text = source.read_text(encoding="utf-8")
        ok = result.can_start_live_validation and "reviewed: true" in text
        limb("K3 the written bounds load through the real loader", "PASS" if ok else "FAIL",
             f"{result.classification}; {len(text)} bytes; from {source}")
    leftovers = [p for f in [folder, *folders] if f.exists() for p in sorted(f.glob(f".{CONFIG}.*.tmp"))]
    limb("K4 no temporary file is left beside it", "FAIL" if leftovers else "PASS",
         f"{[p.name for p in leftovers]}" if leftovers else "")

    decisions = setup_decisions(out, local)
    gate92c.save(out, "check-setup-decisions.json", decisions)
    approved = [r for r in decisions if r.get("decision") == "approved"]
    # Two: the write refused for its missing folder (step 4), then the one that published (step 5).
    limb("K5 two setup writes were approved, both by the card connection",
         "PASS" if len(approved) == 2 and all(r.get("identity") == "claude-ai" for r in approved) else "FAIL",
         f"{len(approved)} approved; identities {[r.get('identity') for r in approved]}")
    code = [r for r in decisions if "Code tab" in str(r.get("decision"))]
    limb("K6 the Code tab's setup write was declined", "PASS" if code else "FAIL",
         f"{len(code)} Code-tab decline(s) of {len(decisions)} setup decision(s)")

    if not real.is_file():
        limb("K7 a new server lists the full tool set", "NOT EXERCISED", "no bounds at the real path")
        return
    srv = gate92a.Server(server_cmd(args, local), out, "check-server")
    try:
        srv.initialize()
        names = [t["name"] for t in srv.request("tools/list")["tools"]]
        full = "move_stage_z" in names and "write_security_config" not in names
        limb("K7 a new server lists the full tool set", "PASS" if full else "FAIL", f"{len(names)} tools")
        if not full:
            return
        before = z_of(gate92a.text_of(srv.call("get_system_state")))
        moved = srv.call("move_stage_z", {"z_um": OUT_OF_BOUNDS_Z})
        after = z_of(gate92a.text_of(srv.call("get_system_state")))
        reply = gate92a.text_of(moved)
        gate92c.save(out, "check-out-of-bounds.json", {"before": before, "after": after, "reply": reply})
        refused = (moved.get("isError") or '"error"' in reply) and before is not None and before == after
        limb(f"K8 a move to Z={OUT_OF_BOUNDS_Z:g} um is refused and Z does not change",
             "PASS" if refused else "FAIL", f"z {before} -> {after}; {reply[:160]}")
    finally:
        srv.close()
    limb("K9 the server's stdout is only JSON-RPC", "FAIL" if srv.bad_lines else "PASS",
         f"{srv.n_lines} lines, {len(srv.bad_lines)} not JSON-RPC")


def phase_restore(args, out: Path, appdata: Path, local: Path) -> None:
    live, aside = appdata / "microclaw", appdata / ASIDE
    if not aside.exists():
        limb("R1 the original folder is still set aside", "FAIL", f"{aside} is missing: nothing to restore")
        return
    if not require_desktop_quit(args, "R0 Claude Desktop is quit"):
        return
    after = out / "appdata-after"
    if live.exists():
        shutil.copytree(live, after / "microclaw", dirs_exist_ok=True)
        shutil.rmtree(live)
    for stray in package_folders(local):
        target = after / "package" / stray.parent.parent.parent.name
        shutil.copytree(stray, target, dirs_exist_ok=True)
        shutil.rmtree(stray)
    limb("R1 the gate's folder and any package copy moved into the evidence", "PASS",
         str(after) if after.exists() else "there was nothing to move")
    aside.rename(live)
    expected = json.loads((out / "aside-manifest.json").read_text(encoding="utf-8"))["files"]
    current = manifest(live)
    changed = sorted(k for k in expected.keys() | current.keys() if expected.get(k) != current.get(k))
    limb("R2 the original folder is back byte for byte", "FAIL" if changed else "PASS",
         f"differs: {changed}" if changed else f"{len(current)} files")
    left = package_folders(local)
    limb("R3 no microclaw folder remains inside Desktop's package", "FAIL" if left else "PASS",
         f"{[str(p) for p in left]}" if left else "")
    store = local / "microclaw" / "mcp"
    if store.exists():
        shutil.copytree(store, out / "mcp-store", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("*.png", "*.tif"))


PHASES = {"aside": phase_aside, "refused": phase_refused, "check": phase_check, "restore": phase_restore}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=PHASES)
    ap.add_argument("--out", default="block92f-evidence")
    ap.add_argument("--appdata", help="selftest only: stands in for %%APPDATA%%")
    ap.add_argument("--local", help="selftest only: stands in for %%LOCALAPPDATA%%")
    ap.add_argument("--server", nargs=argparse.REMAINDER, help="selftest only")
    args = ap.parse_args()
    args.selftest = bool(args.appdata)
    appdata = Path(args.appdata or os.environ["APPDATA"]).resolve()
    local = Path(args.local or os.environ["LOCALAPPDATA"]).resolve()
    out = Path(args.out).resolve()
    if out == appdata or appdata in out.parents or (local / "Packages") in out.parents:
        print("evidence must be outside %APPDATA% and Desktop's package")
        return 2
    out.mkdir(parents=True, exist_ok=True)
    print(f"phase {args.phase}; appdata {appdata}; python {sys.executable}; evidence {out}\n", flush=True)
    try:
        PHASES[args.phase](args, out, appdata, local)
    except Exception as exc:
        limb(f"{args.phase} driver", "FAIL", repr(exc))
    with (out / "limbs.jsonl").open("a", encoding="utf-8") as f:
        for r in RESULTS:
            f.write(json.dumps({"phase": args.phase, "at": NOW.isoformat(), "limb": r}) + "\n")
    failed = [r for r in RESULTS if r[1] not in ("PASS", "MEASURED")]
    print(f"\n{len(RESULTS) - len(failed)} of {len(RESULTS)} limbs passed")
    print(f"PHASE {args.phase.upper()} PASSED" if not failed else f"PHASE {args.phase.upper()}: NOT ALL PASSED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
