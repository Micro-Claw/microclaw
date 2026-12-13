"""Measure and score Studio MDA from recorded calls, ledger and physical datasets."""

import argparse
import ast
from copy import deepcopy
from datetime import datetime
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("gate93a", HERE / "93-block93a-demo-gate.py")
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
base, probe = prior.base, prior.probe
NotExercised = base.NotExercised
EXPOSURES = (13, 27)
MODES = dict(M1="ND_TIFF", M2="MULTIPAGE_TIFF", M3="SINGLEPLANE_TIFF_SERIES",
             M4="ND_TIFF", M5="ND_TIFF")
REPLAY_ARMS = tuple(MODES)[:4]
SESSION_NAME = "gate93b-session"


def feature_probe():
    from microclaw import tools
    from microclaw.tools_schema import TOOLS

    settings = next((tool["input_schema"]["properties"].get("settings", {})
                     for tool in TOOLS if tool["name"] == "run_mda"), {})
    if "channels" not in settings.get("properties", {}):
        print("NOT EXERCISED: installed slot lacks block 93b. Run step 0 (install.bat on this branch).")
        return 2
    print(f"FEATURE READY: {tools.__file__}")
    return 0


def plan(directory, presets):
    for arm, mode in MODES.items():
        cancel = arm == "M5"
        settings = dict(name=arm, save_dir=str(directory / arm), save_mode=mode,
                        n_frames=20 if cancel else 4, interval_s=0.5 if cancel else 0,
                        exposure_ms=20)
        if arm != "M4":
            settings.update(channels=presets, exposure_ms=list(EXPOSURES))
        yield dict(id=arm, tool="run_mda", input=dict(settings=settings),
                   abort="stop" if cancel else None, abort_at=1 if cancel else None)


def dialog(manager):
    from microclaw.tools import _read_mda_settings

    return _read_mda_settings(manager.get_acquisition_settings())


def dataset(path, mode, count):
    if not path or type(count) is not int:
        return {"error": f"No usable dataset path or image count: {path!r}, {count!r}"}
    facts = dict(path=str(path), mode=mode)
    try:
        # Count is an observed count. The probe reads physical records and pixels.
        rows, summary = probe.read_when_written(Path(path), mode, count, facts)
        facts.update(images=[dict(axes=axes, exposure_ms=md.get("Exposure-ms")) for axes, md in rows],
                     channel_names=summary.get("ChNames"))
    except Exception as exc:
        facts["error"] = f"{type(exc).__name__}: {exc}"
    return facts


def replay_source(source, folder, *, tamper=False):
    """Relocate save roots only. The tamper arm changes one recorded property value."""
    relocated = set()

    def relocate(match):
        settings = ast.literal_eval(match[1])
        name = settings["name"]
        if name not in REPLAY_ARMS or name in relocated:
            raise NotExercised(f"unexpected standalone acquisition name {name!r}")
        relocated.add(name)
        settings["save_dir"] = str(folder / name)
        return "_mda_input = " + repr(settings)

    source = re.sub(r"^_mda_input = (.+)$", relocate, source, flags=re.MULTILINE)
    if not relocated:
        raise NotExercised("could not relocate the standalone acquisition roots")
    if not tamper:
        return source
    for match in re.finditer(r"^_authorized_effects = (.+)$", source, re.MULTILINE):
        effects = ast.literal_eval(match[1])
        for preset, entries in effects.items():
            if entries:
                entries[0][2] += "-gate93b-tamper"
                changed = source[:match.start(1)] + repr(effects) + source[match.end(1):]
                return changed, preset
    raise NotExercised("export has no recorded preset property value to alter")


class Gate(base.Gate):
    def measure(self):
        from microclaw import tools

        if (self.out / "measure.json").exists():
            raise NotExercised("measure already captured here")
        self.close_microclaw("Measure needs the bridge to itself.")
        parsed, guard, ctrl = self.connect(base.PORT)
        facts = {}
        try:
            presets, _ = probe.discover(ctrl.core, None, facts)
        except probe.Unavailable as exc:
            raise NotExercised(str(exc)) from exc

        root = Path(guard.resolve_in_workspace(".") if parsed.constraints.workspace_dir else self.root)
        directory = root.resolve() / f"gate93b-{self.out.name}"
        directory.mkdir(parents=True, exist_ok=False)
        self.save("measure", dict(presets=presets, config=facts, directory=str(directory),
                                  product=str(Path(tools.__file__).resolve())))
        self.say(f"Datasets: {directory}")
        manager = ctrl.studio.acquisitions()
        arms = {}
        for row in plan(directory, presets):
            arm = row["id"]
            self.say(f"RUN {arm}")
            if arm == "M2":
                try:
                    probe.preflight(directory, ctrl.core, 8, MODES[arm])
                except Exception as exc:
                    self.say(f"NOT EXERCISED {arm}: {exc}")
                    self.save(arm, {"unexercised": str(exc)})
                    continue
            self.save(arm, row)
            try:
                self.run_arm(row, ctrl, guard, manager)
            except Exception:
                failure = traceback.format_exc()
                self.say(f"{arm} capture error:\n{failure}")
                self.save(arm, dict(self.need(arm), capture_error=failure))
            captured = self.need(arm)
            if captured.get("result") is not None:
                arms[arm] = captured
            if (prior.ledger_facts(ctrl)["in_flight"]
                    or captured.get("result", {}).get("acquisition") == "unterminated"):
                self.say("STOPPING: the acquisition worker still owns the bridge.")
                break
        else:
            self.replay(ctrl, guard, manager, directory, arms)
        self.say("RECORDED: measure")

    def run_arm(self, row, ctrl, guard, manager):
        from microclaw import tools

        arm = row["id"]
        row.update(ledger_before=prior.ledger_facts(ctrl), before=dialog(manager))
        self.save(arm, row)
        prompts, events = [], []
        cancel = threading.Event()
        trigger = {}
        started = time.perf_counter()

        # 88a abort row: latch Stop on the first qualifying progress event.
        def sink(event):
            events.append(deepcopy(event))
            if (row["abort"] and not trigger and event.get("type") == "acquisition_progress"
                    and (event.get("frames_accounted") or 0) >= row["abort_at"]):
                trigger.update(frames=event["frames_accounted"], elapsed_s=time.perf_counter() - started)
                cancel.set()

        previous = tools.CONFIRM_FN
        tools.CONFIRM_FN = base.recording_confirm(prompts, lambda rows: self.save(arm + "-confirmations", rows))
        try:
            result = json.loads(tools.execute_tool(
                row["tool"], deepcopy(row["input"]), ctrl, guard, cancel=cancel,
                acquisition_event_sink=sink, acquisition_session_id="gate93b-measure", tool_call_id=arm))
        finally:
            tools.CONFIRM_FN = previous
        row.update(result=result, ledger_after=prior.ledger_facts(ctrl), events=events,
                   abort_trigger=trigger, confirmations=prompts)
        self.save(arm, row)
        if row["ledger_after"]["in_flight"] or result.get("acquisition") == "unterminated":
            return
        try:
            row.update(after=dialog(manager), core_exposure_ms=ctrl.core.get_exposure())
            row["dataset"] = dataset(result.get("dataset_path"), MODES[arm],
                                     result.get("datastore", {}).get("image_count"))
        finally:
            self.save(arm, row)

    def replay(self, ctrl, guard, manager, directory, arms):
        from microclaw.tools import export_session_script

        records = prior.records_for(arms)
        self.save("measure-records", records)
        path = directory / "routine.py"
        exported = export_session_script(ctrl, guard, str(path), records)
        self.save("export", exported)
        if not path.is_file():
            return
        if "M5" in exported.get("emitted_tool_use_ids", []):
            self.say("STOPPING replay: export would reacquire the cancellation arm.")
            return
        source = path.read_text(encoding="utf-8")
        (self.out / "routine.py").write_text(source, encoding="utf-8")
        # A partial M5 has an explicit terminal refusal after M1–M4.
        if self.run_script(source, directory, manager, "replay"):
            self.run_script(source, directory, manager, "tampered")

    def execute_script(self, script):
        proc = subprocess.run([sys.executable, "-I", str(script)], cwd=script.parent,
                              stdin=subprocess.DEVNULL, capture_output=True,
                              encoding="utf-8", errors="replace", timeout=180)
        return proc.returncode, proc.stdout, proc.stderr

    def run_script(self, source, directory, manager, label):
        folder = directory / label
        folder.mkdir()
        script = folder / "routine.py"
        expected = None
        try:
            if label == "tampered":
                source, expected = replay_source(source, folder, tamper=True)
            else:
                source = replay_source(source, folder)
        except NotExercised as exc:
            self.save(label, dict(unexercised=str(exc)))
            return False
        script.write_text(source, encoding="utf-8")
        (self.out / f"{label}.py").write_text(source, encoding="utf-8")
        data = dict(before=dialog(manager), preset=expected)
        self.say(f"RUN {label} using {sys.executable}")
        try:
            code, stdout, stderr = self.execute_script(script)
        except subprocess.TimeoutExpired as exc:
            for stream, output in (("stdout", exc.stdout), ("stderr", exc.stderr)):
                if isinstance(output, bytes):
                    output = output.decode("utf-8", errors="replace")
                (self.out / f"{label}-{stream}.txt").write_text(output or "", encoding="utf-8")
            self.save(label, dict(data, error=str(exc)))
            return False  # Studio may still own the acquisition.
        (self.out / f"{label}-stdout.txt").write_text(stdout, encoding="utf-8")
        (self.out / f"{label}-stderr.txt").write_text(stderr, encoding="utf-8")
        data.update(code=code, stderr=stderr,
                    directories=sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_dir()))
        self.save(label, data)
        if manager.is_acquisition_running():
            self.say(f"STOPPING: Studio still reports an acquisition running after {label}.")
            return False
        data["after"] = dialog(manager)
        if label == "replay":
            data["datasets"] = {}
            for arm in REPLAY_ARMS:
                paths = sorted(p for p in (folder / arm).glob("*") if p.is_dir())
                data["datasets"][arm] = (dataset(paths[0], MODES[arm], 4 if arm == "M4" else 8)
                                         if len(paths) == 1 else {"error": f"Expected one dataset, got {paths}"})
        self.save(label, data)
        return True

    def session(self):
        prep = self.need("measure")
        if (self.out / "session.json").exists():
            raise NotExercised("session already started here")
        self.close_microclaw("Start the gate session with MicroClaw closed.")
        started = base.now()
        folder = Path(prep["directory"]) / "session"
        self.save("session", dict(started_at=started.isoformat(), directory=str(folder)))
        p1, p2 = prep["presets"]
        self.say("Launch MicroClaw from the desktop icon and start a fresh chat in Firefox.")
        self.say(f'S1: Use run_mda to take 5 time points at 0 s interval with channels '
                 f'{p1} at 13 ms and {p2} at 27 ms, name {SESSION_NAME}, save in "{folder}".')
        self.ask("Paste S1 into the Firefox chat. Approve the confirmation, wait for the reply, "
                 "then type DONE in this gate console.", "S1", {"DONE"})
        self.capture_history(started)
        for path in self.root.glob("*_microclaw_confirmations.jsonl"):
            if datetime.fromtimestamp(path.stat().st_mtime, started.tzinfo) >= started:
                shutil.copy2(path, self.out / "session-history" / path.name)
        self.say("RECORDED: session")


def captured(gate, arm):
    row = gate.need(arm)
    if "unexercised" in row:
        raise NotExercised(row["unexercised"])
    return row


def readable(facts):
    base.require(not facts.get("error"), facts.get("error"))
    base.require(bool(facts.get("images")), "dataset contained no readable images")
    return facts["images"]


def channel_signature(facts, presets):
    rows = readable(facts)
    base.require(facts["channel_names"] == presets, f"Summary.ChNames: {facts['channel_names']!r}")
    output = []
    for row in rows:
        axes = row["axes"]
        base.require(set(axes) <= {"time", "channel", "z", "position"}
                     and all(type(value) is int for value in axes.values())
                     and axes.get("z", 0) == axes.get("position", 0) == 0,
                     f"unexpected image axes: {axes}")
        channel = axes.get("channel")
        base.require(channel in (0, 1), f"unexpected channel coordinate: {axes}")
        exposure = row["exposure_ms"]
        base.require(probe.near(exposure, EXPOSURES[channel]),
                     f"{presets[channel]} at {axes}: saved {exposure} ms, expected {EXPOSURES[channel]} ms")
        output.append((axes.get("time", 0), channel, exposure))
    return output


def check_outcome(gate, arm):
    result = captured(gate, arm)["result"]
    expected = "partial" if arm == "M5" else "completed"
    base.require(result.get("outcome") == expected, f"expected {expected}: {result.get('outcome')}")
    if arm == "M5":
        base.require(result.get("cancelled") is True, "cancelled flag missing")
    return expected


def check_images(gate, arm):
    row = captured(gate, arm)
    result = row["result"]
    if arm == "M4":
        images = readable(row["dataset"])
        base.require(len(images) == result.get("frames_accounted") == 4, "expected four frames")
        base.require(all(probe.near(image["exposure_ms"], 20) for image in images), "expected 20 ms per frame")
        base.require(not ({"last_planned_channel", "final_channel", "time_channel_coverage",
                           "authorized_preset_effects", "images_planned", "images_accounted",
                           "final_channel_error", "count_unit", "dose_accounting"}
                          & result.keys()) and "channels" not in result["resolved_settings"],
                     "unexpected channel fields in the control")
        base.require(probe.near(row["core_exposure_ms"], 20), "Core exposure did not read back 20 ms")
        return "four 20 ms images and a scalar Core exposure"
    signature = channel_signature(row["dataset"], gate.need("measure")["presets"])
    points = [(t, c) for t, c, _ in signature]
    frames = 20 if arm == "M5" else 4
    expected = {(t, c) for t in range(frames) for c in range(2)}
    count = len(points)
    base.require(count == len(set(points)) == result.get("images_accounted") ==
                 result.get("datastore", {}).get("image_count") and result.get("images_planned") == frames * 2,
                 f"coordinate, datastore or planned count mismatch: {points}")
    base.require(sorted(map(tuple, result["time_channel_coverage"])) == sorted(points),
                 "result coverage differs from physical records")
    if arm == "M5":
        base.require(0 < count < 40 and set(points) <= expected,
                     f"expected readable cancelled subset of the plan: {points}")
    else:
        base.require(set(points) == expected, f"missing coverage: {expected - set(points)}")
        base.require("final_channel" in result, "final_channel read-back missing")
    return f"{count} physical images with matching channel exposures and coverage"


def check_abort(gate):
    row = captured(gate, "M5")
    if not row.get("abort_trigger"):
        raise NotExercised("the first accounted image never triggered Stop")
    first = next(event["frames_accounted"] for event in row["events"]
                 if event.get("type") == "acquisition_progress" and event.get("frames_accounted"))
    base.require(first == row["abort_trigger"]["frames"], "Stop was not latched at first progress")
    result = row["result"]
    return (f"Stop at {first} accounted images. Last planned preset {result.get('last_planned_channel')!r}; "
            f"final read-back {result.get('final_channel')!r} (informational)")


def check_dose(gate, arm):
    row = captured(gate, arm)
    count = len(readable(row["dataset"]))
    expected = count * max(EXPOSURES) if arm == "M5" else (80 if arm == "M4" else 160)
    before, after = row["ledger_before"], row["ledger_after"]
    delta = after["illuminated_ms"] - before["illuminated_ms"]
    base.require(delta == expected and after["frames"] - before["frames"] == count
                 and after["reserved_ms"] == before["reserved_ms"] and not after["in_flight"],
                 f"charged {delta} ms for {count} saved images, expected {expected} ms; ledger {after}")
    return f"ledger charged {delta:g} ms, reservation released"


def check_consent(result, prompts, presets):
    matches = [p["summary"] for p in prompts if p.get("kind") == "acquisition"
               and p.get("approved") and p.get("summary", "").startswith("RUN MMSTUDIO MDA:\n")]
    base.require(len(matches) == 1, f"expected one approved MDA confirmation, got {len(matches)}")
    details, plan_text = matches[0].split("\n\nPlan: ", 1)
    shown = json.loads(details.split("\n", 1)[1])["channels"]
    base.require(shown == result["resolved_settings"]["channels"], "consent and builder read-back differ")
    base.require([(spec["config"], spec["exposure_ms"]) for spec in shown] ==
                 list(zip(presets, EXPOSURES)), f"unexpected consented presets/exposures: {shown}")
    base.require(all(f"{preset}: {ms:g} ms" in plan_text for preset, ms in zip(presets, EXPOSURES)),
                 "consent plan text lacks the preset/exposure pairs")
    return "approved confirmation matches both read-back preset exposures"


def check_arm_consent(gate, arm):
    row = captured(gate, arm)
    return check_consent(row["result"], row["confirmations"], gate.need("measure")["presets"])


def check_restore(gate, arm):
    row = captured(gate, arm)
    before, result = row["before"], row["result"]
    ran = result.get("settings_that_ran") or {}
    if not any(isinstance(ran.get(key), str) and not ran[key].startswith("<unreadable:")
               and ran[key] != before.get(key) for key in ("prefix", "root")):
        raise NotExercised("run settings did not demonstrate an overwrite in prefix or root")
    base.require(result.get("mda_dialog_settings") == "restored" and before == row.get("after"),
                 f"dialog settings differed or restoration failed: {result.get('mda_dialog_settings')}")
    return "distinct run settings, exact dialog read-back restored"


def check_export(gate):
    result = gate.need("export")
    base.require(result.get("emitted_tool_use_ids") == list(REPLAY_ARMS), f"exported calls: {result}")
    base.require([row["tool_use_id"] for row in result["not_emitted_calls"]] == ["M5"],
                 "partial M5 must be refused")
    script = ast.parse((gate.out / "routine.py").read_text(encoding="utf-8"))
    imports = [node.module for node in ast.walk(script) if isinstance(node, ast.ImportFrom)]
    imports.extend(alias.name for node in ast.walk(script) if isinstance(node, ast.Import)
                   for alias in node.names)
    base.require(not any(name and name.split(".")[0] == "microclaw" for name in imports),
                 "standalone script imports microclaw")
    return "M1–M4 emitted as standalone source, partial M5 refused"


def check_replay(gate, arm):
    replay = gate.need("replay")
    if "unexercised" in replay:
        raise NotExercised(replay["unexercised"])
    base.require("error" not in replay, replay.get("error"))
    measured = readable(captured(gate, arm)["dataset"])
    replayed = readable(replay["datasets"][arm])
    def signature(images):
        return [(row["axes"].get("time", 0), row["axes"].get("channel"), row["exposure_ms"]) for row in images]
    base.require(signature(measured) == signature(replayed), f"{arm} replay differs image for image")
    return f"{len(replayed)} replayed images match time, channel index and exposure"


def check_replay_refusal(gate):
    replay = gate.need("replay")
    base.require(replay.get("code") not in (None, 0)
                 and "Only a completed MDA can be reproduced" in replay.get("stderr", ""),
                 "standalone did not reach the expected partial M5 refusal")
    return "standalone stopped at M5's recorded refusal"


def check_replay_restore(gate):
    replay = gate.need("replay")
    base.require(replay.get("after") == replay["before"], "standalone changed the dialog read-back")
    return "standalone restored the dialog"


def check_tamper(gate):
    data = gate.need("tampered")
    if "unexercised" in data:
        raise NotExercised(data["unexercised"])
    base.require(not data.get("directories"), f"tampered script created directories: {data['directories']}")
    base.require(data.get("code") not in (0, None) and
                 f"Channel preset {data['preset']!r} differs from its recorded authorized effects" in data["stderr"],
                 "standalone did not refuse the altered recorded value")
    return f"{data['preset']!r} effect mismatch refused before any dataset directory"


def session_call(gate):
    session = gate.need("session")
    history = gate.out / "session-history"
    if not list(history.glob("*_microclaw_history.jsonl")):
        raise NotExercised("no captured Firefox history")
    calls = [call for call in base.recorded_calls(gate.out, session) if call["name"] == "run_mda"]
    base.require(len(calls) == 1, f"expected one run_mda call, found {len(calls)}")
    return session, calls[0]


def check_session_arguments(gate):
    session, call = session_call(gate)
    presets = gate.need("measure")["presets"]
    settings = call["input"]["settings"]
    base.require(settings.get("channels") == presets and settings.get("exposure_ms") == list(EXPOSURES)
                 and settings.get("n_frames") == 5 and settings.get("interval_s") == 0
                 and settings.get("name") == SESSION_NAME
                 and Path(settings["save_dir"]).resolve() == Path(session["directory"]).resolve(),
                 f"unexpected S1 arguments: {settings}")
    return "one run_mda call with the requested arguments"


def check_session_result(gate):
    _, call = session_call(gate)
    result = call["result"]
    base.require(result.get("outcome") == "completed" and result.get("mda_dialog_settings") == "restored",
                 f"S1 outcome/restoration: {result.get('outcome')}, {result.get('mda_dialog_settings')}")
    return "completed and restored"


def check_session_images(gate):
    _, call = session_call(gate)
    settings, result = call["input"]["settings"], call["result"]
    presets = gate.need("measure")["presets"]
    facts = dataset(result.get("dataset_path"), settings.get("save_mode", "ND_TIFF"), 10)
    gate.save("S1-dataset", facts)
    signature = channel_signature(facts, presets)
    base.require(len(signature) == result.get("images_accounted") == 10
                 and {(t, c) for t, c, _ in signature} == {(t, c) for t in range(5) for c in range(2)},
                 "expected ten physical S1 images and full time/channel coverage")
    return "ten saved images with full time/channel coverage"


def check_session_consent(gate):
    session, call = session_call(gate)
    history = gate.out / "session-history"
    started = datetime.fromisoformat(session["started_at"])
    path = None
    for log in history.glob("*_microclaw_history.jsonl"):
        if any(block.get("type") == "tool_use" and block.get("id") == call["id"]
               for line in log.read_text(encoding="utf-8").splitlines() if line.strip()
               for block in (json.loads(line).get("content") or [])
               if isinstance(block, dict)):
            path = log.with_name(log.name.replace("_history.jsonl", "_confirmations.jsonl"))
            break
    if path is None or not path.is_file():
        raise NotExercised("no confirmation audit for the captured S1 chat")
    prompts = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            event = json.loads(line)
            if datetime.fromisoformat(event["timestamp"]) >= started:
                prompts.append(dict(event, approved=event["decision"] == "approved"
                                    or event["decision"].startswith("approved:session:")))
    return check_consent(call["result"], prompts, gate.need("measure")["presets"])


def verify(gate):
    checks = [
        *((f"{arm}.outcome", check_outcome, arm) for arm in MODES),
        *((f"{arm}.images", check_images, arm) for arm in MODES),
        *((f"{arm}.consent", check_arm_consent, arm) for arm in ("M1", "M2", "M3")),
        *((f"{arm}.dose", check_dose, arm) for arm in MODES),
        ("M5.abort", check_abort),
        *((f"R184.{arm}", check_restore, arm) for arm in MODES),
        ("X.export", check_export),
        *((f"X.{arm}", check_replay, arm) for arm in REPLAY_ARMS),
        ("X.partial-refusal", check_replay_refusal), ("X.restore", check_replay_restore),
        ("X.tamper", check_tamper),
        ("S1.call", check_session_arguments), ("S1.result", check_session_result),
        ("S1.images", check_session_images), ("S1.consent", check_session_consent),
    ]
    report = {}
    for limb, check, *args in checks:
        try:
            status, details = "PASS", check(gate, *args)
        except NotExercised as exc:
            status, details = "NOT EXERCISED", str(exc)
        except Exception as exc:
            status, details = "FAIL", f"{type(exc).__name__}: {exc}"
        report[limb] = dict(status=status, details=details)
        gate.say(f"{status} {limb}: {details}")
    gate.save("verify", dict(limbs=report))
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("probe", "measure", "session", "verify"))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.phase == "probe":
        return feature_probe()
    if args.out is None:
        parser.error("--out is required")
    from microclaw.paths import user_data_dir

    gate = Gate(user_data_dir(), args.out)
    try:
        if args.phase == "verify":
            return int(any(row["status"] != "PASS" for row in verify(gate).values()))
        getattr(gate, args.phase)()
        return 0
    except NotExercised as exc:
        gate.say(f"NOT EXERCISED: {exc}")
        return 2
    except Exception:
        gate.say("PHASE FAILED:\n" + traceback.format_exc())
        return 1


if __name__ == "__main__":
    sys.exit(main())
