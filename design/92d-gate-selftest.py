"""Selftest for design/92d-gate.py, run off-rig before the runbook ships.

The two exported scripts are written by the REAL `export_session_script`, from
records shaped the way `microclaw/mcp_server.py` builds them, so the gate's
string checks are checked against the exporter, not against this file. The
standalone run is a stand-in that writes a real NDTiff dataset with ndstorage's
writer. Every scored limb is then broken once and must stop passing.

  .venv/bin/python design/92d-gate-selftest.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from microclaw import tools  # noqa: E402
from microclaw.conversation import AuditLog  # noqa: E402
from microclaw.safety import SafetyConstraints, SafetyGuard  # noqa: E402

FRAMES, NAME = 15, "gate92d"

FAKE_RUN = '''
import sys
from pathlib import Path
import numpy as np
from ndstorage.ndtiff_dataset import NDTiffDataset
data, frames = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 15
writer = NDTiffDataset(str(data), name="gate92d", writable=True)
writer.initialize({})
try:
    for t in range(frames):
        writer.put_image({"time": t}, np.zeros((8, 8), dtype=np.uint16), {})
    writer.finish()
finally:
    writer.close()
'''


def write_dataset(data: Path, frames: int = FRAMES) -> None:
    script = data.parent / "write_dataset.py"
    script.write_text(FAKE_RUN, encoding="utf-8")
    subprocess.run([sys.executable, str(script), str(data), str(frames)], check=True)


def records(calls):
    out = []
    for job_id, name, inputs, content in calls:
        out += [{"role": "assistant", "content": [{"type": "tool_use", "id": job_id, "name": name, "input": inputs}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": job_id, "content": content}]}]
    return out


def export(data: Path, guard, calls, path: str, running):
    return tools.export_session_script(None, guard, str(data / path), records(calls),
                                       mcp_running_jobs=running)


def fixture(timelapse_frames=FRAMES, span_s=150, export_mid_run=True, chat_frames=FRAMES):
    tmp = Path(tempfile.mkdtemp(prefix="92d-selftest-"))
    home, data, out = tmp / "home", tmp / "block92d-data", tmp / "evidence"
    subprocess.run([sys.executable, str(HERE / "92d-gate.py"), "prepare", "--out", str(out),
                    "--data", str(data), "--home", str(home)], stdout=subprocess.DEVNULL)  # P3 is NOT EXERCISED here
    guard = SafetyGuard(SafetyConstraints())
    snap_id, tl_id = uuid.uuid4().hex, uuid.uuid4().hex
    snap = (snap_id, "snap_and_analyze", {}, [
        {"type": "text", "text": json.dumps({"mean_intensity": 12.0})}])
    tl_inputs = {"n_frames": FRAMES, "interval_s": 10, "exposure_ms": 10,
                 "save_dir": str(data), "name": NAME}
    tl = (tl_id, "run_timelapse", tl_inputs, json.dumps({
        "status": "Timelapse complete.", "frames": FRAMES, "dataset_path": str(data / f"{NAME}_1")}))
    if export_mid_run:
        export(data, guard, [snap], "during.py", [{"tool": "run_timelapse", "job_id": tl_id}])
    else:
        export(data, guard, [snap, tl], "during.py", [])
    export(data, guard, [snap, tl], "session.py", [])
    log = AuditLog(home / "mcp" / "key" / "x_microclaw_acquisitions.jsonl")
    t0 = "2099-01-01T00:00:00+00:00"
    log.append({"type": "server_start"})
    for kind, at, extra in (("acquisition_construction", t0, {}),
                            ("acquisition_event_submission", t0, {}),
                            ("acquisition_progress", t0, {"frames_accounted": timelapse_frames}),
                            ("acquisition_teardown_completion",
                             f"2099-01-01T00:{span_s // 60:02d}:{span_s % 60:02d}+00:00", {})):
        log.append({"type": kind, "timestamp": at, "tool_call_id": tl_id, **extra})
    write_dataset(data, chat_frames)
    return tmp, home, data, out


def run(tmp, home, data, out, phase, fake_frames=FRAMES):
    args = [sys.executable, str(HERE / "92d-gate.py"), phase, "--out", str(out), "--data", str(data),
            "--home", str(home)]
    if phase == "script":
        runner = tmp / "fake_run.py"
        runner.write_text(FAKE_RUN.replace("int(sys.argv[2]) if len(sys.argv) > 2 else 15",
                                           str(fake_frames)), encoding="utf-8")
        args += ["--fake-run", str(runner)]
    code = subprocess.run(args, cwd=tmp, stdout=subprocess.DEVNULL).returncode
    rows = [json.loads(l) for l in (out / "limbs.jsonl").read_text(encoding="utf-8").splitlines()]
    (out / "limbs.jsonl").unlink()
    got = {r["limb"][0].split()[0]: r["limb"][1] for r in rows if r["phase"] == phase}
    got["exit"] = "zero" if code == 0 else "nonzero"
    return got


def main() -> int:
    wrong = {}

    def expect(label, got, want):
        bad = {k: (v, got.get(k)) for k, v in want.items() if got.get(k) != v}
        if bad:
            wrong[label] = bad
        print(f"{'ok ' if not bad else 'BAD'} {label}: {got}")

    # The good run: every limb passes.
    f = fixture()
    expect("good script", run(*f, "script"), {"S1": "PASS", "exit": "zero"})
    expect("good verify", run(*f, "verify"),
           {"M1": "PASS", "E1": "PASS", "E2": "PASS", "X1": "PASS", "X2": "PASS", "exit": "zero"})
    shutil.rmtree(f[0])

    # Controls: each breaks one limb, which must stop passing.
    f = fixture(span_s=60)
    run(*f, "script")
    expect("short run", run(*f, "verify"), {"M1": "FAIL", "exit": "nonzero"})
    shutil.rmtree(f[0])

    f = fixture(export_mid_run=False)
    run(*f, "script")
    expect("export after the run", run(*f, "verify"), {"E1": "FAIL", "exit": "nonzero"})
    shutil.rmtree(f[0])

    f = fixture()
    text = (f[2] / "session.py").read_text(encoding="utf-8")
    block = text[text.index("# RECORDED TOOL: run_timelapse"):]
    (f[2] / "session.py").write_text(text + "\n" + block, encoding="utf-8")
    run(*f, "script")
    expect("timelapse twice", run(*f, "verify"), {"E2": "FAIL", "exit": "nonzero"})
    shutil.rmtree(f[0])

    f = fixture()
    expect("short standalone script", run(*f, "script", fake_frames=3), {"S1": "PASS"})
    expect("short standalone verify", run(*f, "verify"), {"X1": "FAIL", "exit": "nonzero"})
    shutil.rmtree(f[0])

    f = fixture(chat_frames=4)
    run(*f, "script")
    expect("short chat dataset", run(*f, "verify"), {"X2": "FAIL", "exit": "nonzero"})
    shutil.rmtree(f[0])

    f = fixture()
    (f[2] / "session.py").unlink()
    expect("no session.py", run(*f, "script"), {"S1": "NOT EXERCISED", "exit": "nonzero"})
    expect("no session.py verify", run(*f, "verify"), {"E2": "NOT EXERCISED", "X1": "NOT EXERCISED"})
    shutil.rmtree(f[0])

    print("\nSELFTEST PASSED" if not wrong else f"\nSELFTEST FAILED: {json.dumps(wrong, indent=1)}")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
