"""Block 93-P. Standalone, disk-scored probes for the two MM acquisition routes."""
import argparse
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from itertools import product
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import threading
import time
import traceback
from types import SimpleNamespace

GROUP = "Channel"
MODES = ("ND_TIFF", "MULTIPAGE_TIFF", "SINGLEPLANE_TIFF_SERIES")
SPEC = "org.micromanager.acquisition.ChannelSpec$Builder"
LIST = "java.util.ArrayList"
SAVE_MODE = "org.micromanager.data.Datastore$SaveMode"
SETTINGS = "org.micromanager.acquisition.SequenceSettings"
EXPOSURES = (13.0, 27.0)
CORE_EXPOSURE = 41.0
NOT = "NOT EXERCISED"


class Deadline(TimeoutError):
    pass


class Unavailable(Exception):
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
    try:
        finished = done.wait(seconds)
    except KeyboardInterrupt as exc:
        raise Deadline("foreground interrupted while operation was outstanding") from exc
    if not finished:
        raise Deadline(f"operation exceeded {seconds}s")
    ok, value = result[0]
    if not ok:
        raise value
    return value


class Report:
    def __init__(self, probe):
        self.data = dict(probe=probe, limbs={}, runs={})
        self.unsafe = False

    def mark(self, key, status, reason, **details):
        self.data["limbs"][key] = dict(status=status, reason=reason, **details)
        print(f"{key}: {status} | {reason}", flush=True)

    def check(self, key, ok, reason, **details):
        self.mark(key, "PASS" if ok else "FAIL", reason, **details)

    def error(self, key, exc):
        if isinstance(exc, Deadline):
            self.unsafe = True
        self.mark(key, "FAIL", f"{type(exc).__name__}: {exc}",
                  traceback=traceback.format_exc())

    @property
    def exit_code(self):
        return int(any(row["status"] == "FAIL" for row in self.data["limbs"].values()))


def vector(obj):
    return [obj.get(i) for i in range(obj.size())]


def config(core, preset):
    data = core.get_config_data(GROUP, preset)
    settings = [data.get_setting(i) for i in range(data.size())]
    return {(s.get_device_label(), s.get_property_name()): s.get_property_value()
            for s in settings}


def discover(core, requested, facts):
    available = vector(core.get_available_configs(GROUP))
    names = requested or available[:2]
    facts.update(available=available, chosen=names)
    if len(names) != 2 or len(set(names)) != 2 or any(n not in available for n in names):
        raise Unavailable("two distinct Channel presets are required")
    configs = {name: config(core, name) for name in names}
    facts["presets"] = {
        name: [dict(device=d, property=p, value=v) for (d, p), v in settings.items()]
        for name, settings in configs.items()
    }
    first, second = (configs[n] for n in names)
    facts["differences"] = [
        dict(device=d, property=p, sequenceable=core.is_property_sequenceable(d, p))
        for d, p in sorted(first.keys() | second.keys())
        if first.get((d, p)) != second.get((d, p))
    ]
    camera = core.get_camera_device()
    facts.update(camera=camera, exposure_sequenceable=core.is_exposure_sequenceable(camera))
    geometry = [(d, p) for d, p in first.keys() | second.keys()
                if (d == "Core" and p == "Camera")
                or (d == camera and any(word in p.lower() for word in
                                         ("binning", "roi", "exposure", "pixeltype", "bitdepth")))]
    if geometry:
        raise Unavailable(f"presets touch camera geometry or exposure: {sorted(geometry)}")
    return names, configs


def state(core, xy, z):
    return dict(channel=core.get_current_config(GROUP), exposure=core.get_exposure(),
                shutter_open=core.get_shutter_open(),
                xy=[core.get_x_position(xy), core.get_y_position(xy)] if xy else None,
                z=core.get_position(z) if z else None)


def near(actual, expected, tolerance=0.001):
    try:
        return math.isclose(float(actual), expected, abs_tol=tolerance, rel_tol=0)
    except (ValueError, TypeError):
        return False


def restore(core, entry, xy, z, properties, report):
    errors = []
    if report.unsafe:
        report.mark("restore", "FAIL", "hardware state could not safely be restored after an unconfirmed stop or deadline")
        return

    def restore_channel():
        if entry["channel"] and core.get_current_config(GROUP) != entry["channel"]:
            core.set_config(GROUP, entry["channel"])
            core.wait_for_config(GROUP, entry["channel"])

    def restore_property(device, prop, value):
        if core.get_property(device, prop) != value:
            core.set_property(device, prop, value)
            if device != "Core":
                core.wait_for_device(device)

    def restore_xy():
        core.set_xy_position(xy, *entry["xy"])
        core.wait_for_device(xy)

    def restore_z():
        core.set_position(z, entry["z"])
        core.wait_for_device(z)

    actions = [restore_channel]
    actions.extend(lambda d=d, p=p, v=v: restore_property(d, p, v)
                   for (d, p), v in properties.items())
    actions.append(lambda: core.set_exposure(entry["exposure"]))
    # Demo run 3: the White Light Shutter was found open after P2, and the
    # probe never read it. Close (or reopen) it to its entry state.
    actions.append(lambda: core.get_shutter_open() == entry["shutter_open"]
                   or core.set_shutter_open(entry["shutter_open"]))
    if xy:
        actions.append(restore_xy)
    if z:
        actions.append(restore_z)
    for action in actions:
        try:
            bounded(action)
        except Deadline as exc:
            errors.append(str(exc))
            report.check("restore", False, "restoration deadline", errors=errors)
            return
        except Exception as exc:
            errors.append(str(exc))
    try:
        actual = bounded(state, core, xy, z)
        mismatches = bounded(lambda: [
            f"{d}-{p}" for (d, p), v in properties.items() if core.get_property(d, p) != v])
        ok = (actual["channel"] == entry["channel"]
              and near(actual["exposure"], entry["exposure"])
              and actual["shutter_open"] == entry["shutter_open"]
              and (not xy or all(near(a, b, 0.01) for a, b in zip(actual["xy"], entry["xy"])))
              and (not z or near(actual["z"], entry["z"], 0.01)))
        report.check("restore", ok and not errors and not mismatches,
                     "entry state read-back after restoration", expected=entry, actual=actual,
                     errors=errors, property_mismatches=mismatches)
    except Exception as exc:
        report.error("restore", exc)


def static_class(port, classpath):
    from pyjavaz.bridge import Bridge
    from pyjavaz import JavaClass

    ref = Bridge._cached_bridges_by_port.get(port)
    bridge = ref() if ref is not None else None
    if bridge is not None:
        bridge._class_factory.classes.pop("java.lang.Class", None)
    return JavaClass(classpath, port=port)


def nd_images(path):
    from ndstorage import NDTiffDataset
    from ndstorage.ndtiff_index import NDTiffIndexEntry

    # ndstorage's coordinate-list method does not promise file order. Walk
    # physical index records, including duplicates, up to Java's zero padding.
    contents = (path / "NDTiff.index").read_bytes()
    axes = []
    offset = 0
    while offset is not None and offset < len(contents):
        entry = NDTiffIndexEntry.unpack_single_index_entry(contents, offset)
        if entry is None:
            break
        offset, coordinates, _ = entry
        axes.append(coordinates)
    with NDTiffDataset(str(path)) as saved:
        rows = []
        for coordinates in axes:
            saved.read_image(**coordinates)
            rows.append((coordinates, saved.read_metadata(**coordinates)))
        return rows, saved.summary_metadata


def tiff_axes(md):
    # NonPropertyMapJSONFormats.CoordsFormat writes completeCoords and
    # legacy index keys. Preserve the actual complete coordinate map.
    if "completeCoords" in md:
        return md["completeCoords"]
    return {axis: md[key] for axis, key in (
        ("time", "FrameIndex"), ("channel", "ChannelIndex"),
        ("z", "SliceIndex"), ("position", "PositionIndex")) if key in md}


def read_when_written(path, mode, count, run, seconds=30):
    """Frozen is not written: demo run 1 read a multipage file at freeze that
    MM had not finished (tag 50839 at offset 0) and that was intact later.
    Never close the store to force it: Datastore.close() with the MDA display
    open deadlocked MM 2.0.3's EDT (DisplayController.requestToClose ->
    canCloseViewer -> DefaultDatastore.close). Poll the files, no Java calls."""
    started, attempts, last = time.monotonic(), [], None
    while True:
        try:
            with open(os.devnull, "w") as quiet, redirect_stdout(quiet), redirect_stderr(quiet):
                last = studio_images(path, mode)
            if len(last[0]) == count:
                break
            attempts.append(f"{len(last[0])} of {count} images")
        except Exception as exc:
            attempts.append(f"{type(exc).__name__}: {exc}")
        if time.monotonic() - started > seconds:
            break
        time.sleep(0.25)
    run.update(readable_after_freeze_s=round(time.monotonic() - started, 3),
               read_attempts_before_readable=len(attempts), first_read_error=(attempts or [None])[0])
    if last is None:
        raise ValueError(f"saved data unreadable {seconds}s after freeze: {attempts[-1]}")
    return last


def studio_images(path, mode):
    from tifffile import TiffFile, read_micromanager_metadata

    if mode == "ND_TIFF":
        return nd_images(path)
    rows = []
    if mode == "MULTIPAGE_TIFF":
        summary = {}
        for file in sorted(path.glob("*.ome.tif")):
            with TiffFile(file) as stack:
                summary = read_micromanager_metadata(stack.filehandle, keys={"Summary"})["Summary"]
                for page in stack.pages:
                    tag = page.tags[51123].value
                    md = tag if isinstance(tag, dict) else json.loads(tag.rstrip(
                        b"\0" if isinstance(tag, bytes) else "\0"))
                    page.asarray()
                    rows.append((tiff_axes(md), md))
        return rows, summary
    summary = {}
    seen = set()
    for file in sorted(path.rglob("metadata.txt")):
        doc = json.loads(file.read_text(encoding="utf-8-sig"))
        summary = doc.get("Summary", summary)
        for key, coordinates in doc.items():
            if key.startswith("Coords-"):
                name = key[len("Coords-"):]
                md = doc["Metadata-" + name]
                image = path / name  # key carries the position folder
                with TiffFile(image) as stack:
                    stack.pages[0].asarray()
                seen.add(image)
                rows.append((tiff_axes(coordinates), md))
    if seen != set(path.rglob("*.tif")):
        raise ValueError("single-plane pixels and metadata sidecar disagree")
    return rows, summary


def p1_cases(entry):
    z = entry["z"]
    xy = entry["xy"]
    return {
        "a": dict(exposures=(13.0, 13.0)),
        "b": {},
        "c": dict(interval=0.5),
        "d.tpzc": dict(z=z, order="tpzc", needs="Z"),
        "d.tpcz": dict(z=z, order="tpcz", needs="Z"),
        "e": dict(xy=[xy, [xy[0] + 5, xy[1]]] if xy else None, needs="XY"),
        "f": dict(frames=20, interval=0.5, abort=True),
    }


def p1_plan(names, *, exposures=EXPOSURES, order="tpzc", frames=3,
            interval=0, xy=None, z=None, **_):
    from pycromanager import multi_d_acquisition_events

    # The generator recurses left to right. Missing axes are skipped.
    return multi_d_acquisition_events(
        num_time_points=frames, time_interval_s=interval,
        channel_group=GROUP, channels=names, channel_exposures_ms=exposures,
        order=order, xy_positions=xy, z_start=None if z is None else z - 2,
        z_end=None if z is None else z + 2, z_step=None if z is None else 4)


def score_p1(report, key, run, events, rows, configs, cancelled):
    expected = [event["axes"] for event in events]
    actual = [axes for axes, _ in rows]
    planned = {frozenset(event["axes"].items()): event["exposure"] for event in events}
    run.update(count=len(rows), planned_count=len(events), images=[],
               last_saved_channel=actual[-1].get("channel") if actual else None,
               last_planned_channel=expected[-1]["channel"])
    for axes, md in rows:
        channel = axes.get("channel")
        settings = configs.get(channel, {})
        cache = md.get("SystemStateCache", {})
        properties = {}
        # AcqEngMetadata.addImageMetadata supplies Axes/Exposure. Device
        # tags are flat (89 Camera-TestProperty1). The AcqEngMetadata cache
        # uses the same device-property keys; record its provenance if present.
        for (device, prop), value in settings.items():
            name = f"{device}-{prop}"
            source = "image tag" if name in md else "SystemStateCache" if name in cache else None
            actual_value = md.get(name, cache.get(name))
            properties[name] = dict(expected=value, actual=actual_value, source=source,
                                    matches=actual_value is not None and str(actual_value) == value)
        wanted = planned.get(frozenset(axes.items()))
        # AcqEngJ's flat "Channel" tag names the camera channel ("Default" on
        # a single-camera rig), not the preset; the preset is in Axes.
        metadata_channel = md.get("Axes", {}).get("channel")
        run["images"].append(dict(
            axes=axes, metadata_channel=metadata_channel, camera_channel=md.get("Channel"), exposure_ms=md.get("Exposure"),
            wanted_exposure_ms=wanted, exposure_ok=wanted is not None and near(md.get("Exposure"), wanted),
            channel_ok=channel in configs and metadata_channel == channel, properties=properties,
            elapsed_ms=md.get("ElapsedTime-ms"), image_time=md.get("Time"),
            sequence_event=md.get("Event"), metadata_keys=sorted(md)))
    images = run["images"]
    report.check(key + ".coverage", 0 < len(rows) < len(events) if cancelled else len(rows) == len(events),
                 "partial image count" if cancelled else "complete image count")
    report.check(key + ".order", bool(rows) and actual == expected[:len(actual)], "physical index order")
    report.check(key + ".channel", bool(rows) and all(i["channel_ok"] for i in images),
                 "indexed channel agrees with per-image channel metadata")
    properties = [prop for image in images for prop in image["properties"].values()]
    observed = [prop for prop in properties if prop["source"] is not None]
    if observed:
        report.check(key + ".properties", all(prop["matches"] for prop in observed),
                     "observed preset setting tags agree with the preset",
                     observed=len(observed), missing=len(properties) - len(observed))
    else:
        report.mark(key + ".properties", NOT, "no preset device-property tags in saved image metadata")
    report.check(key + ".exposure", bool(rows) and all(i["exposure_ok"] for i in images),
                 "AcqEngJ exposure tags agree with requested exposures")


P1_LIMBS = ("acquisition", "read", "coverage", "order", "channel", "properties",
            "exposure", "corelog", "batch")


def skip_missing(report, key, limbs, reason):
    for limb in limbs:
        name = f"{key}.{limb}"
        if name not in report.data["limbs"]:
            report.mark(name, NOT, reason)


def corelog(run, path, offset, out, key, differences):
    with path.open("rb") as stream:
        if path.stat().st_size < offset:
            raise ValueError("CoreLog truncated during arm")
        stream.seek(offset)
        log = stream.read().decode("utf-8", errors="replace")
    (out / f"{key}.CoreLog.txt").write_text(log, encoding="utf-8")
    patterns = {
        "set_config": r"setConfig|(?:Setting|Set|Applying) config|(?:will|did) apply preset",
        "property_set": r"Did set (?:Core )?property|setProperty",
        "load_property_sequence": r"loadPropertySequence|load(?:ing|ed)? property sequence",
        "sequence_start": r"start\w*Sequence|(?:Start(?:ed|ing)|Did start) (?:continuous )?[^\n]*sequence",
        "boundaries": r"\bsequence\b|SequenceAcquisition",
    }
    run["corelog"] = {label: [dict(line=i, text=line) for i, line in enumerate(log.splitlines(), 1)
                              if re.search(pattern, line, re.I)]
                      for label, pattern in patterns.items()}
    # A camera sequence alone can be a burst on a single channel. Require a
    # property load mentioning a differing setting for positive attribution.
    loads = run["corelog"]["load_property_sequence"]
    run["channel_sequence_loads"] = [row for row in loads if any(
        item["device"] in row["text"] and item["property"] in row["text"]
        for item in differences)]


def p1_acquire(env, out, key, events, cancel):
    abort_ready = threading.Event()
    camera_count = 0
    camera_batches = []

    def after_camera(event):
        nonlocal camera_count
        batch = event if isinstance(event, list) else [event]
        axes = [item["axes"] for item in batch if "axes" in item]
        if axes:
            camera_batches.append(axes)
            camera_count += len(axes)
            # A previous snap/batch has had time to reach the writer.
            if camera_count >= 3:
                abort_ready.set()
        return event

    acq = bounded(env.acquisition, directory=str(out), name=key, show_display=False,
                  image_saved_fn=None, post_camera_hook_fn=after_camera,
                  seconds=30)
    bounded(acq.acquire, events)
    if cancel:
        # The hook signals only. Abort from the foreground, outside the
        # remote hook's request/reply path.
        try:
            triggered = abort_ready.wait(15)
        except KeyboardInterrupt:
            triggered = False
        bounded(acq.abort)
        # abort() clears the event queue, terminator included, and the event
        # source then waits in get() forever, so await_completion joins it
        # forever (design/24 spike A_10; tools.py puts None for the same
        # reason). Demo run 3 of 3 hung here. __exit__ = mark_finished + await.
        bounded(acq.mark_finished)
    else:
        triggered = False
        bounded(acq.mark_finished)
    bounded(acq.await_completion, seconds=45)
    path = Path(bounded(acq.get_dataset).path)
    return path, triggered, camera_batches


def p1(env, core, report, out, entry, names, configs):
    facts = report.data["discovery"]
    differences = facts["differences"]
    batch_ready = bool(differences) and all(item["sequenceable"] for item in differences)
    log_path = None
    debug = None
    try:
        debug = bounded(core.debug_log_enabled)
        bounded(core.enable_debug_log, True)
        log_path = Path(bounded(core.get_primary_log_file))
        for key, case in p1_cases(entry).items():
            run = report.data["runs"][key] = dict(case=case)
            started = time.monotonic()
            try:
                if report.unsafe:
                    raise Unavailable("previous arm left acquisition state unconfirmed")
                run["entry_channel"] = bounded(core.get_current_config, GROUP)
                if (case.get("needs") == "Z" and entry["z"] is None
                        or case.get("needs") == "XY" and entry["xy"] is None):
                    raise Unavailable(f"{case['needs']} device unavailable")
                events = p1_plan(names, **case)
                run["plan"] = events
                offset = log_path.stat().st_size
                try:
                    path, triggered, batches = p1_acquire(
                        env, out, key, events, case.get("abort", False))
                except (Exception, KeyboardInterrupt):
                    # A failed lifecycle leaves no reliable proof that motion
                    # and exposure have stopped.
                    report.unsafe = True
                    raise
                run["exit_channel"] = bounded(core.get_current_config, GROUP)
                run["exit_shutter_open"] = bounded(core.get_shutter_open)
                run["dataset"] = str(path)
                run["post_camera_batches"] = batches
                run["abort_requested_from_post_camera"] = triggered
                report.check(key + ".acquisition", not case.get("abort") or triggered,
                             "acquisition and writer stopped" if not case.get("abort") or triggered
                             else "aborted after post-camera hook deadline")
                # These hook axes join directly to the saved index axes.
                mixed_batches = [batch for batch in batches if len(
                    {a["channel"] for a in batch if "channel" in a}) > 1]
                run["mixed_channel_batches"] = mixed_batches
                try:
                    corelog(run, log_path, offset, out, key, differences)
                    found = any(run["corelog"][name] for name in
                                ("set_config", "property_set", "sequence_start"))
                    report.check(key + ".corelog", found, "CoreLog contains hardware operation witnesses")
                except Exception as exc:
                    report.error(key + ".corelog", exc)
                if mixed_batches and any(not item["sequenceable"] for item in differences):
                    report.check(key + ".batch", False,
                                 "mixed-channel camera batch crossed a non-sequenceable preset change")
                elif not batch_ready:
                    report.mark(key + ".batch", NOT,
                                "no sequenceable preset change to exercise; owed to triggered illumination")
                elif run.get("channel_sequence_loads") or mixed_batches:
                    report.check(key + ".batch", bool(run.get("corelog", {}).get("sequence_start")),
                                 "channel batch evidence has a CoreLog sequence-start witness")
                else:
                    report.mark(key + ".batch", NOT, "no attributable channel sequence load and start witnessed")
                rows, _ = nd_images(path)
                report.check(key + ".read", bool(rows), "saved index, metadata and pixels decoded")
                score_p1(report, key, run, events, rows, configs, case.get("abort", False))
            except Unavailable as exc:
                skip_missing(report, key, P1_LIMBS, str(exc))
            except Exception as exc:
                failed = "read" if key + ".acquisition" in report.data["limbs"] else "acquisition"
                report.error(key + "." + failed, exc)
                skip_missing(report, key, P1_LIMBS, "arm prerequisite failed")
            finally:
                run["duration_s"] = time.monotonic() - started
                if "entry_channel" in run and "exit_channel" not in run and not report.unsafe:
                    try:
                        run["exit_channel"] = bounded(core.get_current_config, GROUP)
                    except Exception as exc:
                        report.error(key + ".readback", exc)
    finally:
        if debug is not None and not report.unsafe:
            try:
                bounded(core.enable_debug_log, debug)
            except Exception as exc:
                report.error("debug_log_restore", exc)


SPEC_STEPS = ("constructor", "channel_group", "config", "exposure", "use_channel",
              "build", "readback", "add")
BUILD_STEPS = ("ArrayList", *(f"spec{i}.{step}" for i in range(2) for step in SPEC_STEPS),
               "SequenceSettings.Builder", "channels", "use_channels", "channel_group", "build", "readback")
P2_LIMBS = ("settings", "acquisition", "read", "coverage", "channel", "exposure", "order")


class ConstructionFailed(Exception):
    pass


def construction(report, label, fn, *args):
    key = "p2.construct." + label
    try:
        value = bounded(fn, *args)
        if label.rsplit(".", 1)[-1] not in {"add", "readback"}:
            require(value is not None, "bridge returned a null object")
    except Exception as exc:
        report.error(key, exc)
        raise ConstructionFailed(label) from exc
    report.check(key, True, "bridge step succeeded")
    return value


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_spec(spec):
    result, accessors = {}, {}
    for key, choices in {
        "group": ("channel_group", "channelGroup"),
        "config": ("config",),
        "exposure": ("exposure",),
    }.items():
        for name in choices:
            try:
                member = getattr(spec, name)
                value = member() if callable(member) else member
                if value is None:
                    continue
            except AttributeError:
                continue
            result[key] = value
            accessors[key] = name + ("()" if callable(member) else "")
            break
        else:
            raise AttributeError(f"no accessor for spec {key}")
    return dict(values=result, accessors=accessors)


def build_channels(env, manager, names, report):
    readbacks = report.data["channel_specs"] = []
    try:
        channels = construction(report, "ArrayList", env.java_object, LIST)
        for i, (name, exposure) in enumerate(zip(names, EXPOSURES)):
            prefix = f"spec{i}."
            builder = construction(report, prefix + "constructor", env.java_object, SPEC)
            for method, value in (("channel_group", GROUP), ("config", name),
                                  ("exposure", exposure), ("use_channel", True)):
                builder = construction(report, prefix + method,
                                       lambda: getattr(builder, method)(value))
            spec = construction(report, prefix + "build", lambda: builder.build())

            def readback():
                result = read_spec(spec)
                readbacks.append(result)
                require(result["values"] == dict(group=GROUP, config=name, exposure=exposure),
                        f"channel spec differs from request: {result}")

            construction(report, prefix + "readback", readback)

            def add():
                require(channels.add(spec) is True and channels.size() == i + 1,
                        "ArrayList.add did not insert a ChannelSpec")

            construction(report, prefix + "add", add)
        builder = construction(report, "SequenceSettings.Builder",
                               lambda: manager.sequence_settings_builder())
        for method, value in (("channels", channels), ("use_channels", True), ("channel_group", GROUP)):
            builder = construction(report, method, lambda: getattr(builder, method)(value))
        base = construction(report, "build", lambda: builder.build())

        def confirm():
            specs = [read_spec(spec) for spec in vector(base.channels())]
            report.data["built_channel_specs"] = specs
            require(base.use_channels() and base.channel_group() == GROUP
                    and [s["values"] for s in specs] == [s["values"] for s in readbacks],
                    "built SequenceSettings did not retain the two requested channels")

        construction(report, "readback", confirm)
        return base
    except ConstructionFailed as exc:
        skip_missing(report, "p2.construct", BUILD_STEPS, f"construction stopped at {exc}")
        return None


def p2_cases():
    return {
        **{f"a.{mode}": dict(mode=mode, frames=3) for mode in MODES},
        **{f"b.{order}": dict(mode="ND_TIFF", frames=2, order=order) for order in range(4)},
        "c": dict(mode="ND_TIFF", frames=20, cancel=True),
    }


def mda_settings(base, modes, out, key, entry_z, *, mode, frames, order=None, cancel=False):
    builder = base.copy_builder()
    values = dict(use_frames=True, use_slices=order is not None, use_position_list=False,
                  use_autofocus=False, use_custom_intervals=False, is_test_acquisition=False,
                  save=True, save_mode=modes.value_of(mode), root=str(out), prefix=key,
                  interval_ms=500.0 if cancel else 0.0, num_frames=frames)
    if order is not None:
        # AcquisitionWrapperEngine.calculateSlices regenerates the list.
        values.update(acq_order_mode=order, relative_z_slice=False,
                      slice_z_bottom_um=entry_z - 2, slice_z_top_um=entry_z + 2,
                      slice_z_step_um=4.0)
    for method, value in values.items():
        builder = getattr(builder, method)(value)
    return builder.build()


def preflight(root, core, count, mode):
    root.mkdir(parents=True, exist_ok=True)
    # Test actual creation in the root the Java process will use.
    with tempfile.TemporaryFile(dir=root):
        pass
    size = bounded(lambda: core.get_image_width() * core.get_image_height()
                   * core.get_bytes_per_pixel())
    # MultipageTiffWriter preallocates a 4 GiB stack even for six images.
    minimum = max(1.25 * count * size, 2**32 if mode == "MULTIPAGE_TIFF" else 0)
    require(size > 0 and shutil.disk_usage(root).free > minimum,
            f"save preflight needs positive image size and more than {minimum:.0f} free bytes")


def mda_acquire(manager, settings, run, cancel):
    store = bounded(manager.run_acquisition_with_settings, settings, False, seconds=30)
    require(store is not None, "MMStudio returned a null datastore")
    start = time.monotonic()
    stopped = False
    while time.monotonic() - start < 45:
        count, running = bounded(lambda: (store.get_num_images(), manager.is_acquisition_running()))
        if cancel and running and count > 0 and not stopped:
            run["abort_requested_at_count"] = count
            bounded(manager.abort_acquisition)
            stopped = True
        if not running and bounded(store.is_frozen):
            return Path(bounded(store.get_save_path)), count
        time.sleep(0.05)
    if not stopped:
        bounded(manager.abort_acquisition)
    raise Deadline("MDA writer/engine failed to finish within 45s")


def studio_channel(md, axes, summary):
    # The legacy engine sets Channel on TaggedImage, but MMStudio's
    # MetadataFormat does not serialize a Channel field. Its durable naming
    # is Summary ChNames indexed by the saved image coordinate.
    index = axes.get("channel")
    labels = summary.get("ChNames", [])
    if type(index) is int and 0 <= index < len(labels):
        return md.get("Channel", labels[index]), "Channel" if "Channel" in md else "Summary.ChNames"
    return md.get("Channel"), "Channel" if "Channel" in md else None


def score_p2(report, key, run, rows, summary, names, case, store_count):
    frames = case["frames"]
    slices = 2 if "order" in case else 1
    cancelled = case.get("cancel", False)
    expected = set(product(range(frames), range(2), range(slices)))
    coverage = [(a.get("time", 0), a.get("channel"), a.get("z", 0)) for a, _ in rows]
    valid = all("channel" in a and set(a) <= {"time", "channel", "z", "position"}
                and a.get("position", 0) == 0 and all(type(i) is int for i in a.values())
                for a, _ in rows)
    unique = len(set(coverage)) == len(rows)
    valid &= unique and set(coverage) <= expected and len(rows) == store_count
    valid &= (0 < len(rows) < len(expected) and "abort_requested_at_count" in run
              if cancelled else set(coverage) == expected)
    images = []
    for axes, md in rows:
        index = axes.get("channel")
        name, source = studio_channel(md, axes, summary)
        wanted = EXPOSURES[index] if type(index) is int and index in (0, 1) else None
        exposure = md.get("Exposure-ms")
        images.append(dict(axes=axes, channel=name, channel_source=source, exposure_ms=exposure,
                           wanted_exposure_ms=wanted, elapsed_ms=md.get("ElapsedTime-ms"),
                           channel_ok=wanted is not None and name == names[index],
                           exposure_ok=wanted is not None and near(exposure, wanted),
                           metadata_keys=sorted(md)))
    run.update(images=images, actual_axes=sorted({axis for axes, _ in rows for axis in axes}),
               count=len(rows), planned_count=len(expected), datastore_count=store_count,
               time_channel_coverage=sorted({(t, c) for t, c, _ in coverage}, key=repr),
               outcome=("partial" if valid else "unconfirmed") if cancelled else
               ("completed" if valid else "unconfirmed"),
               last_planned_channel=names[-1],
               last_saved_channel=images[-1]["channel"] if images else None)
    report.check(key + ".coverage", valid, "partial coverage after abort" if cancelled else "full unique coordinate coverage")
    report.check(key + ".channel", bool(rows) and all(i["channel_ok"] for i in images),
                 "per-image channel metadata resolves to the requested preset")
    report.check(key + ".exposure", bool(rows) and all(i["exposure_ok"] for i in images)
                 and near(run["core_exposure_before"], CORE_EXPOSURE),
                 "saved per-channel exposure differs from the seeded Core exposure")
    if "order" in case:
        channel_inner = list(product(range(frames), range(2), range(2)))
        channel_inner = [(t, c, z) for t, z, c in channel_inner]
        stack_per_channel = list(product(range(frames), range(2), range(2)))
        order = {tuple(channel_inner): "channel innermost",
                 tuple(stack_per_channel): "stack per channel"}.get(tuple(coverage))
        report.check(key + ".order", order is not None, "MDA order from physical index records",
                     observed=order, acq_order_mode=case["order"])


def p2(env, core, report, out, entry, names):
    manager = bounded(env.manager)
    serializer = None
    gui = report.data["gui_mda"] = {"source": "AcquisitionManager.getAcquisitionSettings"}

    def gui_snapshot(label):
        try:
            gui[label] = json.loads(bounded(
                lambda: serializer.to_json_stream(manager.get_acquisition_settings())))
        except Deadline:
            raise
        except Exception as exc:
            gui[label + "_error"] = str(exc)

    try:
        serializer = bounded(env.static, SETTINGS)
        gui_snapshot("before")
    except Deadline:
        raise
    except Exception as exc:
        gui["before_error"] = str(exc)
    base = build_channels(env, manager, names, report)
    modes = None
    if base is not None:
        modes = bounded(env.static, SAVE_MODE)
    for key, case in p2_cases().items():
        run = report.data["runs"][key] = dict(case=case)
        limbs = P2_LIMBS if "order" in case else P2_LIMBS[:-1]
        started = time.monotonic()
        phase = "settings"
        try:
            if report.unsafe:
                raise Unavailable("previous bridge operation left hardware state unconfirmed")
            run["entry_channel"] = bounded(core.get_current_config, GROUP)
            if base is None:
                raise Unavailable("channel construction prerequisite failed")
            if "order" in case and entry["z"] is None:
                raise Unavailable("Z device unavailable")
            root = out / "mda"
            preflight(root, core, case["frames"] * (4 if "order" in case else 2), case["mode"])
            built = bounded(mda_settings, base, modes, root, key, entry["z"], **case)
            report.check(key + ".settings", True, "save root, disk preflight and run settings")
            phase = "acquisition"
            bounded(core.set_exposure, CORE_EXPOSURE)
            run["core_exposure_before"] = bounded(core.get_exposure)
            try:
                path, count = mda_acquire(manager, built, run, case.get("cancel", False))
            except (Exception, KeyboardInterrupt):
                report.unsafe = True
                raise
            run.update(dataset=str(path), exit_channel=bounded(core.get_current_config, GROUP),
                       exit_shutter_open=bounded(core.get_shutter_open))
            report.check(key + ".acquisition", True, "engine idle and datastore frozen")
            phase = "read"
            rows, summary = read_when_written(path, case["mode"], count, run)
            report.check(key + ".read", bool(rows), "persisted coordinates, metadata and pixels decoded")
            score_p2(report, key, run, rows, summary, names, case, count)
        except Unavailable as exc:
            skip_missing(report, key, limbs, str(exc))
        except Exception as exc:
            report.error(key + "." + phase, exc)
            skip_missing(report, key, limbs, "run prerequisite failed")
        finally:
            run["duration_s"] = time.monotonic() - started
            if "entry_channel" in run and "exit_channel" not in run and not report.unsafe:
                try:
                    run["exit_channel"] = bounded(core.get_current_config, GROUP)
                except Exception as exc:
                    report.error(key + ".readback", exc)
    if not report.unsafe and serializer is not None:
        gui_snapshot("after")
    gui["changed"] = gui["before"] != gui["after"] if {"before", "after"} <= gui.keys() else None


def real_environment(port):
    from pycromanager import Acquisition, Core, Studio
    from pyjavaz import JavaObject

    return SimpleNamespace(core=lambda: Core(port=port),
                           acquisition=lambda **kw: Acquisition(port=port, **kw),
                           java_object=lambda name: JavaObject(name, port=port),
                           static=lambda name: static_class(port, name),
                           manager=lambda: Studio(port=port).acquisitions())


def execute(env, probe, out, requested, report):
    entry = None
    properties = {}
    try:
        core = bounded(env.core)
        xy, z = bounded(lambda: (core.get_xy_stage_device(), core.get_focus_device()))
        facts = report.data["discovery"] = dict(xy_device=xy, z_device=z)
        names, configs = bounded(discover, core, requested, facts)
        initial = report.data["entry"] = bounded(state, core, xy, z)
        keys = dict.fromkeys(setting for preset in configs.values() for setting in preset)
        properties = bounded(lambda: {(d, p): core.get_property(d, p) for d, p in keys})
        report.data["entry_properties"] = [
            dict(device=d, property=p, value=v) for (d, p), v in properties.items()]
        entry = initial
        if probe == "p1":
            p1(env, core, report, out, entry, names, configs)
        else:
            p2(env, core, report, out, entry, names)
    except Exception as exc:
        if isinstance(exc, Unavailable):
            report.mark("setup", NOT, str(exc))
        else:
            report.error("setup", exc)
        if probe == "p2":
            skip_missing(report, "p2.construct", BUILD_STEPS, "setup prerequisite failed")
        cases = p1_cases(dict(z=None, xy=None)) if probe == "p1" else p2_cases()
        for key, case in cases.items():
            limbs = P1_LIMBS if probe == "p1" else P2_LIMBS if "order" in case else P2_LIMBS[:-1]
            skip_missing(report, key, limbs, str(exc))
        if entry is None:
            report.mark("restore", NOT, "no acquisition state was changed")
    finally:
        if entry:
            restore(core, entry, xy, z, properties, report)


# Offline shadows model the MMCoreJ/Studio signatures named above and
# pyjavaz.bridge._JavaClassFactory naming. They expose no Python collection
# protocol. Acquisitions write real ndstorage pixels, metadata and index.
class JavaList:
    def __init__(self, values=()):
        self.values = list(values)

    def size(self):
        return len(self.values)

    def get(self, index):
        return self.values[index]

    def __iter__(self):
        raise TypeError("Java collection is not iterable")


class ArrayList(JavaList):
    def __init__(self, fault=None):
        super().__init__()
        self.fault = fault

    def add(self, spec):
        refuse_step(self.fault, f"spec{self.size()}.add")
        self.values.append(spec)
        return True


class Configuration(JavaList):
    def get_setting(self, index):
        return self.values[index]

    def get(self, index):
        raise AttributeError("Configuration exposes getSetting")


class PropertySetting:
    def __init__(self, device, prop, value):
        self.device, self.prop, self.value = device, prop, value

    def get_device_label(self):
        return self.device

    def get_property_name(self):
        return self.prop

    def get_property_value(self):
        return self.value


class FakeCore:
    PRESETS = {"A": "0", "B": "1"}

    def __init__(self, out, fault):
        self.fault = fault
        self.channel, self.exposure = ("" if fault == "unmatched_entry" else "A"), 7.0
        self.xy, self.z = [15.0, 80.0], 100.0
        self.shutter = False
        self.debug = False
        self.log = out / "CoreLog.txt"
        self.log.touch()

    def get_available_configs(self, group):
        assert group == "Channel"
        return JavaList(["A"] if self.fault == "one_preset" else self.PRESETS)

    def get_config_data(self, group, name):
        assert group == "Channel"
        return Configuration([PropertySetting("Lamp", "State", self.PRESETS[name]),
                              PropertySetting("Lamp", "Output", "Open")])

    def is_property_sequenceable(self, device, prop):
        assert (device, prop) == ("Lamp", "State")
        return self.fault not in ("nonsequenceable", "nonsequenceable_mixed")

    def is_exposure_sequenceable(self, camera):
        assert camera == "Camera"
        return True

    def get_camera_device(self):
        return "Camera"

    def get_xy_stage_device(self):
        return "XY"

    def get_focus_device(self):
        return "Z"

    def get_current_config(self, group):
        assert group == "Channel"
        return self.channel

    def set_config(self, group, name):
        assert group == "Channel"
        if self.fault != "restore":
            self.channel = name

    def wait_for_config(self, group, name):
        assert group == "Channel"

    def get_property(self, device, prop):
        assert device == "Lamp"
        return "Open" if prop == "Output" else self.PRESETS.get(self.channel, "2")

    def set_property(self, device, prop, value):
        assert (device, prop) == ("Lamp", "State")
        if self.fault != "restore":
            self.channel = next((name for name, state in self.PRESETS.items() if state == value), "")

    def get_exposure(self):
        return self.exposure

    def get_shutter_open(self):
        return self.shutter

    def set_shutter_open(self, value):
        self.shutter = bool(value)

    def set_exposure(self, value):
        self.exposure = value

    def get_x_position(self, device):
        assert device == "XY"
        return self.xy[0]

    def get_y_position(self, device):
        assert device == "XY"
        return self.xy[1]

    def set_xy_position(self, device, x, y):
        assert device == "XY"
        self.xy = [x, y]

    def get_position(self, device):
        assert device == "Z"
        return self.z

    def set_position(self, device, z):
        assert device == "Z"
        self.z = z

    def wait_for_device(self, device):
        assert device in ("XY", "Z", "Lamp")

    def debug_log_enabled(self):
        return self.debug

    def enable_debug_log(self, on):
        self.debug = on

    def get_primary_log_file(self):
        return str(self.log)

    def get_image_width(self):
        return 8

    get_image_height = get_image_width

    def get_bytes_per_pixel(self):
        return 0 if self.fault == "mda_preflight" else 2


def fixture_nd(path, rows, summary):
    from ndstorage import NDTiffDataset
    import numpy as np

    path.mkdir()
    with NDTiffDataset(str(path), writable=True) as dataset:
        dataset.initialize(summary)
        for axes, md in rows:
            dataset.put_image(axes, np.zeros((8, 8), dtype=np.uint16), md)
        dataset.finish()


class FakeAcquisition:
    """JavaBackendAcquisition queues work and delivers disk notifications on a worker."""

    def __init__(self, core, directory, name, show_display, image_saved_fn, post_camera_hook_fn):
        assert show_display is False
        self.core, self.callback = core, image_saved_fn
        self.after_camera = post_camera_hook_fn
        self.path = Path(directory) / (name + "_1")
        self.stop = threading.Event()
        self.submitted = threading.Event()
        self.images_written = threading.Event()
        self.done = threading.Event()
        self.error = None

    def acquire(self, events):
        self.events = events
        threading.Thread(target=self._run, daemon=True).start()

    def mark_finished(self):
        self.terminated = True
        self.submitted.set()

    def abort(self):
        # pycromanager: abort() clears the event queue, terminator included.
        self.terminated = False
        self.stop.set()
        self.submitted.set()

    def await_completion(self):
        # Without a terminator the real event source blocks in get() and
        # await_completion's join never returns.
        require(getattr(self, "terminated", False), "event source never terminated: join hangs")
        require(self.done.wait(3), "fixture worker deadline")
        if self.error:
            raise self.error

    def get_dataset(self):
        return SimpleNamespace(path=str(self.path))

    def _run(self):
        from ndstorage import NDTiffDataset
        import numpy as np

        try:
            fault = self.core.fault
            if fault == "acquisition":
                raise RuntimeError("fixture acquisition failure")
            events = list(self.events)
            if fault == "wrong_order":
                events[:2] = reversed(events[:2])
            if fault == "missing":
                events.pop(1)
            if fault != "no_corelog":
                with self.core.log.open("a") as logfile:
                    logfile.write('setConfig Channel\n[dbg,Core:dev:Lamp] Did set property "State" to "1"\n')
                    if fault not in ("nonsequenceable", "no_batch"):
                        logfile.write("loadPropertySequence Lamp State\n")
                        if fault != "load_without_start":
                            logfile.write("startSequenceAcquisition\n")
            singles = fault in ("nonsequenceable", "no_batch")
            batch_size = 1 if singles else 2
            pending_notifications = []
            self.path.mkdir()
            with NDTiffDataset(str(self.path), writable=True) as dataset:
                dataset.initialize({})
                for i, event in enumerate(events):
                    if self.stop.is_set():
                        break
                    if self.after_camera and i % batch_size == 0:
                        batch = event if singles else events[i:i + batch_size]
                        assert self.after_camera(batch) is batch
                    axes = event["axes"]
                    channel = axes["channel"]
                    self.core.channel = channel
                    self.core.exposure = event["exposure"]
                    if "x" in event:
                        self.core.xy = [event["x"], event["y"]]
                    if "z" in event:
                        self.core.z = event["z"]
                    md = {"Axes": dict(axes), "Channel": "Default", "Exposure": event["exposure"],
                          "Lamp-State": FakeCore.PRESETS[channel], "Lamp-Output": "Open"}
                    if fault == "no_properties":
                        del md["Lamp-State"], md["Lamp-Output"]
                    if i == 0:
                        if fault == "wrong_property":
                            md["Lamp-Output"] = "Closed"
                        if fault == "wrong_exposure":
                            md["Exposure"] = 10.0
                        if fault == "wrong_channel":
                            md["Axes"]["channel"] = "other"
                    dataset.put_image(axes, np.zeros((8, 8), dtype=np.uint16), md)
                    pending_notifications.append(axes)
                    if self.events[-1].get("min_start_time", 0) > 1:
                        self.stop.wait(0.02)
                self.images_written.set()
                require(self.submitted.wait(2), "submission did not close")
                dataset.finish()
                if self.callback:
                    for axes in pending_notifications:
                        self.callback(axes, dataset)
            if fault == "unreadable":
                (self.path / "NDTiff.index").unlink()
        except Exception as exc:
            self.error = exc
        finally:
            # Force a differing final read-back even if cancelled on A.
            self.core.channel = "B"
            self.done.set()


def refuse_step(fault, step):
    if fault == "construct:" + step:
        raise TypeError(f"bridge refused {step}")


class ChannelSpec:
    # pyjavaz methods and public fields coexist. config()/exposure() mask
    # the identically named Java fields, as observed in design/32.
    def __init__(self, values, fault, index):
        self.values = values.copy()
        self.channelGroup = self.values["channel_group"]
        self.useChannel = self.values["use_channel"]
        self.fault = fault
        self.index = index

    def channel_group(self):
        return self.channelGroup

    def config(self):
        return self.values["config"]

    def exposure(self):
        refuse_step(self.fault, f"spec{self.index}.readback")
        return self.values["exposure"]


class ChannelBuilder:
    def __init__(self, fault, index):
        self.values = dict(channel_group="", config="", exposure=10.0, use_channel=True)
        self.fault, self.index = fault, index

    def __getattr__(self, name):
        if name not in self.values:
            raise AttributeError(name)

        def setter(value):
            refuse_step(self.fault, f"spec{self.index}.{name}")
            self.values[name] = value
            return self
        return setter

    def build(self):
        refuse_step(self.fault, f"spec{self.index}.build")
        return ChannelSpec(self.values, self.fault, self.index)


class SequenceSettings:
    def __init__(self, values, fault=None):
        self.values = dict(values)
        self.fault = fault

    def channels(self):
        refuse_step(self.fault, "readback")
        return self.values["channels"]

    def use_channels(self):
        return self.values["use_channels"]

    def channel_group(self):
        return self.values["channel_group"]

    def copy_builder(self):
        return SequenceBuilder(self.values)


class SequenceBuilder:
    FIELDS = set("""channels use_channels channel_group use_frames use_slices use_position_list
                    use_autofocus use_custom_intervals is_test_acquisition save save_mode root
                    prefix interval_ms num_frames acq_order_mode relative_z_slice slice_z_bottom_um
                    slice_z_top_um slice_z_step_um""".split())

    def __init__(self, values=(), fault=None):
        self.values = dict(values)
        self.fault = fault

    def __getattr__(self, name):
        if name not in self.FIELDS or name == self.fault:
            raise AttributeError(name)

        def setter(value):
            refuse_step(self.fault, name)
            if name == "channels":
                assert isinstance(value, ArrayList)
            self.values[name] = value
            return self
        return setter

    def build(self):
        refuse_step(self.fault, "build")
        return SequenceSettings(self.values, self.fault)


class EnumShadow:
    def __init__(self, name):
        self._name = name

    def name(self):
        return self._name


class SaveModes:
    def value_of(self, name):
        assert name in MODES
        return EnumShadow(name)


class SettingsClass:
    def to_json_stream(self, settings):
        return json.dumps(settings.values, default=str)


class FakeStore:
    def __init__(self, manager, path, rows, labels, mode, cancel):
        self.manager, self.path = manager, path
        self.rows, self.labels, self.mode = rows, labels, mode
        self.cancel, self.frozen = cancel, False
        if not cancel:
            self.finish(rows)

    def finish(self, rows):
        if self.mode == "ND_TIFF":
            fixture_nd(self.path, rows, {"ChNames": self.labels})
        elif self.mode == "MULTIPAGE_TIFF":
            # Demo run 1: at freeze the file was not yet parseable; it was
            # intact afterwards. Finish it shortly after freeze.
            def late(rows=list(rows)):
                time.sleep(0.3)
                write_tiff_fixture(self.path, self.mode, rows, self.labels)
            threading.Thread(target=late, daemon=True).start()
        else:
            write_tiff_fixture(self.path, self.mode, rows, self.labels)
        self.rows = rows
        self.frozen = True
        self.manager.running = False

    def get_num_images(self):
        return len(self.rows) if self.frozen else 2

    def is_frozen(self):
        return self.frozen

    def get_save_path(self):
        return str(self.path)

    def close(self):
        raise AssertionError("Datastore.close() deadlocks MM with the MDA display open")


def write_tiff_fixture(path, mode, rows, labels):
    import numpy as np
    from tifffile import TiffWriter, imwrite

    path.mkdir()
    pix = np.zeros((8, 8), np.uint16)
    if mode == "MULTIPAGE_TIFF":
        # MM multipage TIFF has a separate summary header at byte 32.
        # tifffile writes tag 51123/IFDs. Reserve the prefix with an initial
        # alignment page layout and patch in MM's header before any IFD.
        import struct

        file = path / "test.ome.tif"
        with TiffWriter(file, byteorder="<", ome=False) as writer:
            summary = json.dumps({"ChNames": labels}).encode()
            writer.filehandle.seek(40 + len(summary))
            for axes, md in rows:
                item = json.dumps(dict(md, completeCoords=axes))
                writer.write(pix, metadata=None, extratags=[(51123, "s", 0, item, False)])
        with file.open("r+b") as stream:
            stream.seek(8)
            stream.write(struct.pack("<8I", 54773648, 0, 483765892, 0, 99384722, 0,
                                     2355492, len(summary)))
            stream.write(summary)
    else:
        # MM writes <root>/Default/metadata.txt whose keys carry "Default/".
        (path / "Default").mkdir()
        doc = {"Summary": {"ChNames": labels}}
        for i, (axes, md) in enumerate(rows):
            name = f"Default/img_{i}.tif"
            imwrite(path / name, pix)
            doc["Coords-" + name] = dict(completeCoords=axes)
            doc["Metadata-" + name] = dict(md, FileName=name)
        (path / "Default" / "metadata.txt").write_text(json.dumps(doc), encoding="utf-8")


class FakeManager:
    """AcquisitionManager and Datastore APIs from MMJ_ bytecode."""
    def __init__(self, core, fault):
        self.core, self.fault = core, fault
        self.gui = SequenceSettings(dict(num_frames=5))
        self.running = False

    def get_acquisition_settings(self):
        return self.gui

    def sequence_settings_builder(self):
        refuse_step(self.fault, "SequenceSettings.Builder")
        return SequenceBuilder(fault=self.fault)

    def run_acquisition_with_settings(self, built, block):
        assert isinstance(built, SequenceSettings) and block is False
        if self.fault == "mda_run":
            return None
        s = built.values
        mode = s["save_mode"].name()
        labels = [spec.config() for spec in s["channels"].values]
        exposures = [spec.exposure() for spec in s["channels"].values]
        acquire = []
        for t in range(s["num_frames"]):
            if s["use_slices"]:
                assert s["slice_z_top_um"] - s["slice_z_bottom_um"] == 4
                order = [(c, z) for c in range(2) for z in range(2)] if s["acq_order_mode"] % 2 else [
                    (c, z) for z in range(2) for c in range(2)]
            else:
                order = [(0, 0), (1, 0)]
            for c, z in order:
                acquire.append((dict(time=t, channel=c, z=z, position=0),
                                {"Exposure-ms": exposures[c]}))
        if self.fault == "mda_exposure":
            acquire[0][1]["Exposure-ms"] = self.core.exposure
        if self.fault == "mda_channel":
            labels.reverse()
        if self.fault == "mda_missing":
            acquire.pop()
        if self.fault == "mda_order" and s["use_slices"]:
            acquire[:2] = reversed(acquire[:2])
        self.gui = built  # demo run 3: MM replaces the dialog's settings
        self.core.shutter = True  # left open, so restore must close it
        self.running = True
        self.core.channel = "B"
        cancel = s["interval_ms"] > 0
        self.store = FakeStore(self, Path(s["root"]) / (s["prefix"] + "_1"),
                               acquire, labels, mode, cancel)
        if self.fault == "mda_unreadable" and mode == "ND_TIFF" and not cancel:
            (self.store.path / "NDTiff.index").unlink()
        return self.store

    def is_acquisition_running(self):
        return self.running

    def abort_acquisition(self):
        assert self.store.cancel
        count = len(self.store.rows) if self.fault == "mda_full_after_abort" else 3
        self.store.finish(self.store.rows[:count])


def fake_environment(out, fault):
    core = FakeCore(out, fault)
    spec_index = 0

    def construct(classpath):
        nonlocal spec_index
        if classpath == LIST:
            refuse_step(fault, "ArrayList")
            return ArrayList(fault)
        assert classpath == SPEC
        refuse_step(fault, f"spec{spec_index}.constructor")
        builder = ChannelBuilder(fault, spec_index)
        spec_index += 1
        return builder

    return SimpleNamespace(core=lambda: core, java_object=construct,
                           static=lambda name: {SETTINGS: SettingsClass, SAVE_MODE: SaveModes}[name](),
                           manager=lambda: FakeManager(core, fault),
                           acquisition=lambda **kw: FakeAcquisition(core, **kw))


def selftest():
    def scenario(probe, fault, check):
        with tempfile.TemporaryDirectory() as temp, open(os.devnull, "w") as quiet:
            out = Path(temp)
            report = Report(probe)
            with redirect_stdout(quiet):
                execute(fake_environment(out, fault), probe, out, None, report)
            statuses = {key: row["status"] for key, row in report.data["limbs"].items()}
            check(statuses, report)
            print(f"ok {probe} {fault or 'healthy'}")

    def status(key, expected="FAIL"):
        def verify(statuses, report):
            assert statuses.get(key) == expected, report.data["limbs"]
            assert report.exit_code == int(expected == "FAIL" or "FAIL" in statuses.values())
        return verify

    def healthy(expected):
        def verify(statuses, report):
            assert report.exit_code == 0, report.data["limbs"]
            assert all(statuses.get(key) == "PASS" for key in expected), statuses
        return verify

    def full_p1(statuses, report):
        runs = report.data["runs"]
        healthy([f"{key}.{limb}" for key in runs for limb in P1_LIMBS] + ["restore"])(
            statuses, report)
        for key, expected in {
            "d.tpzc": [(0, "A"), (0, "B"), (1, "A"), (1, "B")],
            "d.tpcz": [(0, "A"), (1, "A"), (0, "B"), (1, "B")],
        }.items():
            assert [(e["axes"]["z"], e["axes"]["channel"]) for e in runs[key]["plan"][:4]] == expected
        assert [e["min_start_time"] for e in runs["c"]["plan"]] == [0, 0, 0.5, 0.5, 1, 1]
        assert runs["f"]["abort_requested_from_post_camera"] and runs["f"]["exit_channel"] == "B"
    scenario("p1", None, full_p1)

    # Recreate the old wait-before-abort ordering against the corrected fake.
    # Even after all pixels are written, the callback cannot wake that wait.
    with tempfile.TemporaryDirectory() as temp, open(os.devnull, "w") as quiet:
        out = Path(temp)
        notified = threading.Event()
        acq = FakeAcquisition(FakeCore(out, None), str(out), "f", False,
                              lambda axes, dataset: notified.set(), None)
        events = p1_plan(["A", "B"], **p1_cases(dict(z=None, xy=None))["f"])
        acq.acquire(events)
        assert acq.images_written.wait(2)
        assert not notified.wait(0.02)
        acq.abort()
        acq.mark_finished()
        acq.await_completion()
        assert notified.is_set()
        with redirect_stdout(quiet):
            rows, _ = nd_images(acq.path)
        assert len(rows) == len(events)
    print("ok p1 saved-callback abort would leave full coverage")

    # Demo runs 1-3: abort() then await_completion() with no terminator hung
    # every time. The fake must refuse that lifecycle.
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)
        acq = FakeAcquisition(FakeCore(out, None), str(out), "f", False, None, None)
        acq.acquire(p1_plan(["A", "B"], **p1_cases(dict(z=None, xy=None))["f"]))
        acq.mark_finished()
        acq.abort()
        try:
            acq.await_completion()
        except ValueError as exc:
            assert "never terminated" in str(exc)
        else:
            raise AssertionError("abort without a following terminator must not complete")
        assert acq.done.wait(3)  # let the worker leave the temp dir
    print("ok p1 abort clears the terminator")
    for fault, key in (
        ("wrong_property", "a.properties"), ("wrong_exposure", "b.exposure"),
        ("wrong_channel", "c.channel"), ("wrong_order", "d.tpzc.order"),
        ("missing", "e.coverage"), ("restore", "restore"),
        ("no_corelog", "f.corelog"), ("acquisition", "a.acquisition"),
        ("unreadable", "a.read"), ("load_without_start", "a.batch"),
    ):
        scenario("p1", fault, status(key))

    def software_switching(statuses, report):
        healthy([f"{key}.{limb}" for key in report.data["runs"] for limb in P1_LIMBS
                 if limb != "batch"] + ["restore"])(statuses, report)
        assert all(statuses[f"{key}.batch"] == NOT for key in report.data["runs"])
    scenario("p1", "nonsequenceable", software_switching)
    scenario("p1", "nonsequenceable_mixed", status("a.batch"))
    scenario("p1", "no_properties", status("a.properties", NOT))
    scenario("p1", "no_batch", status("a.batch", NOT))
    scenario("p1", "unmatched_entry", status("restore", "PASS"))
    scenario("p1", "one_preset", status("restore", NOT))

    def full_mda(statuses, report):
        expected = [f"{key}.{limb}" for key, case in p2_cases().items()
                    for limb in (P2_LIMBS if "order" in case else P2_LIMBS[:-1])]
        healthy(expected + ["restore"] + ["p2.construct." + step for step in BUILD_STEPS])(
            statuses, report)
        assert report.data["runs"]["c"]["outcome"] == "partial"
        assert len(report.data["runs"]["c"]["time_channel_coverage"]) == 3
        assert report.data["gui_mda"]["changed"] is True
        assert report.data["limbs"]["restore"]["actual"]["shutter_open"] is False
        assert report.data["runs"]["a.ND_TIFF"]["exit_shutter_open"] is True
    scenario("p2", None, full_mda)
    for fault, key in (
        ("mda_channel", "a.ND_TIFF.channel"), ("mda_exposure", "a.ND_TIFF.exposure"),
        ("mda_missing", "a.ND_TIFF.coverage"), ("mda_order", "b.0.order"),
        ("mda_full_after_abort", "c.coverage"), ("mda_run", "a.ND_TIFF.acquisition"),
        ("mda_preflight", "a.ND_TIFF.settings"), ("mda_unreadable", "a.ND_TIFF.read"),
    ):
        scenario("p2", fault, status(key))

    def blocked(step):
        def verify(statuses, report):
            assert [key for key, value in statuses.items() if value == "FAIL"] == [
                "p2.construct." + step], statuses
            assert all(statuses[key + ".acquisition"] == NOT for key in p2_cases())
            assert statuses["restore"] == "PASS"
        return verify
    for step in BUILD_STEPS:
        scenario("p2", "construct:" + step, blocked(step))
    print("SELFTEST PASSED")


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", choices=["p1", "p2"], nargs="?")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--port", type=int, default=4827)
    parser.add_argument("--channels", help="two comma-separated presets in the Channel group")
    args = parser.parse_args()
    if args.selftest:
        selftest()
        return 0
    if not args.probe or not args.out:
        parser.error("probe and --out are required")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = Report(args.probe)
    report.data.update(port=args.port, output=str(out))
    requested = [name.strip() for name in args.channels.split(",")] if args.channels else None
    with (out / "probe.log").open("w", encoding="utf-8", buffering=1) as log:
        with redirect_stdout(Tee(sys.stdout, log)), redirect_stderr(Tee(sys.stderr, log)):
            try:
                execute(real_environment(args.port), args.probe, out, requested, report)
            except (Exception, KeyboardInterrupt) as exc:
                report.error("probe", exc)
            finally:
                report.data["hardware_state_unconfirmed"] = report.unsafe
                (out / "report.json").write_text(json.dumps(report.data, indent=2) + "\n", encoding="utf-8")
                print(f"exit {report.exit_code} | report {out / 'report.json'}", flush=True)
                if report.unsafe:
                    # pycro-manager owns non-daemon helper threads. A stalled
                    # dependency must not hold the process after the deadline.
                    sys.stdout.flush()
                    sys.stderr.flush()
                    os._exit(report.exit_code)
    return report.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
