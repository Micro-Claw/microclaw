# design/93 — More than one channel in one acquisition

**Status:** draft, 2026-12-11. Coordinator of its own blocks (CLAUDE.md block
workflow). Start commit `9c87c97`.

## Problem

A microscopist asks for "DAPI and GFP, a 20 µm stack, at these six positions".
Microclaw can't run that as one acquisition. Every acquisition tool takes **one**
channel, and `run_mda` takes none:

| Tool | Channel today | Where |
|---|---|---|
| `run_zstack`, `run_timelapse` | `channel: str`, mapped to `channels=[channel]` | `_build_acquisition_events`, `tools.py:4631` |
| `run_multiposition_acquisition` | `protocol_params.channel: str` (shared `_PROTOCOL_PARAMS_SCHEMA`, four tools) | `tools_schema.py:44` |
| `run_mda` | none; the builder hard-codes `use_channels=False`, and the schema has `additionalProperties: false` | `_build_mda_settings`, `tools.py:12134` |

Today the workaround is one call per channel. That gives one dataset per channel
per position, a full z-stack or movie on each channel before the next starts, and
a channel wheel that turns once per call instead of once per plane. `_check_acquisition_channel`'s
own refusal text already tells the agent to do this ("once per channel if the run needs
more than one"). design/88 listed "typed channels … on the settings route" under
*Not now*, and this note takes up that row.

Goal: both tools accept several channels when asked, written to **one** dataset
with a `channel` axis. That dataset must keep exporting to a standalone script.

## What the engine does with a channel switch (read 2026-12-11)

Read off `AcqEngJ-0.39.4.jar` (Micro-Manager 2.0.3-20260625, this laptop) with
`javap -p -c`, `Engine.isSequencable`, in addition to contracts 1 and 3 and
design/89 fact 4:

1. **Two consecutive events with different config presets batch only if every
   differing setting is sequenceable.** For each setting whose value differs,
   the engine calls `core.isPropertySequenceable(device, property)`. If any one
   is not, the pair does not batch. If all are, the pair batches subject to
   `getPropertySequenceMaxLength`. This is design/89 fact 4 seen from the
   channel side.
2. **Different exposures batch only if `isExposureSequenceable(camera)`**, and
   then within `getExposureSequenceMaxLength`.
3. **Frames of one time point share a deadline.** `multi_d_acquisition_events`
   stamps `min_start_time` from the time index, so every channel at time *t*
   gets the same truncated millisecond. Contract 1's predicate
   (`_refuse_sequenced_time_axis`, `_single_run_timing`) iterates over the
   **time index only**. With more than one channel, it misses the pairs inside
   one time point, which share a deadline and batch whenever fact 1 allows it.

Consequences:

- On a rig whose channel presets switch state devices (filter wheels, the demo
  config's `Dichroic`/`Emission`/`Excitation`, assumed not sequenceable and to
  be measured), a zero-interval multi-channel run is **not** one burst. It
  breaks at every channel switch, and software applies each preset.
- On a rig with triggered, sequenceable illumination, the same request **is**
  one hardware-sequenced burst, and the device steps through the presets on
  each trigger.
- `timelapse`'s `hardware_sequenced_burst=(interval_s == 0 and n_frames > 1)`
  (`tools.py:5679`) feeds the "one hardware-sequenced burst of N frames, Stop
  cannot be relied on" disclosure (`tools.py:3080`). With channels that
  sentence is true on the second kind of rig and false on the first.

## Decisions

**D1 — Interface: `channels: list[str]`, replacing `channel`.** This applies
to `run_zstack`, `run_timelapse` and `_PROTOCOL_PARAMS_SCHEMA`, which four tools share
(`run_multiposition_acquisition`, `run_tile_acquisition`,
`run_multiposition_with_autofocus`, `run_adaptive_survey`). A one-element list is today's behaviour. `exposure_ms`
takes either one number, used for every channel, or a list the same length as
`channels`. No compatibility shim for `channel`: there's no legacy anchoring,
and a single-item list costs the caller two characters. *Operator decision
needed: this is a public rename.*
The alternative was `channels: [{"preset", "exposure_ms"}]`. It rules out a
length mismatch, but it makes the common case, "DAPI and GFP", verbose for
both agent and user. A length mismatch refuses at plan time instead.

**D2 — Order: the channel is the innermost axis by default.** All channels at
each plane, and all channels at each time point. This is Micro-Manager's own
MDA default (`AcqOrderMode.TIME_POS_SLICE_CHANNEL = 0`, and the builder
initialises `slicesFirst` and `timeFirst` to false; javap, 2026-12-11), so both tools agree with each other and
with what a microscopist expects from the MDA dialog. It also means no
misregistration between channels of one plane. pycro-manager's default
(`"tpcz"`) is the opposite (one full stack per channel), so the event builder
must pass `order` explicitly. The tile scan's contract (the engine default
silently interleaves) applies here too. One optional boolean,
`channels_first: bool = false`, gives a full stack per channel when the user
asks for it (slow filter wheel, fixed sample). It maps to `"tpcz"` and, on the MDA
side, to whichever of `slicesFirst`/`acqOrderMode` P2 shows produces a stack
per channel. The flag's direction is not inferred from its name. It refuses with one channel or no z axis.
*Operator decision needed: default and name.*

**D3 — One channel-shape helper, called live and by the exporter.** Five places
build the same `channel_group`/`channels`/`channel_exposures_ms` dict today:
`_build_acquisition_events`, `_emit_acquisition` (`tools.py:345`),
`_emit_multiposition` (`:776`, `:952`) and `_emit_adaptive` (`:1907`,
`:2026`). Fold them into one pure `_channel_shape(channels, exposure_ms,
channels_first)`. It returns event-builder kwargs, and the emitters `repr` its
output. Nothing new needs inlining into the script, and the live and exported
paths can't diverge on order or exposure alignment.

**D4 — Dose and plan come from each event's own exposure.** `plan_events`
assumes one exposure per frame (`acquisition.py:133`), and `illuminated_ms` is
`frames × exposure_ms_per_frame`. With 10 ms DAPI and 500 ms GFP, that
under-counts dose and duration. Sum each event's `exposure` (falling back to
`exposure_ms`, then to the core). Store `illuminated_ms` instead of deriving it,
and keep `exposure_ms_per_frame` as the **maximum** for per-frame bounds.
`guard.check_exposure` and `_check_acquisition_channel` run once per channel,
before any hardware effect.

**D5 — The burst disclosure must be evaluated, not assumed.** Add a plan-time
mirror of `isSequencable`'s config and exposure branches (facts 1 and 2): for
each consecutive pair of presets, compare `core.get_config_data(group,
preset)` settings and ask `is_property_sequenceable` for each difference. Also
ask `is_exposure_sequenceable` when exposures differ. The result is one
boolean per run, read once at plan time, never per frame. The burst disclosure
uses it. It must be bridge-shaped: a `Configuration` is `size()`/`getSetting(i)`,
not iterable (pyjavaz). If any read fails, the plan says *unknown* and keeps
the disclosure. An enumeration that fails must say so, never "not a burst".

**D6 — v1 refuses a hook, a hook capability or `laser_slot` with more than one
channel, at plan time and in the tool.** Two reasons:

- Fact 3 means `_refuse_sequenced_time_axis` can't see the batches that matter.
- Every hook strategy is written for a single-channel stream: focus feedback
  would act twice per plane, and an intensity hook would compare GFP to DAPI.

Contract 6 applies: the refusal goes in the tool, keyed on
`HOOK_CAPABILITY_ARGS` and `hook_strategy`, so the multiposition hooked
shared-dataset path (`_emit_multiposition :776`) and the unbounded `max_frames`
successor (`tools.py:5612`, which clones **one** seed event) are both covered.
`laser_slot` pre-flights a single EMU trigger slot and has no meaning for two.
Hooks over channels become a register row: they need the predicate extended
over (t, c) pairs plus a channel-aware hook contract.

**D7 — `run_mda` builds `ChannelSpec`s.** `SequenceSettings.Builder` takes
`useChannels`, `channelGroup` and `channels(ArrayList<ChannelSpec>)`.
`ChannelSpec$Builder` has `channelGroup`, `config`, `exposure`, `useChannel`,
`doZStack` and `zOffset` (javap, MMJ_.jar 2026-06-26). Settings gain `channels`
and, per D1, a list-or-number `exposure_ms`.

What follows from that:

- `n_frames` stays the time-point count. Planned frames become
  `n_frames × len(channels)`. `_supervise_mda`'s `frames_planned`,
  `_mda_writer_complete`'s count and the disk preflight all move to the
  product.
- `_read_mda_settings` already reads channels back (`tools.py:12106`). Extend
  it to read `config` and `channelGroup` too, so the consent summary names the
  presets and not just exposures.
- `_emit_mda` inlines `_build_mda_settings`, so the export follows with no
  new emitter. Its frame count in `AcquisitionPlan` must use the product.
- Slices and positions on `run_mda` stay *Not now*, as design/88 has them.

**Unchanged:**

- **The channel source stays MM's `"Channel"` group.** A rig without one keeps
  the existing `_check_acquisition_channel` refusal. Making the group
  configurable is a separate generality question, not one this note needs.
- **No channel restore after the run.** The rig ends on the last preset, as a
  single-channel run ends on its one preset today (no-state-change-on-exit
  memory). The result names `final_channel` so the user isn't surprised.

## Probes (demo machine, before any runner codes on the bridge)

Ship both as a one-line `.ps1` running a committed `design/93-probes.py`, with
a bridge-shaped selftest. Outputs are not committed.

- **P1 — two-channel zero-interval `Acquisition`, 2 channels × 5 frames,
  channel innermost.** Record each frame's channel metadata, the CoreLog's
  `setConfig`/`loadPropertySequence`/`startSequenceAcquisition` counts, and
  D5's predicate for the demo's `Channel` presets. Pass when the predicted
  burst structure equals the observed one and every frame's `Channel` metadata
  matches its `axes`. If the demo has no sequenceable preset, say so. The
  batched arm is then **NOT EXERCISED** and owed to a rig with triggered
  illumination (M2), never inferred.
- **P2 — `run_mda` channel settings over the bridge.** Construct
  `java.util.ArrayList` and `ChannelSpec$Builder` through pyjavaz, then build,
  read back with `_read_mda_settings`, and run 2 channels × 3 frames to
  ND-TIFF. Unknowns this settles: whether `channels(...)` accepts a pyjavaz
  `ArrayList` shadow (cf. the `Arrays.asList` failure in CLAUDE.md), whether a
  null `color` is accepted, which
`slicesFirst`/`acqOrderMode` setting gives a stack per channel (D2), whether MM's MDA honours per-channel exposure over
  `core.set_exposure`, and the NDTiff `channel` axis values (preset names?).
  Also rerun the R157 spike as a cadence control (design/88 88b memory).

## Blocks

| Block | Scope | Acceptance |
|---|---|---|
| **93-P** | P1, P2 | demo machine, operator-run; findings folded into this note |
| **93a** | D1–D6 for `run_zstack`, `run_timelapse`, `run_multiposition_acquisition` (and the other `_PROTOCOL_PARAMS_SCHEMA` users by schema): shared helper, plan, refusals, emitters, tool descriptions | A test that **execs** each emitted script against bridge-shaped fakes and asserts the event order and per-event exposure. Tests for: the plan's illuminated time under mixed exposures, the burst predicate against a `Configuration`-shaped fake written from `isSequencable`, the parameterized hook refusal over `HOOK_CAPABILITY_ARGS`, and one test that `channel` is refused as unknown. Demo gate: 2-channel z-stack at 2 positions, one dataset per position with a `channel` axis, exported script re-run. |
| **93b** | D7 on `run_mda` | Demo gate: 2-channel × N-frame MDA in each save mode, frame count = product, the consent summary names presets, exported script re-run. |

93a and 93b are independent after 93-P. Their gates can share one demo
session. `R71` (multi-channel `open_artifact` caveat, never checked) is settled
by either gate for free, so add it to the gate.

## Not now

- Hooks over multi-channel streams (D6). New register row.
- Slices and positions on `run_mda`.
- `snap` with channels (`protocol="snap"` is display-only).
- A configurable channel group.
- Per-channel z offset or skip-frames (`ChannelSpec` has them, and nobody has
  asked).
