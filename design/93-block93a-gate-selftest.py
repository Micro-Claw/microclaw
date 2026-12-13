"""Run the gate with the actual tools, portable script, and NDTiff reader/writer."""

import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace
import queue

import numpy as np
from ndstorage import NDTiffDataset
import pycromanager

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
PROGRAM = HERE / "93-block93a-demo-gate.py"
gate = SimpleNamespace(**runpy.run_path(str(PROGRAM)))
probe = gate.probe


class Core(probe.FakeCore):
    """Reuse the probe's non-iterable MM vectors and Configuration settings."""

    def get_x_position(self, device=None):
        return super().get_x_position(device or "XY")

    def get_y_position(self, device=None):
        return super().get_y_position(device or "XY")

    def get_position(self, device=None):
        return super().get_position(device or "Z")

    def set_xy_position(self, x, y):
        super().set_xy_position("XY", x, y)

    def set_position(self, z):
        super().set_position("Z", z)

    def device_busy(self, _device):
        return False

    def is_sequence_running(self):
        return False


class JavaBackend:
    """Acquisition submits events and joins the writer in __exit__."""

    def __init__(self, core, directory, name, image_saved_fn=None, image_process_fn=None,
                 pre_hardware_hook_fn=None, post_hardware_hook_fn=None, **_kwargs):
        self.core, self.saved, self.process = core, image_saved_fn, image_process_fn
        self.pre, self.post = pre_hardware_hook_fn, post_hardware_hook_fn
        Path(directory).mkdir(parents=True, exist_ok=True)
        # ndstorage owns the unique dataset directory, stack name and physical index.
        self.writer = NDTiffDataset(str(directory), name=name, writable=True)
        self.writer.initialize({})
        self._dataset_disk_location = self.writer.path
        self._exception = None
        self.finished = False

    def __enter__(self):
        return self

    def acquire(self, events):
        self.events = events

    def mark_finished(self):
        self.finished = True

    def await_completion(self):
        assert self.finished
        with self.writer as writer:
            for index, event in enumerate(self.events):
                if self.pre:
                    event = self.pre(event)
                if "x" in event:
                    self.core.set_xy_position(event["x"], event["y"])
                if "z" in event:
                    self.core.set_position(event["z"])
                if "config_group" in event:
                    self.core.set_config(*event["config_group"])
                if "exposure" in event:
                    self.core.set_exposure(event["exposure"])
                if self.post:
                    event = self.post(event)
                axes = event["axes"]
                md = {"Axes": dict(axes), "Channel": "Default", "Exposure": self.core.get_exposure(),
                      "ElapsedTime-ms": float(event.get("min_start_time", 0)) * 1000 + index * 30}
                for (device, prop), value in probe.config(self.core, self.core.channel).items():
                    md[f"{device}-{prop}"] = value
                image = np.arange(64, dtype=np.uint16).reshape(8, 8)
                if self.process:
                    frame = self.process(image, md, queue.Queue())
                    if frame is None:
                        continue
                    image, md = frame
                writer.put_image(axes, image, md)
                if self.saved:
                    self.saved(axes, writer)
            writer.finish()

    def __exit__(self, *_exc):
        self.mark_finished()
        self.await_completion()


def install_bridge(core):
    class Acquisition:
        def __new__(cls, **kwargs):
            return JavaBackend(core, **kwargs)

    pycromanager.Core = lambda: core
    pycromanager.Acquisition = Acquisition
    from microclaw import tools

    tools.Acquisition = Acquisition


class Fake:
    def __init__(self, root, owner):
        from microclaw.safety import SafetyConstraints, SafetyGuard, StageConstraints

        self.owner = owner
        self.core = Core(root, None)
        install_bridge(self.core)
        self.guard = SafetyGuard(SafetyConstraints(stage=StageConstraints(
            x_min=0, x_max=200, y_min=0, y_max=200, z_min=0, z_max=200,
        )))
        self.ctrl = SimpleNamespace(core=self.core, studio=SimpleNamespace(
            live=lambda: SimpleNamespace(is_live_mode_on=lambda: False)
        ))
        self.history = []

    def serve_listening(self):
        return None

    def replay_command(self, script):
        env_prefix = f"import sys,runpy; sys.path.insert(0,{str(REPO)!r}); "
        return [sys.executable, "-B", "-c",
                env_prefix + f"sys.argv=[{__file__!r},'--replay',{str(script)!r}]; "
                f"runpy.run_path({__file__!r},run_name='__main__')"]

    def answer(self, key):
        from microclaw.tools import execute_tool

        session = self.owner.need("session")
        if key == "S1":
            params = dict(z_start_um=99, z_end_um=101, z_step_um=1, channels=["A", "B"],
                          exposure_ms=[13, 27], save_dir=session["directory"], name=gate.SESSION_NAME)
            raw = execute_tool("run_zstack", params, self.ctrl, self.guard)
            self.dataset_path = json.loads(raw)["dataset_path"]
            self.history += gate.records_for({"S1": dict(tool="run_zstack", input=params, result=json.loads(raw))})
            answer = "DONE"
        else:
            self.history += gate.records_for({"S2": dict(tool="open_artifact",
                                                       input={"path": str(sorted(Path(self.dataset_path).glob("*NDTiffStack*.tif"))[0])},
                                                       result={"opened": True})})
            answer = "NO"
        path = self.owner.root / "fixture_microclaw_history.jsonl"
        path.write_text("".join(json.dumps(msg) + "\n" for msg in self.history), encoding="utf-8")
        return answer


def exercise(root, *, session=True):
    class Gate(gate.Gate):
        def connect(self, _port):
            return SimpleNamespace(constraints=self.fake.guard._c), self.fake.guard, self.fake.ctrl

    owner = Gate(root, root / "evidence")
    owner.fake = Fake(root, owner)
    owner.measure()
    if session:
        owner.session()
    return gate.verify(owner)


def installed_probes(root):
    def probe_tree(tree):
        code = (f"import sys,runpy; sys.path.insert(0,{str(tree)!r}); "
                f"sys.argv=[{str(PROGRAM)!r},'probe']; runpy.run_path({str(PROGRAM)!r},run_name='__main__')")
        return subprocess.run([sys.executable, "-I", "-c", code], cwd=root,
                              capture_output=True, text=True, check=False)

    current = probe_tree(REPO)
    print("CURRENT FEATURE PROBE:", current.stdout.strip(), current.stderr.strip())
    assert current.returncode == 0
    old = root / "8dfb127"
    old.mkdir()
    with tempfile.TemporaryFile() as archive:
        subprocess.run(["git", "archive", "8dfb127", "microclaw"], cwd=REPO, stdout=archive, check=True)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as source:
            source.extractall(old, filter="data")
    baseline = probe_tree(old)
    print("8dfb127 FEATURE PROBE:", baseline.stdout.strip(), baseline.stderr.strip())
    assert baseline.returncode == 2 and "NOT EXERCISED" in baseline.stdout


MUTATIONS = {
    "L7.drift": ("microclaw/tools.py",
                 "if _effects != _authorized_effects.get(_preset):",
                 "if False and _effects != _authorized_effects.get(_preset):"),
    "L2.A1": ("microclaw/tools.py",
              'return channels, exposures, "tpcz" if channels_first or len(channels or ()) < 2 else "tpzc"',
              'return channels, exposures, "tpcz"'),
    "L3.A1": ("microclaw/acquisition.py", "self.ledger.illuminated_ms += exposure",
              "self.ledger.illuminated_ms += self.plan.exposure_ms_per_frame"),
    "L5": ("microclaw/tools.py", '    if refused:\n        raise ValueError("Multiple channels',
           '    if False and refused:\n        raise ValueError("Multiple channels'),
}


def mutate(root):
    for limb, (file, before, after) in MUTATIONS.items():
        path = REPO / file
        original = subprocess.check_output(["git", "show", f"HEAD:{file}"], cwd=REPO)
        assert path.read_bytes() == original, f"refusing to mutate local changes in {file}"
        assert original.count(before.encode()) == 1, (file, before)
        destination = root / limb
        destination.mkdir()
        try:
            path.write_bytes(original.replace(before.encode(), after.encode(), 1))
            env = dict(os.environ, PYTHONPYCACHEPREFIX=str(destination / "cache"))
            result = subprocess.run([sys.executable, "-B", __file__, "--mutant", str(destination)],
                                    cwd=REPO, env=env, capture_output=True, text=True)
            (destination / "selftest.log").write_text(result.stdout + result.stderr, encoding="utf-8")
            report_file = destination / "evidence" / "verify.json"
            assert result.returncode == 1 and report_file.is_file(), result.stdout + result.stderr
            row = json.loads(report_file.read_text(encoding="utf-8"))["limbs"][limb]
            assert row["status"] == "FAIL", (limb, row, result.stdout)
            print(f"MUTATION {limb}: {row['status']} {row['details']}")
        finally:
            path.write_bytes(subprocess.check_output(["git", "show", f"HEAD:{file}"], cwd=REPO))


def evidence_controls(root, evidence):
    """Prove the remaining checks can fail using one changed observation each."""
    cases = {
        "L1.A1": ("A1.json", lambda row: row["datasets"][0]["images"][0]["metadata"]["Axes"].update(channel="wrong")),
        "L4.A1": ("A1.json", lambda row: row["after"].update(channel="wrong")),
        "L6": ("A3.json", lambda row: row["datasets"][0]["images"][0]["metadata"].update(Exposure=27)),
        "L7.replay": ("replay.json", lambda row: row.update(code=1)),
        "L8": ("A5.json", lambda row: row["result"]["timing"].pop("observed_per_field_channel_spacing")),
    }

    class QuietGate(gate.Gate):
        def say(self, text):
            pass

    for limb, (filename, change) in cases.items():
        target = root / ("control-" + limb)
        shutil.copytree(evidence, target)
        path = target / filename
        row = json.loads(path.read_text(encoding="utf-8"))
        change(row)
        path.write_text(json.dumps(row), encoding="utf-8")
        report = gate.verify(QuietGate(root, target))
        assert report[limb]["status"] == "FAIL", report[limb]
        print(f"EVIDENCE CONTROL {limb}: FAIL")

    target = root / "control-source"
    shutil.copytree(evidence, target)
    source = target / "routine.py"
    source.write_text(source.read_text(encoding="utf-8") + "\nimport microclaw\n", encoding="utf-8")
    report = gate.verify(QuietGate(root, target))
    assert report["L7.source"]["status"] == "FAIL"
    print("EVIDENCE CONTROL L7.source: FAIL")

    target = root / "control-S1"
    shutil.copytree(evidence, target)
    history, = (target / "session-history").glob("*.jsonl")
    calls = [json.loads(line) for line in history.read_text(encoding="utf-8").splitlines()]
    args = calls[0]["content"][0]["input"]
    args["channel"] = args.pop("channels")[0]
    history.write_text("".join(json.dumps(call) + "\n" for call in calls), encoding="utf-8")
    report = gate.verify(QuietGate(root, target))
    assert report["S1"]["status"] == "FAIL"
    print("EVIDENCE CONTROL S1: FAIL")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--replay":
        script = Path(sys.argv[2])
        install_bridge(Core(script.parent, None))
        runpy.run_path(str(script), run_name="__main__")
    elif len(sys.argv) > 1 and sys.argv[1] == "--mutant":
        sys.exit(int(any(row["status"] != "PASS" for row in exercise(Path(sys.argv[2]), session=False).values())))
    else:
        with tempfile.TemporaryDirectory(prefix="gate93a-selftest-") as directory:
            root = Path(directory)
            installed_probes(root)
            active = root / "active"
            active.mkdir()
            report = exercise(active)
            assert all(row["status"] == "PASS" for row in report.values()), report
            print(f"SELFTEST: {len(report)} limbs PASS")
            opened = json.loads((active / "evidence" / "verify.json").read_text(encoding="utf-8"))["R71"]
            assert opened["answer"] == "NO" and len(opened["open_calls"]) == 1, opened
            assert opened["open_calls"][0]["input"]["path"].endswith(".tif"), opened
            print("R71: the session opened the TIFF stack file and its answer was recorded")
            evidence_controls(root, active / "evidence")
            mutate(root)
