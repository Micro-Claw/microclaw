# design/93 — More than one channel in one acquisition

**Status:** **CLOSED 2026-12-13.** 93-P, 93a and 93b are merged (PRs #75–#77).
The batching evidence that only a triggered-illumination rig can give is R188.
Open rows from this notebook: R185, R186, R187, R188. Draft r2, 2026-12-11.
Coordinator of its own blocks (CLAUDE.md block workflow). Start commit `9c87c97`. r1 was reviewed by Codex at `5f32a44`.
Its fourteen findings are folded in below, and the bytecode claims they
depended on were rechecked with `javap`. D1 and D2 are operator decisions
(2026-12-11).

## Problem

A microscopist asks for "DAPI and GFP, a 20 µm stack, at these six positions".
Microclaw can't run that as one acquisition. Every acquisition tool takes **one**
channel, and `run_mda` takes none:

| Tool | Channel today | Where |
|---|---|---|
| `run_zstack`, `run_timelapse` | `channel: str` → `channels=[channel]` | `_build_acquisition_events`, `tools.py:4631` |
| `run_multiposition_acquisition`, `run_tile_acquisition`, `run_multiposition_with_autofocus`, `run_adaptive_survey` | `protocol_params.channel: str` (shared `_PROTOCOL_PARAMS_SCHEMA`) | `tools_schema.py:44`, validated in `_protocol_shape_kwargs` `tools.py:7813` |
| `run_mda` | none; the builder hard-codes `use_channels=False` | `_build_mda_settings`, `tools.py:12134` |

The workaround today is one call per channel, which gives one dataset per
channel per position and a full stack or movie on each channel before the next
starts. design/88 listed "typed channels … on the settings route" under *Not
now*, and this note takes up that row.

**Goal:** both tool families accept several channels when asked, written to
**one dataset per acquisition group** with a `channel` axis, with standalone
export intact. **One channel stays the common case** (operator, 2026-12-11).
A one-element `channels` list must behave exactly as `channel` does today: the
same events, plan, dose, disclosures, export and timing. Every test below has a
one-channel control.

## Engine facts (javap, 2026-12-11)

These were read from `AcqEngJ-0.39.4.jar` and `MMJ_.jar` (Micro-Manager
2.0.3-20260625, this laptop), and add to contracts 1 and 3 and design/89
fact 4.

1. **`Engine.isSequencable(List<Event> batch, Event next, int newSeqLength)`
   decides batching on far more than channel.** It covers config presets,
   where every differing setting must be `isPropertySequenceable` and within
   `getPropertySequenceMaxLength`; Z, XY and named stages; and exposure
   (`isExposureSequenceable`, max length). It compares deadlines only between
   different time indices. A plan-time model of all of that would be a second
   engine, and an incomplete one.
2. **All channels of one time point share a deadline.** `multi_d_acquisition_events`
   stamps `min_start_time` from the time index. Contract 1's predicate
   (`_refuse_sequenced_time_axis`, `_single_run_timing`, `tools.py:5453`)
   iterates over the time index only, so it cannot see pairs inside a time
   point. Whether those pairs batch is rig-dependent:
   - filter-wheel and state-device presets don't batch;
   - triggered, sequenceable illumination does.
3. **`ChannelSpec$Builder()` defaults:** `exposure = 10.0`, `doZStack = true`,
   `useChannel = true`, `color = Color.gray`, `zOffset = 0`,
   `skipFactorFrame = 0`, and empty strings for `channelGroup`, `config` and
   `camera`. **An MDA channel built without an explicit exposure runs at
   10 ms, silently.** Always set it.
4. **The MDA's slice/channel order is decided by `AcquisitionWrapperEngine`
   switching on `acqOrderMode`, which rewrites `slicesFirst`/`timeFirst`**
   (review finding 11). Builder defaults establish neither the GUI's setting
   nor the order that actually runs, and only a probe with Z enabled can.

## Decisions

**D1 — `channels: list[str]` replaces `channel`** (operator, 2026-12-11).

- **Where:** `run_zstack`, `run_timelapse` and `_PROTOCOL_PARAMS_SCHEMA`.
- **Exposure:** `exposure_ms` is one number for every channel, or a list the
  same length as `channels`.
- **Refused:** an empty list, duplicate presets, an exposure list without
  `channels`, a length mismatch, and non-finite or non-positive exposures.
- **Omitted:** `channels` omitted means no channel axis, as today.
  `exposure_ms` omitted keeps today's meaning, the current core exposure for
  every event, and the dispatched events must match that.
- **Out of scope:** the survey's deferred `acquire_on_hit.channel` and its
  search switch (`tools.py:10132`) stay scalar. That phase remains
  single-channel.
- **Recorded sessions:** they still say `channel`, and the exporter reads
  params verbatim (`tools.py:1022`). Translate `channel: x` to
  `channels: [x]` once, at the record boundary, which is cheaper than a
  refusal and is not a shim in live code.
- **Also update:** the nested-key hints (`tools.py:12937`), the protocol and
  export fixtures, the SMLM skill's call example (`skills/smlm/SKILL.md:263`),
  and `_check_acquisition_channel`'s refusal text. Its "once per channel"
  advice stays, but only for rigs whose channels don't come from MM's
  `Channel` group, which is what that refusal is about.

**D2 — The channel is the innermost axis by default, with one switch to
reverse it** (operator, 2026-12-11).

- **Default:** all channels at each plane, then all channels at each time
  point.
- **`channels_first: bool = false`:** gives a full stack per channel. The
  operator expects to choose this per experiment, so it is a first-class
  argument, not a buried option. It refuses with fewer than two channels or
  with no z axis.
- **Order strings:** compose them explicitly and never rely on pycro-manager's
  `"tpcz"` default.
  - Channel-innermost is `"tpzc"`, or `"ptzc"` on position-outer routes.
  - `channels_first` is `"tpcz"`, or `"ptcz"`.
- **MDA side:** `channels_first` maps to whichever `acqOrderMode` P2b shows
  actually produces a stack per channel. No ordering claim is made beyond
  what the order means. Consecutive channels can still differ through drift.

**D3 — One pure channel-shape helper, used live and by the exporter.** Six
sites build the `channel_group`/`channels`/`channel_exposures_ms` dict today:

- `_build_acquisition_events`;
- `_emit_acquisition` (`:345`);
- `_emit_multiposition` (`:776`, `:952`);
- `_emit_adaptive` (`:1907`, `:2026`).

One `_channel_shape(channels, exposure_ms, channels_first)` returns the
normalised channels, the per-channel exposures and the order. The emitters
`repr` its output. Shared kwargs are **not** sufficient for export by
themselves (finding 6): every emitted preflight, meaning exposure checks,
`set_exposure`, plan and disk sizing, must consume the same normalised
exposures and order as the live path.

**D4 — Plans, dose and the ledger use each image's own exposure** (findings
2 and 7).

- **Plan:** `plan_events` computes illuminated time as the sum of each event's
  `exposure`, falling back to `exposure_ms`, then to the core exposure.
- **Duration:** an exposure-only clock, `t = max(t, deadline) + exposure` per
  event in dispatch order. It is documented as excluding hardware overhead,
  and it keeps the bounded-repetition case.
- **Plan constructors to audit:** `plan_events`, `_plan_protocol_repetitions`
  (`:7873`), `_plan_with_hook_dose` (`:8674`),
  `_adaptive_timelapse_runtime_plan` (`:218`), fixed-position (`:9324`),
  survey (`:9842`), and both MDA planners (live and `_emit_mda`).
- **Supervision:** runtime and quiet-time supervision stay separate from dose.
- **Ledger:** `Reservation.commit_frame()` charges the scalar
  `plan.exposure_ms_per_frame` (`acquisition.py:87`, verified). Charging the
  maximum while reserving the sum would disagree with the plan.
  - **pycro-manager routes:** charge each saved image by its own
    `axes.channel` exposure (`tools.py:4808`).
  - **MDA:** accounts by increases in image count (`:12367`) and cannot tell
    which channels finished. For a partial run it charges the **largest**
    channel exposure per image, a conservative rule stated in the result.
  - **Hooks:** extra hook exposures (`hooks.py:172`) keep their own charge.
  - **Release:** on stop, release the unspent reservation by the same rule.

**D5 — Disclose that batching is possible; don't predict it** (finding 1).
r1 proposed a plan-time mirror of `isSequencable` (fact 1). It is dropped. With
two or more channels and a time point whose channels share a deadline, the
existing disclosure sink (`tools.py:3121`) says that the engine may batch
images, including the channels within one time point, and that Stop may be
delayed during a batch. At `interval_s == 0` with two or more channels, the
existing "one hardware-sequenced burst" clause becomes "**may** run as one
hardware-sequenced burst of N images" on rigs whose presets sequence. That is
true on both kinds of rig, whereas "is" is false on a filter wheel. A
one-channel run keeps today's wording exactly. The deadline
predicate stays where software must act between exposures (D6).

**D6 — v1 refuses `hook_strategy` and every `HOOK_CAPABILITY_ARGS` capability
when there are two or more channels, at each tool's entry and before any side
effect** (finding 4).

- **Why:** fact 2 means the deadline predicate cannot see the batches, and the
  existing hook strategies were written for one image per event position.
  - That is a v1 scope choice, not a claim that no hook could handle channels.
  - An observation-only hook is a plausible first extension (register row).
- **Before what:** the refusal runs before:
  - log setup, position marking and exposure writes;
  - for `run_tile_acquisition`, delegation, so an error result cannot fall
    through to its return-to-centre move (`tools.py:8385`).
- **Where:** covers the always-hooked `run_multiposition_with_autofocus`
  (`:8465`) and `run_adaptive_survey`.
- **What stays:**
  - one-channel calls and the existing capability-only refusals are unchanged;
  - `max_frames` needs no extra rule, because it is already bounded and
    already requires a hook (`:5522`).
- **`laser_slot`:** with two or more channels it refuses, because it
  pre-flights one EMU trigger line and identifies no preset.

**D7 — Every preset is validated before anything moves** (finding 3).

- **Today:** `_check_acquisition_channel` (`:3786`) checks the name allowlist
  and that channels come from the `Channel` group. It does not check that the
  preset **exists**, or that its effects are authorized the way `set_channel`'s
  executor authorizes them (`authorization.py:1892`, `:1913`).
- **Order today:** the position-outer route moves the stage before the child
  acquisition's checks (`tools.py:7907`).
- **v1 rule:** the outer tool validates the whole list once, before the first
  move. Each preset must exist, its effects must pass the same authorization
  `set_channel` applies, and a preset whose effects touch camera, ROI, binning
  or exposure **refuses**. Such a preset breaks the plan's single-geometry
  assumption, and the per-channel exposure belongs in `exposure_ms`. The
  emitted script applies the same acceptance rule.

**D8 — `run_mda` builds `ChannelSpec`s** (findings 5, 6, 11).

- **Settings:** settings gain `channels` and `exposure_ms` per D1.
  `run_mda` has no slices, so it omits `channels_first` and sets
  `acq_order_mode=0` explicitly when channels are enabled.
- **Specs:** each `ChannelSpec` gets `channelGroup`, `config` and an
  **explicit** `exposure` (fact 3). Colour stays at its default.
  With channels enabled, the runner skips the Core exposure write because
  P2a showed that Studio uses the spec exposures.
- **Bridge construction:**
  - Instances (`ChannelSpec$Builder`, `java.util.ArrayList`) go through the
    existing `JavaObject` constructor path (`controller.py:771`).
  - Any static access goes through `_new_static_java_class`.
  - The emitted MDA script declares these construction dependencies
    explicitly.
- **Planning:** consent and planning use the **builder read-back**, never the
  input. `_read_mda_settings` already reads the settings-level `channel_group`
  through `_MDA_SCALARS`. Extend it to read each spec's `config` and
  `channelGroup`, whichever accessor pyjavaz exposes.
- **Counts:** `n_frames` stays the time-point count. Planned images are
  `n_frames × len(channels)`, and that product drives progress, disk preflight
  and the plan.
- **Writer completion stays on the observed count.** `_mda_writer_complete`
  verifies that the images written are flushed (`:12169`). Putting the planned
  product there would strand a valid cancelled dataset. Completeness is
  checked separately: a successful run requires full (time, channel) coverage,
  and a readable short run reports `outcome: partial`.
- **Not now:** slices and positions on `run_mda` stay not-now, as in design/88.

**D9 — Cadence and rollover count images, not time points** (finding 9).

- **Cadence:** `_report_frame_spacing` (`:5806`) rejects a repeated time
  coordinate within a field, so every multi-channel movie would read as
  ambiguous. Report the cadence per channel, measured at a fixed channel.
- **Rollover:** the rollover disclosure (`:3087`) divides aggregate bytes by
  aggregate frames and applies one file bound. Compute crossings per dataset
  (the repeated-position route reserves per dataset, `:8226`). Express any
  suggested split in whole time points or planes, and label frame counts as
  *images*.

**D10 — The final preset is a read-back, not an assumption** (finding 12).
Microclaw restores nothing on exit (standing decision). The result reports
`final_channel` only from a post-run `get_current_config("Channel")`
read-back, alongside `last_planned_channel`. The two can differ after
sequencing, cancellation or engine cleanup, and P1/P2 measure whether they do.

**Measured (93-P):** they differ after a cancel, on both routes. P1 arm f
saved Cy5 last and read back DAPI. The post-camera hook saw a fourth event,
DAPI t1, and the CoreLog applied DAPI a fourth time, but that image was never
saved. So a cancelled run can expose one image it does not save. P2c also
saved Cy5 and read back DAPI. n=1 per route.

**Unchanged:** the channel source stays MM's `"Channel"` group. A rig without
one keeps the existing refusal and its one-call-per-channel advice.

## Probes (demo machine, before any runner codes on the bridge)

These are a committed `design/93-probes.py` with a bridge-shaped selftest,
shipped as a one-line `.ps1`. Outputs are not committed. Each arm reports
PASS, FAIL or **NOT EXERCISED** independently.

**P1, pycro-manager `Acquisition`, two channels.** Every arm correlates the
CoreLog's batch boundaries, `setConfig` and `loadPropertySequence` calls with
each saved image's `axes`, `Channel` metadata and exposure metadata.

- **a.** zero interval, equal exposure;
- **b.** zero interval, unequal exposure;
- **c.** positive interval, so channels share a deadline within a time point;
- **d.** a Z transition, channel-innermost versus `channels_first`;
- **e.** an XY transition between two positions;
- **f.** cancellation mid-run.

Each arm also records the entry and exit `Channel` read-back (D10). If the
demo's presets are not sequenceable, the batched arms are **NOT EXERCISED**
and owed to a rig with triggered illumination (M2). They are never inferred.

**P2, `run_mda` over the bridge.**

- **a.** Construct `ArrayList` and `ChannelSpec$Builder`, build, read back
  per-spec config and exposure, and run 2 channels × 3 frames with mixed
  exposures in each save mode. Record the actual axes. Confirm the
  per-channel exposure is honoured over `core.set_exposure`.
- **b.** With Z enabled, map each `acqOrderMode` to the order that actually
  runs (D2). P2a alone cannot settle this.
- **c.** Cancellation and a short run: observed count, coverage and the
  `partial` report (D8).
- **Controls:** take the entry and exit `Channel` read-back.

## Probe results (93-P, demo machine, 2026-12-12)

Four rounds were run, and three of them failed on the probe, not the product.
Round 4 (`0a2a085`) scored **P1: 57 PASS, 7 NOT EXERCISED** and **P2: 76
PASS**. Both restores read back the entry state, shutter included. The scores
come from `report.json`, the CoreLogs and the datasets.

- **P1 a–e:** 60 of 60 images carry the right `Axes.channel`, exposure and
  preset device properties. Every post-camera batch was one event, and no
  CoreLog shows a sequence start. The demo's presets change filter labels,
  which can't be sequenced, so every `batch` limb is **NOT EXERCISED**. That
  evidence is owed to a rig with triggered illumination. AcqEngJ's flat
  `Channel` tag is the *camera* channel (`Default`); the preset is in
  `Axes.channel`.
- **P2a:** `ArrayList`/`ChannelSpec$Builder` construct over the bridge, and
  each step reads back. Every save mode ran 2 channels × 3 frames, and the
  saved exposures were 13/27 ms, against a Core exposure seeded at 41 ms. So
  the per-channel exposure wins (fact 3). In 1 of 2 rounds, a
  `MULTIPAGE_TIFF` file was unreadable at freeze, for 0.55 s. That is why D8's
  writer check polls after freeze, and `_mda_writer_complete` already does.
  `SINGLEPLANE_TIFF_SERIES` keys in `metadata.txt` carry the `Default/`
  position folder.
- **P2b settles D2:** `acqOrderMode` 0 and 2 run channel-innermost, and 1 and 3
  run the whole stack per channel. That is 2 of 2 rounds, from the physical
  index order. Channel-innermost maps to 0, and `channels_first` maps to 1.
- **P2c:** a cancel after 1 image gives a readable 1-of-40 dataset, scored
  `partial` (D8).
- **`runAcquisitionWithSettings` replaces the operator's MDA dialog settings**
  (root, prefix, channels, frames, interval). This was seen in 2 of 2 rounds.
  It predates this note, because `run_mda` does it today: **R184**.
- **Never close an MDA datastore over the bridge.** With the MDA display open,
  `Datastore.close()` deadlocked MM 2.0.3's EDT (`DefaultDatastore.close` →
  `DisplayController.requestToClose` → `canCloseViewer` → `close`), and MM had
  to be restarted. The product doesn't do this.
- **Cancel through pycro-manager:** call `abort()`, *then* `mark_finished()`.
  `abort()` clears the event queue's terminator, so `await_completion` joins
  an event thread that never ends (design/24 A_10). It cost three rounds, and
  the first reading of it blamed the engine.
- After round 3 the shutter was found open. It is not attributed, because
  round 3's probe never read the shutter and its arm f had hung unrestored.
  Round 4 read the shutter closed at entry, after every arm and at restore.

## R184 probe (block 93b, demo machine, 2026-12-13)

`setAcquisitionSettings` cannot be null-guarded away and is not the deadlock
it resembles. In 2.0.3, `MMUIManager.getAcquisitionWindow()` builds the
dialog when the manager is constructed, so `mdaDialog_` is never null.
`updateGUIBlocking` is `invokeAndWait` from the bridge thread, which hangs
only if the EDT is busy (javap, `MMJ_.jar`).

`design/93-block93b-probe-r184.py` snapshot the settings and ran a 3-frame
MDA, which overwrote 5–6 fields, then restored and read back. It did this in
four states: dialog never opened or open, MDA viewer closed or open. **All 4
arms restored every field exactly**, including a two-spec channel list, n=1
each. The call returned in ≤ 0.016 s (one Windows clock tick), or 0.391 s
with the viewer open and the dialog never opened. The bridge answered after
every arm. The operator saw the original Count and Interval in the dialog
each time. That check had no before-restore control, so a dialog that never
repainted would also pass it. The measured fact is the engine read-back.

## Blocks

| Block | Scope | Acceptance |
|---|---|---|
| **93-P** | P1, P2 | demo machine, operator-run; findings folded into this note |
| **93a** | D1–D7, D9, D10 on the pycro-manager tools: helper, validation order, plans, ledger, disclosures, refusals, emitters, record translation, descriptions | Tests **exec** emitted scripts built from real session-record shapes (including a recorded `channel`) against bridge-shaped fakes, through refusal as well as dispatch. Also: ledger charges under mixed exposure, full and partial; hook/capability refusal parameterized over `HOOK_CAPABILITY_ARGS` × every tool, asserting no move or exposure write happened; refusal of a geometry-changing preset before the first move; a one-channel control for every assertion. Demo gate: a 2-channel z-stack at 2 positions, one dataset per acquisition group with a `channel` axis, exported script re-run. |
| **93b** | D8, D9, D10 on `run_mda`, and R184 after its probe | Demo gate: 2 channels × N frames with mixed exposure in each save mode; image count = product; consent names presets and exposures from read-back; a cancelled run reports `partial` with its dataset readable; exported script re-run. |

**93-P scope note:** the probes score correctness of channel switching and
bridge shapes, not cadence. Durations are recorded for the reader, and no limb
is scored on them, so the R157 control is not needed and is dropped.

### Run ledger

| Block | Branch | Start commit | PR | Status |
|---|---|---|---|---|
| 93-P | `design93/93p-probes` | `5590eb7` | #75 | **closed 2026-12-12**: 4 demo rounds; rounds 1–3 failed on 5 probe defects (channel scorer, multipage read at freeze, single-plane path, a `Datastore.close` fix that deadlocked MM, abort without terminator), round 4 passed; R184 opened |
| 93a | `design93/93a-channels` | `8402925` | #76 | **closed 2026-12-13**: 1 review revision (4 findings); demo gate passed on round 1, 21/21 limbs, no product or gate defects; R71 closed, R185 opened |
| 93b | `design93/93b-mda-channels` | `e6eeb46` | #77 | **closed 2026-12-13**: R184 probe 4/4 arms restored; 1 runner turn and 3 revisions (7 review findings, then R184, then the gate); demo gate passed on round 1, 36/36, with no product or gate defects; R184 closed, R186 and R187 opened |

93b is independent of 93a.

**93a's demo gate, measured 2026-12-13 (n=1 per arm):**
- Every saved image carried its own preset's filter labels and exposure.
- The default order was z outer, channel inner. `channels_first` gave one stack per channel.
- The ledger charged 240, 240, 78, 0 (refused) and 120 ms, the sum of per-image exposures.
- A two-channel timelapse at 1 s held 1.008–1.080 s per channel.
- `final_channel` agreed with Core in all four arms.
- The exported script replayed all 7 datasets image for image. A copy with one recorded preset effect added refused before writing anything.
- D5's "may batch" disclosure has no rig evidence: DemoCamera does not sequence, and the gate did not read the event sink.
- **R71** is closed. Opened in ImageJ, the session's TIFF stack showed 6 flat planes, with no named channels or composite, as `agent.py`'s caveat says. The model also told the user so unprompted.

**93b's demo gate, measured 2026-12-13 (n=1 per arm):**
- Two channels (Cy5 13 ms, DAPI 27 ms) × 4 time points gave 8 images in each save mode. Every image carried its own channel's exposure, and the (time, channel) coverage was full.
- The ledger charged 160 ms for each of those runs, 80 ms for the no-channel control, and 216 ms (8 × 27) for the cancelled run, under the stated largest-exposure rule.
- The cancelled run latched Stop at image 4, 1.17 s in. The engine drained to 8 images, ending on a complete pair, and the result reported `partial`. That is design/88's ~1 s abort lag.
- `final_channel` equalled `last_planned_channel` in every arm, including the cancelled one. 93-P had seen them differ after a cancel, so this is a second n=1, not a contradiction.
- The dialog read back unchanged after all five arms, each of which had overwritten `prefix` and `root`.
- The standalone replay rewrote M1–M4 image for image, restored the dialog, and stopped at M5's recorded refusal. A copy with one Cy5 effect altered refused before creating a dataset directory.
- The driven session made one `run_mda` call with exactly the asked arguments. Its consent named 10 images and 200 ms, and it completed with 10 images.

## Not now

- Hooks over multi-channel streams (D6). Register row; an observation-only
  hook first.
- Presets that change camera geometry or exposure (D7). Register row if
  anyone needs them.
- Slices and positions on `run_mda`.
- `snap` with channels, the survey's deferred `acquire_on_hit` channel, and a
  configurable channel group.
- Per-channel z offset or skip-frames.
