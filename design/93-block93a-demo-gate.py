"""Measure and score block 93a from tool records and physical NDTiff index entries."""

import argparse
import ast
import importlib.util
import json
import math
import re
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = load_module("gate93_base", "88-block88a-demo-gate.py")
probe = load_module("gate93_probe", "93-probes.py")
NotExercised = base.NotExercised
EXPOSURES = (13, 27)
SESSION_NAME = "gate93a-session"


def feature_probe():
    from inspect import signature
    from microclaw import tools
    from microclaw.tools_schema import TOOLS

    schema = next(tool["input_schema"]["properties"] for tool in TOOLS
                  if tool["name"] == "run_zstack")
    if "channels" not in signature(tools.run_zstack).parameters or "channels" not in schema:
        print("NOT EXERCISED: installed slot lacks block 93a. Run step 0 (install.bat on this branch).")
        return 2
    print(f"FEATURE READY: {tools.__file__}")
    return 0


def plan(directory, names, entry):
    rows = {}
    x, y = entry["xy"]
    z = entry["z"]
    for arm in ("A1", "A2", "A3", "A4"):
        positions = [{"name": f"{arm}-p{i + 1}", "x_um": x + 20 * i, "y_um": y}
                     for i in range(2)]
        protocol = dict(z_start_um=z - 1, z_end_um=z + 1, z_step_um=1,
                        channels=names, exposure_ms=list(EXPOSURES))
        if arm == "A2":
            protocol["channels_first"] = True
        if arm == "A3":
            protocol.update(channels=names[:1], exposure_ms=EXPOSURES[0])
        params = dict(protocol="zstack", positions=positions, protocol_params=protocol,
                      name=arm, save_dir=str(directory / arm))
        if arm == "A4":
            params["hook_strategy"] = "snr_observer"
        rows[arm] = ("run_multiposition_acquisition", params)
    rows["A5"] = ("run_timelapse", dict(n_frames=3, interval_s=1, channels=names,
                                      exposure_ms=list(EXPOSURES), name="A5",
                                      save_dir=str(directory / "A5")))
    return rows


def datasets(result):
    return [Path(row["dataset_path"]) for row in result.get("results", [result])
            if row.get("dataset_path")]


def dataset_facts(path):
    rows, _ = probe.nd_images(path)
    return dict(path=str(path), images=[
        dict(axes=axes, metadata=metadata) for axes, metadata in rows
    ], stacks=sorted(p.name for p in path.glob("*NDTiffStack*.tif")))


def read_datasets(paths):
    facts = []
    for path in paths:
        try:
            facts.append(dataset_facts(path))
        except Exception as exc:
            facts.append(dict(path=str(path), error=f"{type(exc).__name__}: {exc}"))
    return facts


def records_for(arms):
    records = []
    for arm, row in arms.items():
        records.extend([
            {"role": "assistant", "content": [
                {"type": "tool_use", "id": arm, "name": row["tool"], "input": row["input"]}]},
            {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": arm, "content": json.dumps(row["result"])}]},
        ])
    return records


def tamper(source, preset):
    """Change one captured definition, preserving the live preset and script logic."""
    pattern = re.compile(r"^_authorized_effects = (.+)$", re.MULTILINE)
    for match in pattern.finditer(source):
        effects = ast.literal_eval(match[1])
        if preset in effects:
            effects[preset] = [*effects[preset], ["Gate93a", "DriftControl", "changed"]]
            return source[:match.start(1)] + repr(effects) + source[match.end(1):]
    raise NotExercised(f"no recorded authorized effects for {preset!r} to tamper with")


def ledger_facts(ctrl):
    from microclaw.tools import _existing_acquisition_ledger

    ledger = _existing_acquisition_ledger(ctrl)
    if ledger is None:
        return dict(frames=0, illuminated_ms=0, reserved_ms=0, in_flight=False)
    return dict(frames=ledger.frames, illuminated_ms=ledger.illuminated_ms,
                reserved_ms=ledger._reserved_illuminated_ms, in_flight=ledger.in_flight)


class Gate(base.Gate):
    def measure(self):
        from microclaw import tools

        if (self.out / "measure.json").exists():
            raise NotExercised("measure already captured here")
        self.close_microclaw("Measure needs the bridge to itself.")
        parsed, guard, ctrl = self.connect(base.PORT)
        core = ctrl.core
        xy, z = core.get_xy_stage_device(), core.get_focus_device()
        if not xy or not z:
            raise NotExercised("a Core XY stage and focus device are required")
        entry = probe.state(core, xy, z)
        facts = {}
        try:
            names, _ = probe.discover(core, None, facts)
        except probe.Unavailable as exc:
            raise NotExercised(str(exc)) from exc
        root = Path(guard.resolve_in_workspace(".") if parsed.constraints.workspace_dir else self.root)
        directory = root.resolve() / f"gate93a-{self.out.name}"
        directory.mkdir(parents=True, exist_ok=False)
        self.save("measure", dict(entry=entry, presets=names, config=facts, directory=str(directory),
                                  product=str(Path(tools.__file__).resolve())))
        self.say(f"Datasets: {directory}")
        arms = {}
        previous = tools.CONFIRM_FN
        prompts = []
        tools.CONFIRM_FN = base.recording_confirm(prompts, lambda rows: self.save("confirmations", rows))
        try:
            for arm, (tool, params) in plan(directory, names, entry).items():
                row = dict(tool=tool, input=params, before=probe.state(core, xy, z),
                           ledger_before=ledger_facts(ctrl))
                self.save(arm, row)
                self.say(f"RUN {arm} {tool}")
                result = tools.execute_tool(tool, params, ctrl, guard)
                row["result"] = json.loads(result)
                row["ledger_after"] = ledger_facts(ctrl)
                self.save(arm, row)
                if row["ledger_after"]["in_flight"] or row["result"].get("outcome") == "unterminated":
                    raise RuntimeError(f"{arm} left acquisition teardown pending")
                row["after"] = probe.state(core, xy, z)
                row["save_directory_exists"] = Path(params["save_dir"]).exists()
                row["datasets"] = read_datasets(datasets(row["result"]))
                arms[arm] = row
                self.save(arm, row)
                self.say(f"{arm}: {row['result'].get('error', row['result'].get('status'))}")
            self.replay(ctrl, guard, directory, arms, names)
        finally:
            tools.CONFIRM_FN = previous
            if not ledger_facts(ctrl)["in_flight"]:
                self.save("measure-exit", probe.state(core, xy, z))
        self.say("RECORDED: measure")

    def replay(self, ctrl, guard, directory, arms, names):
        from microclaw.tools import export_session_script

        records = records_for(arms)
        self.save("measure-records", records)
        source_path = directory / "routine.py"
        self.save("export", export_session_script(ctrl, guard, str(source_path), records))
        source = source_path.read_text(encoding="utf-8")
        (self.out / "routine.py").write_text(source, encoding="utf-8")
        self.run_script(source, directory, "replay")
        try:
            changed = tamper(source, names[1])
        except NotExercised as exc:
            self.say(f"NOT EXERCISED: tamper control: {exc}")
        else:
            (self.out / "tampered.py").write_text(changed, encoding="utf-8")
            self.run_script(changed, directory, "tampered")

    def run_script(self, source, directory, label):
        folder = directory / label
        folder.mkdir()
        script = folder / "routine.py"
        script.write_text(source, encoding="utf-8")
        command = [sys.executable, "-I", str(script)]
        if self.fake:
            command = self.fake.replay_command(script)
        self.say(f"RUN {label} using {sys.executable}")
        proc = subprocess.run(command, cwd=folder, stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", errors="replace", timeout=120)
        (self.out / f"{label}-stdout.txt").write_text(proc.stdout, encoding="utf-8")
        (self.out / f"{label}-stderr.txt").write_text(proc.stderr, encoding="utf-8")
        indexes = sorted(folder.rglob("NDTiff.index"))
        self.save(label, dict(code=proc.returncode,
                              directories=sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_dir()),
                              datasets=read_datasets([p.parent for p in indexes])))

    def session(self):
        prep = self.need("measure")
        if (self.out / "session.json").exists():
            raise NotExercised("session already started here")
        self.close_microclaw("Start the gate session with MicroClaw closed.")
        started = base.now()
        folder = Path(prep["directory"]) / "session"
        p1, p2 = prep["presets"]
        self.save("session", dict(started_at=started.isoformat(), directory=str(folder)))
        self.say("Launch MicroClaw from the desktop icon and start a fresh chat in Firefox.")
        self.say(f'S1: Acquire one z-stack in a single run_zstack call at the current XY using '
                 f'channels={json.dumps([p1, p2])} and exposure_ms=[13, 27]. Read the current focus '
                 f'and take three planes 1 um apart centered on it. Save in "{folder}" '
                 f'with name "{SESSION_NAME}".')
        self.ask("Paste S1, approve the acquisition, and type DONE after the reply.", "S1", {"DONE"})
        self.capture_history(started)
        calls = base.recorded_calls(self.out, self.need("session"))
        matches = session_acquisitions(calls, str(folder))
        valid = [call for call in matches if valid_session_run(call, prep["presets"])]
        paths = datasets(valid[0]["result"]) if len(valid) == 1 else []
        if not paths:
            self.say("S2 has no recorded S1 dataset to open.")
            return
        # R71 is about the prompt's claim that opening a multi-channel dataset's TIFF
        # stack file shows channels as planes. A dataset directory opens in MM's own
        # viewer instead, which is not the path the claim describes.
        stacks = sorted(paths[0].glob("*NDTiffStack*.tif"))
        if not stacks:
            self.say(f"S2 has no NDTiff stack file in {paths[0]}.")
            return
        self.say(f'S2: Open the TIFF stack file "{stacks[0]}" with open_artifact.')
        answer = self.ask("After pasting S2 and waiting for the reply: did an ImageJ window open, and does it let "
                          "you pick the two channels by name (a C slider or composite)? Type YES (named channels), "
                          "NO (plain planes, no named channels) or NOWINDOW.", "R71", {"YES", "NO", "NOWINDOW"})
        paths = stacks
        self.capture_history(started)
        self.save("session", dict(started_at=started.isoformat(), directory=str(folder),
                                  open_path=str(paths[0]), answer=answer))
        self.say("RECORDED: session")


def session_acquisitions(calls, directory):
    return [call for call in calls
            if call["name"] in {"run_zstack", "run_multiposition_acquisition", "run_timelapse"}
            and (Path(call["input"].get("save_dir") or ".") == Path(directory)
                 or call["input"].get("name") == SESSION_NAME)]


def valid_session_run(call, presets):
    params = call["input"]
    shape = params if call["name"] == "run_zstack" else params.get("protocol_params", {})
    result = call["result"]
    return (call["name"] in {"run_zstack", "run_multiposition_acquisition"}
            and shape.get("channels") == presets and not result.get("error")
            and bool(datasets(result))
            and all(row.get("dataset_path") and not row.get("error")
                    for row in result.get("results", [result])))


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def captured_run(gate, arm):
    row = gate.need(arm)
    if "result" not in row:
        raise NotExercised(f"{arm} did not return")
    require(not row["result"].get("error"), f"{arm}: {row['result'].get('error')}")
    if "datasets" not in row:
        raise NotExercised(f"{arm} dataset observations were not captured")
    for dataset in row["datasets"]:
        require("error" not in dataset, f"{arm} dataset: {dataset.get('error')}")
    return row


def signature(image):
    return tuple(sorted(image["axes"].items())), float(image["metadata"]["Exposure"])


def expected_stack(channels, *, channels_first=False):
    if channels_first:
        return [{"z": z, "channel": channel} for channel in channels for z in range(3)]
    return [{"z": z, "channel": channel} for z in range(3) for channel in channels]


def check_images(gate, arm):
    prep, row = gate.need("measure"), captured_run(gate, arm)
    names = prep["presets"][:1] if arm == "A3" else prep["presets"]
    exposure = dict(zip(names, EXPOSURES))
    configs = prep["config"]["presets"]
    expected = expected_stack(names)
    if arm == "A5":
        expected = [{"time": t, "channel": ch} for t in range(3) for ch in names]
    expected_axes = {tuple(sorted(a.items())) for a in expected}
    count = 1 if arm == "A5" else 2
    require(len(row["datasets"]) == count, f"{arm}: expected {count} datasets")
    if arm != "A5":
        labels = [p["name"] for p in row["input"]["positions"]]
        require([r["position"] for r in row["result"]["results"]] == labels,
                f"{arm}: results do not cover the planned positions")
    for data in row["datasets"]:
        images = data["images"]
        require(data["stacks"], f"{data['path']}: no NDTiff stack files")
        require(len(images) == len(expected), f"{data['path']}: expected {len(expected)} images, got {len(images)}")
        require({tuple(sorted(i["axes"].items())) for i in images} == expected_axes,
                f"{data['path']}: indexed axes differ from the expected grid")
        for image in images:
            axes, md = image["axes"], image["metadata"]
            channel = axes.get("channel")
            require(md.get("Axes", {}).get("channel") == channel, f"{data['path']} {axes}: Axes.channel mismatch")
            require(probe.near(md.get("Exposure"), exposure[channel]), f"{data['path']} {axes}: exposure {md.get('Exposure')}")
            cache = md.get("SystemStateCache", {})
            for prop in configs[channel]:
                key = f"{prop['device']}-{prop['property']}"
                require(str(md.get(key, cache.get(key))) == prop["value"],
                        f"{data['path']} {axes}: expected {key}={prop['value']}; observed {md.get(key, cache.get(key))}")
    return f"{count} datasets, {len(expected)} physical images each; axes, exposure and preset tags agree"


def check_order(gate, arm):
    names = gate.need("measure")["presets"]
    row = captured_run(gate, arm)
    require(row["datasets"], f"{arm}: no datasets")
    expected = expected_stack(names, channels_first=arm == "A2")
    for data in row["datasets"]:
        actual = [image["axes"] for image in data["images"]]
        require(actual == expected, f"{data['path']}: physical order {actual}, expected {expected}")
    return "physical NDTiff index order agrees"


def check_dose(gate, arm):
    row = captured_run(gate, arm)
    images = [image for dataset in row["datasets"] for image in dataset["images"]]
    require(images, f"{arm}: no saved images to compare with the ledger")
    before, after = row["ledger_before"], row["ledger_after"]
    dose = math.fsum(float(image["metadata"]["Exposure"]) for image in images)
    charged = after["illuminated_ms"] - before["illuminated_ms"]
    require(probe.near(charged, dose), f"{arm}: ledger {charged} ms, saved {dose} ms")
    require(after["frames"] - before["frames"] == len(images), f"{arm}: ledger image count differs")
    require(probe.near(after["reserved_ms"], 0) and not after["in_flight"],
            f"{arm}: reservation still open: {after}")
    require(not any(r.get("budget_overrun") for r in [row["result"], *row["result"].get("results", [])]),
            f"{arm}: product reported a budget overrun")
    return f"{dose:g} ms charged for {len(images)} saved images; no remaining reservation"


def check_final(gate, arm):
    row = captured_run(gate, arm)
    require(row["datasets"], f"{arm}: no datasets")
    results = row["result"].get("results", [row["result"]])
    for result, data in zip(results, row["datasets"], strict=True):
        require(data["images"], f"{data['path']}: empty dataset")
        require(result.get("last_planned_channel") == data["images"][-1]["axes"]["channel"],
                f"{data['path']}: planned preset differs from the last saved preset")
    require(row["result"].get("last_planned_channel") == row["datasets"][-1]["images"][-1]["axes"]["channel"],
            f"{arm}: top-level planned preset differs from last saved preset")
    require(row["result"].get("final_channel") == row["after"]["channel"],
            f"{arm}: reported final preset differs from post-run Core read-back")
    return f"reported final preset agrees with Core ({row['after']['channel']!r})"


def check_refusal(gate):
    row = gate.need("A4")
    if "result" not in row or "after" not in row:
        raise NotExercised("A4 did not return with a post-call state")
    require("Multiple channels are incompatible" in row["result"].get("error", ""),
            f"A4 did not refuse the multichannel hook: {row['result']}")
    before, after = row["before"], row["after"]
    require(all(probe.near(a, b) for a, b in zip(before["xy"], after["xy"], strict=True)),
            f"A4 moved XY: {before} -> {after}")
    require(all(probe.near(before[k], after[k]) for k in ("z", "exposure")) and
            before["channel"] == after["channel"], f"A4 changed state: {before} -> {after}")
    require(not row["save_directory_exists"] and not row["datasets"],
            "A4 created a save directory or returned a dataset")
    return "hook refused; XY, Z, exposure and preset unchanged; no save directory"


def check_single(gate):
    preset = gate.need("measure")["presets"][0]
    row = captured_run(gate, "A3")
    require(len(row["datasets"]) == 2, "A3 should write two independent stacks")
    for data in row["datasets"]:
        require([signature(i) for i in data["images"]] ==
                [(tuple(sorted(axes.items())), 13.0) for axes in expected_stack([preset])],
                f"{data['path']}: one-preset stack differs in shape, order or exposure")
    return "two three-plane stacks with one preset at 13 ms"


def check_script(gate):
    exported = gate.need("export")
    require(exported.get("complete"), f"export incomplete: {exported.get('not_emitted_calls')}")
    source = (gate.out / "routine.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        modules = ([alias.name for alias in node.names] if isinstance(node, ast.Import)
                   else [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
        require(not any(name.split(".")[0] == "microclaw" for name in modules),
                f"standalone script imports {modules}")
    return "export complete, parses and has no MicroClaw imports"


def check_replay(gate):
    replay = gate.need("replay")
    require(replay["code"] == 0, f"standalone exit {replay['code']}; see replay-stderr.txt")
    expected = [data for arm in ("A1", "A2", "A3", "A5") for data in captured_run(gate, arm)["datasets"]]
    require(len(expected) == len(replay["datasets"]), "standalone dataset count differs")
    actual_by_name = {Path(data["path"]).name: data for data in replay["datasets"]}
    for expected_data in expected:
        name = Path(expected_data["path"]).name
        actual = actual_by_name.get(name)
        require(actual is not None and "error" not in actual, f"{name}: standalone dataset unreadable or absent")
        require(sorted(signature(i) for i in actual["images"]) ==
                sorted(signature(i) for i in expected_data["images"]), f"{name}: standalone images differ")
        require(all(i["metadata"].get("Axes", {}).get("channel") == i["axes"].get("channel")
                    for i in actual["images"]), f"{name}: replayed preset tag differs from index")
    return f"standalone exit 0; {len(expected)} dataset signatures agree"


def check_tamper(gate):
    replay = gate.need("tampered")
    message = (gate.out / "tampered-stderr.txt").read_text(encoding="utf-8")
    require(replay["code"] != 0 and "differs from its recorded authorized effects" in message,
            f"drift refusal missing (exit {replay['code']}); see tampered-stderr.txt")
    require(not replay["directories"] and not replay["datasets"], "tampered script created a dataset directory")
    return "altered recorded effects refused before writing any dataset"


def check_cadence(gate):
    names = gate.need("measure")["presets"]
    row = captured_run(gate, "A5")
    timing = row["result"].get("timing", {})
    fields = timing.get("observed_per_field_channel_spacing") or {}
    require(len(fields) == 1, f"A5 per-channel cadence missing: {timing}")
    gaps = next(iter(fields.values()))
    require(set(gaps) == set(names), f"A5 cadence presets {list(gaps)}, expected {names}")
    for channel in names:
        require(len(gaps[channel]) == 2 and all(math.isfinite(gap) and gap > 0 for gap in gaps[channel]),
                f"A5 {channel}: expected two positive time gaps, got {gaps[channel]}")
    return f"saved-image cadence in seconds: {gaps}"


def check_session(gate):
    session = gate.need("session")
    if not (gate.out / "session-history").exists():
        raise NotExercised("no captured history for S1")
    calls = base.recorded_calls(gate.out, session)
    candidates = session_acquisitions(calls, session["directory"])
    require(len(candidates) == 1 and valid_session_run(candidates[0], gate.need("measure")["presets"]),
            f"S1 expected one completed two-preset stack; captured {candidates}")
    return f"{candidates[0]['name']} {candidates[0]['id']}: {datasets(candidates[0]['result'])}"


def verify(gate):
    checks = [
        *((f"L1.{arm}", check_images, arm) for arm in ("A1", "A2", "A3", "A5")),
        *((f"L2.{arm}", check_order, arm) for arm in ("A1", "A2")),
        *((f"L3.{arm}", check_dose, arm) for arm in ("A1", "A2", "A3", "A5")),
        *((f"L4.{arm}", check_final, arm) for arm in ("A1", "A2", "A3", "A5")),
        ("L5", check_refusal), ("L6", check_single),
        ("L7.source", check_script), ("L7.replay", check_replay), ("L7.drift", check_tamper),
        ("L8", check_cadence), ("S1", check_session),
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

    answer = None
    opened = []
    try:
        session = gate.need("session")
        answer = session.get("answer")
        opened = [call for call in base.recorded_calls(gate.out, session)
                  if call["name"] == "open_artifact" and call["input"].get("path") == session.get("open_path")]
    except Exception as exc:
        gate.say(f"S2 history unavailable: {exc}")
    gate.say(f"S2 / R71 (informational): operator answer {answer!r}; open call history {opened}")
    gate.save("verify", dict(limbs=report, R71=dict(answer=answer, open_calls=opened)))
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
