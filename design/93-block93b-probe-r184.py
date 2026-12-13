"""Block 93b, R184. Can MicroClaw put the operator's MDA settings back after run_mda?

MM 2.0.3 (javap, MMJ_.jar): runAcquisitionWithSettings -> executeAcquisition
-> engine.setSequenceSettings(run), which posts AcquisitionSettingsChangedEvent;
AcqControlDlg.onSettingsChanged repaints only when the dialog is displayable.
setAcquisitionSettings(s) -> engine.setSequenceSettings(s), then
mdaDialog_.updateGUIBlocking(), which is SwingUtilities.invokeAndWait from a
non-EDT thread. mdaDialog_ is never null in 2.0.3: MMUIManager.getAcquisitionWindow()
constructs the dialog when the manager is built. The hazard under test is the
invokeAndWait holding the bridge while the EDT is busy, the shape of 93-P's
Datastore.close deadlock. Every Java call here is bounded; one Deadline stops
every later arm.

Arms, in this order:
  A  dialog never opened since MM started, no MDA display
  D  dialog never opened, MDA display open
  B  dialog open, no MDA display
  C  dialog open, MDA display open
Each arm snapshots getAcquisitionSettings, runs a 3-frame MDA with distinct
settings, confirms the run overwrote them (the R184 control), calls
setAcquisitionSettings(snapshot) and reads back. Limbs report PASS, FAIL or
NOT EXERCISED independently. The probe never closes a datastore.
"""
import argparse
from contextlib import redirect_stderr, redirect_stdout
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import traceback
from types import SimpleNamespace

NOT = "NOT EXERCISED"
SAVE_MODE = "org.micromanager.data.Datastore$SaveMode"
SCALARS = (
    "prefix", "root", "save", "should_display_images", "use_frames", "num_frames",
    "interval_ms", "use_position_list", "use_slices", "slice_z_bottom_um",
    "slice_z_top_um", "slice_z_step_um", "relative_z_slice", "use_channels",
    "channel_group", "use_autofocus", "skip_autofocus_count",
    "keep_shutter_open_channels", "keep_shutter_open_slices", "acq_order_mode",
    "camera_timeout", "comment", "save_mode", "use_custom_intervals",
)
RUN_FRAMES = 3
RUN_INTERVAL_MS = 250.0
ARMS = (
    ("A", False, False, "dialog never opened, no MDA display"),
    ("D", False, True, "dialog never opened, MDA display open"),
    ("B", True, False, "dialog open, no MDA display"),
    ("C", True, True, "dialog open, MDA display open"),
)
LIMBS = ("overwrite_control", "restore_returned", "restore_read_back", "bridge_alive", "dialog_shows")


class Deadline(TimeoutError):
    pass


def bounded(fn, *args, seconds=15, **kwargs):
    """A stalled Java call cannot keep the foreground waiting indefinitely."""
    done = threading.Event()
    result = []

    def work():
        try:
            result.append((True, fn(*args, **kwargs)))
        except BaseException as exc:
            result.append((False, exc))
        finally:
            done.set()

    threading.Thread(target=work, daemon=True).start()
    if not done.wait(seconds):
        raise Deadline(f"operation exceeded {seconds}s")
    ok, value = result[0]
    if not ok:
        raise value
    return value


class Report:
    def __init__(self):
        self.data = dict(probe="r184", limbs={}, arms={})
        self.unsafe = False

    def mark(self, key, status, reason, **details):
        self.data["limbs"][key] = dict(status=status, reason=reason, **details)
        print(f"{key}: {status} | {reason}", flush=True)

    def check(self, key, ok, reason, **details):
        self.mark(key, "PASS" if ok else "FAIL", reason, **details)

    def error(self, key, exc):
        if isinstance(exc, Deadline):
            self.unsafe = True
        self.mark(key, "FAIL", f"{type(exc).__name__}: {exc}", traceback=traceback.format_exc())

    @property
    def exit_code(self):
        statuses = [limb["status"] for limb in self.data["limbs"].values()]
        return 1 if self.unsafe or "FAIL" in statuses else 0


def read_settings(settings):
    """Same reading as microclaw's _read_mda_settings: getters are methods,
    enums by .name(), ArrayList by size()/get(i), useChannel a field."""
    out = {}
    for name in SCALARS:
        try:
            value = getattr(settings, name)()
            if name == "save_mode" and value is not None:
                value = value.name()
            out[name] = value if value is None or isinstance(value, (bool, int, float, str)) else str(value)
        except Exception as exc:
            out[name] = f"<unreadable: {type(exc).__name__}>"
    try:
        raw = settings.channels()
        out["channels"] = [dict(config=str(raw.get(i).config()),
                                exposure_ms=float(raw.get(i).exposure()),
                                use_channel=bool(raw.get(i).useChannel))
                           for i in range(int(raw.size()))]
    except Exception as exc:
        out["channels"] = f"<unreadable: {type(exc).__name__}>"
    return out


def run_settings(snapshot, modes, root, prefix, display):
    builder = snapshot.copy_builder()
    for method, value in dict(
        use_frames=True, use_slices=False, use_channels=False, use_position_list=False,
        use_autofocus=False, use_custom_intervals=False, is_test_acquisition=False,
        save=True, save_mode=modes.value_of("ND_TIFF"), root=str(root), prefix=prefix,
        interval_ms=RUN_INTERVAL_MS, num_frames=RUN_FRAMES, should_display_images=display,
    ).items():
        builder = getattr(builder, method)(value)
    return builder.build()


def acquire(env, manager, built, seconds=60):
    store = bounded(manager.run_acquisition_with_settings, built, False, seconds=30)
    if store is None:
        raise RuntimeError("MMStudio returned a null datastore")
    start = time.monotonic()
    while time.monotonic() - start < seconds:
        running = bounded(manager.is_acquisition_running)
        if not running and bounded(store.is_frozen):
            return int(bounded(store.get_num_images))
        env.sleep(0.1)
    raise Deadline(f"MDA did not finish within {seconds}s")


def run_arm(env, report, out, key, dialog_open, display, label):
    arm = report.data["arms"][key] = dict(label=label, dialog_open=dialog_open, display=display)
    manager = env.manager()
    snapshot = bounded(manager.get_acquisition_settings)
    before = arm["before"] = read_settings(snapshot)
    root = out / f"arm-{key}"
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=root):
        pass  # MM shows a modal for a root it cannot create; settle it here.
    built = run_settings(snapshot, env.modes(), root, f"probe93b-r184-{key}", display)
    arm["images"] = acquire(env, manager, built)
    after_run = arm["after_run"] = read_settings(bounded(manager.get_acquisition_settings))
    changed = sorted(k for k in before if before[k] != after_run.get(k))
    arm["changed_by_run"] = changed
    report.check(f"{key}.overwrite_control", bool(changed),
                 f"the run changed {changed}" if changed else
                 "the run left every setting as it was, so restoring tests nothing")
    started = time.monotonic()
    try:
        bounded(manager.set_acquisition_settings, snapshot, seconds=20)
    except Exception as exc:
        arm["restore_s"] = time.monotonic() - started
        report.error(f"{key}.restore_returned", exc)
        if report.unsafe:
            raise
    else:
        arm["restore_s"] = time.monotonic() - started
        report.check(f"{key}.restore_returned", True,
                     f"setAcquisitionSettings returned in {arm['restore_s']:.3f} s")
    restored = arm["restored"] = read_settings(bounded(manager.get_acquisition_settings))
    differing = sorted(k for k in before if before[k] != restored.get(k))
    if not changed:
        report.mark(f"{key}.restore_read_back", NOT, "overwrite control did not fire")
    else:
        report.check(f"{key}.restore_read_back", not differing,
                     "read-back equals the snapshot" if not differing else f"still differs: {differing}",
                     differing=differing)
    version = bounded(env.core().get_version_info)
    report.check(f"{key}.bridge_alive", bool(version), f"core answered: {version}")
    if not dialog_open:
        report.mark(f"{key}.dialog_shows", NOT, "dialog not displayed in this arm; checked when it is opened before arm B")
    else:
        answer = env.ask(
            f"\n[arm {key}] Look at Micro-Manager's Multi-Dimensional Acquisition window.\n"
            f"  Time points 'Count' should read {before['num_frames']} and 'Interval' "
            f"{before['interval_ms']} ms (the run used {RUN_FRAMES} and {RUN_INTERVAL_MS:g}).\n"
            "Type y if it shows the original values, n if it shows the run's, then Enter: ")
        report.check(f"{key}.dialog_shows", answer == "y", f"operator answered {answer!r}")
    return before


def execute(env, report, out):
    original = None
    for index, (key, dialog_open, display, label) in enumerate(ARMS):
        if report.unsafe:
            for limb in LIMBS:
                report.mark(f"{key}.{limb}", NOT, "an earlier call exceeded its bound; MM may need a restart")
            continue
        if key == "B":
            answer = env.ask(
                "\nOpen Micro-Manager's Multi-D Acq. window now (main window, Multi-D Acq. button).\n"
                + (f"  Its time points 'Count' should read {original['num_frames']} and 'Interval' "
                   f"{original['interval_ms']} ms, the values from before arm A.\n" if original else "")
                + "Type y if it shows those values, n if not, then Enter: ")
            if original is None:
                report.mark("A+D.dialog_opened_after_restore", NOT, "no snapshot from arm A")
            else:
                report.check("A+D.dialog_opened_after_restore", answer == "y", f"operator answered {answer!r}")
        try:
            before = run_arm(env, report, out, key, dialog_open, display, label)
            original = original or before
        except Exception as exc:
            report.error(f"{key}.arm", exc)
            for limb in LIMBS:
                report.data["limbs"].setdefault(f"{key}.{limb}", dict(status=NOT, reason="arm stopped early"))


def static_class(port, classpath):
    from pyjavaz.bridge import Bridge
    from pyjavaz import JavaClass

    ref = Bridge._cached_bridges_by_port.get(port)
    bridge = ref() if ref is not None else None
    if bridge is not None:
        bridge._class_factory.classes.pop("java.lang.Class", None)
    return JavaClass(classpath, port=port)


def real_environment(port):
    from pycromanager import Core, Studio

    studio = Studio(port=port)
    return SimpleNamespace(core=lambda: Core(port=port), manager=studio.acquisitions,
                           modes=lambda: static_class(port, SAVE_MODE),
                           ask=lambda prompt: input(prompt).strip().lower(), sleep=time.sleep)


# --- Offline selftest: bridge-shaped shadows of the 2.0.3 behaviour above ---

class JavaList:
    def __init__(self, items):
        self._items = list(items)

    def size(self):
        return len(self._items)

    def get(self, i):
        return self._items[i]

    def __iter__(self):
        raise TypeError("'java_util_ArrayList' object is not iterable")


class Spec:
    def __init__(self, config, exposure):
        self._config, self._exposure, self.useChannel = config, exposure, True

    def config(self):
        return self._config

    def exposure(self):
        return self._exposure


class Enum:
    def __init__(self, name):
        self._name = name

    def name(self):
        return self._name

    def __str__(self):
        return f"<java_object at 0x{id(self):x}>"


class Settings:
    def __init__(self, **values):
        self._values = values
        for name in SCALARS:
            setattr(self, name, (lambda n: lambda: self._values[n])(name))

    def channels(self):
        return JavaList(self._values["_channels"])

    def copy_builder(self):
        return Builder(dict(self._values))


class Builder:
    def __init__(self, values):
        self._values = values

    def __getattr__(self, name):
        def setter(value):
            self._values[name] = value
            return self
        return setter

    def build(self):
        return Settings(**self._values)


class Store:
    def __init__(self, n):
        self.n = n

    def is_frozen(self):
        return True

    def get_num_images(self):
        return self.n


class Manager:
    def __init__(self, mode):
        self.mode = mode
        self.engine = Settings(**OPERATOR)

    def get_acquisition_settings(self):
        return self.engine

    def run_acquisition_with_settings(self, settings, blocking):
        self.engine = settings  # executeAcquisition: engine.setSequenceSettings(run)
        return Store(settings.num_frames())

    def is_acquisition_running(self):
        return False

    def set_acquisition_settings(self, settings):
        if self.mode == "hang":
            threading.Event().wait()
        if self.mode == "raise":
            raise RuntimeError("java.lang.NullPointerException")
        if self.mode != "ignored":
            self.engine = settings


OPERATOR = dict({name: None for name in SCALARS}, prefix="operator", root="C:/data",
                save=True, should_display_images=True, use_frames=True, num_frames=1000,
                interval_ms=0.0, use_channels=True, channel_group="Channel",
                acq_order_mode=0, save_mode=Enum("MULTIPAGE_TIFF"),
                _channels=[Spec("DAPI", 13.0), Spec("Cy5", 27.0)])


def fake_environment(mode, answer="y"):
    manager = Manager(mode)
    modes = SimpleNamespace(value_of=Enum)
    core = SimpleNamespace(get_version_info=lambda: "MMCore fake")
    return SimpleNamespace(core=lambda: core, manager=lambda: manager, modes=lambda: modes,
                           ask=lambda prompt: answer, sleep=lambda s: None)


def selftest():
    statuses = {}
    for mode, answer in (("ok", "y"), ("ok", "n"), ("raise", "y"), ("ignored", "y"), ("hang", "y")):
        report = Report()
        with tempfile.TemporaryDirectory() as tmp:
            if mode == "hang":
                global_bounded = globals()["bounded"]

                def short(fn, *a, seconds=15, **k):
                    return global_bounded(fn, *a, seconds=min(seconds, 0.5), **k)
                globals()["bounded"] = short
            try:
                with open(os.devnull, "w") as sink, redirect_stdout(sink):
                    execute(fake_environment(mode, answer), report, Path(tmp))
            finally:
                if mode == "hang":
                    globals()["bounded"] = global_bounded
        statuses[(mode, answer)] = {k: v["status"] for k, v in report.data["limbs"].items()}
        statuses[(mode, answer), "unsafe"] = report.unsafe
    ok = statuses[("ok", "y")]
    assert all(ok[f"{k}.{l}"] == "PASS" for k, *_ in ARMS for l in LIMBS if not (l == "dialog_shows" and k in "AD")), ok
    assert ok["A.dialog_shows"] == NOT and ok["A+D.dialog_opened_after_restore"] == "PASS", ok
    assert statuses[("ok", "n")]["B.dialog_shows"] == "FAIL"
    assert statuses[("ok", "n")]["A+D.dialog_opened_after_restore"] == "FAIL"
    raised = statuses[("raise", "y")]
    assert raised["A.restore_returned"] == "FAIL" and raised["A.restore_read_back"] == "FAIL", raised
    assert raised["A.bridge_alive"] == "PASS", raised
    ignored = statuses[("ignored", "y")]
    assert ignored["A.restore_returned"] == "PASS" and ignored["A.restore_read_back"] == "FAIL", ignored
    hung = statuses[("hang", "y")]
    assert statuses[("hang", "y"), "unsafe"] and hung["A.restore_returned"] == "FAIL", hung
    assert all(hung[f"{k}.{l}"] == NOT for k in "DBC" for l in LIMBS), hung
    # The control must be able to fire: a run that changes nothing is NOT EXERCISED.
    report = Report()
    env = fake_environment("ok")
    env.manager().run_acquisition_with_settings = lambda s, b: Store(3)
    with tempfile.TemporaryDirectory() as tmp, open(os.devnull, "w") as sink, redirect_stdout(sink):
        execute(env, report, Path(tmp))
    assert report.data["limbs"]["A.overwrite_control"]["status"] == "FAIL"
    assert report.data["limbs"]["A.restore_read_back"]["status"] == NOT
    # The reader never iterates a Java list.
    assert read_settings(Settings(**OPERATOR))["channels"][1] == dict(config="Cy5", exposure_ms=27.0, use_channel=True)
    print("selftest passed: ok, operator-no, raise, ignored, hang, inert-control")


class Tee:
    def __init__(self, terminal, log):
        self.terminal, self.log = terminal, log

    def write(self, value):
        self.terminal.write(value)
        self.log.write(value)
        return len(value)

    def flush(self):
        self.terminal.flush()
        self.log.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--port", type=int, default=4827)
    args = parser.parse_args()
    if args.selftest:
        selftest()
        return 0
    if not args.out:
        parser.error("--out is required")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = Report()
    report.data.update(port=args.port, output=str(out))
    with (out / "probe.log").open("w", encoding="utf-8", buffering=1) as log:
        with redirect_stdout(Tee(sys.stdout, log)), redirect_stderr(Tee(sys.stderr, log)):
            try:
                execute(real_environment(args.port), report, out)
            except (Exception, KeyboardInterrupt) as exc:
                report.error("probe", exc)
            finally:
                report.data["mm_may_need_restart"] = report.unsafe
                (out / "report.json").write_text(json.dumps(report.data, indent=2, default=str) + "\n",
                                                 encoding="utf-8")
                print(f"exit {report.exit_code} | report {out / 'report.json'}", flush=True)
                if report.unsafe:
                    sys.stdout.flush()
                    sys.stderr.flush()
                    os._exit(report.exit_code)
    return report.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
