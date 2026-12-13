"""Exercise the gate off-rig through the actual tools, standalone source and disk readers."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
import tempfile
import traceback
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
PROGRAM = HERE / "93-block93b-demo-gate.py"
sys.path.insert(0, str(REPO))
gate = SimpleNamespace(**runpy.run_path(str(PROGRAM)))
probe = gate.probe

from microclaw import tools
from microclaw.safety import SafetyConstraints, SafetyGuard
import pycromanager
from tests import mda_fakes


class Store(probe.FakeStore):
    def __init__(self, manager, path, rows, labels, mode, cancel):
        self.sequence_settings = manager.settings
        super().__init__(manager, path, rows, labels, mode, cancel)

    def finish(self, rows):
        if self.mode != "ND_TIFF":
            return super().finish(rows)

        import numpy as np
        from ndstorage import NDTiffDataset

        # A named writer creates both the suffixed dataset directory and the
        # <name>_NDTiffStack.tif filename recorded in its index.
        with NDTiffDataset(str(self.path.parent), name=self.sequence_settings.prefix(),
                           writable=True) as writer:
            self.path = Path(writer.path)
            writer.initialize({"ChNames": self.labels})
            for axes, metadata in rows:
                writer.put_image(axes, np.zeros((8, 8), dtype=np.uint16), metadata)
            writer.finish()
        self.rows = rows
        self.frozen = True
        self.manager.running = False

    def get_summary_metadata(self):
        return SimpleNamespace(get_sequence_settings=lambda: self.sequence_settings)

    def get_num_images(self):
        return len(self.rows) if self.frozen else 1


class Manager(mda_fakes.Manager):
    """Studio 2.0.3 replaces dialog settings at dispatch, and returns a live datastore."""
    def __init__(self, core):
        super().__init__()
        self.core = core
        self.running = False
        specs = mda_fakes.ArrayList()
        specs.add(mda_fakes.ChannelSpec("Channel", "A", 18.0, True))
        specs.add(mda_fakes.ChannelSpec("Channel", "B", 24.0, True))
        self.settings = mda_fakes.Settings(dict(prefix="operator", root="/operator", num_frames=17,
                                               interval_ms=700, channels=specs, use_channels=True,
                                               channel_group="Channel", acq_order_mode=1))
        self.entry_settings = self.settings

    def run_acquisition_with_settings(self, settings, block):
        assert block is False
        s = settings.values
        assert Path(s["root"]).is_dir()
        self.settings = settings
        self.running = True
        specs = settings.channels()
        enabled = [specs.get(i) for i in range(specs.size()) if specs.get(i).useChannel]
        labels = [spec.config() for spec in enabled] or ["Default"]
        rows = []
        for t in range(s["num_frames"]):
            for channel, spec in enumerate(enabled or [None]):
                axes = dict(time=t, position=0, z=0)
                if spec is not None:
                    axes["channel"] = channel
                    self.core.channel = spec.config()
                exposure = spec.exposure() if spec is not None else self.core.get_exposure()
                rows.append((axes, {"Exposure-ms": exposure, "Channel": "Default"}))
        self.store = Store(self, Path(s["root"]) / (s["prefix"] + "_1"), rows, labels,
                           s["save_mode"].name(), s["interval_ms"] > 0)
        return self.store

    def is_acquisition_running(self):
        return self.running

    def abort_acquisition(self):
        self.store.finish(self.store.rows[:1])
        self.core.channel = "A"  # P2c observed a preset after the last saved image.

    def set_acquisition_settings(self, settings):
        assert not self.running
        self.settings = settings


class FakeGate(gate.Gate):
    def __init__(self, root):
        super().__init__(root, root / "evidence", fake=self)
        self.core = probe.FakeCore(root, None)
        self.core._creation_port = gate.base.PORT
        self.manager = Manager(self.core)
        self.guard = SafetyGuard(SafetyConstraints())
        self.ctrl = SimpleNamespace(core=self.core, _port=gate.base.PORT,
                                    studio=SimpleNamespace(acquisitions=lambda: self.manager))
        self.allow_tamper = False

    def serve_listening(self):
        return None

    def connect(self, port):
        assert port == gate.base.PORT
        return SimpleNamespace(constraints=self.guard._c), self.guard, self.ctrl

    def execute_script(self, script):
        source = script.read_text(encoding="utf-8")
        if self.allow_tamper:
            assert script.parent.name == "tampered"
            needle = "if _effects != _authorized_effects.get(_preset):"
            assert needle in source
            source = source.replace(needle, "if False and _effects != _authorized_effects.get(_preset):", 1)
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            try:
                exec(compile(source, str(script), "exec"), {"__name__": "__main__", "__file__": str(script)})
            except Exception:
                traceback.print_exc()
                code = 1
            else:
                code = 0
        return code, stdout.getvalue(), stderr.getvalue()

    def answer(self, key):
        assert key == "S1"
        session = self.need("session")
        prompts = []
        call = dict(tool="run_mda", input=dict(settings=dict(n_frames=5, interval_s=0,
                    channels=["A", "B"], exposure_ms=[13, 27], name=gate.SESSION_NAME,
                    save_dir=session["directory"])))
        with patch.object(tools, "CONFIRM_FN", gate.base.recording_confirm(prompts, lambda rows: None)):
            call["result"] = json.loads(tools.execute_tool(call["tool"], call["input"], self.ctrl, self.guard))
        rows = gate.prior.records_for({"S1": call})
        (self.root / "fixture_microclaw_history.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        (self.root / "fixture_microclaw_confirmations.jsonl").write_text(
            "".join(json.dumps(dict(row, decision="approved")) + "\n" for row in prompts), encoding="utf-8")
        return "DONE"


def installed_probes(root):
    def invoke(tree):
        code = (f"import sys,runpy; sys.path.insert(0,{str(tree)!r}); "
                f"sys.argv=[{str(PROGRAM)!r},'probe']; runpy.run_path({str(PROGRAM)!r},run_name='__main__')")
        return subprocess.run([sys.executable, "-I", "-c", code], cwd=root,
                              capture_output=True, text=True, check=False)

    current = invoke(REPO)
    print("CURRENT FEATURE PROBE:", current.stdout.strip(), current.stderr.strip())
    assert current.returncode == 0
    old = root / "e6eeb46"
    old.mkdir()
    with tempfile.TemporaryFile() as archive:
        subprocess.run(["git", "archive", "e6eeb46", "microclaw"], cwd=REPO, stdout=archive, check=True)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as source:
            source.extractall(old, filter="data")
    baseline = invoke(old)
    print("e6eeb46 FEATURE PROBE:", baseline.stdout.strip(), baseline.stderr.strip())
    assert baseline.returncode == 2 and "NOT EXERCISED" in baseline.stdout


def score_control(owner, item, limb, mutate, expected="FAIL", other_failures=()):
    original = owner.need(item)
    modified = owner.need(item)
    mutate(modified)
    try:
        owner.save(item, modified)
        # Keep the full verify path, suppressing the unrelated passing limbs.
        with patch.object(owner, "say"):
            report = gate.verify(owner)
        print(f"CONTROL {limb}: {report[limb]['status']} — {report[limb]['details']}")
        assert report[limb]["status"] == expected
        assert all(row["status"] == "PASS" for key, row in report.items() if key not in (limb, *other_failures)), report
    finally:
        owner.save(item, original)


def exercise(root):
    owner = FakeGate(root)
    with (patch.object(pycromanager, "Core", lambda: owner.core),
          patch.object(pycromanager, "Studio", lambda port: owner.ctrl.studio),
          patch.object(pycromanager, "JavaObject", mda_fakes.java_object),
          patch.object(pycromanager, "JavaClass", lambda cls, port: mda_fakes.static_class(port, cls)),
          patch.object(tools, "_ACQUISITION_POLL_S", 0.02)):
        owner.measure()
        owner.session()
        report = gate.verify(owner)
        assert all(row["status"] == "PASS" for row in report.values()), report
        assert owner.manager.settings is owner.manager.entry_settings
        for arm, pattern in (("M1", "*_NDTiffStack*.tif"), ("M2", "*.ome.tif"),
                             ("M3", "Default/metadata.txt")):
            assert list(Path(owner.need(arm)["dataset"]["path"]).glob(pattern)), (arm, pattern)

        score_control(owner, "M1", "M1.images",
                      lambda r: r["dataset"]["images"][0].update(exposure_ms=41),
                      other_failures=("X.M1",))
        score_control(owner, "M2", "M2.images", lambda r: r["dataset"]["images"].pop(),
                      other_failures=("M2.dose", "X.M2"))
        score_control(owner, "M3", "M3.dose", lambda r: r["ledger_after"].update(
            illuminated_ms=r["ledger_before"]["illuminated_ms"] + 8 * 27))
        score_control(owner, "M5", "M5.outcome", lambda r: r["result"].update(outcome="completed"))
        score_control(owner, "M4", "R184.M4", lambda r: r.update(after=r["result"]["settings_that_ran"]))
        score_control(owner, "M4", "R184.M4",
                      lambda r: r["result"]["settings_that_ran"].update(
                          prefix=r["before"]["prefix"], root=r["before"]["root"]),
                      expected="NOT EXERCISED")

        owner.allow_tamper = True
        challenge = root / "tamper-challenge"
        challenge.mkdir()
        owner.run_script((owner.out / "routine.py").read_text(encoding="utf-8"),
                         challenge, owner.manager, "tampered")
        assert owner.need("tampered")["directories"]
        with patch.object(owner, "say"):
            report = gate.verify(owner)
        print(f"CONTROL X.tamper: {report['X.tamper']['status']} — {report['X.tamper']['details']}")
        assert report["X.tamper"]["status"] == "FAIL"
    print("93b gate selftest passed (off-rig).")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="gate93b-") as tmp:
        root = Path(tmp)
        installed_probes(root)
        exercise(root)
