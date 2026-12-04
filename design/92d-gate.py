"""design/92 block 92d demo-machine gate: export over MCP.

Three phases around the Chat steps in design/92d-gate.md. Each prints one line
per limb (PASS / FAIL / NOT EXERCISED / MEASURED) and exits nonzero unless every
scored limb passed.

  python design/92d-gate.py prepare --out <dir>   # Desktop QUIT, after install.bat
  python design/92d-gate.py script  --out <dir>   # Desktop QUIT: run the exported script once
  python design/92d-gate.py verify  --out <dir>   # score the two exports, both datasets, the run

What is under test: the MCP server keeps one record of finished calls, and
`export_session_script` compiles it. `during.py` is exported while the
timelapse runs, so it must leave the timelapse out and name it. `session.py` is
exported afterwards and must emit the timelapse exactly once, and running it
standalone must take exactly one new dataset with every planned frame.

The timelapse's job id is read from the server's own acquisition record
(`tool_call_id`, under %LOCALAPPDATA%\\microclaw\\mcp), never from the chat.

`--home` and `--fake-run` exist for the selftest only.
"""

from __future__ import annotations

import argparse
import ast
import datetime
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
_spec = importlib.util.spec_from_file_location("gate92c", HERE / "92c-gate.py")
gate92c = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate92c)
limb, RESULTS = gate92c.limb, gate92c.RESULTS
NOW = datetime.datetime.now(datetime.timezone.utc)

NAME = "gate92d"          # the dataset name the Chat prompt asks for
FRAMES = 15               # 15 frames at 10 s outlasts one 100 s dispatch wait
INTERVAL_S = 10
JOB_WAIT_S = 100.0        # microclaw.mcp_server.JOB_WAIT_S
SCOPE = "covers every finished call served by this MicroClaw MCP server process"
PARTIAL = "finished calls only"


def save(out: Path, name: str, value) -> None:
    (out / name).write_text(json.dumps(value, indent=2, default=str), encoding="utf-8")


def load(out: Path, name: str) -> dict:
    path = out / name
    if not path.is_file():
        raise FileNotFoundError(f"{name} missing: run the earlier phase first")
    return json.loads(path.read_text(encoding="utf-8"))


def datasets(data: Path) -> list[str]:
    return sorted(p.name for p in data.iterdir() if p.is_dir() and p.name.startswith(NAME))


def dataset_facts(path: Path) -> dict:
    from ndstorage import Dataset
    reader = Dataset(str(path))
    try:
        coords = reader.get_image_coordinates_list()
        return {"frames": len(coords), "index_entries": len(reader.index),
                "axes": sorted({k for c in coords for k in c})}
    finally:
        reader.close()


def imports(tree: ast.AST) -> list[str]:
    nodes = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
    return [a.name for n in nodes for a in n.names] + [getattr(n, "module", "") or "" for n in nodes]


def timelapse_runs(root: Path, since: str) -> list[dict]:
    """Every run this gate's server recorded, keyed by its job id (tool_call_id)."""
    stamp = datetime.datetime.fromisoformat(since)
    runs: dict[str, dict] = {}
    for path in gate92c.acquisition_files(root, stamp):
        for r in gate92c.records(path):
            call = r.get("tool_call_id")
            if not call:
                continue
            run = runs.setdefault(call, {"job_id": call, "file": path.name, "types": [], "times": []})
            run["types"].append(r.get("type"))
            if r.get("timestamp"):
                run["times"].append(r["timestamp"])
            for key in ("frames_accounted", "frames_planned", "dataset_path"):
                if r.get(key) is not None:
                    run[key] = r[key]
    return [r for r in runs.values() if "acquisition_event_submission" in r["types"]]


# -- phases --------------------------------------------------------------------
def phase_prepare(args, out: Path, root: Path, data: Path) -> None:
    try:
        from microclaw import mcp_server
        ok = ("export_session_script" in mcp_server.OFFLINE_TOOLS
              and not hasattr(mcp_server, "EXPORT_REFUSED"))
        limb("P1 the installed slot carries 92d", "PASS" if ok else "FAIL",
             f"{mcp_server.__file__} (run install.bat on this branch)" if not ok else mcp_server.__file__)
    except Exception as exc:
        limb("P1 the installed slot carries 92d", "FAIL", repr(exc))
    if data.exists() and any(data.iterdir()):
        limb("P2 the data folder is empty", "FAIL", f"{data} has files; delete it and rerun prepare")
    else:
        data.mkdir(parents=True, exist_ok=True)
        limb("P2 the data folder is empty", "PASS", str(data))
    if args.home:
        limb("P3 the bounds let the server write in the data folder", "NOT EXERCISED", "selftest")
    else:
        try:
            from microclaw import config, paths
            result = config.validate_safety_config(paths.default_safety_config())
            constraints = getattr(result.parsed, "constraints", None) if result.parsed else None
            workspace = getattr(constraints, "workspace_dir", None)
            inside = workspace is None or Path(os.path.realpath(data)).is_relative_to(
                os.path.realpath(os.path.expanduser(workspace)))
            limb("P3 the bounds let the server write in the data folder",
                 "PASS" if result.classification == "ready" and inside else "FAIL",
                 f"classification={result.classification}; workspace_dir={workspace}")
        except Exception as exc:
            limb("P3 the bounds let the server write in the data folder", "FAIL", repr(exc))
    save(out, "prepare.json", {"started_at": NOW.isoformat(), "data": str(data), "root": str(root)})


def phase_script(args, out: Path, root: Path, data: Path) -> None:
    prep = load(out, "prepare.json")
    if (out / "script.json").exists():
        limb("S1 the exported script ran", "NOT EXERCISED", "script.json exists; refusing to run it twice")
        return
    for name in ("during.py", "session.py"):
        if (data / name).is_file():
            shutil.copy2(data / name, out / name)
    source = data / "session.py"
    if not source.is_file():
        limb("S1 the exported script ran", "NOT EXERCISED", f"no {source}: step 3's export did not write it")
        return
    before = datasets(data)
    cmd = [sys.executable, "-I", str(source)]
    if args.fake_run:
        cmd = [sys.executable, "-I", args.fake_run, str(data)]
    started = datetime.datetime.now(datetime.timezone.utc)
    done = subprocess.run(cmd, cwd=str(data), stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=1800)
    (out / "script-stdout.txt").write_text(done.stdout, encoding="utf-8")
    (out / "script-stderr.txt").write_text(done.stderr, encoding="utf-8")
    after = datasets(data)
    new = [n for n in after if n not in before]
    result = {"exit_code": done.returncode, "before": before, "after": after, "new": new,
              "started_at": started.isoformat(),
              "took_s": (datetime.datetime.now(datetime.timezone.utc) - started).total_seconds(),
              "started_prepare": prep["started_at"]}
    if len(new) == 1:
        try:
            result["dataset"] = dataset_facts(data / new[0])
        except Exception as exc:
            result["dataset_error"] = repr(exc)
    save(out, "script.json", result)
    limb("S1 the exported script ran", "PASS" if done.returncode == 0 else "FAIL",
         f"exit {done.returncode} in {result['took_s']:.1f} s; new datasets {new}")


def phase_verify(args, out: Path, root: Path, data: Path) -> None:
    prep = load(out, "prepare.json")
    runs = timelapse_runs(root, prep["started_at"])
    save(out, "runs.json", runs)
    run = runs[0] if len(runs) == 1 else None

    def check(name, fn):
        try:
            status, detail = fn()
        except FileNotFoundError as exc:
            status, detail = "NOT EXERCISED", str(exc)
        except AssertionError as exc:
            status, detail = "FAIL", str(exc)
        except Exception as exc:
            status, detail = "FAIL", repr(exc)
        limb(name, status, detail)

    def need(cond, detail):
        if not cond:
            raise AssertionError(detail)

    def script(name):
        path = out / name
        if not path.is_file():
            raise FileNotFoundError(f"{name} was not exported (or the script phase did not copy it)")
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text)
        need(not any(n.split(".")[0] == "microclaw" for n in imports(tree)), f"{name} imports microclaw")
        return text

    def m0():
        need(run is not None, f"{len(runs)} acquisitions recorded since prepare; expected exactly 1 timelapse")
        need(run.get("frames_accounted") == FRAMES, f"run accounted {run.get('frames_accounted')} of {FRAMES}")
        need("acquisition_teardown_completion" in run["types"], "no teardown record")
        times = sorted(datetime.datetime.fromisoformat(t) for t in run["times"])
        span = (times[-1] - times[0]).total_seconds()
        need(span > JOB_WAIT_S, f"the run lasted {span:.1f} s, not past one {JOB_WAIT_S:.0f} s dispatch wait")
        return "PASS", f"job {run['job_id']}: {FRAMES} frames, {span:.1f} s, so it crossed a microclaw_wait"
    check("M1 Chat's timelapse ran once, all frames, longer than one dispatch wait", m0)

    def e1():
        text = script("during.py")
        need(run is not None, "no single recorded timelapse to compare with")
        head = "\n".join(text.splitlines()[:6])
        need(SCOPE in head, "no process-scope line near the top")
        need(PARTIAL in text, "does not say it covers finished calls only")
        need(f"run_timelapse ({run['job_id']})" in text,
             f"does not name the running timelapse by its job id {run['job_id']}")
        need("# RECORDED TOOL: run_timelapse" not in text, "emits the timelapse that was still running")
        need("# RECORDED TOOL: snap_and_analyze" in text, "the finished snap is missing")
        return "PASS", "left the running timelapse out and named it"
    check("E1 during.py: exported mid-run, finished calls only, names the running job", e1)

    def e2():
        text = script("session.py")
        head = "\n".join(text.splitlines()[:6])
        need(SCOPE in head, "no process-scope line near the top")
        need(PARTIAL not in text, "still says finished calls only after the run finished")
        counts = {t: text.count(f"# RECORDED TOOL: {t}") for t in
                  ("run_timelapse", "snap_and_analyze", "export_session_script",
                   "microclaw_wait", "microclaw_start", "get_system_state")}
        need(counts["run_timelapse"] == 1, f"run_timelapse recorded {counts['run_timelapse']} times")
        need(counts["snap_and_analyze"] >= 1, "the snap is missing")
        lifecycle = {t: c for t, c in counts.items()
                     if t in ("export_session_script", "microclaw_wait", "microclaw_start") and c}
        need(not lifecycle, f"lifecycle or export calls recorded: {lifecycle}")
        need("NOT EMITTED" not in text, "a recorded call could not be emitted")
        need(f"name='{NAME}'" in text and f"'num_time_points': {FRAMES}" in text,
             f"the timelapse is not emitted with name {NAME} and {FRAMES} time points")
        return "PASS", f"recorded tools {counts}"
    check("E2 session.py: the timelapse once, the snap, no lifecycle calls", e2)

    def x1():
        result = load(out, "script.json")
        need(result["exit_code"] == 0, f"exit {result['exit_code']}; see script-stderr.txt")
        need(len(result["new"]) == 1, f"new datasets {result['new']}; the acquisition must run once")
        ds = result.get("dataset") or {}
        need(ds.get("frames") == ds.get("index_entries") == FRAMES,
             f"frames {ds.get('frames')}, index {ds.get('index_entries')}, planned {FRAMES} "
             f"({result.get('dataset_error')})")
        return "PASS", f"{result['new'][0]}: {FRAMES} frames in {result['took_s']:.1f} s"
    check("X1 session.py standalone: exit 0, exactly one new dataset, every frame", x1)

    def x2():
        result = load(out, "script.json")
        chat = [n for n in result["before"]]
        need(len(chat) == 1, f"datasets before the standalone run: {chat}; Chat's timelapse should make one")
        facts = dataset_facts(data / chat[0])
        need(facts["frames"] == FRAMES, f"Chat's dataset {chat[0]} holds {facts['frames']} frames")
        return "PASS", f"Chat's dataset {chat[0]}: {FRAMES} frames"
    check("X2 Chat's own dataset holds every frame", x2)


PHASES = {"prepare": phase_prepare, "script": phase_script, "verify": phase_verify}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=PHASES)
    ap.add_argument("--out", default="block92d-evidence")
    ap.add_argument("--data", default=str(REPO / "block92d-data"))
    ap.add_argument("--home", help="selftest only: stands in for %%LOCALAPPDATA%%\\microclaw")
    ap.add_argument("--fake-run", help="selftest only: a stand-in for the exported script")
    args = ap.parse_args()
    root = Path(args.home).resolve() if args.home else gate92c.home(argparse.Namespace(home=None))
    out, data = Path(args.out).resolve(), Path(args.data).resolve()
    out.mkdir(parents=True, exist_ok=True)
    print(f"phase {args.phase}; python {sys.executable}; data {data}; evidence {out}\n", flush=True)
    try:
        PHASES[args.phase](args, out, root, data)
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
