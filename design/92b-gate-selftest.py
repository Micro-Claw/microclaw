"""Run design/92b-gate.py against the real MCP server over a fake rig.

  python design/92b-gate-selftest.py            # expects every limb to PASS

The server is the real `microclaw mcp` (jobs, cards, store, audit). Only the
Micro-Manager side is fake: startup is satisfied, and the acquisition tools
behave as design/92 D4 says the real ones do — Studio MDA honours Stop, the
ordinary timelapse wait loop does not (R65/R01). Sizes are shrunk.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent

LAUNCHER = r'''
import os, sys, time
from pathlib import Path
from types import SimpleNamespace
directory = Path(sys.argv[1])
from microclaw import config, knowledge_manager, session_startup, tools, mcp_server
from microclaw.__main__ import main
from microclaw.safety import SafetyConstraints
mcp_server.JOB_WAIT_S = 6
knowledge_manager.KNOWLEDGE_PATH = directory / "knowledge.yaml"
if not knowledge_manager.KNOWLEDGE_PATH.exists():
    knowledge_manager.KNOWLEDGE_PATH.write_text("samples: {}\n", encoding="utf-8")
config.validate_safety_config = lambda path: config.ConfigValidationResult(
    Path(path), SimpleNamespace(constraints=SafetyConstraints(workspace_dir=None)), True, ())

class Controller:
    def __init__(self, *, port, guard): pass
    def is_connected(self): return True

real_connect = session_startup.connect_live_rig
session_startup.connect_live_rig = lambda port, parsed: real_connect(port, parsed, controller_factory=Controller)
session_startup.validate_live_rig = lambda ctrl, parsed, *, guard: None

def progress(frames, planned, path):
    tools._emit_acquisition_diagnostic(
        {"type": "acquisition_progress", "frames_accounted": frames,
         "frames_planned": planned, "dataset_path": path}, lifecycle=True, acknowledge=True)

import numpy as np
from ndstorage import NDTiffDataset

def dataset(save_dir, name):
    # A real NDTiff dataset at <save_dir>/<name>_1, as the real tools write:
    # the gate counts frames from disk, not from the result.
    return NDTiffDataset(dataset_path=save_dir, name=name, writable=True, summary_metadata={})

def run_timelapse(ctrl, guard, n_frames, interval_s, save_dir, name="t", exposure_ms=None, **kw):
    # Like the real wait loop: Stop is not polled (R65/R01).
    ds = dataset(save_dir, name)
    for k in range(n_frames):
        time.sleep(interval_s)
        ds.put_image({"time": k}, np.zeros((8, 8), np.uint16), {})
        progress(k + 1, n_frames, ds.path)
    ds.finish()
    # The real result's shape: no frame count, only the gaps between frames.
    return {"status": "Timelapse complete.", "dataset_path": ds.path,
            "inter_frame_gap_summary": {"count": max(n_frames - 1, 0)}}

def run_mda(ctrl, guard, settings, analysis=None):
    if not tools.CONFIRM_FN("RUN MMSTUDIO MDA:\nfake", kind="acquisition"):
        return {"error": "User declined the MDA."}
    cancel = tools._ACQUISITION_EVENT_CONTEXT.cancel
    n = settings["n_frames"]
    ds = dataset(settings["save_dir"], settings.get("name", "mda"))
    frames = 0
    while frames < n and not cancel.is_set():
        time.sleep(0.01)
        ds.put_image({"time": frames}, np.zeros((8, 8), np.uint16), {})
        frames += 1
        if frames % 50 == 0:
            progress(frames, n, ds.path)
    ds.finish()
    outcome = "cancelled" if frames < n else "completed"
    return {"status": "MMStudio MDA " + outcome + ".", "outcome": outcome,
            "dataset_path": ds.path, "frames_accounted": frames}

tools.TOOL_REGISTRY["get_system_state"] = lambda ctrl, guard: {"exposure_ms": 10}
tools.TOOL_REGISTRY["run_timelapse"] = run_timelapse
tools.TOOL_REGISTRY["run_mda"] = run_mda
sys.argv = ["microclaw", "--safety-config", str(directory / "bounds.yaml"), "mcp"]
main()
'''

def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="92b-selftest-"))
    env = dict(os.environ, LOCALAPPDATA=str(tmp / "local"), XDG_DATA_HOME=str(tmp / "local"))
    launcher = tmp / "fake_server.py"
    launcher.write_text(LAUNCHER, encoding="utf-8")
    # Shrink the gate's sizes, then run its main() with the fake server.
    driver = tmp / "driver.py"
    driver.write_text(
        "import importlib.util, sys\n"
        f"spec = importlib.util.spec_from_file_location('g', {str(HERE / '92b-gate.py')!r})\n"
        "g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)\n"
        "g.LONG_TIMELAPSE = dict(n_frames=8, interval_s=1)\n"
        "g.SHORT_TIMELAPSE = dict(n_frames=8, interval_s=1)\n"
        "g.STOP_AFTER_S = 1.0\n"
        "sys.exit(g.main())\n", encoding="utf-8")
    cmd = [sys.executable, str(driver), "--out", str(tmp / "evidence"),
           "--server", sys.executable, str(launcher), str(tmp)]
    code = subprocess.run(cmd, cwd=tmp, env=env).returncode
    print(f"selftest evidence: {tmp}")
    print("SELFTEST PASSED" if code == 0 else "SELFTEST FAILED")
    return code


if __name__ == "__main__":
    sys.exit(main())
