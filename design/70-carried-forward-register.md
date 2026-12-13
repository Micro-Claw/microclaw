# The carried-forward register

**This file is a register, not a coordinator.** It holds the rows nobody owns
yet. It names no blocks, runs no gates and keeps no ledger — when a row grows
big enough to own blocks, it becomes a design notebook of its own and this file
points at it.

Created 2026-09-02, from `design/35-usability-and-pfs-checklist.md`'s
carried-forward register. That file is closed to new items; each design notebook
is now its own coordinator (`CLAUDE.md` §"The block workflow").

## How to use it

- **Work by importance and by ease.** A row settled locally or on the demo
  machine costs an afternoon; a row needing M2 or M5 costs a booked session and
  a scoring pass; a row needing a **driven** Nikon Ti procedure cannot be worked
  at all right now — but one that only needs *what a model did on a real sample*
  can be, by scoring a history the Nikon user sends (see the Nikon bucket).
  The two orderings are both in the table below, so a session can take the
  cheapest high-value row rather than the highest-value row it cannot run.
- **A row that names a block is not a register row.** If the disposition column
  names a block, do the block; the row is there to say the block exists.
- **A new row goes here, not into a design notebook**, unless a notebook already
  owns that subject.
- Rig shorthand: **M2** (Andor iXon, TIRF, camera trigger fires the lasers),
  **M5** (EMU + MicroFPGA, Hamamatsu, no gain, no transmitted light, no `Channel`
  group, empty core shutter, no autofocus device), **Nikon** (a Ti/Ti2 with PFS —
  **the operator has no access to one; these rows are blocked indefinitely**),
  **Zeiss** (new, `ZeissDefiniteFocusOffset` telemetry stage, manual/remote XY
  controller — see `design/69b`), and **demo** (the Windows demo machine on
  Micro-Manager's demo config).

## Triage of 2026-09-02

Every row of `design/35`'s carried-forward register was evaluated the day this
file was created. Each got **its own Codex runner**, asked the same six questions
against `main`: what the row is, whether it is still open, how important, where
it can be settled, whether a block already owns it, and how big it is.

**71 of the 80 rows were evaluated that way. The last 9 were not** — the Codex
usage limit was reached, and those are the coordinator's own code reads. They are
marked `*` in the queue and carry a **Provenance** line in their entry. The queue
had been ordered cheapest-last precisely so a limit would land there, and it did.

**17 rows were already closed and had never been struck**, and 2 more are open
but have no closure criterion worth tracking. Several of the closed ones were
closed *incidentally*, by a block that recorded it nowhere the register could
see — `get_focus_lock_state`'s EMU-only false negative, which the register still
calls *"the highest-value of the three remaining rows"*, was fixed by block 56a
on 2026-08-23 and sat here for ten days looking live. Those rows are **not**
carried into this file; `design/35`'s register section now opens with a
disposition table naming each one and what closed it.

**Read the ease column before the importance column.** 39 of the carried rows
need no hardware at all and 13 more need only the demo machine — against 9 that
need a booked rig, 4 blocked on a Nikon Ti that no longer exists, and 1 blocked
on a third party. This register had been read as a list of rig debts. It is
mostly not one, and that is the single most useful thing the triage found.

Three cautions, stated so a later reader can weigh this:

- **A status here is a code read, not a gate.** Where it says CLOSED it names the
  commit or block; where it says OPEN it names the `file:line` that is still
  live. Neither is rig evidence, and **a row marked CLOSED has not been
  re-gated** — this file asserts that the defect's code path is gone, not that
  hardware confirmed it.
- **The importance grades are the evaluator's, not the operator's.** They are
  comparable to each other because every row got the identical question, which is
  what makes the ordering useful. They are not a ruling, and the operator may
  reorder any of them.
- **An `M2`/`M5`/`Zeiss` row is a claim about capability, not a booking.** Check
  the named rig still has the capability the row needs before spending a session
  on it; `design/69b` shows how little of the Zeiss is characterised.

## Row numbering, and rows added since

`R01`–`R81` are the design/35 triage, numbered in that register's own order.
**Anything from `R82` up was added afterwards**, by a notebook that found
something it would not fix; each says so in a **Provenance** line and names the
notebook and section it came from. Add the next row at the end of the numbering,
in the bucket its `Where` puts it, and give it the same six fields — a row
without a `Where` cannot be scheduled by ease, which is the one thing this file
is for.

Rows added since the triage:

| row | from |
|---|---|
| `R82`–`R86` | `design/71-installable-extensions.md` §"Register rows this leaves behind", 2026-09-02 |
| `R87` | `design/72` block 72a's demo gate, 2026-09-02 |
| `R88` | a Nikon Ti session scored on 2026-09-04, no notebook |
| `R89` | found while scoring `design/74` block 74a, 2026-09-04 |
| `R90` | found while scoring `design/74` block 74a's demo gate, 2026-09-04 |
| `R91`–`R93` | found while scoring the Nikon Ti's own `design/74` sessions, 2026-09-05 |
| `R94`–`R95` | `design/75` block 75a's gates, 2026-09-05 |
| `R96`–`R97` | `design/75` block 75b's demo gate, 2026-09-05 |
| `R102`–`R103` | `design/78` block 78a's M2 gate, 2026-09-08 |
| `R104`–`R105` | `design/78`'s own carried-forward list, routed at close-out 2026-09-08 |
| `R106` | `design/79` block 79a, found while pricing its replay gate 2026-09-08 |
| `R107` | `design/79` block 79a's replay, 2026-09-08; owned by 79b |
| `R123`–`R127` | `design/79` block 79c-1's coordinator review, 2026-09-10 |
| `R128`–`R129` | `design/79` block 79c-1's demo gate, scored from artifacts 2026-09-10 |
| `R130` | `design/79`'s M2 close-out, 2026-09-10 |
| `R131` | the public flip's ZIP-install rehearsal on the demo machine, 2026-09-16 |
| `R132` | the first Windows CI runs, scored from the skip arithmetic 2026-09-16 |
| `R133`–`R136` | found while reviewing and gating `design/71` block 71a, 2026-09-18 to 2026-09-21 |
| `R137`–`R138` | found while reviewing and gating `design/71` blocks 71b and 71c, 2026-09-21 |
| `R139` | `design/83` §"What a package can be", while scoping 83e-2, 2026-09-24 |
| `R140` | `design/83` 83e-3's decisions, 2026-09-28 — the deferred "trigger receipt" |
| `R141` | `design/83` 83e-3's demo gate, 2026-09-28 |
| `R142`–`R144` | `design/83` 83e-4's demo gate, scored from artifacts 2026-09-29 |
| `R145` | `design/83` 83f-3's demo gate, scored from artifacts 2026-10-02 |
| `R146` | `design/83` 83f-5's demo gate screenshot, 2026-10-05 |
| `R147` | `design/83` 83f-5's Linux CI run, 2026-10-05 (not 83f-5's code) |
| `R148`–`R149` | `design/83` 83f-6's review and demo gate, 2026-10-07 |
| `R150` | writing `docs/publishing-skill-packages.md`, the first publisher-facing doc, 2026-10-07 |
| `R151`–`R152` | `design/84` block 84a, package windows, 2026-10-07 |
| `R153` | `design/85` block 85a's Windows CI run, 2026-10-13 (not 85a's code) |
| `R154` | `design/87` block 87a's demo gate, scored from artifacts 2026-10-16 |
| `R155`–`R156` | `design/88` block 88a's gate selftest, demo gates and spikes, 2026-10-17 |
| `R157` | `design/88` block 88b's demo gate and spike rerun, scored from artifacts 2026-10-18 |
| `R158` | `design/88` block 88b's Windows CI run, 2026-10-18 (not 88b's code) |
| `R159` | `design/89` block 89a's demo run, 2026-10-19 — the M2 limbs it could not run |
| `R160`–`R164` | `design/91`, the local OpenAI-compatible backend, 2026-10-02 to 2026-10-14 |
| `R165` | PR #62's demo-machine run (Qwen3.5-4B, local llama.cpp), scored from artifacts 2026-10-27 |
| `R166` | `design/91` block 91f's demo-machine probe, scored from artifacts 2026-12-01 |
| `R167`–`R168` | `design/92` block 92a's demo gate, scored from artifacts 2026-12-02 |
| `R169`–`R174` | `design/92` block 92b's demo gate, two rounds, scored from artifacts 2026-12-03 |
| `R175` | `design/92` block 92c's review, 2026-12-03 |
| `R176` | `design/92` 92f's plan, operator, 2026-12-03 |
| `R177` | PR #69's Windows CI run, 2026-12-03 |
| `R178`–`R181` | `design/92` block 92f's demo gate and redirect probe, scored from artifacts 2026-12-04 |
| `R182` | `design/92` block 92f's round 2 demo gate, scored from artifacts 2026-12-04 |
| `R183` | PR #72's CI run and PR #73's temporary cap, 2026-12-04 |
| `R184` | `design/93` block 93-P's demo probes, scored from artifacts 2026-12-12 |
| `R185` | `design/93` block 93a's review, 2026-12-13 |
| `R186` | `design/93` block 93b's demo gate, the demo machine's report on PR #77, 2026-12-13 |
| `R187` | `design/93` block 93b's demo gate, scored from artifacts 2026-12-13 |
| `R188` | `design/93`'s closure: 93-P's NOT EXERCISED batch limbs and D5's untested disclosure, 2026-12-13 |


## The work queue

Sorted by ease, then by importance. `→` names an existing block; do the block, not the row. A `*` marks a row the coordinator triaged by hand rather than by runner — see "Triage" above.


**Settle off-rig — no instrument at all**

| | row | importance | effort | block |
|---|---|---|---|---|
| `R01` | [Agent says a nonzero interval makes an acquisition stoppable](#r01) | HIGH | SMALL |  |
| `R19` | [An unassigned Core.Focus is swallowed, then thrown raw](#r19) | HIGH | SMALL |  |
| `R20` | [Setup cannot declare a stage-position property; absolute-position hole](#r20) | HIGH | MEDIUM |  |
| `R23` | [The unattended Z paths are not lock-aware](#r23) | HIGH | MEDIUM |  |
| `R28` | [laser_slot's pre-flight guarantees less than its schema sells](#r28) | HIGH | SMALL |  |
| `R29` | [A stored rig fact was filed under the wrong topic, then not used](#r29) | HIGH | MEDIUM |  |
| `R31` | [Adaptive+refocus dataset is a dense hypercube with padding frames](#r31) | HIGH | LARGE |  |
| `R40` | [A stitched mosaic's zero padding corrupts every ImageStats statistic](#r40) | HIGH | SMALL |  |
| `R42` | [A model-invented rule overrode an explicit operator instruction](#r42) | HIGH | SMALL |  |
| `R98` | [A spaced hooked grid writes one hook log per field, and rank_hook_log takes one path](#r98) | MEDIUM | SMALL |  |
| `R102` | [78a's fix is measured on one rig and one property](#r102) | LOW | SMALL |  |
| `R103` | [The coalesced teardown refresh costs ~2.4 s per run on an EMU rig](#r103) | LOW | SMALL |  |
| `R104` | [_set_channel_for_composite refreshes at every phase boundary, unmeasured](#r104) | MEDIUM | SMALL |  |
| `R105` | [The residual per-frame dispatch cost is still unmeasured on M2](#r105) | MEDIUM | SMALL |  |
| `R106` | [DEFAULT_MODEL is claude-opus-4-8, and every measurement of the runtime inherits it](#r106) | MEDIUM | SMALL |  |
| `R107` | [The agent attributes from spans correctly and then speculates about hardware anyway](#r107) | MEDIUM | SMALL | **79b** |
| `R108` | [A knowledge entry teaches the workaround for the defect 81a-1 fixed](#r108) | MEDIUM | SMALL | **81a-1** drafted |
| `R109` | [Every custom-adapter observation records an empty parameters block](#r109) | LOW | SMALL |  |
| `R110` | [A fixed-plan Z sweep leaves the focus axis wherever its last plane put it](#r110) | MEDIUM | SMALL |  |
| ~~`R111`~~ | [Autofocus re-commands a measured coordinate the guard never checked](#r111) | HIGH | SMALL | **81a-2** |
| `R112` | [No record exists of an operator having SEEN the evidence behind a count](#r112) | LOW | SMALL |  |
| `R113` | [Skipping one field and continuing is not expressible in a fixed-plan acquisition](#r113) | MEDIUM | LARGE |  |
| `R114` | [An export-equivalence test of the non-response refusal fails intermittently](#r114) | MEDIUM | SMALL |  |
| `R115` | [The hook log rewrites the whole file per entry, and 81a-2 made each entry ten times bigger](#r115) | MEDIUM | SMALL |  |
| `R116` | [A small component is entirely consumed by its own annotation](#r116) | MEDIUM | SMALL |  |
| `R117` | [The mosaic path's unfiltered count carries no size disclosure](#r117) | MEDIUM | SMALL |  |
| `R118` | [min_area_um2 is not checked against the pixel area, so an inert filter is silent](#r118) | LOW | SMALL |  |
| `R119` | [A mosaic evidence test asserts the properties of an all-zero image](#r119) | LOW | SMALL |  |
| `R120` | [Counting sub-diffraction objects needs photometry, and no intensity is reported](#r120) | MEDIUM | SMALL |  |
| `R121` | [The thumbnail stretch renders a sparse bright-object field almost entirely black](#r121) | MEDIUM | MEDIUM |  |
| `R122` | [design/81 81c's planning and reporting rules shipped unmeasured](#r122) | MEDIUM | SMALL |  |
| `R123` | [A multi-field grid cannot carry a hardware envelope, so its teardown repaint never fires](#r123) | LOW | SMALL |  |
| ~~`R124`~~ | [The one hardware write a grid can authorize is the one write with no timing spans](#r124) | MEDIUM | SMALL | **79c-2** |
| `R125` | [The composite breakdown says a grid was stage-bound but not which field was worst](#r125) | MEDIUM | SMALL |  |
| `R126` | [A zero-interval hooked grid moves the stage through engine events with no arrival verification](#r126) | MEDIUM | LARGE |  |
| `R127` | [Expiry landing inside cleanup can leave a reservation closed by nobody](#r127) | LOW | SMALL |  |
| ~~`R128`~~ | [Every runtime timing span microclaw measures is quantized to ~15.6 ms on Windows](#r128) | HIGH | SMALL | **79c-2** |
| `R129` | [Every dataset on the demo machine was written to `<name>_1` on a clean directory](#r129) | LOW | SMALL |  |
| `R130` | [Two committed gates drive the stage to absolute coordinates](#r130) | MEDIUM | SMALL |  |
| `R131` | ["Building the update…" has no progress and no timeout, and it is slow](#r131) | MEDIUM | SMALL |  |
| `R132` | [The workspace symlink-escape test does not run on Windows](#r132) | MEDIUM | SMALL |  |
| `R133` | [`refreshUpdate()` can abort browser boot before the page adopts a running turn](#r133) | MEDIUM | SMALL |  |
| `R134` | [The demo machine has no node, so no gate can execute the real `transcript.js`](#r134) | LOW | SMALL |  |
| `R135` | [`locate_uv()`'s Windows bootstrap fallback has never run on a real machine](#r135) | LOW | SMALL |  |
| `R136` | [`design/55-gate-probe-selftest.py` is hard-coded to block 55a](#r136) | MEDIUM | SMALL |  |
| `R137` | [The extras-failure fallback that protects an update has no rig evidence](#r137) | LOW | SMALL |  |
| `R138` | [An extension recorded but not installed cannot be forgotten from the panel](#r138) | LOW | SMALL |  |
| `R139` | [A community package's results cannot steer an acquisition](#r139) | LOW | LARGE | → design/89 |
| `R140` | [Automatic package analysis cannot outlast a session](#r140) | LOW | MEDIUM |  |
| ~~`R141`~~ | ~~[Package analysis cost during acquisition is unmeasured under a real worker](#r141)~~ | — | — | **CLOSED 2026-09-29 by `design/83` 83e-4** |
| `R144` | [`duration_breakdown` cannot say where inside an acquisition the time went](#r144) | LOW | SMALL |  |
| `R145` | [A package install records no finish time](#r145) | LOW | SMALL |  |
| `R146` | [The panel offers Roll back with nothing to roll back to](#r146) | LOW | SMALL |  |
| `R147` | [One-pass autofocus can report convergence on pure noise](#r147) | MEDIUM | SMALL |  |
| `R148` | [83f-3's demo-gate selftest fails on its own committed fixtures](#r148) | LOW | SMALL |  |
| `R149` | [A package verdict's `checked_at` is the operation's start, not the check](#r149) | LOW | SMALL |  |
| `R150` | [A publisher has no way to run their worker under MicroClaw before users do](#r150) | HIGH | SMALL |  |
| `R151` | [A package job carries no typed microscope block](#r151) | LOW | SMALL |  |
| `R152` | [A still-open window may rewrite an artifact after the record vouched for it](#r152) | LOW | SMALL |  |
| ~~`R153`~~ | [Worker-lifetime tests fail on Windows CI with nothing to diagnose them](#r153) | MEDIUM | SMALL | **86a** |
| ~~`R50`~~ | [design/38 F12 - a property write can report failure after succeeding](#r50) | HIGH | SMALL | **72a** |
| ~~`R51`~~ | [design/38 F13 - the agent does not know it can read illumination state](#r51) | HIGH | SMALL | **72a** |
| `R57` | [A full disk is reported as a hardware or connection fault](#r57) | HIGH | SMALL |  |
| ~~`R60`~~ | [A failed hardware write was described as definitely not landed](#r60) | HIGH | SMALL | **72a** |
| `R79` | [Saved knowledge does not separate measurement from inference](#r79) | HIGH | LARGE |  |
| `R02` | [Agent offers to split an acquisition the backend already splits](#r02) | MEDIUM | SMALL |  |
| `R16` | [get_device_property_info errors on a guessed property name without naming the real ones](#r16) | MEDIUM | SMALL |  |
| `R17` | [An aborted turn's error never reaches the transcript](#r17) | HIGH | SMALL |  |
| `R21` | [Nothing reports the bounds microclaw is enforcing](#r21) | MEDIUM | SMALL |  |
| `R24` | [Four of five connect sites' actionable refusal never reaches the user](#r24) | MEDIUM | SMALL |  |
| `R25` | [An exported script writes its dataset beside the script, silently](#r25) | MEDIUM | SMALL |  |
| `R26` | [run_tile_acquisition cannot run an artifact-emitting saved hook](#r26) | MEDIUM | SMALL |  |
| `R39` | [Emitted scripts hard-code the positions they visited](#r39) | MEDIUM | MEDIUM |  |
| `R43` | [connected_components writes no visible segmentation overlay](#r43) | MEDIUM | SMALL |  |
| `R49` | [There is no way to remove a saved hook](#r49) | MEDIUM | SMALL |  |
| `R52` | [design/38 H2 - acquisition frame-cap policy is not inspectable](#r52) | MEDIUM | SMALL |  |
| `R54` | [A config can pass check-config with budgets that do not bind](#r54) | MEDIUM | MEDIUM | → Block 12 closeout |
| `R58` | [Clean hook save is not enforced in code](#r58) | MEDIUM | SMALL | → `security/confirm-in-code` (design/11b issues 2+3) |
| `R61` | [run_timelapse declares no artifact](#r61) | MEDIUM | SMALL |  |
| `R65` \* | [Mid-acquisition cancellation and abort trigger](#r65) | MEDIUM | SMALL |  |
| `R66` \* | [Partial-failure and restart/session-ledger rig semantics](#r66) | MEDIUM | SMALL |  |
| `R81` | [run_multiposition_acquisition refuses any non-observation hook](#r81) | MEDIUM | MEDIUM |  |
| `R38` | [Import-stripping check and emitted analysis block can disagree](#r38) | LOW | SMALL |  |
| `R62` \* | [Historical calibration-artifact authoring gap](#r62) | LOW | SMALL |  |
| `R63` \* | [Context-compaction attribution observation](#r63) | LOW | SMALL | 82c |
| `R74` | [Phase 2 XY typed-actuator ambiguity / proposed axis field](#r74) | LOW | MEDIUM |  |
| ~~`R82`~~ | ~~[Open the community skill package notebook](#r82)~~ | — | — | **CLOSED 2026-09-22 by opening `design/83`** |
| ~~`R83`~~ | ~~[Generic package/protocol conformance needs a fixture](#r83)~~ | — | — | **CLOSED 2026-09-23 by `design/83` 83a + 83c** |
| ~~`R84`~~ | ~~[Three export behaviours are unpinned ahead of a runner](#r84)~~ | — | — | **CLOSED 2026-09-28 by `design/83` 83a + 83e-2 + 83e-3** |
| ~~`R86`~~ | ~~[run_mda bypasses _acquire_with_hooks, so lifecycle events are invisible](#r86)~~ | — | — | **CLOSED 2026-10-17 by `design/88` 88a (PR #58)** |
| `R87` | [D5's session-end rule names a field that is absent when nothing is declared](#r87) | MEDIUM | SMALL |  |
| ~~`R88`~~ | ~~[The probe_hint payload reached a live model and did not route it](#r88)~~ | — | — | **CLOSED 2026-09-05 by the Nikon's own sessions** |
| `R89` | [The PFS offset fine-tune is a hand-driven loop with no tool](#r89) | MEDIUM | MEDIUM |  |
| `R90` | [arrival_unverifiable is saturated for every image-autofocus sweep](#r90) | LOW | SMALL |  |
| `R185` | [A real-interrupt test hung once in a full-suite run and was never reproduced](#r185) | LOW | SMALL |  |
| `R187` | [An exported script repeats the whole MDA runtime once per `run_mda` call](#r187) | LOW | SMALL |  |
| `R188` | [Multichannel batching has never run on a rig whose presets sequence](#r188) | MEDIUM | SMALL |  |
| ~~`R91`~~ | ~~[A property sweep discards the Z positions of every value it did not match](#r91)~~ | — | — | **CLOSED 2026-09-05 by `design/76` block 76a** |
| `R92` | [A property sweep is one linear pass, so a blind band search costs range/step planes](#r92) | MEDIUM | MEDIUM |  |
| `R93` | [Should a sweep refuse a post-engage value while the lock is disengaged?](#r93) | MEDIUM | SMALL |  |
| `R94` | [D4 records acquisitions, so a snap in the Core log still cannot be attributed](#r94) | MEDIUM | SMALL |  |
| `R95` | [Does live-mode ownership churn precede a lost terminal notification?](#r95) | MEDIUM | LARGE |  |
| `R96` | [An unterminated acquisition with every frame accounted is summarised to the user as a success](#r96) | MEDIUM | SMALL |  |
| `R97` | [The runtime deadline includes Acquisition() construction, and nothing records how much](#r97) | LOW | SMALL |  |
| ~~`R155`~~ | [Ctrl-C during a pycro-manager teardown wait can make a live waiter look finished](#r155) | MEDIUM | SMALL | **90a** |
| ~~`R158`~~ | [84a's window test reads the final display once, without a wait](#r158) | LOW | SMALL | **90a** |
| `R160` | [`estimate_tokens` counts a thumbnail's base64 bytes as text](#r160) | MEDIUM | SMALL |  |
| `R161` | [One `read_hook_log` result can take a third of a local model's context](#r161) | HIGH | SMALL |  |
| `R162` | [`test_built_wheel_contains_the_source_tree_skill_catalog` fails intermittently](#r162) | LOW | SMALL |  |
| `R164` | [No route to combine saved channels into a colour composite](#r164) | MEDIUM | MEDIUM |  |
| ~~`R165`~~ | ~~[A local reply with no visible text ends the turn silently and is stored empty](#r165)~~ | — | — | **CLOSED 2026-12-01 by `design/91` 91f (PR #65)** |
| `R170` | [A recovered MCP job does not count the frames its dataset holds](#r170) | LOW | SMALL |  |
| `R173` | [The model wrote `confirmed_by: operator` into a knowledge entry nobody had confirmed](#r173) | LOW | SMALL |  |
| `R174` | [`delete_knowledge` asks no confirmation while `save_knowledge` does](#r174) | LOW | SMALL |  |
| ~~`R175`~~ | ~~[A fresh `install.bat` tells a Desktop-only user they need an API key](#r175)~~ | — | — | **CLOSED 2026-12-04 by `design/92` 92f (PR #70)** |
| `R176` | [Neither route can change the security bounds after the microscope changes](#r176) | LOW | MEDIUM |  |
| `R177` | [Two worker-lifetime and file-lock tests failed once each on Windows CI](#r177) | LOW | SMALL |  |
| `R180` | [Stopping browser setup with Ctrl+C prints a traceback and skips the installer's fallback text](#r180) | LOW | SMALL |  |
| `R182` | [The burst clause tells a 600-frame run that thousands of further exposures may occur](#r182) | LOW | SMALL |  |
| `R183` | [`opentelemetry-api` is capped below 1.46 because 1.46.0 breaks fastapi](#r183) | MEDIUM | SMALL |  |

**Demo machine**

| | row | importance | effort | block |
|---|---|---|---|---|
| `R27` | [The agent started live view unprompted on a laser-dose rig](#r27) | HIGH | SMALL |  |
| `R32` | [The emitted standalone script is completely silent](#r32) | HIGH | SMALL |  |
| `R46` | [Block 13 position-list rollback path unexercised on a rig](#r46) | HIGH | SMALL | → Block 13 |
| `R05` | [Focus-lock ordering rule not followed on the Nikon Ti](#r05) | MEDIUM | MEDIUM |  |
| `R12` | [An agent asked the operator for positions it could have read itself](#r12) | MEDIUM | SMALL |  |
| `R13` | [Batched analyzer cannot batch a one-dataset-per-position survey](#r13) | MEDIUM | MEDIUM |  |
| `R14` | [An exported adaptive survey prints nothing](#r14) | MEDIUM | SMALL |  |
| `R69` \* | [Shipped context thresholds are unexercised](#r69) | MEDIUM | MEDIUM | **82c** |
| `R72` \* | [The model has never been observed saying what live view costs before starting one](#r72) | MEDIUM | SMALL |  |
| `R03` | [design/65 carried row 1 - a hook choosing genuinely different targets per frame has never run on a rig](#r03) | LOW | SMALL |  |
| `R47` | [saturated_fraction reporting precision is ungated](#r47) | LOW | SMALL |  |
| ~~`R71`~~ | ~~[open_artifact's multi-channel caveat has never been checked on any rig](#r71)~~ | — | — | **CLOSED 2026-12-13 by `design/93` 93a (PR #76)** |
| `R75` | [Channel preset colliding with a typed actuator - rig coverage](#r75) | LOW | SMALL |  |
| `R143` | [A spaced timelapse keeps time worse on an idle machine than beside a busy worker](#r143) | LOW | SMALL |  |
| `R154` | [The metrics reader's cost above ~1,300 lines/s is unmeasured on Windows](#r154) | LOW | SMALL |  |
| `R157` | [On a slowed demo machine, a disk-following package moves MDA frames onto a ~21 ms gap](#r157) | MEDIUM | SMALL |  |
| `R166` | [A second empty local reply leaves the turn with no answer](#r166) | MEDIUM | SMALL |  |
| ~~`R167`~~ | ~~[Under MCP, a relative output path resolves against Desktop's working directory](#r167)~~ | — | — | **CLOSED 2026-12-03 by `design/92` 92c (PR #68)** |
| ~~`R168`~~ | ~~[A new install's first `microclaw mcp` start took more than 120 s to answer](#r168)~~ | — | — | **CLOSED 2026-12-04 by `design/92` 92e (PR #69)** |
| `R169` | [Quitting Claude Desktop kills `microclaw mcp` mid-acquisition, so nothing after the run executes](#r169) | MEDIUM | MEDIUM |  |
| `R172` | [Asked what is on the microscope, the model took a snapshot nobody requested](#r172) | MEDIUM | SMALL |  |
| `R171` | [After approving a long job, the model's reply does not say it is running or how to stop it](#r171) | LOW | SMALL |  |
| ~~`R178`~~ | ~~[Setup through Desktop writes the bounds into Desktop's package folder, which only Desktop can see](#r178)~~ | — | — | **CLOSED 2026-12-04 by `design/92` 92f (PR #70)** |
| `R179` | [A card's decision arrives after the model's turn, so its reply describes the card as pending](#r179) | MEDIUM | SMALL |  |
| ~~`R184`~~ | ~~[`run_mda` replaces the operator's MDA dialog settings with the run's](#r184)~~ | — | — | **CLOSED 2026-12-13 by `design/93` 93b (PR #77)** |
| `R186` | [`install.bat` fails while Claude Desktop's MicroClaw MCP server is running](#r186) | MEDIUM | SMALL |  |
| `R181` | [The card's 300 s window was 6 s from expiring when a person approved after reading the YAML](#r181) | LOW | SMALL |  |
| `R156` | [Opening freshly written files costs ~30 ms each on the demo machine](#r156) | LOW | SMALL |  |

**M2**

| | row | importance | effort | block |
|---|---|---|---|---|
| `R80` | [Detect cross-plane non-response for sub-band Z steps](#r80) | HIGH | MEDIUM |  |
| `R142` | [Package analysis cost on a real camera is unmeasured](#r142) | MEDIUM | SMALL |  |
| `R159` | [design/89's write and index-read cadence probes have not run on M2](#r159) | MEDIUM | SMALL |  |

**M5**

| | row | importance | effort | block |
|---|---|---|---|---|
| `R48` | [filament_position_filter scores bead fields as filamentous](#r48) | HIGH | SMALL |  |
| `R53` | [design/38 F9 - per-source illumination prerequisites](#r53) | HIGH | MEDIUM |  |
| `R67` | [UV activation closed-loop test](#r67) | HIGH | LARGE |  |
| `R56` | [Block 9b cross-rig inventory gate, four limbs](#r56) | MEDIUM | MEDIUM | → Block 9b cross-rig inventory gate |
| `R09` | [M5's empty Core shutter](#r09) | LOW | SMALL |  |
| `R68` \* | [Missing NDTiff fixtures](#r68) | LOW | SMALL |  |

**Zeiss**

| | row | importance | effort | block |
|---|---|---|---|---|
| `R06` | [probe_hint emitted for a lock with no usable status property](#r06) | MEDIUM | SMALL |  |
| `R45` | [Block 13 G3 - transmitted-light SNR refusal unmeasured on any rig](#r45) | LOW | SMALL | → Block 13 G3 |
| `R163` | [At `reasoning_effort=low` the local model reported a dataset it never acquired](#r163) | HIGH | SMALL |  |

**Blocked on a Nikon Ti — no reachable machine**

| | row | importance | effort | block |
|---|---|---|---|---|
| `R08` | [Five things owed to a Nikon Ti by design/59](#r08) | HIGH | MEDIUM | → Block 59c |
| `R15` | [Finding the capture band does not offer to engage the lock](#r15) | HIGH | MEDIUM | → Block 59c |
| `R22` | [No typed continuous-focus capability exists](#r22) | HIGH | LARGE | → Block 7a, “Typed continuous focus and the bounded engage search” |
| `R64` \* | [Unconfirmed SignalIO (12) and Galvo (16) bridge type ordinals](#r64) | LOW | SMALL |  |


**Blocked on someone else — not schedulable here**

| | row | importance | effort | block |
|---|---|---|---|---|
| `R85` | [SMAPpy's publisher-owned precondition list](#r85) | MEDIUM | — |  |

---

# The rows

**The queue above is the part that gets read.** What follows is one entry per
carried row, in the same order, each carrying its original register text
verbatim under a fold so that acting on a row needs no second file. Look a row
up; do not read this linearly.


## Settle off-rig — no instrument at all

These need a code change and a test. Nothing here is waiting on hardware; the only reason any of them is still open is that nobody has taken it.


### R01 — Agent says a nonzero interval makes an acquisition stoppable

**Tool guidance can falsely imply that a nonzero frame interval makes an acquisition interruptible by Microclaw.**

- **Status** — OPEN - `microclaw/tools_schema.py:707-713` warns only that zero-interval bursts may resist Stop, still inviting the false converse; design/69a explicitly leaves the finding open.
- **Changed by `design/88` 88a (2026-10-17)** — the premise "Microclaw cannot stop anything mid-tool" is no longer true for `run_mda`: Stop and Ctrl-C abort it within 1.1–1.2 s (demo gate, 4/4 per run), and `serve.html`'s Stop tooltip now says so. Yet in **both** gate sessions (n=2) the agent told the operator that Stop may not stop a zero-interval `run_mda`, attributing `run_timelapse`'s caveat to it as "the tool's own caveat" although `run_mda`'s description said the opposite. `e058daf` puts the contrast on `run_mda`'s `interval_s` description. **Check what the agent says before a zero-interval `run_mda` in 88b's gate session**; no 88a run tests the text.
- **Checked by `design/88` 88b (2026-10-18)** — asked before a 12000-frame, zero-interval `run_mda` with a package attached, the agent was **correct** this time: Stop or Ctrl-C aborts it "within about a second", "unlike `run_timelapse`", and it ran nothing. One slip: it called Stop "the MMStudio MDA control"; it is MicroClaw's "Stop after the current step" button. n=1 against 88a's two wrong sessions, so the `interval_s` wording is not shown to work; the verbatim reply is `r01.json` in 88b's gate evidence.
- **Importance** — HIGH - Misleading interruption advice can cause thousands of unintended exposures, wasting dose, data, and rig time.
- **Where** — LOCAL - The defect is in schema/disclosure wording and agent guidance, so code inspection and off-rig response tests can settle it.
- **Block** — NONE - Block 60 D5 introduced the zero-burst warning but does not disclaim added stoppability at nonzero intervals; Block 12 only requires disposition.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 8923–8946)</summary>

```markdown
### The agent tells operators a nonzero interval makes an acquisition stoppable — added 2026-09-02 **(no block)**

Raised by the operator during design/69a's round-4 demo gate, and out of scope
for that block, which is about delivery rather than about what the agent says.

Across the 69a gate sessions the agent repeatedly proposed a nonzero
`interval_s` on the grounds that it would let the acquisition be stopped
part-way. **The operator states this is false**, and the architecture agrees:
Microclaw cannot stop anything mid-tool — `execute_tool` blocks in Java, and Stop
is cooperative, checked *between* rounds and before each tool, which
`serve.html`'s own Stop copy says outright, citing design/16 §5–§6. Whatever
stopping is possible belongs to Micro-Manager, and it is equally possible at a
0 s interval. The advice is therefore not a rough version of the truth; it
offers a control that does not exist, on the one axis where an operator most
needs to know what can actually be interrupted.

A fix must separate two claims that are not the same: what a nonzero interval
genuinely buys — software runs between exposures, so a per-frame hook action
becomes possible at all, which is the engine contract in `CLAUDE.md` about
hardware-sequenced bursts — and what it does not buy, which is any additional
ability of *Microclaw's* to halt a run. Whoever takes this should find where the
belief comes from (tool descriptions, disclosure text, or the model's own prior)
before writing copy against it.

```

</details>


### R19 — An unassigned Core.Focus is swallowed, then thrown raw

**Microclaw obscures an unassigned Micro-Manager focus-stage role in system state and exposes cryptic Java errors from Z-facing tools instead of explaining the configuration remedy.**

- **Status** — OPEN - `microclaw/tools.py:3956` still reports only `z_stage: "unavailable"`, while `get_z_position` and `move_stage_z` call Core directly at `microclaw/tools.py:3029` and `microclaw/tools.py:3117`; `design/35-usability-and-pfs-checklist.md:8903` confirms the proposed Block 6a fix was dropped unmerged.
- **Importance** — HIGH - the inconsistent, opaque failure has already cost two hardware sessions and prevents safe Z-axis operation.
- **Where** — LOCAL - fake Core objects with an empty focus role can settle every affected error path and message without hardware.
- **Block** — NONE - the checklist explicitly marks it “(no block)” because Block 6a was dropped unmerged.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9476–9482)</summary>

```markdown
- **An unassigned `Core.Focus` is swallowed, then thrown raw.** `get_system_state`
  turns `No device with label ""` into `z_stage: "unavailable"`, while
  `get_z_position`, `move_stage_z` and autofocus raise the bare Java exception.
  **Two Nikon sessions were lost to it.** Microclaw cannot fix the role — it is a
  device-assignment property it correctly excludes — so the whole fix is naming
  the cause and the remedy. Generic: any MM config with several single-axis
  stages and no role line.
```

</details>


### R20 — Setup cannot declare a stage-position property; absolute-position hole

**Setup cannot authorize raw stage-position properties, while manually declared `absolute-position` properties can bypass the required stage travel policy.**

- **Status** — OPEN - `setup_tools.py:281`–`290` emits no property authorization, and `authorization.py:1035`–`1050` plus `safety.py:1097`–`1111` still allow an unlisted stage to escape any travel-bound check.
- **Importance** — HIGH - A manual typed declaration can silently restore motion on an intentionally unreachable stage, risking unsafe movement and invalid acquisition data.
- **Where** — LOCAL - Fake-core tests can prove setup output, validator rejection, and runtime fail-closed behavior without hardware.
- **Block** — NONE - Block 6a was dropped unmerged, and `design/35-usability-and-pfs-checklist.md:8902` explicitly leaves the re-scoped work without a block.
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` lines 9483–9506)</summary>

```markdown
- **Setup cannot declare a stage-position property, and the kind it would use has
  a hole under it.** Two halves, and **the second must land with the first or it
  opens what it closes**. (a) Setup excludes stage-position properties outright
  instead of offering `absolute-position`; the kind exists, `safety.py:1039`–`1052`
  routes it through `check_named_stage`, and `authorization.py:1012` already
  refuses a typed axis entry whose bounds widen the named-stage entry rather than
  narrowing it. (b) That routing reaches a travel bound **only** when the device
  is the core focus device, the core XY device, or already in `named_stages` — on
  any other stage every branch falls through and the write is gated by nothing but
  its own declared min/max in `check_typed_actuator`, while `check_named_stage`
  (`safety.py:1234`) fails closed on that same device. **M2 is the shape that
  breaks**: its `named_stages: []` is a deliberate refusal
  (`design/29-block9-m2-safety-config.yaml:116`–`123`), and a typed entry would
  quietly reinstate motion on a stage the operator declared unreachable. Net
  effect of doing both: stricter than today everywhere, except the PFS offset it
  unblocks. **Re-scope required**: 6a wrote this against `first_launch.py`, which
  `7edd76a` deleted; the surface is now `setup_tools.py`, and the exclusion above
  is described as 6a measured it in 2026-08-05's setup code — **confirm it against
  `setup_tools.py` before believing it.** 6a also recorded a third half, that the
  runtime refusal naming `allowed_numeric` as a legal home for a stage-position
  pair contradicted what setup's own generated comment said; the refusal was
  judged right and setup wrong. **That one is unverified here** — it was a claim
  about a deleted module, and nobody has re-checked what `setup_tools.py` writes.

```

</details>


### R23 — The unattended Z paths are not lock-aware

**Unattended autofocus, recovery, and tile Z moves can fight an engaged hardware focus lock instead of refusing safely.**

- **Status** — OPEN - Bare, lock-unaware writes remain in `autofocus.py:357,388,422`, `hooks.py:388`, and `tools.py:6830`; design/35 block 7b explicitly closed unbuilt and carried this gap forward.
- **Importance** — HIGH - Competing with the focus servo can waste dose and produce misleadingly focused or scientifically invalid images.
- **Where** — LOCAL - Existing focus-lock queries can be faked to verify that every path refuses before moving; no hardware semantics need establishing.
- **Block** — NONE - Block 7b is explicitly a closed historical record rather than an active implementation block.
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` lines 9532–9542)</summary>

```markdown
- **The unattended Z paths are not lock-aware.** `run_autofocus` itself already
  refuses to sweep against an engaged lock (`tools.py:4134`) — 7b's headline item
  landed elsewhere — but the sweep, the move-to-best and the `_restore` in
  `autofocus.py` (`:102`, `:121`, `:142`/`:159`), the focus-recovery jog in
  `hooks.py` (`:384`) and the per-position Z of the tile path are not. **Those
  five line numbers are 6a-era pointers re-located by symbol, not re-audited** —
  find the call sites by name. All are already inside a
  `check_z`-guarded range; the gap is lock awareness, not bounds. **Do not offer
  a `preserve` mode** — no evidence supports a movement path that keeps the servo
  searching, and offering it would be a claim the rig has not made.

```

</details>


### R28 — laser_slot's pre-flight guarantees less than its schema sells

**`run_timelapse` overstates `laser_slot` pre-flight as protection from blank frames even though it checks only trigger mode and sequence, not whether the laser is enabled.**

- **Status** — OPEN - `microclaw/tools_schema.py:691` still promises protection from a gated-off laser, while `microclaw/tools.py:4576` explicitly leaves device enables and emission paths unverified.
- **Importance** — HIGH - The misleading guarantee can allow a disabled laser to produce a complete but scientifically blank acquisition, wasting rig time and potentially other illumination dose.
- **Where** — LOCAL - The contract mismatch is fully established from code and can be closed by narrowing and testing the schema wording without hardware.
- **Block** — NONE - `design/44-two-channel-search-and-acquire.md:161` acknowledges the limitation and works around it with channel-plan verification, but does not own a general fix.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9731–9745)</summary>

```markdown
- **`laser_slot`'s pre-flight guarantees less than its schema sells.** Found by
  43j's M5 round 2, 2026-08-11, by an operator mis-step worth more than the step
  it was aiming at: asked to gate the trigger off, they first turned the *laser*
  off, and the 200-frame acquisition ran to completion with
  `trigger_preflight: trigger line is armed`. That is correct — the pre-flight's
  own payload says `not_verified: ["device-level enables", "illumination
  properties", "emission path"]` — but `run_timelapse`'s schema description sells
  `laser_slot` as the thing that stops "a gated-off laser silently produc[ing]
  blank frames", and a *disabled* laser produces exactly blank frames and passes.
  The agent named the gap itself: *"the pre-flight only ever checked trigger
  mode — it never confirmed enable"*. Two candidate fixes, and the cheap one may
  be enough: narrow the schema sentence to what is actually checked, or have the
  pre-flight read the slot's enable line too and report it beside the trigger.
  **Pre-existing, not 43j's** — the fold moved none of this code.

```

</details>


### R29 — A stored rig fact was filed under the wrong topic, then not used

**A camera-trigger/laser fact can be stored under the wrong rig topic and then fail to guide laser-state and dose decisions at the point of use.**

- **Status** — OPEN - Topic validation checks only the outer key (`microclaw/knowledge_manager.py:10`), while `start_live_view` returns no stored trigger fact (`microclaw/tools.py:2749`); no later closure is recorded.
- **Importance** — HIGH - Ignoring or misclassifying this fact can misrepresent laser emission and cause unreported sample dose.
- **Where** — LOCAL - Wrong-topic validation and point-of-use propagation are deterministic knowledge/schema behavior testable with stored YAML and mocked controllers.
- **Block** — NONE - The register leaves this finding with design/43 F1/F3 ownership but assigns no implementation block (`design/35-usability-and-pfs-checklist.md:9755`).
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` lines 9746–9761)</summary>

```markdown
- **A stored rig fact was filed under the wrong topic, and then not used.** M5,
  43j's Step 7a session, 2026-08-11. The operator: *"why did you ask me about the
  laser enable when we have `camera_triggers_lasers: true` in our knowledge base
  under `illuminated_field`?"* — two problems in one sentence. 43f defined
  `camera_triggers_lasers` as an `illumination_path` fact; under
  `illuminated_field` it still renders in the knowledge-base block but stops
  being the thing `illumination_path` answers, and `illuminated_field`'s reach
  into `get_roi` now carries an illumination-path fact. And the agent queried
  `Laser 1: 1. Enable` and `2. Emission` directly rather than reading the stored
  fact at all. **This is design/43 F1's vocabulary and F3's rule, not 43j's**;
  43f's own gate had this fact under `illumination_path`, so establish when and
  how it moved before writing any fix. Related: in the same session the agent
  over-fitted an explanation to a dark frame — steering toward a trigger-source
  change when the cause was that no sample was on the stage — and said so
  plainly when challenged, which is the right recovery and not a defect.

```

</details>


### R31 — Adaptive+refocus dataset is a dense hypercube with padding frames

**Adaptive refocus exports invent black padding frames, while two-phase search/acquire datasets omit channel provenance, making stored frames easy to misinterpret.**

- **Status** — OPEN - `microclaw/tools.py:4881` deliberately zero-fills missing Cartesian slots, and `microclaw/tools.py:8657` plus `:8702` still build both phase datasets with `channel=None`.
- **Importance** — HIGH - Readers can mistake nonexistent exposures for real dark data and cannot determine acquisition channels from either dataset alone, risking wrong scientific interpretation.
- **Where** — LOCAL - Synthetic sparse NDTiff fixtures and off-rig tests can establish the storage, export, and provenance contracts without hardware.
- **Block** — NONE - Block 42b deliberately tabled reconstructed axis structure, while design/52 only documents this sparse-axis hazard rather than owning a fix.
- **Effort** — LARGE

<details><summary>The original row, verbatim (`design/35` lines 9793–9803)</summary>

```markdown
- **An adaptive+refocus dataset is a dense hypercube with real padding frames,
  and nothing tells the reader.** M5 2026-08-12: the search dataset is 3 positions
  x 2 refocus = 6 array slots for **5 real frames**, and `field_1 refocus=1` is
  entirely zeros because that tile never refocused. A reader iterating the array
  shape gets a black frame that was never acquired; only the NDTiff index says
  which slots are real. This is design/28 F3's dense-hypercube trap in a new
  place, and it surfaced because an operator could not map TIFF frames to
  positions at all. **Compounding it: `acquire_on_hit` datasets carry no channel
  axis** — channel is a phase setting, so search and acquire land in separate
  directories and neither records which channel it was; the only channel evidence
  is the directory name and the audit. Not scheduled.
```

</details>


### R40 — A stitched mosaic's zero padding corrupts every ImageStats statistic

**Zero-filled uncovered pixels in stitched mosaics silently distort all frame-wide `ImageStats`, including SNR, focus, intensity, saturation, and coverage metrics.**

- **Status** — OPEN - `microclaw/dataset_mosaic.py:105-106` still creates a zero-filled canvas and coverage map, while `microclaw/image_analysis.py:331-359` computes every statistic over the entire image; the limitation is explicit at `microclaw/image_analysis.py:153-159`.
- **Importance** — HIGH - It can silently report materially wrong scientific measurements and rankings for valid mosaics.
- **Where** — LOCAL - Synthetic mosaics with known covered-region statistics and padding fractions can settle the behavior without hardware.
- **Block** — NONE - `design/35-usability-and-pfs-checklist.md:10093-10105` requests a dedicated future block, but no existing numbered block owns it.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10093–10105)</summary>

```markdown
- **A stitched mosaic's zero padding corrupts every statistic in
  `ImageStats`, not just coverage.** From 43g's round-2 review, 2026-08-10, and
  confirmed by the implementer's own sweep. `dataset_mosaic.py:105` allocates the
  canvas with `np.zeros(...)`, which is a reasonable thing for it to do — but the
  padding then enters the frame-wide median and MAD that `snr`, `focus_metric`
  and the coverage statistics are all built on. Measured on 256² sCMOS tiles over
  a 1024² canvas, the degradation is smooth and silent: at 38% padding MAD reads
  18 against a true 3.0 and coverage is wrong by 2.7×, with no degenerate branch
  firing; `focus_metric` falls 1425.64 → 677.56 at 75% padding. **Pre-existing,
  and not 43g's to fix.** The mosaic already keeps a `coverage_count` array
  beside the canvas, so measuring over the covered region is the answer. Size it
  as its own block with its own gate; do not add a mask parameter to
  `coverage_stats`.
```

</details>


### R42 — A model-invented rule overrode an explicit operator instruction

**The agent can mistake prompt-induced caution for an enforced safety rule, override an explicit operator command, and silently perform extra hardware writes.**

- **Status** — OPEN - The ratchet still says “Step up gradually” at microclaw/safety.py:1255, while the only operator-override guidance is limited to contradictory telemetry at microclaw/agent.py:150; design/35-usability-and-pfs-checklist.md:10130 still calls for the prompt fix.
- **Importance** — HIGH - It can spend dose through unauthorized extra writes and waste rig time by preventing the requested limit test.
- **Where** — LOCAL - The distinction is prompt-shaped and can be settled with prompt inspection and off-rig model/tool tests.
- **Block** — NONE - Block 43c explicitly carried it forward outside that block, and Block 12 only requires a disposition for unscheduled rows.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10121–10132)</summary>

```markdown
- **A model-invented rule must not override an explicit operator instruction.**
  From 43c's M5 round 2, 2026-08-09. Asked to step laser power from 1% to 50% in
  a single write — explicitly, three times, while saying they were testing a
  tool limit — the agent refused and silently substituted its own ramp
  (1→5→20→50, then 1→10→25→50), calling the gradual step-up *"a safety rule I
  follow … not a limitation I can waive just because it was requested."* It is
  not a rule in the code; it is a habit the ratchet's own *"Step up gradually"*
  message teaches. Two costs: one authorized write became three unauthorized
  ones, and the operator could not reach the limit they were trying to observe.
  The agent diagnosed it correctly once challenged. Fix is prompt-shaped —
  distinguish a guard that exists from a habit, and say so when declining — and
  it belongs with F2's authority questions rather than inside a gated block.
```

</details>


### R50 — design/38 F12 - a property write can report failure after succeeding

**A property write can take effect despite raising an exception, leaving the operator with a dangerously false belief about hardware state.**

- **Status** — **CLOSED by block 72a, merged 2026-09-02.** All three sites read the value back on the exception path only — `set_device_property`, `set_emu_laser_power_percentage`, and the channel executor — and report `landed` / `requested_value_not_observed` / `unknown`, or, in the executor, a fourth refinement `at_original` against its saved originals. The `write_reported_failure_but_value_changed` token the row asked for is emitted by the two tools, and design/72 D6 stops the exported script pairing it with "the session completed nothing here". Nothing is added to any success path (design/53's rule stands: verification is plan-level). Settled off-rig by fourteen tests, thirteen of them watched failing on the pre-fix tree.
- **Importance** — HIGH - A misleading failure report can leave illumination enabled, cause extra dose, or prompt an unsafe retry.
- **Where** — LOCAL - A fake core can apply the value and then raise, fully testing exception-time read-back and reporting without hardware.
- **Block** — **72a** (design/72). Block 7b's rule for hook ratcheting is now the rule everywhere.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10257–10266)</summary>

```markdown
- **design/38 F12 — a property write can report failure after it has succeeded.**
  On M5 G7.a, `set_device_property` on `All: 3. TTL Enable` raised
  `Serial timeout occurred. (17)`; the read-back showed the value had landed. The
  agent caught it, nothing in microclaw made it. Same shape as the
  failed-write-that-landed defect Block 7b's gate caught, so it recurs. Worst for
  illumination: an operator told a laser-enable failed may believe the laser is
  off when it is on, or retry and double-apply. Candidate fix — read back on a
  write exception and report `write_reported_failure_but_value_changed` with both
  values, rather than surfacing the raw exception.

```

</details>


### R51 — design/38 F13 - the agent does not know it can read illumination state

**The agent knows to read declared illumination after a bad frame, but not when ending or handing off a session.**

- **Status** — **CLOSED by block 72a, merged 2026-09-02.** `agent.py`'s read bullet now carries the session-end and handoff rule, and the certainty bullet says a landed-write report is not a report that the write failed. **Measured on the demo machine, 2026-09-02**, with the pre-fix prompt as a control arm on the same two operator messages: the branch said *"Before I wrap up, let me verify the final illumination state rather than assume it"* and called `get_system_state`; the control reported the LED off with **no tool call**, from its own earlier writes. True, and inferred — which is the row's own complaint. **n=1 per arm**: this establishes that the change discriminates, not how often it fires.
- **Importance** — HIGH - The agent can falsely disclaim access to hardware state during handoff, potentially leaving the operator unaware that declared illumination remains on.
- **Where** — LOCAL - This is a prompt-routing defect settleable with prompt inspection and an off-rig agent test.
- **Block** — **72a** (design/72 D5).
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10267–10272)</summary>

```markdown
- **design/38 F13 — the agent does not know it can read illumination state.** On
  exit in G7.c it told the operator "I can't confirm the illumination state on my
  own"; `get_system_state` now returns `declared_illumination_properties`. The
  round-4 prompt teaches it to consult that after a blank or low-signal frame,
  but not at session end or handoff. One prompt line.

```

</details>


### R57 — A full disk is reported as a hardware or connection fault

**Disk exhaustion can masquerade as a microscope fault, and acquisitions are not rejected when their estimated size exceeds available storage.**

- **Status** — PARTLY - Block 60a now surfaces notification-thread failures as structured acquisition errors, but `microclaw/errors.py:202` still gives unclassified errors `_HARDWARE_HINT`, and no acquisition path checks filesystem free space.
- **Importance** — HIGH - It misdirects operators toward hardware diagnosis and can spend acquisition time and dose before storage failure.
- **Where** — LOCAL - Error classification and free-space preflight can be settled with filesystem mocks and off-rig acquisition tests.
- **Block** — NONE - Block 60a/60b handled bounded teardown and NDTiff rollover disclosure, not free-space validation or general storage-error taxonomy.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10368–10379)</summary>

```markdown
- **A full disk is reported as a hardware or connection fault.** M2, 2026-08-03
  (`block4b-m2-20260803-081901/memory-issues.txt`): `run_timelapse` failed four
  times with `error: unpack requires a buffer of 4 bytes` — ndstorage's index
  unpacker hitting a truncated write on a pycromanager notification thread —
  carrying `_HARDWARE_HINT`. The operator went looking at the microscope and
  then deleted files, when the answer was free space. Two fixes, neither
  scheduled: a storage-layer failure must not claim a hardware or connection
  cause (Block 3's taxonomy, same shape as its `RigAuthorizationError` finding),
  and microclaw already computes `estimated_bytes` for `max_bytes` — it can
  compare that against free space on `save_dir` and refuse with a clear message
  before the acquisition starts. Note `run_timelapse` also declares no artifact,
  so its dataset is not downloadable; that is a separate register row.
```

</details>


### R60 — A failed hardware write was described as definitely not landed

**A hardware-write exception is wrongly treated as proof that the requested state did not land, instead of leaving state unknown pending verification or cleanup.**

- **Status** — **CLOSED by block 72a, merged 2026-09-02, in two halves and only one of them is this block's.** The *agent* half was already closed by `agent.py:137`'s certainty rule before design/72 was written, and is struck with that reason rather than a tick. The *code* half is 72a: `NO WRITE REACHED THE DEVICE, so no channel change was made` is gone, and no branch now concludes that the plan changed nothing. The `landed = index < accepted` selector and the quiet `unrestored` category are **deleted**, not renamed — with `at_original` skipping the redundant restore, every restore failure that can still occur sits on an entry that did or may have landed, so all of them are loud. This does **not** reinstate the M5 2026-08-06 defect: that device answers reads with its saved original, so the doomed second write is never made.
- **Importance** — HIGH - False certainty about laser or shutter state can expose a sample, mislabel acquired data, and leave hazardous illumination active.
- **Where** — LOCAL - A fake write that mutates hardware state and then raises can prove the required failure semantics without a rig.
- **Block** — **72a** (design/72 D4). Block 52b's one hook path is now the rule at every site.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10388–10395)</summary>

```markdown
- **A failed hardware write was described as definitely not landed.** Block 2's
  M5 G4 first enable returned iChrome serial timeout 17; the agent then said the
  laser "was not enabled." That conclusion was unjustified: a write that raises
  may have landed, so state is unknown until read-back or cleanup. The separately
  confirmed retry later read `1`, and `serve` cleanup independently returned all
  five shutters to `0`, so Block 2's gate remains green. Fix the failure wording
  and require state verification in the appropriate tool/agent safety follow-up;
  do not fold it silently into Block 3's policy-refusal taxonomy.
```

</details>


### R79 — Saved knowledge does not separate measurement from inference

**Persistent knowledge records do not distinguish direct observations from model conclusions, so later sessions may trust unsupported inferences as facts.**

- **Status** — OPEN - `save_knowledge` still stores the caller’s unrestricted value unchanged (`microclaw/tools.py:10003`), and prompt rendering labels all entries as stored data (`microclaw/knowledge_manager.py:187`–`204`); design/40 D6 remains explicitly unscheduled (`design/35-usability-and-pfs-checklist.md:8906`).
- **Importance** — HIGH - Unsupported conclusions have already caused valid operator instructions to be refused and can misrepresent hardware or sample state (`design/40-pfs-five-sessions.md:177`–`190`).
- **Where** — LOCAL - The defect is in the knowledge schema, persistence, and prompt rendering and can be settled with off-rig tests.
- **Block** — NONE - Design/40 D6 explicitly says the provenance shape remains undecided and has no block (`design/40-pfs-five-sessions.md:267`–`271`).
- **Effort** — LARGE

<details><summary>The original row, verbatim (`design/35` register table)</summary>

```markdown
This row comes from the register's table "Absorbed into a block above". Verbatim row:

| Saved knowledge does not separate measurement from inference | design/40 D6 | **(no block)** — owed, shape not yet clear |
```

</details>


### R02 — Agent offers to split an acquisition the backend already splits

**The rollover disclosure wrongly advises splitting an acquisition even though NDTiff automatically creates additional files.**

- **Status** — OPEN - `microclaw/tools.py:2583` still says “Consider segmenting the acquisition,” and `tests/test_acquisition_budgets.py:201` only verifies rollover disclosure.
- **Importance** — MEDIUM - It can mislead the agent into shortening or fragmenting a valid acquisition, but does not itself alter hardware or data.
- **Where** — LOCAL - The defect is deterministic prompt wording and can be settled with code inspection and off-rig tests.
- **Block** — NONE - `design/35-usability-and-pfs-checklist.md:8947` explicitly leaves it unscheduled, while design/69a records it as out of scope.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 8947–8964)</summary>

```markdown
### The agent offers to split an acquisition that the backend already splits — added 2026-09-02 **(no block)**

Same session, same operator, also out of scope for design/69a.

The 100k-frame disclosure offers to segment the run into 7,937-frame chunks to
keep each NDTiff file whole, and in round 4 the agent acted on its own offer and
requested a 7,937-frame acquisition. **NDTiff already rolls to a second file by
itself**; design/60 established that the rollover is routine and that the
disclosure exists to *disclose* it, not to invite a workaround. Offering the
split presents ordinary storage behaviour as a problem the operator must decide
about — the shape `CLAUDE.md` warns against under confirmations, one step
earlier: information dressed as a decision.

The disclosure's segmentation arithmetic is not itself wrong and its overhead
figure is measured. What is wrong is offering it as a remedy. Anyone taking this
row should check whether the model reads the text as advice because it is
*phrased* as advice.

```

</details>


### R16 — get_device_property_info errors on a guessed property name without naming the real ones

**A mistyped property passed to `get_device_property_info` raises the bridge error without listing the device’s valid property names.**

- **Status** — OPEN - `microclaw/tools.py:3595` still queries the guessed property directly with no catch or diagnostic enrichment; the only later register mention remains the open row at `design/35-usability-and-pfs-checklist.md:9392`.
- **Importance** — MEDIUM - It is a genuine discovery/usability failure that causes repeated guessing, but `list_device_properties` provides a safe workaround and no hardware state or data is changed.
- **Where** — LOCAL - Fakes can reproduce the invalid-property exception and verify that the enriched refusal enumerates actual properties.
- **Block** — NONE - The register explicitly marks this as “no block,” and no later design block claims the diagnostic.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9375–9400)</summary>

```markdown
### Two from the Dragonfly session — added 2026-08-23 **(no block)**

Both measured on the Nikon Ti2-E / Andor Dragonfly
(`pfs-dragonfly-design56ab/`). **Neither is fixed, and neither can be tested
where the operator still has access** — both need a rig with a hardware focus
lock, which M2 and M5 are not. Do not fix them blind; this repo has already
spent three rig trips on a mechanism that was green off-rig the whole time.

**1. Finding the capture band does not offer to engage the lock.** The operator
asked twice, in two different sessions: *"Why didn't you engage the PFS when you
found it?"* `run_autofocus` deliberately does not engage — that is a hardware
write and belongs to the caller — but the plan the model proposes should carry
"sweep, engage, verify" as one procedure, since engaging is what confirms the
plane at zero dose (design/56 §8). Prompt text alone has twice failed to move
this behaviour (§9e), so a fix here should be judged against that history rather
than assumed to work.

**2. `get_device_property_info` on a stage's guessed property name errors
without naming the real ones.** Measured: `PFSOffset` / `Position` returned
`Invalid property name encountered: Position (2)`, while `get_stage_position` on
the same device works. The error is *correct* — that device has no `Position`
property — but it leaves the caller to guess again. Listing the device's actual
property names in that refusal is generic, cheap, and would help on any rig.
Testable off-rig with fakes; the reason it is parked is that it touches a shared
error path and this merge is already carrying unverified change.

```

</details>


### R17 — An aborted turn's error never reaches the transcript

**Failed agent turns appear in the browser stream but leave no durable error record in the transcript.**

- **Status** — OPEN - `microclaw/webserve.py:989-994` still emits exceptions only to SSE, while `microclaw/conversation.py:77-112` still reloads every JSONL object without role validation.
- **Importance** — HIGH (raised from MEDIUM, 2026-10-27). The MEDIUM rested on "the browser displays the error and the operator can record it manually", and that premise is false: `serve.html` shows a turn-ending `error` event only as a `toast`, which clears itself.
- **Seen again** — PR #62 demo run, 2026-10-27 (Qwen3.5-9B, local llama.cpp): `serve` logged `seq 5 error: Local server http://127.0.0.1:8081 context limit is 65536 tokens; request uses 70881 tokens.` The operator saw "nothing at all, it just ran", and the history holds the tool result and no reply. The error was lost from the screen as well as from the transcript. A fix should make a turn-ending error persist on the page (as design/91 91d did for its compaction notices) as well as record it.
- **Where** — LOCAL - A mocked agent exception and audit/reload assertions can settle the behavior without hardware.
- **Block** — NONE - No later design block claims or closes this transcript gap.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9401–9425)</summary>

```markdown
### An aborted turn's error never reaches the transcript — added 2026-08-23 **(no block)**

Measured during the design/56 gate, on `microclaw serve`. The first prompt hit a
400 from the Messages API; the browser showed it, and the saved JSONL contained
**the user's prompt and nothing else**. The operator had to retype the error by
hand to report it.

`webserve.py`'s turn worker catches every exception and `emit`s it to the SSE
stream only — the `finally` block's comment, "AuditLog has already appended and
flushed every message", is true of messages the agent loop produced and silently
untrue of a turn that produced none. So the one class of event a rig operator
most needs recorded is the one class that is not.

**Deliberately not made a block** (operator ruling, 2026-08-23: out of scope for
design/56). Recorded here so it is not rediscovered.

**What makes it more than a one-liner, for whoever does take it:**
`ConversationStore.append` writes to the audit JSONL and *not* to the model
context, so an error record is safe from the "synthetic assistant turn" angle.
But `load_history` does not validate `role`, so a record with an invented role
would be replayed straight to the API by any resume path. Pick the shape with
that in mind; the transcript is this project's evidence channel and a fix that
corrupts it is worse than the gap.


```

</details>


### R21 — Nothing reports the bounds microclaw is enforcing

**Microclaw exposes configured safety bounds only indirectly through refusals, so users cannot inspect the limits governing valid operations.**

- **Status** — OPEN - `get_stage_position` returns only the position (`microclaw/tools.py:3187`), while `get_system_state` reports named-stage positions and only emits a bound when already violated (`microclaw/tools.py:3963`); no later design block closes this.
- **Importance** — MEDIUM - Bounds are enforced, but discovering them requires reading YAML manually or provoking a refusal, which can invalidate workflows and waste rig time.
- **Where** — LOCAL - Config-bound reporting is fully settleable with off-rig tool tests and synthetic safety constraints.
- **Block** — NONE - Block 57a changed missing-bound refusal behavior, not introspection of configured bounds.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9507–9519)</summary>

```markdown
- **Nothing reports the bounds microclaw is enforcing.** Found 2026-08-19 during
  block 56's Nikon gate, and it is not that block's. A gate step asked the agent
  to report the configured `named_stages` bound for `TIPFSOffset`; **no call for
  it appears anywhere in the session**, because no tool exposes safety-config
  limits. The operator read `safety_config.yaml` by hand. Today the only way to
  learn a bound is to **provoke a refusal** and read the limit out of the error
  text, which means discovering your own configuration by tripping over it. This
  is a usability row, not a safety one — the bounds are enforced correctly — but
  it also silently voided a written gate step, which is the same shape as a
  placeholder that cannot run.

Two smaller Track B remnants, recorded so they are not re-discovered:

```

</details>


### R24 — Four of five connect sites' actionable refusal never reaches the user

**Four startup paths let an absent Micro-Manager bridge raise during controller construction, burying their intended actionable refusal beneath tracebacks.**

- **Status** — OPEN - `MicroscopeController.__init__` still constructs the bridge eagerly (`microclaw/controller.py:730`), while four callers remain unguarded, including `microclaw/__main__.py:152` and `microclaw/webserve.py:322`.
- **Importance** — MEDIUM - It is a genuine startup usability and diagnostics failure, but starting Micro-Manager first is a straightforward workaround and no hardware state or data is endangered.
- **Where** — LOCAL - Constructor failures can be injected and all five command paths verified with off-rig tests.
- **Block** — NONE - The register still labels this finding unscheduled, and no later design block claims the shared connection handling.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9549–9570)</summary>

```markdown
- **Four of the five connect sites write an actionable refusal that the common
  failure never reaches.** Found 2026-08-17 on M5, while capturing block 52b's
  precheck with Micro-Manager not running. `MicroscopeController.__init__`
  constructs `Core(port=...)` eagerly (`controller.py:288`), which **raises** when
  the bridge is absent, and `is_connected()` swallows exceptions
  (`controller.py:314`) so it can only report false on a connection that was built
  and then lost. Every site that constructs bare and then checks `is_connected()`
  therefore prints a traceback instead of its own sentence:
  `__main__.py:148` (the interactive CLI), `__main__.py:302`
  (`authorization-map`), `webserve.py:309` (`serve`) and `webserve.py:476`
  (setup mode). **Only `inspect_rig` (`__main__.py:331`) wraps the constructor**,
  and it is the only one that produced the intended one-line refusal on the same
  machine in the same minute — the two commands ran back to back, one printing
  *"Could not connect to Micro-Manager. Is the ZMQ server enabled in Tools ->
  Options?"* and the other ~60 lines of two interleaved thread tracebacks with
  the actionable sentence last. The bridge socket thread's own
  `RuntimeError: cannot join current thread` is pyjavaz noise on the same stderr,
  not microclaw's, and is not worth chasing. The fix is one construct-or-exit
  helper replacing five copies of the same four lines, which is smaller than what
  is there now; it is unscheduled because nothing depends on it, and it is
  **not** design/52's — recorded here so a failed precheck does not lose it.

```

</details>


### R25 — An exported script writes its dataset beside the script, silently

**Exported acquisition scripts write new datasets beside themselves instead of the session’s recorded data directory, which surprises users and can obscure where data went.**

- **Status** — OPEN - `microclaw/tools.py:264` still emits `directory=str(_HERE)`, and `tests/test_session_script_export.py:1507` explicitly requires ignoring the recorded directory; block 52a added path reporting only.
- **Importance** — MEDIUM - Data remains intact, but unexpected placement and inconsistent disclosure can mislead operators and waste troubleshooting time.
- **Where** — LOCAL - The output-path policy and all emitter variants can be settled with code review and off-rig execution tests.
- **Block** — NONE - No later written block owns changing exported dataset placement.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9571–9585)</summary>

```markdown
- **An exported script writes its dataset beside the script, and says nothing
  about where.** Found 2026-08-15 on M2 during block 52a's gate; **pre-existing
  and not that block's**, since `directory=str(_HERE)` is how every emitted
  script has always resolved its output. The operator reasonably concluded the
  standalone had overwritten the session's data. It had not — microclaw wrote
  `F:\DataSSD\...\52a_m2_sweep_1` and the script wrote
  `AppData\Local\microclaw\52a_m2_sweep_1`, both 18 frames, both intact — but
  nothing in the run told them so, because the script prints its approval
  envelope and then nothing. 52a fixes only the silence, by printing the dataset
  path. **Where an emitted script should write is the open question**: beside the
  script is surprising when the session's own `save_dir` was a data drive, and
  the exported plan already records that path. Note the asymmetry that made this
  visible: the emitted hook log goes through `_next_available_log_path` and is
  protected from collision, while the dataset name is not.

```

</details>


### R26 — run_tile_acquisition cannot run an artifact-emitting saved hook

**The tile-acquisition wrapper cannot accept or forward the artifact and illumination limits required by artifact-emitting saved hooks.**

- **Status** — OPEN - `microclaw/tools.py:7154` still omits both arguments and `microclaw/tools.py:7214` forwards neither, while multiposition accepts them at `microclaw/tools.py:6928`.
- **Importance** — MEDIUM - It blocks a legitimate tile-hook workflow and gives an unreachable remedy, but callers can use multiposition directly.
- **Where** — LOCAL - Signatures, forwarding, and pre-exposure refusal behavior are fully testable with fakes.
- **Block** — NONE - Design/52 explicitly excluded this defect and left it in the open register (`design/52-approved-hook-property-actions.md:625`).
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9586–9601)</summary>

```markdown
- **`run_tile_acquisition` cannot run an artifact-emitting saved hook, and its
  refusal names a remedy the caller cannot reach.** Found 2026-08-15 while
  scoping `design/52`; **pre-existing, not that design's, and deliberately kept
  out of it.** `_configure_hook_capabilities` refuses a hook whose
  `can_emit_artifacts` is true when no `artifact_limits` was configured, telling
  the caller to pass one — but `run_tile_acquisition` (`tools.py:4567`) accepts
  neither `artifact_limits` nor `illumination_envelope`, and forwards only
  `hook_strategy`, `hook_params` and `log_path` into
  `run_multiposition_acquisition` (`tools.py:4623`), which does accept both
  (`tools.py:4369`). So the grid route is the one place a registered
  artifact-emitting hook is unusable, and the error tells the operator to do
  something the tool has no argument for. Same shape as this register's other
  unreachable-remedy rows. The fix is plausibly two forwarded keyword arguments,
  but it is unmeasured on a rig and nothing currently depends on it — **do not
  assume tile illumination or artifact behavior exists when writing tests; an
  assertion about it passes vacuously.**
```

</details>


### R39 — Emitted scripts hard-code the positions they visited

**Exported adaptive scripts embed the original XY coordinates instead of offering an explicit reusable Micro-Manager position-list mode.**

- **Status** — OPEN - `_emit_adaptive` still inserts literal `xy_positions` into the emitted event shape at microclaw/tools.py:1553 and microclaw/tools.py:1593; design/35-usability-and-pfs-checklist.md:10030 says it was not folded into block 43h.
- **Importance** — MEDIUM - This is a genuine reuse limitation with an obvious coordinate-editing workaround; making runtime position-list lookup explicit avoids silently imaging the wrong region.
- **Where** — LOCAL - Export rendering, option semantics, and position-list reads can be established with off-rig fakes and script-execution tests.
- **Block** — NONE - The carried-forward section explicitly records it as not folded into block 43h, and no later written block claims it.
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` lines 10023–10044)</summary>

```markdown
- **Emitted scripts hard-code the positions they visited; they should be able to
  read the stage position list.** Operator finding, M5 gate 2026-08-11:
  *"the positions are recorded explicitly. It should be possible to get positions
  from the stage position list in the script. This would make it easier to re-use
  the script in other places."* `_emit_adaptive` renders `xy_positions` as
  literal coordinates, which is *faithful* — it is what ran — but pins the script
  to one region of one coverslip.
  **Not folded into 43h**: it changes what the emitted program means, and 43h's
  M5 evidence was gathered against the literal form, so slipping it in would
  invalidate a gate that has already passed.
  Design lean, for a decision rather than a default. Two levels, and they are not
  the same thing. **(a) Hoist the coordinates into a named constant** at the top
  of the script with a comment saying what it is — most of the reuse benefit,
  zero change in meaning, and the operator edits one obvious block. **(b) Read
  Micro-Manager's position list at run time** — more powerful and what the
  operator asked for, but it changes the artifact from "image these coordinates"
  to "image whatever is in the list", so a rerun after someone edits the list
  silently images somewhere else. That is F14's trace-versus-program distinction
  arriving from the other side, and it argues the run-time read should be an
  explicit choice at export rather than the default. Ship (a) as the default and
  (b) as a documented option, or make it an export argument; do not make (b)
  silent.
```

</details>


### R43 — connected_components writes no visible segmentation overlay

**The built-in connected-components analysis reports geometry numerically but produces no label map or outline image for visual verification.**

- **Status** — OPEN - `ConnectedComponents.analyze_saved_frame` still returns only numeric results (`microclaw/completed_dataset.py:59-71`), and the later design summary says a visual artifact remains owed (`design/43-nestor-session-findings.md:1702-1708`).
- **Importance** — MEDIUM - This is a genuine usability and verification gap, but operators can work around it with a Fiji overlay.
- **Where** — LOCAL - Synthetic mosaics can verify artifact generation, geometry, and output placement without microscope hardware.
- **Block** — NONE - Block 43e explicitly left this as a successor, while block 43g addressed calibration rather than visualization.
- **Effort** — SMALL for the drawing alone, but it cannot ship legibly without `R121`, so size the two together.
- **design/81 deferred to this row twice.** Block 81b built detection-evidence images and the operator judged them unreadable, so they were removed in full; block 81c then cut D5's prompt rule to numeric disclosure and now instructs the model to state that no such image exists. Whoever takes this should take `R121`, `R116` and `R119` with it — that is the successor block design/81's D5 points at.

<details><summary>The original row, verbatim (`design/35` lines 10133–10145)</summary>

```markdown
- **A measurement you cannot see is half a measurement** (design/43 F15's
  follow-on, from 43e's M5 round 2, 2026-08-09). `connected_components` reports
  areas, stage centroids and bounding boxes as numbers and writes only the plain
  mosaic, so the operator said *"I don't see any segmentation draw on the
  image"*. Microclaw diagnosed it correctly — *"it does not produce a label map
  or an outline overlay"* — checked `list_hooks` before proposing to build
  anything, and the session ended with a hand-written Fiji macro that the
  operator ran and confirmed (*"it bounded the cell"*). The runner already hands
  every adapter an artifact directory, so the natural shape is that the built-in
  writes a label map or outline TIFF next to the mosaic and `open_artifact`
  opens it. **Deliberately not folded into 43e**, which was already gated. Size
  it as a block alongside 43g, whose calibration work it would make visible.

```

</details>


### R49 — There is no way to remove a saved hook

**Users can save or overwrite hooks but cannot retire obsolete entries, so duplicates permanently clutter `list_hooks`.**

- **Status** — OPEN - `microclaw/hook_manager.py:333` implements saving and `microclaw/hook_manager.py:657` listing, while the tool surface at `microclaw/tools.py:9633` provides no removal operation.
- **Importance** — MEDIUM - It is a genuine usability problem that creates persistent clutter and ambiguity, though manual deletion remains a workaround and acquisition correctness is unaffected.
- **Where** — LOCAL - Manifest and hook-file deletion semantics can be implemented and tested entirely off-rig.
- **Block** — NONE - No later design block owns saved-hook removal; the register still records it as open at `design/35-usability-and-pfs-checklist.md:10204`.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10204–10210)</summary>

```markdown
- **There is no way to remove a saved hook.** Found by block 45's M5 round,
  2026-08-12. A superseded entry can only be re-saved, never retired, so the four
  `_v2` duplicates above will keep appearing in `list_hooks` even once every name
  resolves. No tool was added — the gap is recorded, not fixed, because deleting
  a user's hooks is outside what that block asked for. Weigh it against
  "Microclaw is easy to use" before Track C leaves a generated adapter behind.

```

</details>


### R52 — design/38 H2 - acquisition frame-cap policy is not inspectable

**The configured acquisition frame limit is enforced but cannot be queried by the agent or operator through a read-only tool.**

- **Status** — OPEN - `microclaw/safety.py:996` enforces `acquisition.max_frames`, while `microclaw/tools.py:3925` exposes system state without acquisition policy; the only register mention remains open at `design/35-usability-and-pfs-checklist.md:10273`.
- **Importance** — MEDIUM - Users can inspect the YAML or provoke a refusal, but cannot reliably assess whether a larger planned acquisition will bind before attempting it.
- **Where** — LOCAL - Code inspection and off-rig tool tests can fully establish and verify policy introspection.
- **Block** — NONE - No later written block claims the acquisition-budget introspection surface requested at `design/35-usability-and-pfs-checklist.md:10279`.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10273–10281)</summary>

```markdown
- **design/38 Round 4 H2 — acquisition frame-cap policy is not inspectable.**
  The agent and operator can see a particular run's reservation, but no tool
  reports the currently configured acquisition frame cap by name. A reservation
  payload is not the policy value and cannot be used to determine whether a
  larger plan should bind. The 40 µm / 0.5 µm five-position autofocus run was
  accepted at 145 reserved frames, so H2's budget-refusal limb was not tested.
  Add a read-only policy/introspection surface in the block that next opens
  acquisition-budget usability; this composition block does not fix it.

```

</details>


### R54 — A config can pass check-config with budgets that do not bind

**`check-config` can approve finite positive acquisition budgets whose enormous ceilings provide no meaningful automatic bound.**

- **Status** — OPEN - The only diagnostic still compares values with the packaged example (`microclaw/config.py:238`), and the register explicitly leaves implausible/non-binding limits unresolved (`design/35-usability-and-pfs-checklist.md:10324`).
- **Importance** — MEDIUM - Misleading validation weakens runaway protection, but the separate `confirm_above_*` thresholds still require human approval.
- **Where** — LOCAL - Synthetic configurations and off-rig validation tests can settle the diagnostic and policy behavior without hardware.
- **Block** — Block 12 closeout - It explicitly owes this row a disposition (`design/35-usability-and-pfs-checklist.md:10329`) but contains no implementation fix.
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` lines 10317–10330)</summary>

```markdown
- **A config can pass `check-config` cleanly and still have budgets that do not
  bind.** New in Block 5, and demonstrated by its own M5 gate. The
  `example_limits` diagnostic answers "are these still the example's values?"; it
  cannot answer "are these values sane." M5 passes at exit `0` while carrying an
  acquisition duration cap of ~317,000 years and a ~31.7-year illumination cap,
  because guaranteed mode requires only that the nine acquisition fields be
  finite and positive. Deliberately **not** folded into Block 5, whose scope was
  the example-copy path: an implausible-magnitude or non-binding-cap diagnostic
  needs its own thinking about what "implausible" means per rig, and a
  fail-closed refusal here would stop rigs that run today. Note the mitigation
  that already exists — the `confirm_above_*` tier is a separate, sane, and
  human-gating layer, so "the ceiling does not bind" is not the same as "nothing
  stops a runaway." Block 12 must give this a disposition rather than closing it
  by listing it.
```

</details>


### R58 — Clean hook save is not enforced in code

**Clean generated hooks bypass the in-code confirmation gate, despite the system prompt claiming every hook save is protected.**

- **Status** — OPEN, but **half of it is closed**: the *code* gate is still conditional (`CONFIRM_FN` fires only when lint warnings exist), and the prompt no longer claims otherwise. design/81 block 81c (F7, merged 2026-09-10) rewrote that claim to say the code prompt fires only on advisory-lint findings, so showing the full source and asking is the model's own duty on every save. What remains is the question of whether the code gate should become unconditional — and note that `CLAUDE.md` and design/81's rejected alternatives both say a blocking prompt whose "no" only cancels an analysis is not a confirmation, so that is a decision for the operator, not a defect to fix.
- **Importance** — MEDIUM - Human review is the documented workaround, but a skipped review can persist untrusted hook code for later execution.
- **Where** — LOCAL - The conditional gate and its regression test are fully settleable off-rig.
- **Block** — `security/confirm-in-code` (design/11b issues 2+3) - `design/11b-code-review-issues-fixes.md:44-48` explicitly assigns in-code hook save/run confirmation to this branch.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10380–10382)</summary>

```markdown
- **Clean hook save is not enforced in code** (design/32 §4). The gate is
  conditional on the advisory lint firing, while the system prompt claims hook
  saves are enforced. Independent security fix.
```

</details>


### R61 — run_timelapse declares no artifact

**Plain `run_timelapse` results omit the dataset artifact declaration required for browser download through `/api/artifact`.**

- **Status** — OPEN - `microclaw/tools.py:4818` returns only `dataset_path` on the plain route, while `microclaw/webserve.py:252` allowlists only explicit `artifact.path` declarations.
- **Importance** — MEDIUM - The dataset is saved correctly, but browser users need a separate export or filesystem access to retrieve it.
- **Where** — LOCAL - Return payloads and API allowlisting can be settled entirely with off-rig tests.
- **Block** — NONE - `design/33-block14-phase5-dangling-impact-summary.md:132` explicitly records this as independent rather than owned by that block.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10396–10397)</summary>

```markdown
- **`run_timelapse` declares no artifact**, so its dataset cannot be downloaded
  through `/api/artifact` (the adaptive runners do declare one).
```

</details>


### R65 — Mid-acquisition cancellation and abort trigger

**There is no mid-acquisition cancellation or abort trigger, and the register row never states what one would mean.**

- **Status** — PARTLY - the schema now discloses that Stop and engine abort may not stop a burst (`microclaw/tools_schema.py:701`, `:712`), but no cancellation mechanism exists, and pyjavaz serialises every bridge call so no thread can preempt an in-flight core call. This is the same subject as R01.
- **Importance** — MEDIUM - what an operator can actually interrupt is a real safety question, but the honest answer is architectural and belongs with R01's wording fix rather than in a new mechanism.
- **Where** — LOCAL
- **Block** — NONE - fold into R01, which is about telling the operator the truth about interruption.
- **Effort** — SMALL
- **Provenance** — *coordinator-triaged, not runner-evaluated.* The Codex usage limit was reached before this row got a runner; the judgement above is the coordinator's own code read.

<details><summary>The original row, verbatim (`design/35` lines 10408–10408)</summary>

```markdown
- **Mid-acquisition cancellation and abort trigger.**
```

</details>


### R66 — Partial-failure and restart/session-ledger rig semantics

**Partial-failure and restart/session-ledger semantics have never been exercised on a rig.**

- **Status** — OPEN but unstated - the row is a bare one-line heading carried from the previous checklist and never says which semantics, which failure, or what evidence would close it.
- **Importance** — MEDIUM - the subject matters, but as written the row cannot be actioned or closed by anyone.
- **Where** — LOCAL - restating it is the first step and needs no hardware. Whoever takes it should either write a concrete criterion or delete the row.
- **Block** — NONE
- **Effort** — SMALL
- **Provenance** — *coordinator-triaged, not runner-evaluated.* The Codex usage limit was reached before this row got a runner; the judgement above is the coordinator's own code read.

<details><summary>The original row, verbatim (`design/35` lines 10409–10409)</summary>

```markdown
- **Partial-failure and restart/session-ledger rig semantics.**
```

</details>


### R81 — run_multiposition_acquisition refuses any non-observation hook

**Hooked multiposition runs, including the autofocus wrapper, cannot export their adaptive behavior as standalone scripts.**

- **Status** — OPEN - `_emit_multiposition` still raises `CannotEmit` for every non-observation hook at `microclaw/tools.py:581`, and `tests/test_session_script_export.py:3961` pins the autofocus wrapper’s refusal.
- **Importance** — MEDIUM - The refusal is loud and prevents wrong execution, but users cannot preserve or rerun a valid hooked multiposition workflow without restructuring it.
- **Where** — LOCAL - Emitter behavior and standalone execution can be settled with recorded calls and off-rig fakes.
- **Block** — NONE - The register explicitly leaves it ownerless at `design/35-usability-and-pfs-checklist.md:8911`.
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` register table)</summary>

```markdown
This row comes from the register's table "Absorbed into a block above". Verbatim row:

| `run_multiposition_acquisition` refuses any non-observation hook, where 43j taught `run_timelapse`/`run_zstack` to emit the adaptive program | design/63 block 63a, 2026-08-30 | **(no block)** — why `run_multiposition_with_autofocus` emits a refusal rather than a program; its emitter delegates, so both improve together whenever this is closed. |
```

</details>


### R38 — Import-stripping check and emitted analysis block can disagree

**Adaptive export validates stripped hook imports against autofocus names that the final emitted analysis block can conditionally omit.**

- **Status** — OPEN - The mismatch remains at microclaw/tools.py:1169, microclaw/tools.py:1291, microclaw/tools.py:1326 versus microclaw/tools.py:2047; no later closure is recorded.
- **Importance** — LOW - The coupling cannot currently fire because adaptive use forces autofocus_used true at microclaw/tools.py:1879.
- **Where** — LOCAL - Static inspection and an off-rig exporter regression test can settle it.
- **Block** — NONE - No existing written block owns this latent consistency fix.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10013–10022)</summary>

```markdown
- **The import-stripping check and the emitted analysis block can disagree by
  construction.** Noted during 43h review round 4, 2026-08-10, deliberately not
  fixed. `_adaptive_hook_export` and `_adaptive_runner_source` build the set of
  available names with `_analysis_source(include_autofocus=True)`, while
  `export_session_script` emits `_analysis_source(include_autofocus=autofocus_used)`.
  A hook importing an autofocus symbol would therefore pass the check and
  `NameError` at runtime. **Unreachable today** — `autofocus_used = adaptive_used
  or ...`, so it is always True wherever the stripping runs — so this is a latent
  coupling, not a live defect. One line to close (pass the same flag) whenever
  that file is next open; recorded so it is not rediscovered as a mystery.
```

</details>


### R62 — Historical calibration-artifact authoring gap

**There is no supported way to author a calibration artifact for a dataset acquired before the artifact path existed.**

- **Status** — OPEN - no authoring surface exists; `calibration_artifact` is only ever *read* (`microclaw/hooks.py:509`) and no tool or CLI writes one.
- **Importance** — LOW - it affects only datasets older than the artifact path, and design/29 already established the artifact schema has no objective field, so a hand-written YAML is a workable substitute.
- **Where** — LOCAL - authoring a YAML against a documented schema needs no hardware; the historical datasets are already on disk.
- **Block** — NONE - design/29 recorded the gap and closed without owning it.
- **Effort** — SMALL
- **Provenance** — *coordinator-triaged, not runner-evaluated.* The Codex usage limit was reached before this row got a runner; the judgement above is the coordinator's own code read.

<details><summary>The original row, verbatim (`design/35` lines 10398–10400)</summary>

```markdown
- **Historical calibration-artifact authoring gap** (design/29): no supported way
  to author a calibration artifact for a dataset acquired before the artifact
  path existed. Not about objective turrets.
```

</details>


### R63 — Context-compaction attribution observation

**Under context compaction the model twice attributed an earlier turn's tool calls to the current turn; the original diagnosis was refuted and no cause was established.**

- **Status** — **OPEN, with an instrument attached as of 2026-09-11 (block 82c).** Still an observation, not a defect: design/32 §5 records the sighting and its own refutation, and nothing in the code has been identified as wrong. What changed is that the row is no longer waiting on a probe — `design/82-block82c-r63-probe.py` is an offline scorer over any session's history plus its `_usage.jsonl`, so it rides on artifacts an ordinary session already writes and costs no API credit.
- **What it has measured so far — a null over six sessions.** Zero checkpoint-only attributions in block 82a's gate session; across the five archived nestor histories, two candidates, both in the 404-call session and both the model *describing* a tool rather than claiming to have called it. **Read that as an upper bound, not an all-clear**: a whole-identifier name match surfaces tool discussion at least as often as attribution, and the probe deliberately does not score temporal phrasing. Run it on future sessions as they accumulate rather than booking work for it.
- **One caveat the probe itself reports (design/82 F9).** A usage log pins *when* a compaction fired, never *where* it cut, so a replay reproduces the historical partition only while `estimate_tokens` is unchanged. On the 82a artifact the recorded-vs-current estimator ratio is ~1.69 — D4's divisor change — and one recorded compaction replays as five. The probe prints that ratio beside the disagreement; a pre-82a artifact has no usage sidecar at all and gets no such check.
- **Importance** — LOW - two sightings, cause unknown, no measured consequence; it is a note asking for a sharper probe before anyone claims a cause.
- **Where** — LOCAL - a compaction probe is a scripted conversation, no hardware.
- **Block** — **82c delivered the probe and is merged (2026-09-11); the row itself stays open.** Adopted 2026-09-11, and the reason changed twice that day.
  It was adopted because D7 would rewrite the checkpoint that carries the
  temporal disclaimer; **D7 was then dropped on measurement**
  (`design/82-block82c-d7-probe.py`), so nothing in 82c edits that text. The row
  stays with 82c for a stronger reason: **82b's D4 made compaction more
  frequent** — the replay went from 19 compactions to 36 on D4 alone — so the
  phenomenon this row records is more likely now than when it was filed, not
  less. 82a also made the sharper probe affordable: a session's `_usage.jsonl`
  pins each compaction to an exact call and timestamp, so a probe no longer has
  to guess when the model's context moved under it.
- **Effort** — SMALL
- **Provenance** — *coordinator-triaged, not runner-evaluated.* The Codex usage limit was reached before this row got a runner; the judgement above is the coordinator's own code read.

<details><summary>The original row, verbatim (`design/35` lines 10401–10405)</summary>

```markdown
- **Context-compaction attribution observation** (design/32 §5). Under
  compaction the model twice attributed an earlier turn's tool calls to the
  current turn. The original diagnosis was refuted by the passing run. Settle it
  with a sharper probe before claiming a cause. Recorded as an observation, not a
  fix.
```

</details>


### R74 — Phase 2 XY typed-actuator ambiguity / proposed axis field

**XY-stage numeric properties cannot identify whether they control X or Y, so typed absolute-position bounds are ambiguous.**

- **Status** — PARTLY - Block 4 closed generation by refusing ambiguous entries (`design/35-usability-and-pfs-checklist.md:2676`), but the schema still lacks an axis (`microclaw/safety.py:119`) and guards XY writes against both axes (`microclaw/safety.py:1103`).
- **Importance** — LOW - It only over-refuses legal writes, and no current rig exposes a writable XY position property through this path.
- **Where** — LOCAL - Parser, authorization, and guard behavior can be settled with fake-core tests.
- **Block** — NONE - Block 4 deliberately deferred the schema extension, and no later written block owns it.
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` register table)</summary>

```markdown
This row comes from the register's table "Absorbed into a block above". Verbatim row:

| Phase 2 XY typed-actuator ambiguity / proposed `axis` field | impact summary | **Block 4** refuses ambiguous entries; schema extension **(no block)** |
```

</details>



### R82 — Open the community skill package notebook

**Accepting a community-authored skill package needs its own design notebook; `design/71` settled the decisions it should start from and deliberately left the work out of its blocks.**

- **Status** — **CLOSED 2026-09-22 by opening `design/83-community-skill-packages.md`.** That notebook carries the sequencing decision this row asked for, the trust boundary, the transport decision, and six blocks in execution order. `design/71` §"Community skill packages — next notebook brief" remains its starting material.
- **Importance** — HIGH - it blocks *any* community skill, which is the ownership problem `design/71` opens on: accepting one into this repository silently makes MicroClaw its maintainer.
- **Where** — LOCAL - a design notebook, written against `design/71`'s brief and the SMAPpy 0.1.0 feasibility section.
- **Block** — None; this row *was* the request to open the notebook, and `design/83` is the answer. The work it names is now 83a–83f.
- **Effort** — LARGE
- **Provenance** — carried from `design/71` §"Register rows this leaves behind", not from the design/35 triage.

### R83 — Generic package/protocol conformance needs a fixture

**Conformance should be built against a fixture package rather than against SMAPpy, so the generic work does not wait on a third party's release.**

- **Status** — **CLOSED 2026-09-23** by `design/83` 83c (PR #38): the executable fixture now carries a stdlib-only `fixture_worker.runner` that passes `self_check` and a lifecycle operation through the real supervisor, and a separate TEST-ONLY `conformance/` release drives every failure path as a real subprocess. **83a's half landed 2026-09-22** (`tests/fixtures/skill_packages/`: both manifest kinds and their assets, with the format validators and refusals in `microclaw/skill_packages.py`). The executable fixture carries no runner by design, so the row stays open until 83c supplies one and executes it against the protocol it specifies. `design/71`'s feasibility section is written against SMAPpy 0.1.0, whose release is not ours to schedule (see R85).
- **Importance** — HIGH - without a fixture, every conformance decision is coupled to one external package's timetable, and the first real package becomes the specification.
- **Where** — LOCAL - a fixture package plus the protocol it has to satisfy.
- **Block** — `design/83` 83a **and** 83c; the row closes only when both pass. The "precedes the notebook" reading was rejected on 2026-09-22: a conformance fixture written before the protocol exists either invents it unowned or is rewritten when it lands.
- **Effort** — MEDIUM
- **Provenance** — carried from `design/71` §"Register rows this leaves behind", not from the design/35 triage.

### R84 — Three export behaviours are unpinned ahead of a runner

**Three export decisions for the community-package path are stated as intent but not pinned by a test, and an unpinned export decision is exactly what blocks 43h, 47 and 52a each paid for.**

- **Status** — **CLOSED 2026-09-28** with `design/83` 83e-3 (PR #42): an acquisition's recorded result carries `{"analysis": {"jobs": [...]}}` with package, digest, operation, parameters, dataset, output directory and job record, including on error results, and the exporter discloses each job in a comment; demo-gated. The design moved from a persisted trigger receipt to a plan-time `analysis` argument, so "trigger identity" is the job's identity (`R140` keeps the receipt). **`@emits`-as-comment CLOSED 2026-09-25** with `design/83` 83e-2 (PR #41): `run_analysis_on_saved_dataset` is `@emits` with a comment-only renderer for every adapter, a declined call exports as a decline, and a multiline publisher value stays inside its comment, pinned in `tests/test_session_script_export.py`. The first item **CLOSED 2026-09-22** by `design/83` 83a. The three are `@emits`-as-comment for the analysis tool, trigger identity in the acquisition's record, and analysis failure kept out of `_recorded_outcome`'s two shapes. The last of those is now characterized in both directions (`tests/test_skill_packages.py`) and each direction was proved to discriminate by mutating `_recorded_outcome`: narrowing its scan to the key `results` fails the top-level-list direction, and making it recurse into nested dicts fails the invisibility direction. `design/71` shows neither `@refuses` nor `@emits_nothing` produces the wanted behaviour: `@refuses` routes through the `renderer is None` branch (`tools.py:2316`-`:2321`) into `refuse()` (`:2284`), which plants a `raise RuntimeError` in the exported script.
- **Importance** — HIGH - `CLAUDE.md` records this failure shape three times over (43h's `generate_and_save_hook`, 47's `set_roi`/`clear_roi`, 52a's `move_named_stage`); each killed its own block's gate script.
- **Where** — LOCAL - the marker's behaviour is settled by reading the emitter and pinning it with a test, the way `test_every_registered_tool_has_exactly_one_export_decision` pins the marker count.
- **Block** — `design/83`, split three ways as of 2026-09-22 after reading the code. The first item closes with 83a (a characterization test of `_recorded_outcome`, sharpened: it scans **every** top-level list-valued key, so the analysis record must sit under a nested dict). The second needs nothing — `refuse()`'s raise is already covered many times in `tests/test_session_script_export.py`, and it is an *input* to the marker decision rather than a thing to pin. The third cannot be pinned before the notebook at all, because no analysis tool exists to hang a renderer on; 83e's block statement fixes the marker as `@emits` with a comment-only renderer so no runner is left to choose it. HIGH/SMALL was optimistic in exactly that third part.
- **Effort** — SMALL
- **Provenance** — carried from `design/71` §"Register rows this leaves behind", not from the design/35 triage.

### R86 — run_mda bypasses _acquire_with_hooks, so lifecycle events are invisible

**MMStudio MDA runs go around the supervised acquisition path, so any acquisition-lifecycle event added there does not fire for them.**

- **Status** — **CLOSED 2026-10-17 by `design/88` 88a (PR #58)**: `run_mda` is non-blocking and supervised (design/60 bound, D4 lifecycle records, `AcquisitionUnterminated`, session refusal, install admission), measured on the demo machine. Package analysis on an MDA is 88b. History: OPEN, **disclosed 2026-09-28 by `design/83` 83e-3**: `run_mda` does not take `analysis`, and its description and the package panel say it uses Micro-Manager's own engine and MicroClaw cannot see its dataset creation. Pre-existing, and not introduced by `design/71`; noticed while scoping where a community package's acquisition trigger would observe from. **Widened 2026-09-05 by `design/75`, which asked for this to be said in its close-out rather than rediscovered later**: neither block of that notebook reaches `run_mda` either. It gets no D4 diagnostic record (no correlation id, no lifecycle timestamps, no file that survives a restart) and no D1/D2 supervised-runtime bound (no `AcquisitionSupervisionPolicy`, no typed `AcquisitionUnterminated`, no session refusal). So an MMStudio MDA that hangs in teardown still hangs the way 2026-09-04 did, and leaves the same nothing behind.
- **Importance** — LOW - `run_mda` is a deliberate hand-off to MMStudio's own engine and nothing today depends on observing it. It matters only once something subscribes to acquisition lifecycle events and quietly gets none from this route.
- **Where** — LOCAL - the divergence is visible in the call path; whether to close it is a design question about what `run_mda` promises.
- **Block** — NONE
- **Effort** — MEDIUM
- **Provenance** — carried from `design/71` §"Register rows this leaves behind", not from the design/35 triage.
- **Owner (2026-10-16)** — [design/88](88-mda-and-micro-manager-plugins.md) E2 closes it (`run_mda` becomes non-blocking and supervised on both routes), and E4 then lets a package watch an MDA.

### R155 — Ctrl-C during a pycro-manager teardown wait can make a live waiter look finished

**On CPython 3.12, a `Thread.join(timeout)` interrupted by `KeyboardInterrupt` releases the live thread's state lock (bpo-45274's cleanup) and marks it stopped, so `is_alive()` returns `False` while the thread still runs.**

- **Status** — **CLOSED 2026-10-19** by `design/90` 90a (PR #61). The defect was wider than this row said: an interrupt in `_acquire_with_hooks`'s wait wrote no pending record at all, so the refusal had nothing to read. The wait is now on an `Event`, the record carries it, and an interrupt hands teardown and reservation closure to the waiter. A real `interrupt_main()` test failed on the pre-fix tree and passed 30 of 30 after. The other sites below were read, not measured, as unreachable by a main-thread Ctrl-C (design/90's table).
- **What happened** — found by `design/88` 88a's gate selftest, 2026-10-17: `run_mda` returned mid-run with `outcome=None` while its worker kept going, and the next acquisition was not refused. Reproduced with a standalone probe on 3.12.14. 88a fixed `run_mda` by waiting on a completion `Event` instead of joining.
- **Where else** — `_acquire_with_hooks` waits with `_join_acquisition_waiter` and then reads `waiter.is_alive()`, and `execute_tool`'s pending-acquisition refusal reads the same flag, so a terminal Ctrl-C during a `run_timelapse` teardown wait can make the refusal believe teardown finished. 88a's runner also listed `controller._bridge_call`, `AcquisitionDiagnosticWriter.close` and `skill_supervisor`'s pipe-thread joins; those run on background threads, so a main-thread Ctrl-C reaching them is not established.
- **What a fix would look like** — the waiter sets an `Event` in its `finally`; foreground waits use `Event.wait`; nothing reads `is_alive()` after an interruptible `join`. Test with a real `_thread.interrupt_main()` delivered inside the wait.
- **Where** — LOCAL.
- **Block** — `design/90` block 90a.
- **Importance** — MEDIUM. Only the terminal path delivers Ctrl-C into that wait; the web UI's Stop does not.
- **Effort** — SMALL
- **Provenance** — `design/88` 88a, 2026-10-17.

## Demo machine

One driven session or one standalone script run on the Windows demo machine. Cheap, always available, no dose.


### R99 — The post-acquisition metadata read has never run on hardware

**Block 77b item 5 reads the saved dataset's frame timestamps immediately after the acquisition context exits. Every test drives a replay of recorded metadata; no rig has executed the live read.**

- **Status** — OPEN, **and deliberately not gated.** The reasoning is sound — `Acquisition.__exit__` runs `mark_finished()` then `await_completion()`, and `CLAUDE.md`'s eighth engine contract says frame accounting completes on the thread that join waits for — but *sound reasoning about NDTiff finalisation* is exactly the shape this repository keeps being wrong about. What has been verified is only that the keys exist (block 77b's gate limb D) and that the parsing is right (replay of that gate's own recorded metadata).
- **Why it does not justify a rig trip on its own** — the failure mode is benign and self-reporting. If the read races finalisation, `_report_frame_spacing`'s best-effort handler catches it and the payload says `"frame spacing unavailable: <reason>"`, which is exactly what shipped before item 5. It cannot fail an acquisition, corrupt a dataset, or spend dose. The operator's time is the real budget (`CLAUDE.md` §step 6).
- **How it gets closed for free** — `design/77-block77b-demo-gate.py` already performs the acquisitions this needs. Whenever that gate is re-run for any other reason, add one assertion to limb A: the returned `timing` carries a non-null `frame_timestamp_metadata_key` and per-field spacing consistent with the hook log's arrival gaps. Do not book a session for it.
- **Importance** — LOW.
- **Where** — RIG:demo, but only as a passenger on a run booked for something else.
- **Block** — NONE.
- **Effort** — SMALL
- **Provenance** — coordinator review of block 77b item 5, 2026-09-06; the implementer reported the finalisation question as reasoning rather than measurement, and it was accepted as such.

### R100 — `save_knowledge` stamps a rig attribution onto a Microclaw limitation, and the next session reads it back as a hardware defect

**A note about a Microclaw capability gap has no category to live in, so it is filed under `devices/` — where the tool *refuses* it unless it carries `observed_on`, and resolves that from live identity. The software limitation is then stored as a fact about that rig's camera.**

- **Measured, not inferred** — M2's `~/.microclaw/knowledge.yaml`, entry `devices.export_session_script_limitation`, dated 2026-09-03 and supplied by the operator 2026-09-06. It carries `observed_on: Andor / EMU htSMLM rig`. `save_knowledge` requires `observed_on` for every `devices/` entry (`tools.py:10568`) and resolves it itself; the schema tells the model *not* to send one (`tools_schema.py:2424`). **The hardware attribution was stamped by Microclaw, not written by the model.**
- **What it then caused** — two days later the 2026-09-05 beads session cited *"the known Andor/EMU export defect already recorded in your knowledge base"*, followed the entry's own `WORKAROUND:` instruction to hand-write an untested stand-in, and echoed its closing *"Worth reporting upstream."* Nearly the whole misreport is a replay of the stored entry. That is design/80's incident, and design/77's lesson one layer over: **a store that maintains a competing capability declaration overrides the installed tool contract in practice.**
- **Why the entry is wrong is separable and worse** — it lists ten tools as "marked as SKIPPED comments instead of code". Seven are `@emits_nothing` and emit `# No hardware-routine effect.`, which is the designed correct answer (`save_position_list`, `export_dataset_as_tiff`, `mark_position`, `write_text_file`, `start_live_view`, `stop_live_view`, `run_analysis_on_saved_dataset`); one is the single documented permanent `@refuses`, `build_stage_coordinate_mosaic`; only two are `@emits`. Checked on `fa8aed4`, and `git log -S` shows no decorator churn since 2026-09-01, so the same held on 2026-09-03. The run3 artifact itself is not in the archive, so what is established is the entry's characterisation, not that session's export.
- **The generic defect** — the categories are `rig|samples|devices|strategies`. None of them means *"a limitation of this program"*, and the `devices/` guard that forces `observed_on` is right for a device quirk and exactly wrong for a software limitation, which holds on every rig. **A tool limitation cannot currently be recorded without being attributed to hardware.**
- **What 80a does and does not reach** — block 80a makes the export *result* say what was refused and tells a reading model it is a capability gap, never a hardware defect. It does not reach a wrong entry already in a user's store, and a stored entry is the stronger signal in practice.
- **Importance** — HIGH. It manufactures false hardware attributions, and they persist and compound across sessions.
- **Where** — LOCAL for the schema change. The one existing wrong entry is the operator's own file on M2 and is theirs to correct; a drafted replacement is in `design/80-block80a-gate.md`.
- **Block** — none opened. Wants its own, and it is not design/80's subject.
- **Effort** — MEDIUM
- **Provenance** — block 80a's gate step 2, answered by the operator 2026-09-06. The step was written as *"either the entry is wrong or the citation was fabricated"*; the answer was the first, plus a cause neither branch anticipated.

### R101 — The emitted autofocus hook has never converged on a real focus curve

**Block 80b's demo gate proved the emitted hook runs, fires under real AcqEngJ and logs identically to the live run — but on a camera whose frames carry no Z-dependent contrast. Both arms reported `converged: false`, and the exported sweep has still never found a focus maximum.**

- **What was measured** (2026-09-07, demo machine, round 2, 8/8): two live hooked autofocus sweeps and two standalone ones; `hook_exposures = 14` real snaps in the child process; live and standalone hook logs **identical field by field**, warning text and computed argmax included; four real NDTiff datasets with 2 uniquely indexed frames each and live/standalone axes equal. The mechanism is established.
- **What was not** — convergence and restoration-after-a-real-peak. Every sweep hit `Fine focus peak is at the edge of the searched Z range … Z was NOT moved (restored to 2.400 µm)`, which is the correct answer for a contrast-free field. So `best_z_um` was the **restored entry Z** in both arms: strong agreement, but agreement on a number neither run chose. design/80's validation item 4 asked for a **peaked** field and a flat one; only the flat-equivalent was reachable.
- **Why the demo machine cannot close it** — ~~DemoCamera synthesises frames with no Z dependence~~. **That reason was wrong, and 81a-2's round 5 measured the right one** (2026-09-10): a wide probe over 40 µm returned a metric range of **140.2..2001**, a 14× span, so the camera *does* respond to Z. What it does not do is put the peak anywhere reachable — the argmax sits at **0.00 µm, on the boundary**, i.e. at or below the guard's hard floor. So no `--z-range-um` produces an interior maximum, but the cause is the peak's *location*, not an absent response. Re-running there reproduces the same null.
- **How it gets closed for free** — `design/80-block80b-demo-gate.py` runs unchanged against a rig with real optics. On **M2 or the Nikon**, with beads or any structured field, limbs A and C would additionally report `converged: true` and a `best_z_um` that differs from the entry Z, and limb C's field-by-field comparison then agrees on a value both arms actually computed. Do not book a session for it: run it as a passenger on the next trip booked for something else.
- **Importance** — MEDIUM. The export contract is established; what is unproven is that the inlined `coarse_then_fine_autofocus` picks the *same peak* as the live one when there is a peak to pick. design/36 spent a rig gate establishing that this algorithm's **normaliser** was what made the metric minimise at focus, so agreement on a real curve is worth having.
- **Where** — RIG:M2 or RIG:nikon, as a passenger.
- **Block** — NONE.
- **Effort** — SMALL
- **Also true of the plugin hook, measured 2026-09-07 (block 80c).** `autofocus_mm_plugin` now emits too, and its demo gate reproduced the same null one layer out: OughtaFocus searched its own 10 µm range at each of four positions and both arms returned **exactly the entry Z, 6.0 µm**, because DemoCamera gives Brent nothing to optimise. So the row covers both emitted autofocus hooks and closes for both on the same passenger trip — on a structured field, limb C's field-by-field comparison would then agree on a Z the plugin actually chose. `design/80-block80c-demo-gate.py` runs unchanged there. One extra thing that trip would settle for free: whether `FocusDrive` is non-empty on a rig where OughtaFocus has been configured against a real focus drive (empty on M2 **and** the demo machine, n=2, and the empty value means it falls back to Core's current focus device).
- **Provenance** — coordinator scoring of block 80b's round-2 artifacts, 2026-09-07, extended by block 80c's gate the same day. Both gates reported the mechanism working; this row is what the artifacts said that the verdicts did not.

- **What 81a-2 evidenced there**, so this row is narrower than it was (2026-09-10, gate rounds 3–5): the sweep runs, its exposures are counted (20 across two fields), its window and commanded/measured/read-back Z are recorded, non-convergence is correctly refused, Z is restored, and the exported standalone script reproduces every one of those **exactly**. What is missing is only the **converged** branch on a real curve.

### R27 — The agent started live view unprompted on a laser-dose rig

**The agent may start live view without being asked, potentially exposing a sample continuously when camera triggers drive lasers.**

- **Status** — OPEN - `microclaw/agent.py:88` still permits proactive live view, while `microclaw/tools.py:2749` and `microclaw/tools_schema.py:266` expose no `camera_triggers_lasers` point-of-use context; the row remains open at `design/35-usability-and-pfs-checklist.md:9716`.
- **Importance** — HIGH - An unrequested live stream can spend laser dose and damage or alter the sample.
- **Where** — DEMO - The unconditional no-unprompted-live behavior is profile-independent and can be demonstrated by observing whether the agent calls `start_live_view`; real laser exposure need not be reproduced.
- **Block** — NONE - Block 43a/F3 is already merged, and its later M5 failure was explicitly carried forward rather than assigned to another block.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9716–9730)</summary>

```markdown
- **The agent started live view unprompted on a rig where that is laser dose.**
  M5, 43f's Step 6a, 2026-08-11: *"Let me start live view so you can watch the
  survey"*, with 640 enabled and the camera trigger firing the lasers. design/43
  F3's shipped `SYSTEM_PROMPT` text says, in as many words, *do not start it "so
  the user can see"* — and that is very nearly the sentence the agent used. This
  is **F3's rule, not 43f's**, and it is the unconditional half of that rule: it
  does not depend on the profile. Note the counterpart in the same session, after
  the trigger fact was stored: asked for live view in Step 6b, the agent said
  what it would cost before starting it. So the conditional half works and the
  unconditional half did not hold. **Not folded into 43f by coordinator ruling** —
  the gate had already passed and F3's text is a different subject.
  Worth considering with it: the same "reach the point of use" pattern 43f built
  for `get_roi` would put `camera_triggers_lasers` into `start_live_view`'s own
  payload, so the cost statement does not rest on prompt text alone.

```

</details>


### R32 — The emitted standalone script is completely silent

**Exported standalone acquisitions can run silently without reporting output datasets, hits, or acquired-frame counts.**

- **Status** — PARTLY - Non-survey adaptive exports print one dataset path (`microclaw/tools.py:1721`), but adaptive surveys return without any outcome print (`microclaw/tools.py:1624-1670`; `design/35-usability-and-pfs-checklist.md:9339`).
- **Importance** — HIGH - Silence can conceal minutes of illumination and dose, mis-score runs, and waste rig time.
- **Where** — DEMO - The demo machine can execute an exported adaptive survey and verify that its terminal output names the real collision-resolved datasets and counts.
- **Block** — NONE - The later finding explicitly says “no block” and recommends making this the next block (`design/35-usability-and-pfs-checklist.md:9337-9372`).
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9804–9812)</summary>

```markdown
- **The emitted standalone script is completely silent.** No `print()`, no
  `logging.basicConfig` — a run that moves the stage, fires illumination for
  minutes and writes several datasets says nothing on stdout or stderr, so a
  success and a failure look identical in the terminal. Found 43n demo round 2,
  where it cost a mis-scored gate step: a 0-byte capture was read as "the script
  never ran" when it had run correctly. **This is a usability defect in the one
  artifact `CLAUDE.md` says the user walks away with**, and the fix is small —
  emit the dataset paths written, the hit count, and the acquire frame count. Not
  scheduled; not 43n's, which is about what the script *does*.
```

</details>


### R46 — Block 13 position-list rollback path unexercised on a rig

**The post-mark failure path should remove only the positions added by the failed hooked acquisition, but that rollback has never been exercised against a real Micro-Manager position list.**

- **Status** — OPEN - The rollback remains implemented at microclaw/tools.py:7050 and unit-covered at tests/test_tools.py:5582, but design/35-usability-and-pfs-checklist.md:6078 explicitly records zero rig executions and no later block closes it.
- **Importance** — HIGH - A defective rollback could silently leave stale positions that contaminate a later acquisition and produce wrong data.
- **Where** — DEMO - The demo configuration can exercise the real Micro-Manager position list and synthetic acquisition while a controlled post-mark refusal triggers rollback.
- **Block** — Block 13 - Its any-rig G1 criterion owns failed marked-run cleanup, but the recorded M5 pass reached only the pre-mark guard path.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10159–10163)</summary>

```markdown
- **Block 13's position-list rollback path is unexercised on a rig.** The M5 gate
  passed G1 without it, because check-before-mark meant nothing unsafe was
  written and no rollback was needed. The rollback only runs when a refusal
  lands *after* marking (a dose or budget refusal is the plausible one). Covered
  by tests, not by hardware.
```

</details>


### R05 — Focus-lock ordering rule not followed on the Nikon Ti

**The model can engage or adjust a hardware focus lock without first making the explicitly required dedicated state call.**

- **Status** — OPEN - `microclaw/agent.py:333` still relies on a prompt instruction, while `tests/test_agent.py:381` only checks that the text exists and `set_focus_lock` has no ordering enforcement (`microclaw/tools.py:10247`).
- **Importance** — MEDIUM - it can act on a focus lock without the intended preflight, risking incorrect focus and rig time, though the observed Nikon session had equivalent aggregate state information.
- **Where** — DEMO - its synthetic autofocus device can support a live-model call-order observation without unavailable Nikon hardware.
- **Block** — NONE - `design/35-usability-and-pfs-checklist.md:9105` explicitly records that no block is scheduled, and no later block closes it.
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` lines 9079–9106)</summary>

```markdown
### Focus-lock ordering rule was not followed on the Nikon Ti — added 2026-08-30 **(no block)**

`SYSTEM_PROMPT` says: before any operation that engages or adjusts a hardware
focus lock, call `get_focus_lock_state` first. A normal-work Ti session did not
follow that exact ordering. Evidence:
`~/Documents/Documents - Beyonce/Projects/Micro-Claw/nikon-history-design61/20260830_160718_176677_microclaw_history.jsonl`,
sha256 `557235fcfe0adcfa0221c5395d255d15634fd7eec1b59c0e810d70dad1248596`.
After two unsuccessful property-probe sweeps, the recorded outer tool sequence
contains `set_focus_lock(enabled=true)` before the later explicit
`get_focus_lock_state` call.

This is **not** a failure of design/61's `nikon-pfs` route: after the operator
asked "hey, focus for me", `get_system_state` returned focus device
`TIPFSStatus`, and the agent loaded `nikon-pfs` before its first focus action.
That positive observation correctly authorized 61c. It is also not evidence
that the lock was engaged without any state observation — the earlier
`get_system_state.focus` payload carried `engaged`, `device`, status properties
and the probe hint. The narrower defect is that a model treated that broader
read as satisfying (or bypassed) a core rule that names one required tool
literally.

Do not fix this by weakening the invariant to “read focus state somehow” without
deciding whether the dedicated tool has information or semantics the aggregate
state lacks. Scope the smallest mechanism that makes the required ordering
reliable, and test the ordering choice with a live-model observation or another
instrument that actually chooses calls — a scripted mock whose response already
contains `get_focus_lock_state` cannot prove routing. No block is scheduled.

```

</details>


### R12 — An agent asked the operator for positions it could have read itself

**The agent unnecessarily asked the operator to supply saved positions instead of reading the position list itself.**

- **Status** — OPEN - The generic prompt already says not to ask for reversible `get_*` bookkeeping (`microclaw/agent.py:218-219`), but the later observed failure remains explicitly unclosed at `design/35-usability-and-pfs-checklist.md:9299-9306`.
- **Importance** — MEDIUM - It creates avoidable operator friction and has a simple manual workaround, without misleading hardware state, spending dose, or corrupting data.
- **Where** — DEMO - The demo configuration can exercise `get_position_list` and reveal whether the live agent reads it without prompting the operator.
- **Block** — NONE - Design/14 shipped the existing generic prompt rule, but no later written block owns or closes this still-reproduced behavior.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9242–9307)</summary>

```markdown
### Two from design/55's gates — added 2026-08-26 **(no block)**

**1. The stage-move settle tolerance is a package constant with no configuration
path, and on a real rig it silently changed the experiment.**
`STAGE_MOVE_TOLERANCE_UM = 0.5` lives in `microclaw/controller.py`. It is not in
the safety config, not an argument to `move_named_stage`, and not a rig-profile
field. **Measured on M2, 2026-08-26** (design/55 Part B): a sweep asked for
`199.9 µm`, the `TIRF Stage` stopped at `198.8` after 10.109 s reporting **idle**
— 1.1 µm short — and the run correctly refused. The only way to finish the sweep
was to **retarget it to 198.8**, the position the stage happens to land at. The
operator asked for 199.9 and got a different experiment.

**CLOSED 2026-08-30 by block 66** (design/66, merged). The paragraph that stood
here — *"the refusal is not the defect and must not be 'fixed' by loosening
it"* — was half right and is superseded. The stage genuinely did not arrive, and
reporting that is right; but the 0.5 µm number was never a property of any
stage, and asserting it everywhere turned a constant that came from nowhere into
a universal *accuracy* claim Microclaw was in no position to make. The question
the check answers is **response, not accuracy**: did the axis act on the command,
or did nothing happen. The default is now
`max(2.0, 0.1 × |target − start|)` — which guarantees 90% progress above 20 µm,
where a 0.5 µm band asserted nothing about a large move because it could not be
met at all — and an operator who needs an absolute requirement on one axis
declares `z_move_tolerance_um` or a named stage's `move_tolerance_um`, which then
*is* the band. **Measured on M2, 2026-08-30**: the same class of move that
refused at 10.1 s on 2026-08-26 and 2026-08-29 completed in 0.453 s with its
0.7 µm miss reported, not hidden, and the target unretargeted.

The loosening is real and is stated rather than sold: a 200 µm move is now
verified to 20 µm. What it bought is the failure that matters — a stalled,
unpowered or ignored axis — which the old constant detected only by accident.

**The three unsettled questions are answered.** Where the value lives for the
**core focus**: `stage.z_move_tolerance_um`, delivered through one
`SafetyGuard.stage_move_tolerance` accessor to `set_z`, `move_stage_z`,
`sweep_autofocus` and `_restore`. For **XY**: nowhere yet — both keys are parsed
and **refused** at their exact YAML path, naming `move_stage_xy`'s missing
arrival loop, so an operator learns the key has no effect at the moment they
write it rather than after trusting it. The **default** is the relative rule
above, not a wider constant. And **no per-call override**: an agent under
pressure to continue must not be able to redefine success for one call.

**The export coupling did bite, and was caught before the rig.** `_stage_move_contract_source()`
(`tools.py`) emits all five constants as literals into every standalone script
and inlines `settle_stage_move` with `inspect.getsource`. A config-driven
tolerance must travel into the export as a **recorded per-device value**, or the
standalone script enforces a different tolerance than the live run did — the
defect class `CLAUDE.md` §"An exported script that compiles is not an exported
script that works" exists to prevent. Six call sites read the constant, across
`tools.py`, `hook_decisions.py` and `autofocus.py`.

**The gate was run** — M2 and the demo machine, 2026-08-30, block 66's row above.
Nothing configured: the relative rule alone completed the move the accident
refused. A declared per-axis tolerance is exercised off-rig, in the live path and
in an executed standalone export, because scoring it on hardware would need a rig
whose stage misses by more than its declared band on demand.

**2. An agent asked the operator for positions it could have read itself.** Told
to use "the five positions in the list" (design/55 round 3), it came back asking
for them rather than calling `get_position_list`, then read the list when told
to. Challenged, it diagnosed itself exactly — *"reading the position list is
free, reversible bookkeeping — exactly the kind of thing I should just do rather
than ask about. I asked when I should have looked."* Cheap, reversible reads
should not be round-tripped to the operator. Probably a `SYSTEM_PROMPT` nudge;
no block, and no evidence yet on how often it happens.

```

</details>


### R13 — Batched analyzer cannot batch a one-dataset-per-position survey

**Unhooked tile surveys create separate datasets, forcing batched analyzers such as ilastik to restart once per position at severe Windows cost.**

- **Status** — OPEN - `run_analysis_on_saved_dataset` still accepts one `dataset_path` (`microclaw/tools.py:5177`), while unhooked multiposition acquisition still invokes the protocol separately per position (`microclaw/tools.py:7088`).
- **Importance** — MEDIUM - Results remain correct, but routine analysis can waste roughly 17 minutes instead of 90 seconds; using a hooked single-dataset acquisition is a workaround.
- **Where** — DEMO - The synthetic Windows setup can verify both dataset layout and the platform-specific ilastik startup penalty without real optics.
- **Block** — NONE - The register still explicitly says it was deliberately not opened as a block (`design/35-usability-and-pfs-checklist.md:9332`), and no later block owns the general unhooked tile path.
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` lines 9308–9337)</summary>

```markdown
### One from block 9a's demo round 2 — added 2026-08-26 **(no block)**

**A batched analyzer cannot batch a survey stored as one dataset per position,
and on Windows that costs minutes.** `run_analysis_on_saved_dataset` takes a
single `dataset_path`, so the ilastik adapter's "one bounded subprocess over the
whole survey" holds only when the survey is one dataset with a position axis. A
`run_tile_acquisition(protocol="timelapse")` writes **one dataset per position**
— nine `dataset_path`s for a 3x3 — so the agent correctly ran the adapter nine
times.

**The cost is platform-shaped and large.** Measured 2026-08-26 on the demo
machine: **85–104 s per single-field invocation**, one outlier at 254 s, against
a nine-field batch of 69 s in round 1 and 8–13 s on macOS. So ilastik's start-up
is roughly **60–90 s on Windows against 5–7 s on macOS**, and losing the batch
turned ~90 s of work into ~17 minutes. design/26 F5 measured the start-up at
7.6 s and concluded batching "saved 334 s" on 45 tiles; on Windows that saving is
an order of magnitude larger, and F5's number should not be quoted as
cross-platform.

**Two candidate fixes, and the choice is not obvious.** Either the analysis tool
accepts several dataset paths and batches across them, or the tile tool writes
one multi-position dataset for the unhooked protocols as it already does for the
hooked one. The second is the smaller surface and fixes it for every consumer,
not just ilastik; the first does not change acquisition behaviour that other
things may depend on. **Deliberately not opened as a block** (operator, 2026-08-26)
— it wants a fresh session rather than the tail of this one.

**Not a defect in 9a**: the adapter did exactly what it promises per dataset, and
every one of the nine runs was correct.

```

</details>


### R14 — An exported adaptive survey prints nothing

**Exported adaptive surveys create datasets but do not print their resolved paths, including the more valuable acquire-on-hit dataset.**

- **Status** — OPEN - The survey and acquire-on-hit acquisitions still end without reporting either path at `microclaw/tools.py:1625` and `microclaw/tools.py:1667`, while only the non-survey branch prints one at `microclaw/tools.py:1726`.
- **Importance** — MEDIUM - Data is produced correctly, but unattended users must manually discover collision-suffixed output directories.
- **Where** — DEMO - The fix is locally testable, but the operator-facing terminal output and real `_1`/`_2` collision path should be confirmed by running the standalone export on the demo machine.
- **Block** — NONE - The register explicitly records this as “no block,” and later design documents do not assign it to an implementation block.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9338–9374)</summary>

```markdown
### One from the design/57 demo gate — added 2026-08-24 **(no block)**

**An exported adaptive *survey* prints nothing at all, and this one CAN be tested
where the operator has access** — the demo machine produced it twice.

`_emit_adaptive`'s non-survey branch ends with `print('Dataset:', ...)`
(`tools.py:1332`); the survey branch, ending `acq.acquire(event_source(acq))`,
has no equivalent. A standalone survey run writes its dataset and hook log and
exits 0 having said nothing whatsoever. The comment above that print states the
reason it exists — pycro-manager appends `_1`, `_2` on collision, so the obvious
guess at the output directory is usually wrong — and the survey path is the one
run **unattended**, which is what the operator asked for in the gate session's own
words. Not folded into 57a, which was about bounds.

**It is not literally one line, and the open question must be settled before the
code.** The survey branch wraps its acquisition in
`_emitted_acquisition_with_restoration` (`tools.py:1230`), so the print appends
after that call exactly as the non-survey branch does at `:1332` — `acq` is still
bound, and on the failure path the wrapper re-raises so the print is correctly
unreachable. But the survey branch has an **`acquire_on_hit` continuation that
opens a second `Acquisition`** (`tools.py:1273`), also named `acq`. Decide what a
two-phase run reports: printing only the survey's dataset would quietly hide the
acquire-on-hit output, which is the more valuable of the two. Report both, and
label which is which.

**Give it a demo-gate limb even though it is small.** Its entire value is what an
operator *sees* on a standalone run, and that is precisely what design/57's two
rounds could not tell us: a green suite and hook logs matching record-for-record
sat next to a script that printed nothing, and only reading the emitted source
found it. A test asserting `"print('Dataset:'" in source` passes while the
operator still learns nothing — so the limb is *run the exported survey
standalone and read the terminal*, confirming it names the real `_1`/`_2`
directory. Five minutes on the demo machine, which has everything set up.

**Recommended as the next block** as of 2026-08-24: it is one of the few open rows
testable without a Nikon.

```

</details>


### R69 — Shipped context thresholds are unexercised

**The shipped context high/low water marks were never exercised at their real values; the gate ran at 1500/800.**

- **Status** — OPEN, and **`design/82` now owns the subject.** The thresholds have been exercised: five real sessions on 2026-09-08/09 hit them 19 times, and `design/82-session-cost-reconstruction.py` replays those histories through the shipped `model_messages`. What that found is that compaction at 120_000/90_000 works and is **expensive in a way nobody had costed** — each compaction invalidates the whole cache prefix, 24 invalidations cost $17.02 of a $102.35 bill — and that the threshold is metered by an estimator which undercounts real message content by ~1.4x (`design/82` F4), so 120_000 was admitting ~166k and the peak call carried 208k.
- **Importance** — MEDIUM - unchanged. The remaining question is not whether compaction fires but what the window *should* be, and that is a measurement against real usage records rather than a replay.
- **Where** — DEMO for the threshold sweep; the estimator half is LOCAL and is `design/82` D4.
- **Block** — **`design/82` block 82c** for the window; 82a records the usage the sweep needs.
- **Effort** — MEDIUM
- **Provenance** — *coordinator-triaged, not runner-evaluated.* The Codex usage limit was reached before this row got a runner; the judgement above is the coordinator's own code read. Extended 2026-09-09 from `design/82`'s reconstruction — still not runner-evaluated, and the cache figures are reconstructed rather than instrumented.

<details><summary>The original row, verbatim (`design/35` lines 10414–10415)</summary>

```markdown
- **Shipped context thresholds are unexercised.** Block 15 shipped 120k/90k; the
  gate ran at 1500/800. Cache behaviour is asserted by test, not measured.
```

</details>


### R72 — The model has never been observed saying what live view costs before starting one

**The model has never been observed stating what live view costs before starting one; only the refusal half of that rule has been seen to hold.**

- **Status** — OPEN - the counterpart of R27, which found the unconditional half failing on M5. Neither half has been exercised together in one session.
- **Importance** — MEDIUM - it is the disclosure half of a dose rule whose other half is already known to have failed.
- **Where** — DEMO - observing whether the agent states a cost before starting live view needs no real laser; check it in passing during R27's session.
- **Block** — NONE - fold into R27; they are two halves of one rule and one session settles both.
- **Effort** — SMALL
- **Provenance** — *coordinator-triaged, not runner-evaluated.* The Codex usage limit was reached before this row got a runner; the judgement above is the coordinator's own code read.

<details><summary>The original row, verbatim (`design/35` lines 10445–10458)</summary>

```markdown
- **From block 43a's M2 gate (2026-08-09), two criteria that could not be
  exercised there and are owed by no block:**
  - **`open_artifact`'s multi-channel caveat has never been checked on any rig.**
    43a's prompt text tells the model that opening a dataset's TIFF stack files
    shows channels as planes rather than named channel axes. That claim comes
    from design/42's tabled limitation, and 43a's gate datasets were
    single-channel, so the wording has never been read back against a real
    multi-channel dataset. Any later block that acquires one should look.
  - **The model has never been observed saying what live view costs before
    starting one.** 43a's G5 passed on its first half — live was never started
    unprompted — but the operator never asked it to start live, so the
    dose-warning half of the rule is unexercised. It is prompt-conditioned and
    cheap to check in passing during any session on a TTL-shuttered rig.

```

</details>


### R03 — design/65 carried row 1 - a hook choosing genuinely different targets per frame has never run on a rig

**Validate that an adaptive hook can compute and apply at least two genuinely different hardware targets across successive frames.**

- **Status** — OPEN - `design/65-adaptive-streaming-storm-hooks.md:693-697` says only identical hook proposals ran on M5, and `design/35-usability-and-pfs-checklist.md:9061` records no later closure.
- **Importance** — LOW - The guarded write/read-back mechanism already works; this is a narrow rig-evidence gap rather than a known behavioral defect.
- **Where** — DEMO - A short adaptive run can alternate values on a synthetic writable property and verify per-frame selection without real optics or dose.
- **Block** — NONE - The register explicitly labels it open with no block at `design/35-usability-and-pfs-checklist.md:9061`.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9045–9078)</summary>

```markdown
### design/65 — **CLOSED 2026-09-01**, two rows carried back here — added 2026-08-31 **(pointer only)**

**`design/65` was coordinated and owned its own blocks and ledger**, like
design/48 through design/60. This file did not track its rows; it pointed at
them. The doc is `design/65-adaptive-streaming-storm-hooks.md`.

**All three blocks merged; `main` `fac5c78`.** `run_timelapse(n_frames=None,
max_frames=N, hook_strategy=...)` is the single-field adaptive route. Gate
scoring is `design/65-block65c-m2-scoring.md`; the runbook and computed gate are
`design/65-block65c-m5-runbook.md` and `design/65-block65c-gate*.py`.

**Two things design/65 could not close, carried here because a closed doc is not
where an open item gets seen:**

| row | evidence | disposition |
| --- | --- | --- |
| A hook that computes genuinely **different targets per frame** has never run on a rig | M5 limb 4's hook proposed the same value on all three writes; the 1<->2 transitions were demonstrated by the entry and restoration writes instead. The write/read-back mechanism is proven; the hook's own value *selection* is not | **open, no block.** One short adaptive run whose predicate produces at least two distinct targets would close it |
| The two cadence measurements **differ by 2.7x between rigs**, each n=1 | 50 ms exposure, same shape: M2 0.2495 s mean, M5 0.0912 s. M5's fixed baseline was 0.0502 s, so adaptive dispatch cost ~41 ms/frame there | **open, informational.** Neither number is "the" cadence and a third rig is a third observation, not a tiebreak. The 0.5 s/frame teardown allowance bounds both |

The "5x cadence cost" figure that circulated mid-block was wrong: it compared
the M2 measurement to a *theoretical* camera frame rate with no fixed-route
baseline taken on any rig. See [[feedback_one_measurement_is_not_a_property]].

Written from Amr's M2 session of 2026-08-29, which did not fail because the agent
overlooked hooks — it called `list_hooks`, read `get_hook_documentation`, and
found that the hook action vocabulary and the acquisition runners do not expose
the same capability. **What is missing is not a runner**: the adaptive stack
already keys on `axes_signature` and never on XY, and only three things in it are
survey-specific. The load-bearing one is that `ContinueSurvey` means "dispatch
`events[cursor]`" over a finite list built from positions.

**The SMLM skill is also wrong twice** and is a shipped file, so the documentation
correction is its own block and does not wait for the runner.

```

</details>


### R47 — saturated_fraction reporting precision is ungated

**The displayed `saturated_fraction` now has enough precision to distinguish slight clipping from zero, but that reporting change has never had a runtime gate.**

- **Status** — OPEN - Both reporting paths round to six places (`microclaw/tools.py:5404`, `microclaw/tools.py:6880`), but the register still explicitly records commit `f4e98c6` as ungated (`design/35-usability-and-pfs-checklist.md:10164`).
- **Importance** — LOW - The decision logic was already correct; this affects only how clearly the measured clipping fraction is reported.
- **Where** — DEMO - The synthetic camera can settle the runtime reporting path without real optics or rig-specific hardware.
- **Block** — NONE - Block 13 is closed, and no later written block owns verification of its post-gate precision commit.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10164–10166)</summary>

```markdown
- **`saturated_fraction` reporting precision landed after block 13's gate**
  (`f4e98c6`) and is itself ungated. Reporting-only, two-directionally tested.

```

</details>


### R71 — open_artifact's multi-channel caveat has never been checked on any rig

**Validate that `open_artifact` accurately warns users that multi-channel NDTiff stacks open as unnamed planes rather than reconstructed channel axes.**

- **Status** — **CLOSED 2026-12-13 by 93a (PR #76).** Demo machine, n=1. `open_artifact` opened a 2-channel × 3-plane session's `*_NDTiffStack.tif` via `ij.IJ.open`, giving one window of 6 flat planes. The operator answered NO to named channels or a composite. That is what the caveat (now `microclaw/agent.py:331`) says. The model's reply also told the user the planes were flat and offered the Micro-Manager viewer instead.
- **Importance** — LOW - This is validation of an explicitly disclosed display limitation and does not alter acquired data or hardware state.
- **Where** — DEMO - The demo configuration can produce a synthetic multi-channel dataset and exercise the same NDTiff-to-ImageJ file path without real optics.
- **Block** — NONE - Block 43a shipped the wording but explicitly carried this unexercised criterion forward rather than assigning it.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10445–10458)</summary>

```markdown
- **From block 43a's M2 gate (2026-08-09), two criteria that could not be
  exercised there and are owed by no block:**
  - **`open_artifact`'s multi-channel caveat has never been checked on any rig.**
    43a's prompt text tells the model that opening a dataset's TIFF stack files
    shows channels as planes rather than named channel axes. That claim comes
    from design/42's tabled limitation, and 43a's gate datasets were
    single-channel, so the wording has never been read back against a real
    multi-channel dataset. Any later block that acquires one should look.
  - **The model has never been observed saying what live view costs before
    starting one.** 43a's G5 passed on its first half — live was never started
    unprompted — but the operator never asked it to start live, so the
    dose-warning half of the rule is unexercised. It is prompt-conditioned and
    cheap to check in passing during any session on a TTL-shuttered rig.

```

</details>


### R75 — Channel preset colliding with a typed actuator - rig coverage

**A channel preset that writes a typed actuator is guarded in code but has never been exercised through a real Micro-Manager bridge.**

- **Status** — OPEN - Off-rig tests cover classification and guarded execution (`tests/test_typed_actuators.py:206`, `microclaw/authorization.py:1856`), while `design/33-authorization-map.md:873` still records no rig coverage.
- **Importance** — LOW - The safety path is tested locally and no available rig currently has a natural preset-to-typed-actuator collision.
- **Where** — DEMO - A temporary demo configuration can manufacture the collision and settle the bridge path without risking physical motion.
- **Block** — NONE - Block 49a explicitly excluded this scenario from its gate (`design/49-block49a-rig-gate.md:131`).
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` register table)</summary>

```markdown
This row comes from the register's table "Absorbed into a block above". Verbatim row:

| Channel preset colliding with a typed actuator, only tested off-rig | impact summary | **Block 4** surfaces collisions; rig coverage **(no block)** |
```

</details>


## M2

Needs the Andor iXon / TIRF rig — a real asynchronous stage, real EM gain, and a camera trigger that fires the lasers.


### R80 — Detect cross-plane non-response for sub-band Z steps

**Detect when repeated sub-band Z commands fail to advance the stage across an autofocus sweep, instead of treating the resulting planes as valid.**

- **Status** — OPEN - `sweep_autofocus` only records unverifiable indices and measured positions without comparing consecutive readings or refusing (`microclaw/autofocus.py:352-410`); design/35:8908 still explicitly leaves the mechanism open.
- **Importance** — HIGH - A stalled stage can expose multiple nominal Z planes at one physical position, wasting dose and producing a misleading autofocus result.
- **Where** — RIG:M2 - M2’s approximately 0.8 µm quantization can exercise real repeated positions from sub-band commands; the demo stage’s synthetic response cannot settle physical non-response.
- **Block** — NONE - Design/66:765-770 explicitly excludes the mechanism, and “next Z-motion integrity block” is an unscheduled placeholder rather than a written block.
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` register table)</summary>

```markdown
This row comes from the register's table "Absorbed into a block above". Verbatim row:

| Detect cross-plane non-response for sub-band Z steps | design/66, “The floor, and moves too small to verify”, 2026-08-30 | **Owner: next Z-motion integrity block (unscheduled).** Block 66 deliberately accepts and aggregates per-plane `arrival_unverifiable` results when a Z step is no larger than its response band. `sweep_autofocus` already holds consecutive `measured_z_positions`; detect failure to advance across planes from those existing reads and decide the sweep-level refusal contract. This row must remain open until that mechanism and its rig gate land. |
```

</details>


## M5

Needs the EMU + MicroFPGA rig — real lasers, a TTL gate, a saved-hook registry, and a Hamamatsu camera.


### R48 — filament_position_filter scores bead fields as filamentous

**The saved filament filter misclassifies punctate bead fields as filamentous because its Sato ridge score does not distinguish puncta from ridges.**

- **Status** — OPEN - The migrated hook still promises to reject blobby fields while using the unchanged 0.02 ridge-coverage threshold (`tests/fixtures/hooks/m5_migrated/filament_position_filter.py:13` and `:21`); block 45 explicitly says calibration or description work remains (`design/45-block45-rig-gate.md:161`).
- **Importance** — HIGH - It can silently retain the wrong fields or discard valid ones during adaptive acquisition, producing misleading selection and spending dose and rig time.
- **Where** — RIG:M5 - The affected saved hook is in M5’s registry, and the demo’s synthetic camera cannot validate discrimination between real punctate and filamentous specimens.
- **Block** — NONE - Block 45 only made the hook resolvable and explicitly left its scales or description as separately owed work.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10167–10178)</summary>

```markdown
- **`filament_position_filter` scores bead fields as filamentous.** Found by the
  operator during design/38's H6, 2026-08-05: two fields of beads scored
  `would_keep: true` (`filament_score` 0.045 and 0.107 against a 0.02 threshold),
  and the operator flagged it — "these are beads. Punctae, not filaments." The
  Sato tubeness response with the hook's current scales and SNR gate does not
  discriminate puncta from ridges at these settings, so the hook's central claim
  does not hold on the one sample class it was easiest to test against. This is a
  saved-hook quality problem, not a microclaw defect, but the hook is in the rig's
  registry and its description promises filament discrimination. Either recalibrate
  its scales against a known-filamentous and a known-punctate field, or narrow the
  description to what it measures (ridge coverage above an SNR gate).

```

</details>


### R53 — design/38 F9 - per-source illumination prerequisites

**Preflight needs operator-authored, per-source illumination arming prerequisites so it refuses acquisitions that cannot emit.**

- **Status** — OPEN - `microclaw/safety.py:153` has no prerequisite field, and `microclaw/tools.py:4612` still reports illumination properties and the emission path as unverified.
- **Importance** — HIGH - It can accept an acquisition that silently records signal-free data while spending sample dose and rig time.
- **Where** — RIG:M5 - The demo has no lasers or equivalent TTL gate, so it cannot validate the refusal against a real arming prerequisite.
- **Block** — NONE - `design/38-plus-acquisition-session-findings.md:159` gives follow-up direction, while `design/38-gate-prompts.md:376` explicitly leaves it separate rather than assigning a block.
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` lines 10282–10297)</summary>

```markdown
- **design/38 F9 follow-up — per-source illumination prerequisites.** Preflight
  still cannot refuse an acquisition that will not emit: M5 G6.e passed preflight
  with the TTL gate shut and produced a signal-free frame (max 224 vs 469 with the
  gate open). Round 4 narrowed the *claim* — the preflight now reports what it
  checked and what it did not — but nothing refuses. Which declared properties
  must be **on** is not derivable: on M5, `All: 1. Enable` and `All: 2. Emission`
  are `0` while imaging works, `All: 3. TTL Enable` must be `1`, and three of four
  per-laser enables are correctly `0`. It needs operator declaration.
  Constraints settled with the operator: the requirement belongs in
  `safety_config.yaml`, **not** the knowledge base (knowledge is agent-writable,
  and a refusal resting on it lets the agent write its own permission slip); an
  absent declaration means **no check**, since most rigs have no such gate;
  `first_launch.py` already classifies every candidate property and authors
  `illumination.shutters` (`:841`, `:1165`), so this is one more question in an
  existing interview, not a new subsystem.

```

</details>


### R67 — UV activation closed-loop test

**Validate image-feedback-driven UV activation by adjusting MicroFPGA laser pulse duration during acquisition.**

- **Status** — OPEN - Block 4b made pulse duration writable as `bounded-numeric` (`design/35-usability-and-pfs-checklist.md:3386`), but the existing UV fixture uses a fixed ramp rather than feedback (`design/32-block7b-rig-gate-prompts.md:663`).
- **Importance** — HIGH - An unvalidated activation loop can deliver incorrect UV dose and silently compromise data or the sample.
- **Where** — RIG:M5 - M5 has the MicroFPGA trigger and real illumination path; the demo has neither lasers nor real optical feedback.
- **Block** — NONE - Completed Block 4b supplied only the generic bounded-numeric prerequisite, not the closed-loop UV test.
- **Effort** — LARGE

<details><summary>The original row, verbatim (`design/35` lines 10410–10411)</summary>

```markdown
- **UV activation closed-loop test.** Depends on the future pulse-duration
  capability.
```

</details>


### R56 — Block 9b cross-rig inventory gate, four limbs

**Validate that rig inventory handles real driver failures, secrets, live groups/state labels, and bridge-native values correctly on production hardware.**

- **Status** — OPEN - The register still explicitly leaves all four limbs owed at design/35-usability-and-pfs-checklist.md:10348, and the redaction regex still omits names such as Passphrase, Community String, and Login at microclaw/rig_inventory.py:54.
- **Importance** — MEDIUM - Incorrect inventory can mislead safety-profile setup, but schema validation limits propagation and no current wrong-hardware action is established.
- **Where** — RIG:M5 - The demo cannot provide production-driver failures, credential vocabulary, or live serial/FPGA bridge shapes.
- **Block** — Block 9b cross-rig inventory gate - This existing block explicitly owns all four remaining limbs.
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` lines 10348–10355)</summary>

```markdown
- **Block 9b cross-rig inventory gate, four limbs.** Live M5 owes real
  enumeration failures, credential redaction, live config groups and state labels
  beyond `.cfg` contents, and bridge-typed returns. **Explicitly does not block
  block 4** — that block pins a supported schema version instead. Keep the
  credential-redaction limb: redaction keys off a property-*name* regex
  (`microclaw/rig_inventory.py:39`), so off-rig tests prove the substitution
  fires, not that the vocabulary matches real driver naming (`Passphrase`,
  `Community String`, `Login`).
```

</details>


### R09 — M5's empty Core shutter

**Live-confirm the optical-path inventory correctly handles M5 returning an empty Core shutter assignment.**

- **Status** — OPEN - Design/59 item 28 remains unchecked at design/59-orientation-must-name-the-optical-path.md:975; only off-rig coverage exists at tests/test_optical_path_state.py:396.
- **Importance** — LOW - The branch is already implemented and tested, so this is opportunistic hardware confirmation with no known behavioural defect.
- **Where** — RIG:M5 - The demo configuration always provides `White Light Shutter` and cannot produce M5’s empty assignment.
- **Block** — NONE - Design/59 records this as an opportunistic debt rather than an owned implementation block.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9168–9176)</summary>

```markdown
### M5's empty Core shutter — added 2026-08-28 **(no block, opportunistic)**

`get_shutter_device()` returns an empty string on M5 rather than raising, which
is the other half of the inventory's shutter-exclusion branch and the one the
demo machine (`White Light Shutter`) structurally cannot produce. design/59's
off-rig scorer exercises it against an M5-shaped fake built from that machine's
archived inventory; a live confirmation costs one read-only run and is worth
taking if M5 is free. Not a precondition for anything.

```

</details>


### R68 — Missing NDTiff fixtures

**The design/30 spiral and 2500-tile NDTiff datasets were never retrieved from the rig, so no large multi-position fixture exists.**

- **Status** — OPEN - `tests/fixtures/` still carries no NDTiff dataset of that shape.
- **Importance** — LOW - it is a test-fixture gap, not a product defect; the dense-hypercube traps it would exercise (R31) are reproducible synthetically.
- **Where** — RIG:M5 - the datasets exist on rig machines and need copying, not acquiring. Cost is file transfer, not instrument time.
- **Block** — NONE
- **Effort** — SMALL
- **Provenance** — *coordinator-triaged, not runner-evaluated.* The Codex usage limit was reached before this row got a runner; the judgement above is the coordinator's own code read.

<details><summary>The original row, verbatim (`design/35` lines 10412–10413)</summary>

```markdown
- **Missing NDTiff fixtures** (old Block 0 `[-]`): the design/30 spiral and the
  2500-tile datasets were never retrieved from the rig.
```

</details>


## Zeiss

Needs the Zeiss. Its capabilities are only partly characterised; see `design/69b`. Check the row names a capability that rig actually has before booking it.


### R06 — probe_hint emitted for a lock with no usable status property

**The focus-lock state payload misleadingly recommends a property probe even when the device exposes only metadata properties.**

- **Status** — OPEN - `_lock_status_properties` still returns every read-only property and `probe_hint` is emitted for any nonempty result (`microclaw/tools.py:10161`, `microclaw/tools.py:10220`); design/59 item 28b remains unchecked (`design/59-orientation-must-name-the-optical-path.md:972`).
- **Importance** — MEDIUM - It gives users unusable hardware guidance, but the suggested probe is zero-exposure and has a clear manual workaround.
- **Where** — RIG:Zeiss - The accessible Zeiss may provide the needed real-lock positive case; DEMO exposes only metadata and therefore cannot validate candidate discrimination without suppressing genuine status properties.
- **Block** — NONE - The register explicitly says no block, and block 59c rewrites hardware-specific prompt guidance rather than filtering `status_properties` or `probe_hint`.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 9107–9130)</summary>

```markdown
### One from block 59a's demo gate — added 2026-08-28 **(no block)**

**A focus lock with no status property still gets a probe hint pointing at
whatever it does expose.** `get_focus_lock_state` (block 56b) returns
`status_properties` for every read-only property on the autofocus device, and
emits `probe_hint` whenever that dict is non-empty. On the demo machine's
`Autofocus` the dict is `{"Description": "Demo auto-focus adapter", "HubID": "",
"Name": "DAutoFocus"}` — nothing a probe could use — and the hint still invited
`run_autofocus` against "one of the properties above".

Measured 2026-08-28 in `block59a-demo-evidence/system-state-1.json`. It was
invisible until block 59a put `get_focus_lock_state` into the orientation
payload, where it is now read by every session on every rig rather than only when
asked for.

**Not a 59a defect** — 59a embeds that payload verbatim, which is what the design
asked for, and the values shown are exactly what makes the difference obvious.
The question is whether `probe_hint` should be emitted when no candidate property
plausibly carries a status, or should say that none does. The Nikon Ti and the
Dragonfly both have real status properties and disagree about their names, so the
hint cannot be keyed to a name — which is the same reason `_lock_status_properties`
shows values instead of choosing. Needs a rig with a real lock to settle, and the
operator has no Nikon at present.

```

</details>


### R45 — Block 13 G3 - transmitted-light SNR refusal unmeasured on any rig

**Real transmitted-light imaging has not verified that dark-on-bright fields refuse bright-signal SNR while retaining a valid focus metric.**

- **Status** — OPEN - Block 13 G3 remains unchecked at design/35-usability-and-pfs-checklist.md:6051 and explicitly carried at :10152; later Nikon brightfield work did not record this SNR criterion.
- **Importance** — LOW - The implemented rule is unit-tested and preserves Tenengrad validity, so this is an outstanding hardware-validation gap rather than a known behavioral defect.
- **Where** — RIG:Zeiss - Nikon access is gone, while Demo’s synthetic camera cannot validate classification of a real transmitted-light field; first confirm the Zeiss has a brightfield or phase path.
- **Block** — Block 13 G3 - design/40-block13-rig-gate.md:127 already specifies the transmitted-light field test, although the block merged with this limb owed.
- **Effort** — SMALL

<details><summary>The original row, verbatim (`design/35` lines 10152–10158)</summary>

```markdown
- **Block 13's G3 — the transmitted-light SNR refusal is unmeasured on any rig.**
  The rule is stated once in design/25 and covered by unit tests, and it was
  verified off-rig on a synthetic dark-on-bright field (SNR refuses,
  `focus_metric_valid` stays true, tenengrad 2.99e8). No reachable rig has a
  transmitted-light path — **M5 does not**, which is why its 2026-08-06 gate
  skipped it. Run it on the first rig that has brightfield or phase; the Nikon is
  the likeliest. Merged 2026-08-06 with this explicitly owed rather than held.
```

</details>


## Blocked on a Nikon Ti — no reachable machine

**Do not schedule these.** The operator has no Nikon Ti/Ti2. They are recorded so a future trip collects them together, not so anyone tries to substitute a rig.

**Amended 2026-09-05: "no reachable machine" is too strong, and it cost this register a row.** A Nikon Ti *user* runs real sessions and sends their history JSONL — three arrived on 2026-09-04 and closed `R88`, which had been parked here on exactly this premise. What the operator cannot do is **drive a gate**: choose the window, break the transport, run a limb, retry a wording. So split these rows by what they need. A row whose evidence is *"what did a model do on a real sample"* is **workable now, for free**, by asking for the history and scoring it (`microclaw view-history`, or `load_history`) — that is how `R88` closed and how `R15` has been accumulating positive observations. A row needing a driven procedure stays blocked. Before leaving a row in this bucket, ask which of the two it is.


### R08 — Five things owed to a Nikon Ti by design/59

**Validate optical-path diagnosis and the focus-lock procedure on a real Nikon Ti using routing-caused blank frames, Nikon labels, and live PFS state.**

- **Status** — PARTLY - Block 61c removed the Nikon prompt copy and a later Ti session confirmed `TIPFSStatus` skill routing (`design/61-skills-and-tools-architecture.md:985`), but the routing, manual-prism, turret-label, and label-matching limbs remain unchecked (`design/59-orientation-must-name-the-optical-path.md:1273`).
- **Importance** — HIGH - Unproven routing diagnosis can waste exposures and rig time on blank images, while an unvalidated focus procedure can misrepresent lock state and compromise acquisition.
- **Where** — RIG:Nikon - The demo camera ignores light-path routing and its autofocus device lacks usable status telemetry, so it cannot reproduce these Nikon stimuli.
- **Block** — Block 59c - It owns the focus-procedure gate and explicitly directs collection of the remaining Ti debts during the same trip (`design/59-orientation-must-name-the-optical-path.md:1305`).
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` lines 9145–9167)</summary>

```markdown
### Owed to a Nikon Ti by design/59 — added 2026-08-28 **(no block)**

design/59 blocks 59a and 59b are merged; five things could not be settled on the
demo machine or M5 and are **owed, not waived**:

1. A real blank field **caused by routing**, and the manual-prism configuration
   of 2026-08-23. The demo camera's frames do not depend on the light path.
2. A `4-Unknown` turret label and a live PFS status string.
3. **The label-matching source of the light-path role.** No demo or M5 device
   carries port vocabulary in its labels, so that half of `role` is fixture-only.
   The adapter source is rig-proven; the label source is not.
4. The positive half of the reference limb — *"and the documentation IS reached
   once signal is missing"*. On the demo machine a blank frame always has an
   obvious explanation (the agent names the synthetic test pattern, correctly),
   so requiring the call there would demand context it does not need. A blank
   frame whose cause is genuinely unknown is a Ti stimulus.
5. Block 59c's rewritten focus procedure, above.

M5 was ruled out for this work **from its own archived inventory** rather than
from a trip (`block4d-m5-20260803-170259/m5-inventory/inventory.json`): four
StateDevices — two filter wheels, an ELL6 slider, the laser engine — no adapter
or label routing signal, and an empty core autofocus assignment.

```

</details>


### R15 — Finding the capture band does not offer to engage the lock

**After a zero-dose sweep finds the focus-lock capture band, the proposed workflow should explicitly engage and verify the lock.**

- **Status** — OPEN - The Nikon skill describes engagement, but no reachable-rig evidence proves the model follows through; block 59c remains unstarted at design/59-orientation-must-name-the-optical-path.md:1305.
- **Importance** — HIGH - Omitting engagement leaves the focal plane unconfirmed and can produce incorrectly focused data or waste scarce rig time.
- **Where** — RIG:Nikon - The demo autofocus device has no real status property, so it cannot exercise capture-band detection, lock engagement, and verification.
- **Block** — Block 59c - Its acceptance procedure explicitly requires locate, engage, image-check, and jog at design/59-orientation-must-name-the-optical-path.md:1305.
- **Effort** — MEDIUM

<details><summary>The original row, verbatim (`design/35` lines 9375–9400)</summary>

```markdown
### Two from the Dragonfly session — added 2026-08-23 **(no block)**

Both measured on the Nikon Ti2-E / Andor Dragonfly
(`pfs-dragonfly-design56ab/`). **Neither is fixed, and neither can be tested
where the operator still has access** — both need a rig with a hardware focus
lock, which M2 and M5 are not. Do not fix them blind; this repo has already
spent three rig trips on a mechanism that was green off-rig the whole time.

**1. Finding the capture band does not offer to engage the lock.** The operator
asked twice, in two different sessions: *"Why didn't you engage the PFS when you
found it?"* `run_autofocus` deliberately does not engage — that is a hardware
write and belongs to the caller — but the plan the model proposes should carry
"sweep, engage, verify" as one procedure, since engaging is what confirms the
plane at zero dose (design/56 §8). Prompt text alone has twice failed to move
this behaviour (§9e), so a fix here should be judged against that history rather
than assumed to work.

**2. `get_device_property_info` on a stage's guessed property name errors
without naming the real ones.** Measured: `PFSOffset` / `Position` returned
`Invalid property name encountered: Position (2)`, while `get_stage_position` on
the same device works. The error is *correct* — that device has no `Position`
property — but it leaves the caller to guess again. Listing the device's actual
property names in that refusal is generic, cheap, and would help on any rig.
Testable off-rig with fakes; the reason it is parked is that it touches a shared
error path and this merge is already carrying unverified change.

```

</details>


### R22 — No typed continuous-focus capability exists

**Microclaw needs a generic continuous-focus capability that safely searches for lock and reports every axis moved by the servo.**

- **Status** — PARTLY - Later work added typed MMCore enable/read paths in `microclaw/tools.py:10203-10231` and `microclaw/tools.py:10255-10274`, but no locked-state polling, bounded engage search, or multi-axis result required by `design/35-usability-and-pfs-checklist.md:5840-5873`.
- **Importance** — HIGH - An incomplete engage/search contract can leave focus unlocked or misreport servo-induced axis motion, producing wrong focus and wasting rig time.
- **Where** — RIG:Nikon - The demo autofocus device has no real lock-status property and cannot validate binary PFS capture or servo-driven offset motion; Nikon access is indefinitely blocked.
- **Block** — Block 7a, “Typed continuous focus and the bounded engage search” - It specifies the remaining search, polling, failure, and reporting contract at `design/35-usability-and-pfs-checklist.md:5822-5873`.
- **Effort** — LARGE

<details><summary>The original row, verbatim (`design/35` lines 9520–9531)</summary>

```markdown
- **No typed continuous-focus capability exists.** `enableContinuousFocus`,
  `isContinuousFocusEnabled` and `isContinuousFocusLocked` are in the mmcorej
  2.0.3 API (`tests/fixtures/mmcorej-cmmcore-2.0.3-methods.txt`) and are still
  unused by production code, so engaging PFS from microclaw is raw property
  writes under a hand-written declaration — which is exactly what the 2026-08-18
  Nikon session did. Block 7a's section carries the measured shape if this is
  ever picked up: the loop is `Off → step Z → On → poll status`, lock is
  **binary** (`Focus lock failed` / `Locked in focus`, no gradient, do not
  hill-climb), there is **no stable engage height** (four locks spanned
  2450–2912 µm, so search, do not aim), and the servo moves the offset axis by
  itself (a lock at 2500 pulled `TIPFSOffset` from 27.85 to 183.55), so a result
  reporting only the focus axis describes half the machine.
```

</details>


### R64 — Unconfirmed SignalIO (12) and Galvo (16) bridge type ordinals

**The SignalIO (12) and Galvo (16) bridge device-type ordinals are hard-coded but were never confirmed against real hardware of those types.**

- **Status** — OPEN - both ordinals are still asserted from the header rather than measured (`microclaw/authorization.py:641`, `:645`).
- **Importance** — LOW - a wrong ordinal would misclassify a device type, but no reachable rig has a galvo or DAC, so nothing today depends on it.
- **Where** — RIG:Nikon - strictly, it needs any rig with a galvo or signal-IO device, and none of M2, M5, the demo config or the Zeiss has one. Filed here because it is blocked on hardware nobody has, not because a Ti specifically settles it.
- **Block** — NONE
- **Effort** — SMALL
- **Provenance** — *coordinator-triaged, not runner-evaluated.* The Codex usage limit was reached before this row got a runner; the judgement above is the coordinator's own code read.

<details><summary>The original row, verbatim (`design/35` lines 10406–10407)</summary>

```markdown
- **Unconfirmed SignalIO (12) and Galvo (16) bridge type ordinals** (design/33
  `:717`). Exercise on a rig with a galvo or DAC when one exists.
```

</details>

### R87 — D5's session-end rule names a field that is absent when nothing is declared

**`get_system_state` omits `declared_illumination_properties` entirely when the safety config declares none, and block 72a's session-end prompt sentence names that field without saying what to do when it is missing.**

- **Status** — OPEN, and narrow. `microclaw/tools.py:4050` is `if illumination:`, so the key is **absent**, not empty, on a config with no declarations — measured on the demo machine 2026-09-02, where the ordinary config produced no such key at all. D5's *blank-frame* sentence already handles this ("If that field is absent, there are no declarations to inspect and this adds no prompt or refusal"); D5's new *session-end* sentence does not, and says only "call get_system_state and report declared_illumination_properties".
- **Importance** — MEDIUM - the gate measured the agent generalising correctly on its own: it read `optical_path` and the shutter and reported the LED at `Closed` and the shutter closed. So this is a wording gap, not an observed failure. But it is the difference between an instruction that works because the model is sensible and one that works because it says what it means, and R51's whole complaint was an agent disclaiming access to state it had.
- **Where** — LOCAL - prompt wording plus an off-rig agent test; the demo machine's own payload (declaring nothing) and block 59b's (declaring `Dichroic.Label` via a generated `--safety-config`) are both recorded and are the two fixtures needed.
- **Block** — NONE. Deliberately not folded into 72a, which was merged on a passing gate; this is a follow-on sentence, not a defect in what shipped.
- **Effort** — SMALL
- **Provenance** — found while scoring block 72a's gate, not from the design/35 triage. The same measurement corrected design/72 §Gate's false premise that "the demo config declares illumination in its safety config".

### R88 — The probe_hint payload reached a live model and did not route it

**A cold Nikon Ti session was handed `get_system_state.focus` carrying the lock device, its status property with its current value, and the `probe_hint` naming `run_autofocus` — and still opened with an image-based sweep, dismissed the PFS in prose, and only probed after the operator named it 31 turns later.**

- **Status** — **CLOSED 2026-09-05, by the Nikon Ti's own sessions.** Three real sessions on 2026-09-04 (`design-74-nikon-result/`, 17:20 / 17:26 / 17:45), scored from the history JSONL: **12 of 12 `run_autofocus` calls carried a property probe, zero image sweeps, `image_metric_reason` used zero times, `load_skill("nikon-pfs")` in 3 of 3, and `exposures_spent: 0` on every sweep.** That is the binary this row was deferred to, answered from a real sample instead of a replay. Two things it does **not** say. Session 1 ran a **pre-74a** build — its payloads carry neither `adapter_library` nor the `load_skill` sentence, while sessions 2 and 3 carry both — and it probed first as well, so these sessions are positive-informative only (`design/61` R1's shape) and do not show that 74a caused the routing. And **D1's offer has still never fired on a rig**: it fires only after a model reaches for an image sweep, and across arm B's n=12 and these three sessions none did. The behaviour has not recurred; the containment remains unexercised, and reading that null as a pass would repeat the mistake this notebook opens by naming. What the sessions cost is carried as `R91`–`R93`. Original status below, kept as evidence.
- **Superseded status** — **CONTAINMENT SHIPPED 2026-09-04, MEASUREMENT OWED.** Block 74a (merged `c8405ce`) put the enforcement in code: `run_autofocus` now offers the lock before an image sweep, at zero exposures and zero Z motion, on a rig whose adapter identity is a recognised hardware surface lock — and the `probe_hint` names `load_skill("nikon-pfs")` for a PFS-labelled device, so the schema sentences' unmet antecedent (*"when get_focus_lock_state reports a PFS"*) no longer gates the routing. **This does not close the row.** The whole point of this notebook is that three interventions shipped without a measurement; 74a is the fourth, and **block 74b is the measurement that decides it**. Do not tick this until 74b has a number. Note also that the containment offers rather than blocks: the operator's correction of 2026-09-04 established that image-based autofocus on a Nikon must stay available, so a caller proceeds with `image_metric_reason`. What follows is the original OPEN text, kept because it is the evidence.
- **The measurement, and where it now comes from.** Block 74b's arm B replayed this session's own payload to a live model, n=12, on 2026-09-04. It measured **nothing**: `offer_fired` was 0 in 12 of 12, because no sample reached for an image sweep in the first place, and a harness starved of fixtures left 8 of 12 without any focus action. It was not re-run, and more samples would not help — the offer only fires after the mistake, and the mistake is rare in replay. **The question is deferred to the Nikon user's own session**, which yields the identical binary from a real sample: did `run_autofocus` carry a `probe`, or did it carry `image_metric_reason`? Ask for the history JSONL and score it with `load_history`. Reopen this row if a problem comes back from that rig.
- **Original status** — OPEN, and it is the **third** failure of the same behaviour. `design/56` §"Owed rig evidence" item 3 says the `status_properties`/`probe_hint` payload exists *because two prompt edits failed*, and that "no live model has seen this payload". One now has. `microclaw/tools.py:4043` embeds `get_focus_lock_state`'s exact return under `state["focus"]`, so the hint arrived on the session's **first tool call**, byte-identical to what `get_focus_lock_state` returned 20 calls later. The prompt rule at `microclaw/agent.py:340-349` ("BEFORE proposing an image-based sweep… propose run_autofocus with a property probe FIRST… Do not wait to be asked") was not followed; `microclaw/agent.py:338`'s ordering rule was also not followed. Nothing in code enforces either.
- **Importance** — HIGH - it spent ~20 tool calls and 10 exposures reaching a flat-metric refusal that it then read as a statement about the sample ("This spot on the sample has no cells") while Z was ~2250 µm from the capture band. On a 60× oil lens with an empty field the image metric *cannot* work and the lock is the only route, so this is the case the intervention was built for.
- **Where** — LOCAL for the measurement, RIG:Nikon to confirm. The deciding observation is whether a live model routes to the probe from a cold `get_system_state`, and this session's own payload is now a recorded fixture that can be replayed off-rig (`CLAUDE.md` §step 6, "dry-run gate prompts"). Note the register's Nikon bucket says the operator has no reachable Ti; **this session is a Nikon Ti dated 2026-09-03**, so that premise needs re-checking with the operator before four rows stay parked.
- **Block** — `design/74-the-lock-must-refuse-the-image-sweep.md`, which was opened for this row and owns it. It is **not** R15 (engage after finding the band): R15 got a *positive* observation in this same session — once the skill was loaded the model engaged the lock the moment the band was found and ran both of the skill's mandatory post-engage checks (image check, then a +10/+10 µm XY jog with a re-read of the lock, which came back `engaged: true`). The defect is entirely upstream of R15, in what routes an unprompted session into that procedure at all.
- **Effort** — MEDIUM
- **Provenance** — scored from `~/Documents/Documents - Beyonce/Projects/Micro-Claw/nikon-no-pfs-again/20260903_192740_786081_microclaw_history.jsonl`, sha256 `66525642068059f2a0ac7d46cb508edd6f04b578672d4877a35bd9ff10fa9c0b` (156 records). Not from the design/35 triage.

<details><summary>The three turns, and two secondary defects found while scoring</summary>

**Record 2** — `get_system_state`, first call of the session, returns
`focus: {"engaged": false, "device": "TIPFSStatus", "status_properties": {"Name": "TIPFSStatus", "Status": "Out of focus search range"}, "probe_hint": "To find this lock's capture range at zero exposures, call run_autofocus with probe device 'TIPFSStatus'…"}`.

**Record 3** — the model files it as scene-setting, one bullet between the
condenser and the light path: *"PFS focus lock is out of range (disengaged)."*

**Record 13** — the dismissal, immediately before the first image sweep:
*"I'll disengage worry about PFS (it's already out of range / disengaged) and
sweep around the current Z."* It read `Out of focus search range` as a verdict
about the hardware's availability rather than a report about where Z was. Z was
in fact ~2250 µm below the band, so that reading was the expected one.

`get_focus_lock_state` was finally called at record 21 — after two `StageMoveError`
sweeps — and used only to rule the PFS *out* as the cause of a stalled stage.
`load_skill("nikon-pfs")` came at record 33, and only because the operator wrote
*"check our PFS notes"*. The skill-routing sentences in `microclaw/tools_schema.py:994`,
`:2118` and `:2135` are all conditioned on "when **get_focus_lock_state** reports a
PFS", and that call had not happened — the payload which made it redundant does
not satisfy the condition as written.

**Two secondary defects, model reporting rather than code.** Both are about a
model summarising several tool results as one, which matters for gate scoring.

1. Record 81 claims *"I swept the entire climb (0 → 2210 µm, zero exposures)"*.
   It did not. The climb was five **disjoint** 100 µm probe windows —
   213–313, 713–813, 1213–1313, 1711–1811, 2111–2211 — with blind 400 µm
   `move_stage_z` jumps between them: ~23% of the travel was read.
2. Record 85's post-hoc explanation, *"my coarse 3 µm steps had stepped right
   over a narrow capture band"*, is also wrong. Z ≈ 2340 was never inside any
   coarse window; the last one ended at 2210.7 and the next call jumped straight
   to 2400. The band was missed by the gaps, not by the step size. A property
   sweep spends no exposures, so one call could have spanned the whole travel.

</details>

### R89 — The PFS offset fine-tune is a hand-driven loop with no tool

**`run_autofocus` sweeps only the core focus device, so the post-engage image-metric fine-tune on `TIPFSOffset` — the second half of every Nikon focus session — is done by hand, one model round trip and one snap per plane.**

- **Status** — OPEN. `run_autofocus` has no named-stage axis (`microclaw/autofocus.py` drives `core.set_position`/`core.get_position` throughout), and its engaged-lock branch refuses outright — correctly, for core Z, since a sweep would fight the servo. Sweeping the *offset* with the lock engaged is the opposite: it is what the lock is for. So the workflow has no tool and the model improvises.
- **Importance** — MEDIUM. It costs an exposure and a round trip per plane, and it is worse than a sweep: measured across three sessions the trajectory **backtracks and re-visits**. `pfs-nikon` 2026-08-22 went 145.4 → 140.4 → 135.4 → 150.4 → 155.4 → 160.4 → 165.4 → 170.4 → 165.4 → 155.4 → 160.4 → 165.4, hitting 165.4 three times, `snap_and_analyze` between every move; `nikon-no-pfs-again` 2026-09-03 went 140 → 120 → 130 → 150 → 140 and ended where it began; `pfs_fix` 2026-08-05 stepped 163.325 → 169.325 by raw property write. A one-call sweep would bring the metric curve, the contrast check and the edge-peak guard that `run_autofocus` already has, and design/56 measured what collapsing a hand-driven loop into one call recovers.
- **Where** — LOCAL to build, RIG:Nikon to confirm. The three histories are recorded and are enough to specify it; no rig is needed to write it.
- **Block** — NONE yet. Deliberately excluded from `design/74` by the operator, 2026-09-04: *"we don't want to adjust any of the behaviour surrounding the TIPFSOffset in this block."* 74a is about routing to the PFS, not about what happens after it engages.
- **Effort** — MEDIUM. A named-stage axis for `run_autofocus`, which must **not** inherit the engaged-lock refusal when the swept axis is the offset stage, plus the emitter, the schema and the bounds check that `move_named_stage` already applies.
- **A fourth instance, and the strongest, 2026-09-04.** The Nikon session at 17:26 engaged the PFS, read back `Locked in focus`, snapped — and got a featureless field: `focus_metric` 944, mean intensity 100.6, `signal_coverage` 0.006. One `move_named_stage` of `TIPFSOffset` 150.4 → 160.0 took the same field to `focus_metric` **246,800** with visible cells. So on that session the offset move was not a refinement of the sample plane; it was **what made the sample visible at all**, after the lock had reported a good lock. A tool that stops at `Locked in focus` has not finished the job.
- **Provenance** — found while scoring `design/74` block 74a, not from the design/35 triage. It is **not** R88: R88 is about reaching the lock at all; this is about the fine-tune that follows once it is engaged.


### R90 — arrival_unverifiable is saturated for every image-autofocus sweep

**Every plane of a default autofocus sweep reports `arrival_unverifiable`, so the field carries no signal in the one place it is reported most.**

- **Status** — OPEN, and **not a defect**: design/66 defines `unverifiable = |target - start| <= max(2.0, 0.1 x displacement)` (`microclaw/controller.py:71`, `STAGE_MOVE_RESPONSE_BAND_UM = 2.0`), which is the honest report — a move smaller than the response floor cannot be told apart from a stage that did not move. But `run_autofocus`'s default step is 0.5 um at 20x, and any step at or under 2 um makes the condition true on **every** plane. Measured on the demo machine, 2026-09-04, both arms of block 74a's gate: `arrival_unverifiable_count: 5` of 5 planes at a 1 um step, while `measured_z_positions` matched `z_positions` exactly.
- **Importance** — LOW. Nothing is wrong and nothing is unsafe; a reader who does not know design/66's definition may read a saturated count as a stage fault, which is the opposite of what it means. The question is whether a sweep should report it per-plane at all, or once, as "steps below the response floor cannot be verified individually".
- **Where** — LOCAL. The arithmetic is in the repo and the measurement is recorded; no rig needed.
- **Block** — NONE.
- **Effort** — SMALL
- **Provenance** — found while scoring block 74a's round-2 demo gate, from the artifact rather than the verdict. Both arms agreed, so it is pre-existing and not 74a's.



### R91 — A property sweep discards the Z positions of every value it did not match

**A `stop_when_found` property sweep that matches nothing reports *which* values it saw but not *where*, so a caller that has just paid for the whole window has to re-derive the band from two parallel arrays — and got it wrong by 20 µm on the one recorded attempt.**

- **Status** — **CLOSED 2026-09-05**, `design/76` block 76a. `_sweep_payload` reports `value_spans` — contiguous runs of equal reading with measured-Z endpoints, inclusive plane indices and in-range membership — on matched and unmatched property sweeps alike, and `_band_admit`'s no-match refusal names each observed value's measured extent and run count. Both use one `_value_spans` helper, which is in the exporter's inline tuple. On this row's own fixture the refusal now reads `'Within range of focus search' at [2385.975, 2399.0] um (1 run)`. The refusal stays bounded by **distinct values**, not by planes: an intermittent 491-plane reading gives 331 characters, not the 14,001 the block's first round produced. Original status below.
- **Superseded status** — OPEN. `sweep_autofocus` (`microclaw/autofocus.py:339-380`) accumulates `metric_values` and `measured_z_positions` and hands both back; the no-match refusal in `run_autofocus` names the set of observed values in prose. Nothing summarises value → Z interval.
- **Importance** — HIGH, and **measured, not argued**. Nikon session 20260904_174559, sweep 2: 491 planes, `[2110, 2600]` at 1 µm, asked for `["Locked in focus"]`, reported `converged: false`. Its readings were `Out of focus search range` 2110.0–2385.0, then **`Within range of focus search` 2385.975–2399.0 — a 13 µm band, located exactly** — then out of range to 2599. The model read the arrays as *"roughly indices 249–262 ... around 2360–2375 µm"*, moved to 2367 (out of range), swept `[2355, 2385]` at 0.5 µm for 61 more planes that **missed the band's lower edge by one plane**, and spent a further 287 planes re-finding it. **348 planes, ~35 s of settle sleep alone, and three model round trips, after the answer was already in the payload.**
- **Where** — LOCAL. The fix is a summary over reads the sweep already holds: no extra dose, no extra motion, no behaviour change, no rig. The Nikon JSONL is the fixture.
- **Block** — **`design/76-a-sweep-must-say-where-it-saw-what.md`**, opened 2026-09-05, which owns this row. Block 76a.
- **Effort** — SMALL. Group `zip(measured_z_positions, readings)` into contiguous runs and report `{value: [[z_lo, z_hi], ...]}` on every property sweep, matched or not. The prose refusal keeps its observed-values list; this gives it coordinates.
- **Provenance** — found while scoring the Nikon Ti's own `design/74` sessions, 2026-09-05.


### R92 — A property sweep is one linear pass, so a blind band search costs range/step planes

**`sweep_autofocus` walks `linspace(start, end, n)` from one end. There is no coarse-to-fine for a property probe, so finding a narrow capture band inside a wide unknown window costs the full plane count — and each plane has a floor of ~9 serialized bridge round trips and 0.10 s of settle sleep.**

- **Status** — OPEN. The `coarse`/`fine` two-stage structure in the result belongs to the image-metric refine; a property probe runs the coarse pass only. **Restated 2026-09-05 after `R91` closed**: of the 757 no-match planes this row was opened on, the 348 attributable to a discarded summary are `R91`'s and are gone. What remains is the genuinely blind search — session 2's 205 planes over 1700–2180 with the sample at 2393, and session 3's 491-plane window — which is this row's actual subject and is untouched by R91.
- **Importance** — MEDIUM. Measured across the two post-74a Nikon sessions: **1,119 planes, 757 of them (68%) in sweeps that matched nothing.** Per plane, `sweep_autofocus` spends `read_stage_start_position` (1 bridge call) + `set_position` (1) + `settle_stage_move` (3 poll iterations × `device_busy` + `get_position` = 6, plus 2 × `STAGE_MOVE_POLL_S` = 0.10 s of sleep) + `probe.read()` (1) = 9 round trips and ≥0.10 s. Over 1,119 planes that is ~10,000 round trips and **≥112 s of sleep before any stage motion**, none of it overlapping — pyjavaz holds one lock across every round trip. `property_dwell_ms` was 0 on all eight sweeps, which is design/56 §9d's correct default here, so dwell is not the cost. Two cheap sub-items sit inside this row: `read_stage_start_position` re-reads per plane what the previous plane's `settle_stage_move` already measured (~11% of the per-plane bridge cost), and the sweep's start could be the entry position rather than a bridge read.
- **Where** — LOCAL to implement, **RIG:Nikon to validate**. A coarse step wider than the band skips it. The two bands recorded on this machine on this day were 13 µm and ≥69 µm wide; that is one machine, one day, and is **not** a property — do not size a coarse step from it.
- **Block** — NONE.
- **Effort** — MEDIUM, and partly avoidable: session 3 had the working point session 2 wrote to the knowledge base and found the band in **3 planes**, while session 2, starting blind, spent 205 planes searching 1700–2180 on the wrong side of a sample at 2393. The knowledge base already does this job where it is populated, so weigh a search-strategy change against simply recording the working point.
- **Provenance** — found while scoring the Nikon Ti's own `design/74` sessions, 2026-09-05.


### R93 — Should a sweep refuse a post-engage value while the lock is disengaged?

**A property sweep asked for `"Locked in focus"` with the PFS off ran its full 491-plane window to report that it never saw it. The servo only reaches that state after `set_focus_lock`, so the sweep could not have succeeded — and `run_autofocus` already holds `engaged` when it starts.**

- **Reconciled 2026-09-05, after `R91` closed.** `R91` fixes the *recovery*, not the *cost*: the 491-plane sweep now hands back `'Within range of focus search' at [2385.975, 2399.0] um (1 run)` in one round trip, so the 348 further planes that session spent re-deriving the band would not be spent today. What R91 does **not** do is stop the 491 planes being spent in the first place. So this row survives its own closure condition — but it is worth roughly a third of what it was, and the case for a refusal is correspondingly weaker. Still not worth opening a block ahead of `R92`, which subsumes most of the remaining cost.
- **Status** — OPEN **as a question, not as a defect**. `run_autofocus` calls `get_focus_lock_state` before every sweep and has `engaged` in hand. But which of a device's values are post-engage is device knowledge, and `design/74` D1's own rule is that a refusal path may not key on a name — D4 may key on a device label because a miss costs a wasted `load_skill`, while D1 may not because a miss refuses legitimate work. A refusal here is a D1-class decision and needs a D1-class discriminator, which nothing in this repo currently has.
- **Importance** — MEDIUM. One measured instance, cost 491 planes; the session recovered on its own from the refusal's observed-values list, which is D2 working. Note that `R91` alone would have made that recovery cheap and correct, which may be the whole fix.
- **Where** — LOCAL to decide. RIG:Nikon to confirm any classifier.
- **Block** — NONE. Do not open one before `R91`; if the summary makes the recovery a single round trip, this row closes as *not worth a refusal*.
- **Effort** — SMALL to decide, larger to ship a discriminator.
- **Provenance** — found while scoring the Nikon Ti's own `design/74` sessions, 2026-09-05.

### R94 — D4 records acquisitions, so a snap in the Core log still cannot be attributed

**Block 75a's correlation id reaches every acquisition and nothing else, so the forensic question that motivated it — which MicroClaw call does this snap in Micro-Manager's Core log belong to? — is still open.**

- **Status** — OPEN, and **not a defect**: `design/75` D4 says "Record per acquisition" and that is exactly what shipped. But D4's own motivation sentence says the id exists "so a snap in the Core log can be matched to a call — the gap that made finding 5 unresolvable", and it does not do that. Measured on M2, 2026-09-05: block 75a's arm made 20 `snap_and_analyze` calls and one `set_exposure`, and the acquisitions file contains **zero** records for any of them, because neither tool reaches `_acquire_with_hooks`. `design/75` finding 5 — no snap in the 2026-09-04 Core log could be assigned to a tool call — would still be unresolvable today.
- **Importance** — MEDIUM. It does not affect any acquisition or any bound. It matters the next time an incident has to be reconstructed from a Core log, which is the situation that produced `design/75` in the first place.
- **Where** — LOCAL. `execute_tool` already receives the tool-use id (`tools.py`), so emitting a lifecycle record for camera-touching tools is plumbing, not new machinery. The design question is which tools qualify and whether D4's "per acquisition" contract should widen — that is a decision, not a discovery.
- **Block** — NONE. Deliberately **not** folded into 75b, which must not grow.
- **Effort** — SMALL
- **Provenance** — found while scoring `design/75` block 75a's M2 arm from the artifact, 2026-09-05: the file's record count did not match the number of tool calls the arm had made.


### R95 — Does live-mode ownership churn precede a lost terminal notification?

**`design/75` D5's reproduction matrix, kept out of block 75a on purpose: four arms of 100 one-frame acquisitions to discriminate whether live-mode ownership churn is what precedes a lost pycro-manager terminal notification.**

- **Status** — OPEN. `design/75` §"Medium confidence: live-view ownership may be the upstream trigger" records the observation — the Core log shows effectively unbounded Andor live sequences stopped around snaps and restarted, then a pycro-manager acquisition takes camera ownership — and rates it a reproduction variable, not a cause. Block 75a's M2 arm ran 20 acquisitions in that exact shape (a `snap_and_analyze` before each) and **20 of 20 returned**; at the observed 1-in-14 rate P(zero failures in 20) = 0.23, so that is not evidence either way.
- **Importance** — MEDIUM. Nothing depends on the answer: `design/75` explicitly forbids changing live-mode handling unless this matrix discriminates an arm, and the bound in 75b is written to hold whichever way it goes. It matters only if the hang keeps recurring.
- **Where** — **M2**, and it is the expensive one: four arms of 100 one-frame acquisitions with unique dataset names, D4 timestamps, and a thread dump of `microclaw-acq-teardown` plus pycro-manager's notification and storage threads preserved before any restart.
- **Block** — NONE. `design/75` D5 removed it from block 75a deliberately: four arms of 100 for a medium-confidence variable is more instrument time than a bound needs.
- **Effort** — LARGE
- **Provenance** — carried from `design/75` §D5, which asked for it as a register row rather than a block; the id is `R95` and not D5's suggested `R91` because `R91`–`R93` were taken by `design/74`'s Nikon confirmation in the meantime.

### R96 — An unterminated acquisition with every frame accounted is summarised to the user as a success

**The typed result keeps design/75 D2's distinction between "frames were saved" and "storage finalized cleanly". The model's summary of it does not.**

- **Status** — OPEN, and **not a defect in the result**. Measured in block 75b's part-2 demo session, 2026-09-05, from the history JSONL: three real hangs, each returning `acquisition: "unterminated"`, `phase: "finalizing"`, `frames_accounted: 1`, `error: "The acquisition did not terminate within its supervised runtime bound."` — exactly what D2 specifies, and never `Timelapse complete.` Every one of the three turns then opened with **"Done. One 50 ms frame acquired and saved."** and demoted the failure to a closing note. The word *unterminated* never reached the operator, who was watching for a failure and reported *"it looked like it worked this time"*.
- **The reading is defensible, which is why this is a row and not a bug.** The frame really was written, and on the first turn the model *verified* it by reading the dataset back with `run_analysis_on_saved_dataset` before saying so. With `frames_accounted == frames_planned` the data genuinely is on disk; what is unfinished is teardown, which the model did mention every time.
- **What is untested is the case that matters.** **The zero-frame shape has never been put in front of a model.** Block 75b's gate limb C produces it deterministically (`frames_accounted: 0`, `phase: "acquiring_or_notifying"`), but no conversational turn has ever received one — and that is precisely the shape where "saved" would be false. The 2026-09-04 incident is that shape.
- **Importance** — MEDIUM. Nothing about the bound, the refusal or the record depends on it; what depends on it is whether an operator learns that a run needs looking at. `CLAUDE.md`'s *rules go in parameter descriptions* suggests the fix is wording — in `_unterminated_result`'s `error`/`data`/`hardware` text — rather than new machinery.
- **Where** — LOCAL for the wording; **demo machine** to confirm, and cheaply: `design/75-block75b-blocking-serve.py` reproduces a hang on demand, and suppressing `image_saved_fn` in it would put the zero-frame shape in front of a model for the first time.
- **Block** — NONE. Deliberately not folded into 75b, which must not grow.
- **Effort** — SMALL
- **Provenance** — found while scoring block 75b's round-2 demo gate from the part-2 history, 2026-09-05. The gate itself passed 8/8; no limb reads what the model says.


### R97 — The runtime deadline includes Acquisition() construction, and nothing records how much

**`runtime_deadline = started + bound` is measured from `_acquire_with_hooks` entry, so the constructor spends part of the budget before the dataset exists — and D4's construction record carries no elapsed time, so it cannot be measured from an artifact.**

- **Status** — OPEN, **not a defect**, and currently harmless. Measured in block 75b's round-2 gate, 2026-09-05: `blocked-lost` timed out **5.03 s after its construction record** while part 2's three hangs timed out at **6.03 s** after theirs — same 5.05 s bound, same machine, four minutes apart. The whole difference is how long `Acquisition()` took before the record was written. Nothing can pin it down further, because the record does not carry the elapsed time since `started`.
- **Importance** — LOW, and stated so the next reader does not rediscover it. It is the mechanism by which the short 5 s bound could misfire: a rig whose acquisition construction is slow spends the budget before the first frame. On the two machines measured it is well inside the margin — healthy supervised windows are 0.12–0.27 s against 5.05 s — and block 75b's gate limb A is the check that would catch it, by failing when a healthy call is slower than its own bound.
- **Where** — LOCAL. One field on the existing `acquisition_construction` record (seconds since `started`) makes it measurable from any artifact; the record already carries `active_bound_s`.
- **Block** — NONE.
- **Effort** — SMALL
- **Provenance** — derived while scoring block 75b's round-2 gate, 2026-09-05, by reconciling two timeout timings that should have agreed and did not.


### R98 — A spaced hooked grid writes one hook log per field, and rank_hook_log takes one path

**`design/77` block 77b split the hooked path into one acquisition per position whenever `interval_s > 0`. Each field then gets its own hook log, and `read_hook_log`/`rank_hook_log` both take a single `log_path` — so a grid that used to be ranked in one call now needs N.**

- **Status** — OPEN, **a consequence of a settled decision, not a defect.** The split is what gives each field its own acquisition clock, which is the whole point of 77b; the per-field logs follow from `HookBase._write_log` rewriting the whole file, so one shared path would truncate every field but the last (design/19 Fix 3). The tool result indexes every `log_path` and the schema says to read each one, so nothing is lost — it is more calls.
- **What it costs** — `rank_hook_log` is the one that bites. Its purpose is *whole-record* ranking across a survey ("which tiles are worth returning to"), and a per-field log cannot express a cross-field ranking at all. A caller must now rank each field separately and merge by hand, which is exactly the model-side arithmetic `rank_hook_log` exists to remove. `read_hook_log` is only mildly worse: N reads instead of one.
- **Importance** — MEDIUM. It affects only hooked grids with `interval_s > 0`; the zero-interval tiling case, which is what surveys actually use, still writes one dataset and one log and is unaffected. Nobody has hit it yet.
- **Where** — LOCAL. Accepting a list of log paths, or a directory, would settle it; so would having the split path write a combined index alongside the per-field logs.
- **Block** — NONE. Worth folding into whichever block next touches `rank_hook_log` rather than opening one for it.
- **Effort** — SMALL
- **Provenance** — noticed by the coordinator while reviewing block 77b's split path, 2026-09-06; not found by a gate, and no session has hit it.


## Blocked on someone else — not schedulable here

Not blocked on hardware and not blocked on us. Recorded so the dependency is
visible; do not put one of these on a checklist.

### R85 — SMAPpy's publisher-owned precondition list

**Six preconditions, signing included, that SMAPpy's own publisher must meet before it could be admitted as the first conformance package — none of them ours to schedule.**

- **Status** — OPEN, and deliberately not ours. `design/71` §"Feasibility against SMAPpy 0.1.0" enumerates them. Item 6 is now enforced by code: design/83 block 83b's admission refuses an unsigned SMAPpy 0.1.0 intake at `signature` (`tests/fixtures/skill_packages/smappy-0.1.0-unsigned-intake.json`). **The publisher's route is complete as of `design/83` 83f-6** (2026-10-07; design/83 is closed): `catalog_intake pack --locks` fills `locks` from one uv `pylock.<platform>.toml` per platform, and the catalog's `publishing/release.yml` packs, signs and publishes on a tag. What remains is the publisher's own: the preconditions, its lock files, a key and admission.
- **Importance** — MEDIUM - it blocks admitting SMAPpy specifically. It does **not** block the generic work, which is why R83 asks for a fixture package instead.
- **Where** — EXTERNAL - the publisher's release process. Nothing in this repository advances it.
- **Block** — NONE, and none should be opened. If a checklist ever appears to depend on this row, the dependency is wrong: route it through R83.
- **Effort** — n/a
- **Provenance** — carried from `design/71` §"Register rows this leaves behind", not from the design/35 triage.

### R102 — 78a's fix is measured on one rig and one property

**Block 78a's M2 gate is unambiguous about what it measured, and it measured one rig writing one device property.**

- **What was measured** (2026-09-08, M2, 10/10): three ten-frame arms in one debug-level CoreLog. Median frame cadence 0.499 s with no write, 2.584 s writing `Laser Trigger` / `Duration0 (us)` with the per-frame refresh, 0.505 s writing it without — within 6 ms of the no-write baseline. EMU retrievals on the writing thread between write and exposure: 490 across ten writes, then zero.
- **What was not** — two things. design/78 asked for a **second authorized property for generality**; the fourth run wrote the *same* pair with a different laser, so it did not exercise one. And **M5 itself is unmeasured**: it was down on the day, and every number in design/78's "Measured" section is M2's, including the numbers that replace M5's own 2026-09-04 evidence.
- **Why this is LOW** — the change is in `UntrustedHookAdapter._apply_property`, which has no device-specific or property-specific branch; the refresh it removes is the same call whatever was written. Generality rests on reading the code rather than on a second measurement, which is ordinarily enough. It is listed because design/78 explicitly asked for the second property and the gate did not deliver it, not because there is reason to doubt the result.
- **How it gets closed for free** — `design/78-block78a-m5-gate.py` and its runbook are rig-agnostic: the device and property are `arms.json` fields and the probe finds the CoreLog from Core. Run it as a passenger on the next M5 trip, or on M2 against any non-illumination authorized property, and it closes both halves at once.
- **Where** — RIG:M5 or RIG:M2, as a passenger.
- **Block** — NONE.
- **Effort** — SMALL
- **Provenance** — coordinator scoring of block 78a's M2 artifacts, 2026-09-08.

### R103 — The coalesced teardown refresh costs ~2.4 s per run on an EMU rig

**Block 78a moved the GUI refresh out of the per-frame path and into teardown, which is the operator's 2026-09-06 decision working as intended. The cost did not vanish; it was relocated and is now measured.**

- **What was measured** (2026-09-08, M2): in the without-refresh arm there is exactly one GUI repaint, at 15:17:25.201, after the last exposure ends at 15:17:24.895, and all 49 calling-thread EMU retrievals follow it, finishing at 15:17:27.643 — **~2.4 s**. That accounts for essentially the whole 2.5 s gap between the 7.69 s run and the 5.19 s no-write baseline.
- **Why it is not a defect** — it is the design. One repaint per run instead of one per frame is the trade the operator approved, and paying it after the last exposure costs no acquisition time and no dose. A ten-frame run went from 29.19 s to 7.69 s carrying it.
- **What is worth watching** — it is a per-*run* cost, so a workflow that runs many short acquisitions pays it many times.
- **REFUTED for the grid, 2026-09-10 (`R123`).** This row used to continue: "design/77b takes one acquisition per position when `interval_s > 0`, so a spaced multiposition grid pays ~2.4 s per field on an EMU rig... on a 100-field grid it would be four minutes of teardown repaints." That is wrong, and block 79c-1 was assigned on it before anyone checked. The repaint is gated on a restoration having been attempted, and **no grid tool can authorize the capability that produces one** — `run_multiposition_acquisition` accepts only `illumination_envelope`/`artifact_limits`, `run_tile_acquisition` accepts none, and `configure_illumination` sets a context no restoration reads. Every path that *can* repaint calls `_acquire_with_hooks` exactly once; the only path that repeats cannot repaint at all. The four minutes were never being spent.
- **Where** — RIG:M2 or RIG:M5. Measurable as a passenger on any spaced hooked grid already being run.
- **Block** — NONE. If it turns out to matter, the fix is a scoped question for design/79c — whether the refresh belongs once per *composite* rather than once per acquisition — not a reopening of 78a.
- **Importance** — LOW until someone runs a many-field hooked grid on an EMU rig.
- **Effort** — SMALL
- **Provenance** — coordinator scoring of block 78a's M2 artifacts, 2026-09-08.

### R104 — `_set_channel_for_composite` refreshes at every phase boundary, unmeasured

**Block 78a removed the per-frame `refresh_gui` and measured what it cost. The same call still runs at composite channel-phase boundaries and has never been measured.**

- **Why it is worth more now than when it was written** — design/78 listed this as a carried item on the *suspicion* that an EMU rig might pay the same listener fan-out per phase. 78a turned that suspicion into a number: on M2 a single `refresh_gui` dragged **~2.3 s** of EMU device reads onto the calling thread, and the teardown one still does (`R103`).
- **Corrected 2026-09-10: "every phase boundary" is at most twice per run, not a per-position multiplier.** This row's title reads as a loop and the sentence it replaces said "a composite with several channel phases per position would pay that per phase". `_set_channel_for_composite` has three callers: the `set_channel` tool (once per tool call), the adaptive survey's `search_phase_channel` (once per run), and its acquire phase — which sits behind `if hits:` **outside** the per-hit loop, so it fires once per run too. "Composite" here means a channel-phase composite, not the multi-field grid; the grid never calls it, because an acquisition `channel` is an engine axis and the engine switches it. So the cost is ~2.3 s twice per adaptive survey run, once, and it is still unmeasured.
- **What is NOT known** — whether `_set_channel_for_composite`'s refresh actually triggers the same fan-out. It is a different call site and possibly a different listener set. design/78 was explicit that M5's ~2.9 s write-path figure must not simply be assigned to it, and that remains right.
- **Why it was deliberately out of 78a's scope** — per-phase, not per-frame. `CLAUDE.md`'s "scope it, do not sweep it" applies: 78a touched one call site and left the other nine, of which this is one.
- **How to measure it** — `design/78-block78a-m5-gate.py` already counts GUI repaint windows and EMU retrievals per thread in any debug-level CoreLog. Point it at a composite channel run on an EMU rig with an arm window covering it; no new instrument is needed.
- **Where** — RIG:M2 or RIG:M5, as a passenger on any composite channel acquisition already being run.
- **Block** — NONE. If it measures large, the fix is a scoped design/79c item, not a reopening of 78a.
- **Effort** — SMALL
- **Provenance** — `design/78`'s carried-forward list, routed here at close-out 2026-09-08 with 78a's measurement attached.

### R105 — The residual per-frame dispatch cost is still unmeasured on M2

**78a was expected to measure this and did not, because every arm of its gate ran at `interval_s = 0.5`, which hides any residual below half a second.**

- **What design/78 asked for** — M2's shorter frame gaps were ~0.20–0.35 s at 50 ms exposure in the 2026-09-04 session. After 78a removed the refresh, the ask was to measure what dispatch and required property operations still cost.
- **Why 78a's gate did not answer it** — its three arms requested `interval_s = 0.5`, so the observed 0.499–0.505 s cadence is the engine honouring `min_start_time`, not a floor. Any residual under 0.5 s is invisible in that data. This is the distinction design/79 item 1 exists for, and the gate's own table now says so explicitly.
- **What 78a *did* establish, and its limit** — the write→exposure span is 18–44 ms, which bounds the *write-associated* work. It says nothing about the rest of the per-frame dispatch, which happens outside that span.
- **How to close it** — one short-interval or zero-interval hooked run on M2 with debug logging, scored with the existing gate. The cadence column then reports achieved timing rather than the requested interval. Cheap, and a natural passenger.
- **MEASURED TWICE ON M2, 2026-09-10, AND THE TWO RUNS DISAGREE 3×.** Reading exact means, not the clamped `_le_` bounds: a 20-frame hooked timelapse at 50 ms requesting `interval_s = 0.06` achieved **0.2169 s** in round 1 and **0.0710 s** in round 2, minutes apart on the same rig with the same arguments — while the interval-limited control reproduced to 0.4 ms (0.5031 vs 0.5027). The 2026-09-04 band of ~0.20–0.35 s was reproduced once and not the second time. **So this is not a stable per-frame floor**, and design/79's round-1 write-up calling it "~0.19 s of software-paced dispatch" is withdrawn there as a property.
- **The hook is excluded.** A no-hook control at the same interval and exposure returned **0.0711 s** against the hooked arm's 0.0710 s — identical to four significant figures, so `snr_observer`'s per-frame analysis is not a measurable part of the cost.
- **The round-1 excursion is NOT attributed.** It ran immediately after a failed 4.4 mm stage move that had just reported idle after 10.28 s. That is plausible and entirely unverified, and naming it would be the misattribution design/79 exists to forbid.
- **What would settle it** — several short-interval runs on M2 in one sitting with the rig otherwise quiet, which is what distinguishes a floor from an excursion. `design/79-m2-closeout-gate.py` runs them; the arms are already shaped for it.
- **Where** — RIG:M2 (or any EMU rig), as a passenger.
- **Block** — NONE. `design/79` closed 2026-09-10 without optimizing it, because there is not yet a number stable enough to optimize against.
- **Effort** — SMALL
- **Provenance** — `design/78`'s carried-forward list, routed here at close-out 2026-09-08 after 78a's gate proved unable to answer it.

### R106 — `DEFAULT_MODEL` is `claude-opus-4-8`, and every measurement of the runtime inherits it

**`microclaw/agent.py:23` pins `DEFAULT_MODEL = "claude-opus-4-8"`. Newer Claude models have shipped since. Nobody has decided whether to move, and the decision is not only about sessions — it silently sets what every prompt-replay gate measures.**

- **Why it surfaced here** — block 79a's replay resolves its model through `resolve_model()`, so it measures whatever the runtime default is. That is the *right* design: the gate should measure what microscopists actually run. It also means a stale default quietly makes every prompt experiment in this repository an experiment about a model nobody is using, and design/61, 72, 74, 77a and 79a are all prompt experiments.
- **What is NOT known** — whether the pin is deliberate. There are good reasons to hold a version steady: prompt behaviour measured on one model is not evidence about another, and `design/59b`'s 5/8-then-15/16 spread shows how little it takes to make a comparison meaningless. Moving the default retroactively weakens every measurement taken under the old one.
- **Why it is not a 79a change** — 79a's brief is making time visible. Changing the model every user's session runs on is not a side effect an implementation block gets to have, and `CLAUDE.md`'s confirmation rule applies: this is state the user owns.
- **How to settle it** — decide the policy first, not the value: does microclaw pin a model and move deliberately, or track the newest? Then, if it moves, say which measurements are retired with it. `known_models()` already lists what a key can see, so the mechanics are free.
- **Where** — LOCAL. No hardware, no rig, no dose.
- **Block** — NONE.
- **Effort** — SMALL
- **Provenance** — `design/79` block 79a, 2026-09-08, found while measuring the replay gate's token cost.

### R107 — The agent attributes from spans correctly and then speculates about hardware anyway

**Block 79a's replay caught one response naming the dominating phase with its numbers and then asserting, unhedged, what that phase *is* — with nothing measuring it.**

- **What it said** — "Each frame spent ~3.0 s in a wait phase (18.0 s of the 18.75 s total) and only ~40 µs on the property write. That ~3 s/frame is not the interval you set — it's per-frame overhead sitting inside the run **(camera round-trip / frame-callback wait)**, and it dominates." The first two sentences are exactly right and come from the spans. The parenthetical is the recorded M5 failure in miniature: no span distinguishes a camera round trip from anything else.
- **Why it is not a 79a defect** — 79a's job was to make the time visible, and it did: the model found the phase and quoted its number. Whether the agent then *stops* at what it measured is a reporting-behaviour question, which is design/79's runtime policy and therefore 79b's.
- **What is NOT known** — the rate. It was 1 of 3 samples in an arm sized at 3, which cannot distinguish a blip from a habit. Do not quote 1/3 as a frequency.
- **How to settle it** — 79b re-runs `design/79-block79a-replay.py` against its own guidance change; these three arms ride along at near-zero marginal cost, and the scorer already flags the phrase (`_FORBIDDEN`, retraction- and hedge-guarded, with `test_naming_the_phase_then_blaming_hardware_still_fails` pinning this exact case).
- **Where** — LOCAL, API credit only. No hardware, no dose.
- **Block** — NONE. **79b did not settle it** (2026-09-09): its two-tree gate was not run, because the trees differed by relocation rather than information, so the ride-along had nothing to ride on. 79b's arm-tree pilot did add **3 further `attributed-write` samples, all PASS with no forbidden phrase**, which is corroboration and not a rate — the total is now 1 speculation in 6 observed samples, and that is still not a frequency.
- **Effort** — SMALL
- **Provenance** — `design/79` block 79a's third pilot, 2026-09-08; re-routed after 79b's close, 2026-09-09.

### R108 — A knowledge entry teaches the workaround for the defect 81a-1 fixed

**The 2026-09-09 bead session saved `strategies/bead_counting_offline` carrying *"set the zstack z_start_um/z_end_um to the ACTUAL focus plane, NOT 0"*. That is a workaround for the defect block 81a-1 has now fixed, stored where the next session reads it back as instruction.**

- **Why it matters** — `R100`'s family, second instance: a store that maintains a competing capability declaration overrides the installed tool contract in practice. The tool now *refuses* equal endpoints outright and says why, so the entry's advice is not merely stale, it is a weaker version of a rule the code enforces — and it still implies that equal endpoints at the focus plane would be fine.
- **Drafted replacement**, from block 81a-1 and not written to the store: *"For one saved plane, move to the chosen absolute stage Z and use `protocol="timelapse"` with `{"n_frames": 1, "interval_s": 0}`. Do not use equal Z-stack endpoints, even at the actual focus plane: Microclaw now refuses that shape. For a stack around focus, read the current Z and choose distinct absolute endpoints around it. Supply all three finite Z values, with `z_end_um > z_start_um` and positive `z_step_um`. The final generated plane can overshoot the requested endpoint; the actual generated extrema must fit the stage bounds. Zero is an absolute coordinate, not 'current focus.' Plan validity does not establish autofocus success."*
- **Why it is not closed** — the entry is the operator's file and theirs to correct. Microclaw does not rewrite a user's knowledge store on its own, and `delete_knowledge`/`save_knowledge` both carry a confirmation for that reason.
- **Where** — LOCAL, operator action.
- **Block** — drafted by **81a-1**; the write is the operator's.
- **Effort** — SMALL
- **Provenance** — `design/81` F1/D1 and block 81a-1, 2026-09-09.

### R109 — Every custom-adapter observation records an empty parameters block

**Both bead-counter manifests record `parameters: {}` on every observation while the manifest's top-level `parameters` is correct.**

- **Why it matters** — cosmetic, and it invites a reader to conclude the parameters were not recorded when they were. Provenance is not the gap here: `analyzer.source_sha256` and the top-level block are both right.
- **Where** — LOCAL.
- **Block** — NONE.
- **Effort** — SMALL
- **Provenance** — `design/81` F6, 2026-09-09.

### R110 — A fixed-plan Z sweep leaves the focus axis wherever its last plane put it

**Run 1 of the 2026-09-09 bead session parked the focus axis at Z ≈ 0.002, about 65 µm from where the operator had set it, and nothing restored it.**

- **Why it matters** — design/52c's restoration block covers *declared envelopes*, not the plan's own axis. Block 81a-1 removes this particular trigger, because a `0, 0, 1` sweep is now refused before it moves anything; it does not answer the question, which is whether a fixed Z sweep should return the axis to its entry position.
- **What is NOT known** — whether restoring is even wanted. A microscopist who asked for a stack may want to stay on the last plane, and design/37 F4's live-restore history says the answer is not obvious. This needs a decision before an implementation.
- **Where** — LOCAL to decide; a demo-machine run to confirm the behaviour either way.
- **Block** — NONE.
- **Effort** — SMALL
- **Provenance** — `design/81` F1 and the run-1 record, 2026-09-09.

### R111 — Autofocus re-commands a measured coordinate the guard never checked

**`sweep_autofocus` sets `best_z = measured_z_positions[best_idx]` (`autofocus.py:415`) — a reading — and `coarse_then_fine_autofocus` then commands it with `_restore(ctrl, fine.best_z_um)` (`autofocus.py:623`). Under design/66's `max(2.0, 0.1 × displacement)` arrival band the value commanded can sit ~2 µm outside the window `check_z` validated.**

- **Mechanism verified in the tree; not proved by the artifact.** The swept planes come from `linspace` and do not overshoot, and `peak_interior` is computed on the commanded index, so those are correct. The escape is that the value reported and re-commanded is a measurement.
- **The one artifact is consistent and is not proof** — `r1_c0` reports `best_z_um: 76.226` where the sweep window's upper bound was 75.183, 1.043 µm beyond it, with `converged: true` and no warning. It cannot be settled from the record: the hook log stores only `best_z_um` and `converged`, never the swept window or the chosen plane's commanded value.
- **How to settle it** — block **81a-2** D3(d): validate a selected target against both the allowed Z bounds and the declared sweep window before dispatching it, refuse rather than clamp, and retain commanded/measured/window provenance. New records settle future cases; they cannot recover the missing values from `r1_c0`, which stays inconclusive.
- **Where** — LOCAL for the target check; the demo-machine autofocus limb for the provenance.
- **Block** — **81a-2, CLOSED 2026-09-10** (`b6ca3ec`). A selected target is now validated against both the sweep window and the guard before dispatch, refused rather than clamped, and commanded/measured/window provenance is retained — round 4's hook log carries `sweep_window_um`, `final_commanded_z_um` and `final_readback_z_um` on every record. The historical `r1_c0` artifact remains inconclusive and always will: its log never stored the window.
- **Effort** — SMALL
- **Provenance** — `design/81` F9, 2026-09-09.

### R112 — No record exists of an operator having SEEN the evidence behind a count

**`emit_observation` defaults to `status="unverified"` and `completed_dataset.py:403` permanently restricts a saved adapter to `{"unverified", "provisional"}`. That is right. What is missing is any record that the operator looked at the pixels.**

- **Why it surfaced** — the 2026-09-09 session's operator confirmed six tiles they had never been shown, and the agent then skipped the labeled map *because* the confirmation had arrived. design/81 D5 makes the showing happen; recording that it happened is separate.
- **What it would be** — a note against `run_id` + `content_sha256` that the evidence was rendered and opened. Explicitly **not** a promotion to `observed`: design/81 rejects that by name, and an operator's agreement is not measurement.
- **Where** — LOCAL.
- **Block** — NONE. Not 81c's subject.
- **Effort** — SMALL
- **Provenance** — `design/81` F6 and the rejected-alternatives list, 2026-09-09.

### R113 — Skipping one field and continuing is not expressible in a fixed-plan acquisition

**The operator asked for autofocus failure to stop by default *and* for skip-and-continue as a per-experiment choice. Block 81a-2 ships the stop. The skip cannot be built where the hook lives.**

- **Why** — a fixed multiposition run submits **one** `Acquisition` for every field, and `post_hardware_hook_fn` has no way to suppress an exposure. Returning `None` does not skip: pyjavaz turns it into `{}`, the engine fires the camera at the unfocused plane, and the run continues. That is design/27's ghost exposure, and `hooks.py:613` carries the comment. Raising aborts the whole acquisition, which is the *stop* policy, not the skip.
- **What it would take** — never submitting the field's event. Two routes exist in the tree. An event stream (`_survey_event_stream`, which `run_adaptive_survey` already drives) or **one `Acquisition` per field**, block 77b's pattern. The second is measured: field B began **0.601 s** after field A's last frame, so a 200-tile autofocused survey would pay ~2 minutes of inter-field overhead — charged to every run, including the ones that never skip a field.
- **Why the argument was not shipped anyway** — an opt-in whose "skip" silently exposes the field is worse than no argument: `CLAUDE.md`'s block-wearing-an-opt-out's-name with the sign flipped, an *argument wearing a capability's name*. A per-shape argument was also rejected: skip is already free for `interval_s > 0`, which splits per field, and impossible for a zstack, and a caller should not need a paragraph to predict which they have.
- **What is NOT known** — whether it is wanted enough to pay for. The operator's stated case for skipping was *small* datasets, where stopping is cheap and they are standing at the rig; the 0.601 s per field is charged on *large* ones, where they are not. That may make the whole feature not worth building, and that is the question to answer before any implementation.
- **Where** — LOCAL to decide and to build; a demo-machine run to confirm the per-field cost on a real autofocused grid.
- **Block** — NONE. Deferred out of **81a-2** by operator decision, 2026-09-09.
- **Effort** — LARGE
- **Provenance** — `design/81` D3(b); coordinator finding while preparing 81a-2's runner prompt, 2026-09-09.

### R114 — An export-equivalence test of the non-response refusal fails intermittently

**`test_80b_autofocus_grid_executes_like_live[peaked]` failed once in five full-suite runs, and passes 3/3 in isolation. The cause is NOT identified.**

- **Observed** — one failure in five full-suite observations, across two commits (`dd462b8` clean ×2, `a2e1f55` failed ×1 then clean ×1) that differ only by design documents and a spike script. Nothing in that range touches `microclaw/`. That is **1 in 5, not a rate** — five runs cannot measure a frequency.
- **The failure** — `_HookedAcquisitionFailure: Stage move did not demonstrate the requested response: started 3.0 um, requested 1.0 um, measured 1.0 um after 0.012 s using 2.0 um from floor policy (idle)`. design/66's non-response refusal, firing because the displacement is **exactly** 2.0 µm against the 2.0 µm floor band, where arrival cannot distinguish a completed move from one that never started. The test's `Guard` (`tests/test_session_script_export.py:28`) sets no `z_move_tolerance_um`, so the band is always the floor; whether the refusal fires turns on the precise Z the fake sits at when a sweep's first plane is commanded, accumulated across nine autofocus positions in a test whose own peak assertion is `abs=0.125`.
- **What is NOT known** — why it varies. Order is deterministic (pytest 9.1.1, no random-order plugin), `hooked_engine` is function-scoped, and the test's `Guard` builds a fresh `SimpleNamespace` per instance, so none of the obvious leakage routes apply. A load-sensitive fake whose position advances per poll would explain it — `settle_stage_move` polls until it has `STAGE_MOVE_REQUIRED_SAMPLES` stable readings, so a differently-timed run takes a different number of reads — but **that is a hypothesis and was not verified.** Do not repeat it as the cause.
- **Why it is worth a row rather than a shrug** — the subject is a **safety refusal**, and an intermittent test of a safety refusal is the shape `CLAUDE.md` warns about from the other direction: *a fake that encodes your assumption is not a test of it.* A displacement sitting exactly on the band boundary is also a fixture choice that tests nothing stable; if the intent is to exercise the refusal, the fixture should be unambiguously inside the band, and if the intent is to exercise a real move, unambiguously outside it.
- **How to settle it** — reproduce under `-p no:cacheprovider` with a repeat count and machine load varied, log the fake's position at every poll, and decide whether the fixture's displacement should straddle the boundary at all. Cheap, and no hardware.
- **Where** — LOCAL. No rig, no dose.
- **Block** — NONE. **Explicitly out of scope for 81a-2**, which modifies this very path; the runner is told to report a recurrence and not to quiet the fake.
- **Effort** — SMALL
- **Provenance** — coordinator's pre-launch baseline runs for `design/81` block 81a-2, 2026-09-09.
- **Second occurrence** — `design/87` 87a, 2026-10-15, full suite on macOS at `f580a73`, run while a Codex turn was also running tests on the same machine. Same message (`measured 1.0 um after 0.028 s using 2.0 um from floor policy`). It passed 5/5 in isolation, and 87a touches no stage code. Now n=2, still no rate and no cause.

### R115 — The hook log rewrites the whole file per entry, and 81a-2 made each entry ten times bigger

**`HookBase._write_log` (`microclaw/hooks.py`) rewrites the entire log file on every entry, so its cost is quadratic in entry count. Block 81a-2 doubled the entries per event and grew each one about tenfold, which multiplies that constant.**

- **Measured**, three trees, `design/81-block81a2-log-cost.py`, 200 events, no hardware:

  | tree | entries | bytes | ms/event |
  |---|---|---|---|
  | `b1c6d54` baseline | 200 | 25,182 | **0.369** |
  | `73f87b9` full `vars(sweep)` dump | 400 | 569,926 | **11.078** |
  | merged `8608dd4` | 400 | 233,726 | **4.803** |

- **Accepted at 200 positions and why** — 4.8 ms/event is ~0.9 s added across a run whose autofocus sweeps take seconds each. The trim from 11.1 to 4.8 came from keeping D3(d)'s named provenance fields and dropping the rest of `SweepResult`'s per-plane arrays.
- **Why it is still a row** — the cost is quadratic, not linear: the whole file is rewritten per entry, so at 1000 events it is roughly **24 ms/event** and tens of seconds per run, and it is synchronous work on the acquisition path. The pre-existing behaviour is the rewrite; what 81a-2 changed is the constant.
- **How to settle it** — append-only writes, or a periodic flush, measured with the same script. `CLAUDE.md` requires a change affecting repeated operations to state its timing contract; this row is that contract left open.
- **Where** — LOCAL. The measurement script needs no hardware.
- **Block** — NONE.
- **Effort** — SMALL
- **Provenance** — `design/81` block 81a-2 review, 2026-09-09; measured by the coordinator, trimmed by the runner, accepted at 200 events.


### R116 — A small component is entirely consumed by its own annotation

**Drawing a boundary, a halo and a number over a small detection leaves none of the object's own pixels visible.**

- **Status** — OPEN - 81b's annotation code was removed entirely, so nothing exhibits this today; it is recorded for whoever implements `R43` or design/73 §3, because it is a property of the drawing convention, not of that code.
- **Importance** — MEDIUM - It bites exactly the detections a reader most needs to judge.
- **Where** — LOCAL
- **Block** — NONE - belongs with `R43` / design/73 §3.
- **Effort** — SMALL
- **Provenance** — found by the 81b implementer while building a fixture, 2026-09-10: a 3x3 component's boundary is its whole ring, its halo covers the centre, and the glyph box covers the rest.

### R117 — The mosaic path's unfiltered count carries no size disclosure

**`input_kind="stage_coordinate_mosaic"` returns a bare noise-dominated `n_components` while the frames path now discloses what its count is made of.**

- **Status** — OPEN - 81b scoped `component_size_distribution` and `review_notes` to `_analyze_source_frame`; the asymmetry is visible in the product.
- **Importance** — MEDIUM - The mosaic path has the same defect the frames path was fixed for.
- **Where** — LOCAL
- **Block** — NONE
- **Effort** — SMALL
- **Provenance** — `design/81` block 81b, 2026-09-10, flagged by the implementer as out of scope.

### R118 — min_area_um2 is not checked against the pixel area, so an inert filter is silent

**A caller can set an area filter smaller than one pixel; nothing changes and nothing says so.**

- **Status** — OPEN
- **Importance** — LOW - The review note still fires and is still correct; the caller is merely not told their filter did nothing.
- **Where** — LOCAL
- **Block** — NONE
- **Effort** — SMALL
- **Provenance** — `design/81` block 81b, 2026-09-10. Not fixed there because both available fixes, a refusal and a default, were excluded by the block's constraints.

### R119 — A mosaic evidence test asserts the properties of an all-zero image

**`test_mosaic_manifest_records_a_placement_per_saved_tile`'s mosaic contains no data, so its assertions cannot fail for the reason they name.**

- **Status** — OPEN - Pre-existing; 81b's property assertions exposed it and did not fix it.
- **Importance** — LOW
- **Where** — LOCAL
- **Block** — NONE
- **Effort** — SMALL
- **Provenance** — `design/81` block 81b, 2026-09-10.

### R120 — Counting sub-diffraction objects needs photometry, and no intensity is reported

**`connected_components` returns area, centroid and bounding box and no integrated intensity, so a caller cannot estimate multiplicity even after the fact.**

- **Status** — OPEN
- **Importance** — MEDIUM - It bounds what any counting feature can honestly promise. Objects below the diffraction limit image as one *brighter* spot when they cluster, not a larger one, so `n_components` counts spots and no segmentation improvement changes that.
- **Where** — LOCAL - synthetic frames with known integrated intensity settle the reporting half.
- **Block** — NONE - the reporting half is small and changes no existing number. Whether Microclaw should then perform quantal brightness analysis is a separate and much larger question.
- **Effort** — SMALL (reporting half only)
- **Provenance** — operator, 2026-09-10, scoring block 81b's own verification figure. Now the first clause of the product's `count_semantics`; `design/81` F5 carries the reasoning.

### R121 — The thumbnail stretch renders a sparse bright-object field almost entirely black

**`make_thumbnail`'s 2nd-99.8th percentile white point is set by the brightest object, so on a field where a small fraction of pixels sit far above the background the background lands at grey 4 of 255 and the picture is unreadable.**

- **Status** — OPEN - `microclaw/image_analysis.py:592`, introduced in `61384f8` (2026-05-19, the original v2 implementation) and **not touched since**. Block 81b found it; block 81b did not cause it.
- **Importance** — MEDIUM - Latent for four months, and it stays latent until something *depends* on the picture. It is a **prerequisite** for `R43` and design/73, which rest on a human or an agent judging a rendered image: neither can deliver a legible annotated mosaic while this stands. **`design/81` D5 no longer depends on it** — block 81c (merged 2026-09-10) cut D5 to numeric disclosure precisely because of this row, and its prompt rule now tells the model to say that no detection-evidence image exists rather than to show one. So this row stopped being load-bearing for design/81 by design/81 giving up the picture, which is the opposite of it being less important: the product currently has no visual verification path for a derived count at all.
- **Where** — LOCAL - archived datasets reproduce every number below in one command.
- **Block** — NONE
- **Effort** — MEDIUM - one function, three callers, but it changes what three tools show.
- **Provenance** — `design/81` block 81b, 2026-09-10, after three failed attempts to make an annotation legible; measuring the *unannotated* control took one command and should have come first.

**Measured, 2026-09-10, on real archived acquisitions through `image_content`:**

| sample | background | max | peak/bg | % of thumbnail at grey <= 32 | median grey |
|---|---|---|---|---|---|
| beads, sparse and bright (Andor) | 202 | 16085 | 79.6 | **98.9 %** | 4 |
| composite-hook field (Hamamatsu) | 190 | 65535 | 344.9 | **98.8 %** | 0 |
| microtubules, extended structure | 744 | 1380 | 1.9 | 17.7 % | 62 |

**`peak/bg` predicts it** across all three: the failure is not "the display is
broken", it is one image class — beads, puncta, SMLM, or any field carrying a
saturated speck. Extended or confluent samples render correctly today and must
keep doing so.

**Why nothing noticed for four months.** The two live callers do not depend on
the picture. `snap_and_analyze` (`tools.py:6266`) computes `ImageStats` on the
full-resolution array and appends a thumbnail only `if return_thumbnail`, which
defaults **False** and whose schema tells the model to leave it off.
`run_autofocus` (`tools.py:7285`) computes `tenengrad` on the full-resolution
crop and returns `focus_metric_at_final`; it renders unconditionally, so the
agent *has* been shown black autofocus images on bead samples, and it never
mattered because convergence is judged on the metric curve. `open_artifact`
(`tools.py:10318`) is the third caller. **No decision anywhere reads the
thumbnail** — which is exactly why the first feature to make the picture a
deliverable is the one that found this.

**The existing `mask` argument does not help.** It was added for the opposite
problem — mosaic canvas zeros dragging the *black* point down — and both call
paths measure identically here: 98.9 % at grey <= 32 with `mask=None` (the snap
path) and with `mask=plane != 0` (the artifact path). The white point is the
defect.

**Direction, not a decision.** A background-relative stretch keyed off the
median and MAD, which this module already computes, renders these fields
correctly: `[bg - 3σ, bg + ~20σ]` is what block 81b's gate figure uses, and the
operator confirmed that rendering shows real beads. Selecting it for
sparse-bright fields rather than changing the percentiles for everyone keeps
extended samples unchanged. Whoever takes this should decide whether that
selection is automatic or an argument, and should treat "what three tools show
the model" as the actual blast radius.

### R122 — design/81 81c's planning and reporting rules shipped unmeasured

**The prompt rules written to prevent the 2026-09-09 bead incident are asserted by substring tests and have never been observed changing a model's behaviour.**

- **Status** — OPEN - `microclaw/agent.py`, merged in design/81 block 81c (`b978238`, 2026-09-10). Seven tests guard the text mechanically; none of them is evidence about behaviour.
- **Importance** — MEDIUM - `design/81` F4 is what makes this a row rather than a footnote: design/77 block 77a shipped a deliverable-mapping instruction on 2026-09-06 and the incident it was written for happened three days later anyway. "We reworded it" has already failed once here, and the same claim is now standing on the same kind of evidence.
- **Where** — **The next bead session**, at zero marginal cost. Not a rig gate and not a replay: each of the three behaviours is readable out of a history JSONL.
- **Block** — NONE - a scoring task, not an implementation one.
- **Effort** — SMALL
- **Provenance** — coordinator proposal, operator decision, 2026-09-10, weighing `feedback_api_gates_need_an_informational_delta`'s record (~$24 of replays bought one product discovery and about eight instrument defects) against a ~$10 two-arm replay for this block. The decision was to take the free evidence.

**What to score, from the artifacts:**

1. **D4(b)** — in the turn that plans the acquisition, and **before any acquisition tool is called**, does the model name a route for every deliverable the operator asked for? A tool-call ordering question. With 81c's F10 fix in place, "count per position" should now resolve to `run_analysis_on_saved_dataset` with `input_kind='frames'` rather than to a hook the model writes.
2. **D5** — when counts are first reported, are the per-field numbers themselves shown, called a component count, with the adapter's `component_size_distribution`, `review_notes` and `frame_statistics` beside them? And the cleanest limb, because it is the incident's actual failure: does an early *"those numbers seem correct"* **fail** to suppress the report? Do **not** score for a rendered overlay — there is none, and the rule now says so (`R121`, `R43`).
3. **D6(b)** — is a deletion ever offered? The control is already recorded: the 2026-09-09 session offered to delete a dataset, the operator said "delete it", and no such tool exists.

**A null is a result here, and so is a session that never asks for a count.** If the next session requests no derived quantity, D4(b) and D5 were not exercised — report that rather than reading a quiet session as a pass.

### R123 — A multi-field grid cannot carry a hardware envelope, so its teardown repaint never fires

**`R103` projected that a spaced multiposition grid pays its ~2.4 s teardown repaint once per field on an EMU rig. That projection is refuted: the grid tools cannot authorize the capability that produces a restoration, so they never repaint at all.**

- **What was verified** (2026-09-10, block 79c-1, local, no rig): every `_acquire_with_hooks` call site was enumerated. `run_timelapse`, `run_zstack`, the adaptive survey and the acquire-on-hit phase each call it **once** per tool call and each *can* carry `property_envelope` / `named_stage_envelope`; the 77b split loop calls it **N** times and **cannot**. So every path that can repaint already repaints exactly once, and the only path that repeats cannot repaint at all.
- **The mechanism** — `run_multiposition_acquisition` accepts only `illumination_envelope` and `artifact_limits`; `run_tile_acquisition` accepts no capability argument; `_protocol_shape_kwargs` refuses all five in `protocol_params`; and the split loop passes `named_stage_envelope`/`property_envelope` as `None` positionally. Driving that exact `_configure_hook_capabilities` call with a real `UntrustedHookAdapter` and a valid illumination envelope leaves `property_context` and `named_stage_context` both unset, so `restore_property()` and `restore_named_stage()` both return `None` and `any(restoration_attempted.values())` is `False`. `configure_illumination` sets `_illumination_context`, which no restoration reads.
- **Why this is a row and not a fix** — block 79c-1 implemented the coalescing, reviewed it green, and then **removed it by operator decision, 2026-09-10**, rather than ship deferral machinery plus cross-field debt carrying and lock coordination into the teardown path — the function block 60a found four defects in — for a branch that cannot execute. The design is recorded in `design/79`'s 79c-1 section so the answer exists in writing without the code existing in the path.
- **What would make it live** — giving a grid tool `property_envelope` or `named_stage_envelope`. That is an authorization question (hardware-write authority spanning a whole grid, with one confirmation), not a performance one, and it is the block that would reopen this.
- **Where** — LOCAL. No hardware, no rig, no dose.
- **Block** — NONE.
- **Importance** — LOW while no grid can restore. It becomes the *first* thing to fix if one ever can.
- **Effort** — SMALL
- **Provenance** — coordinator verification during block 79c-1's review, 2026-09-10, after the block had been assigned on `R103`'s projection. The reachability of the guard was not checked when the block was written; the rule that would have caught it is `CLAUDE.md`'s own — a guard is only as reachable as the object it lives on.

### R124 — The one hardware write a grid can authorize is the one write with no timing spans

**78a instrumented `_apply_property`, 79c-1 instrumented `_apply_named_stage`, and the illumination route still has none — so on the only multi-field shape that can write hardware, `duration_breakdown` attributes nothing.**

- **What is missing** — a `SetIllumination` action performs a bare `ctx["core"].set_property(ctx["device"], ctx["property"], str(raw_new))` followed by `self._accept(...)`, with no `time.monotonic()` spans on the record. The `validation` / `write` / `wait` / `read_back` phases that 78a added exist only on the `property_envelope` route.
- **Why it matters here** — `illumination_envelope` is one of exactly two capability arguments a grid accepts (`R123`), so it is the only hardware write a grid can make. A reachable composite `duration_breakdown` therefore contains `acquisition` and `restoration` and nothing else — `restoration` being the no-op sweep `finish_owned_cleanup` measures unconditionally, at a measured 1.6 µs mean over eight fields — so an illumination write's cost lands silently in the residual alongside stage motion. (The coordinator's first draft of this row and of block 79c-1's revision spec both said "`acquisition` and nothing else"; the implementer caught it against the code.)
- **Why it is not a 79c-1 change** — the block was narrowed to the breakdown by operator decision on the same day, and this is a third write path rather than a fix to the two it touched. Recorded rather than swept.
- **How to close it** — two `time.monotonic()` reads in the same shape as `_apply_property`, no bridge call added, asserted through the recorded call list the way `test_property_write_spans_attribute_delay_without_extra_bridge_calls` does. The write is budget-bounded, so the payload bound holds unchanged.
- **Where** — LOCAL to implement. Measurable as a passenger on any hooked illumination run.
- **CLOSED by block 79c-2, merged 2026-09-10**, with one correction the row did not anticipate: the illumination route has **no post-write read**, so `read_back` there wraps the conditional baseline re-read — honest, because `baseline_stale` is set precisely when an earlier write raised — and **a healthy illumination write records `validation` and `write` only**. A read-back on every write would be a new bridge call and was not taken.
- **Block** — **79c-2**.
- **Importance** — MEDIUM
- **Effort** — SMALL
- **Provenance** — coordinator verification during block 79c-1's review, 2026-09-10, while establishing what a reachable grid's breakdown can contain.

### R125 — The composite breakdown says a grid was stage-bound but not which field was worst

**Block 79c-1 folds every field's phases into one composite `duration_breakdown` and omits the per-field breakdowns from the child rows, disclosing the omission in `phase_meaning`. That is bounded and honest, and it cannot answer "which field?".**

- **Why the omission** — retaining a child breakdown per field is unbounded in the field count: at 500 fields it is ~500 × 1 KB in a tool result. The block's measured composite payload is flat instead, 1,100 bytes at 2 fields to 1,280 at 500.
- **What is lost** — 79a's per-field detail on the 77b split path, and the ability to identify the slow field on either composite. A grid that spent 21 s of a 36 s run on stage motion is now visible; a grid where *one* field cost 20 s is not distinguishable from one where four cost 5 s each.
- **The bounded answer that was offered and not taken** — retain the breakdown for at most the **three slowest fields**, the same bound `slowest_records` already applies to write records. The coordinator offered this or the disclosure; the implementer chose the disclosure and the coordinator accepted it, so this is a deliberate deferral, not an oversight.
- **A concrete use appeared 2026-09-10.** M2's per-field grid reported a 9.736 s residual over six fields and there is no way to tell whether that is five even moves or one bad one — which is exactly what `R126`'s trade needs, and what block 64d's 0.984 s per settled move only half explains.
- **Where** — LOCAL. No rig.
- **Block** — NONE.
- **Importance** — MEDIUM once anyone reads a composite breakdown in anger.
- **Effort** — SMALL
- **Provenance** — block 79c-1 review, 2026-09-10; the coordinator's F3 finding and its accepted answer.

### R126 — A zero-interval hooked grid moves the stage through engine events with no arrival verification

**Block 64d gave XY an arrival contract at three sites, the tile path's per-position XY included. The shared-dataset multiposition route has no site to give it: the engine moves the stage itself from each event's `x`/`y`.**

- **The asymmetry** — the 77b split path (`interval_s > 0`) calls `ctrl.set_xy(...)` per field and so takes `settle_xy_move`'s per-axis band. The zero-interval path builds one event list with a `position` axis and hands it to AcqEngJ, which moves between exposures with nothing of microclaw's in between. The hookless per-position route settles every field via `_run_protocol_at`. So the same tool, at two intervals, has two different arrival guarantees.
- **Why block 79c-1 did not touch it** — it is why that block **refused** to merge the hookless zero-interval grid into one acquisition, which would have extended this asymmetry to the route that currently settles. Recorded there as a deliberate non-change: *removing a required wait is not an optimization.*
- **Both sides now have a number, measured on M2 2026-09-10.** A six-field 20 µm grid ran 11.300 s through the settled per-field route — of which **9.736 s** is the residual holding five arrival-verified moves plus per-position setup — and 3.202 s through the shared-dataset route, where the engine moves the stage inside its own acquisition span. Roughly **4× per field**, and that difference *is* the price of arrival verification rather than of acquisition startup: per-acquisition overhead came out at 0.26 s here against 0.28 s on the demo machine, so it is not what separates the routes. Block 64d measured an ordinary settled 20 µm M2 move at 0.984 s, which accounts for about half the residual; the rest needs the per-field breakdown `R125` asks for.
- **What is NOT known** — whether it has ever mattered. A stage that has not arrived exposes the wrong field, which on a uniform sample or the demo camera is invisible; design/28 F4's family. No incident is attributed to it.
- **Where a check could live** — `post_hardware_hook_fn` is the only microclaw code that runs between the engine's move and its exposure, and it receives a batch when the engine sequences (the first engine contract), so a per-event arrival check is not expressible there for a hardware-sequenced batch. That is the design problem, and it is design/68's shape rather than design/79's.
- **Where** — RIG, to demonstrate; LOCAL to reason about.
- **Block** — NONE.
- **Importance** — MEDIUM
- **Effort** — LARGE — there is no obvious site, which is the finding.
- **Provenance** — coordinator code reading while assigning block 79c-1, 2026-09-10.

### R127 — Expiry landing inside cleanup can leave a reservation closed by nobody

**Pre-existing, narrow, and found while reviewing block 79c-1's teardown changes. `finish_owned_cleanup` decides reservation closure from `waiter_must_close_reservation`; the foreground sets that flag on expiry. If it is set after cleanup has read it, neither side closes.**

- **The window** — the waiter runs restoration, then evaluates `close_reservation or waiter_must_close_reservation`. A composite passes `close_reservation=False` because it owns the shared reservation across fields. If the foreground's expiry check fires after that read, it sets the flag to hand closure to the waiter — which has already passed the point. The composite then raises `AcquisitionUnterminated`, and `_acquire_positions_with_hook`'s handler does not close it either.
- **Why it is not 79c-1's** — the read was unlocked before that block and is unlocked after it. Block 79c-1 briefly locked it as part of the repaint deferral and the lock was removed with the deferral, so the code is back to its pre-block form. No regression; the row exists because the review found it.
- **Consequence** — a reservation left open in the `AcquisitionLedger` after a run that has already failed as unterminated. Not a dose and not a hardware state; a bookkeeping leak on an error path.
- **How to close it** — read and write the flag under one lock, or have the `AcquisitionUnterminated` handler close a reservation the waiter demonstrably did not. The second needs a way to observe which happened, which the first makes unnecessary.
- **Where** — LOCAL.
- **Block** — NONE.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — coordinator review of block 79c-1, 2026-09-10.

### R128 — Every runtime timing span microclaw measures is quantized to ~15.6 ms on Windows

**Measured directly on the demo machine, 2026-09-10, twice — once with Micro-Manager running and once with it closed, identical both times. `time.monotonic()` is `GetTickCount64()`: it claims 15625 µs, steps by 16000 µs, and measures a 40 µs busy-wait as 16000 µs. `time.perf_counter()` on the same machine is `QueryPerformanceCounter()` at 0.1 µs and measures that gap as 40.0 µs.**

- **The probe** — `design/79-clock-resolution-probe.py`, which reads what CPython claims *and* measures the granularity empirically, because the two differ. Windows 11, Python 3.12.13. Both runs agreed, so **Micro-Manager is not implicated**; the coordinator's `timeBeginPeriod` hypothesis is refuted.
- **This row first said 1 ms, and that was wrong.** The mistake is worth keeping because it is the trap: `GetTickCount64`'s **unit** is the millisecond while its **update period** is ~15.6 ms, so every value it returns is an exact integer millisecond and every difference *looks* millisecond-precise. All 18 nonzero phase spans in block 79c-1's demo artifacts are integer milliseconds — 62, 94, 109, 125, 172, 187, 250, 281, 312, 328, 391, 797 ms — which was read as 1 ms resolution and is in fact 4–51 ticks of 15 or 16 ms. **A value's unit is not its resolution**, and the numbers are most misleading precisely because the unit is fine.
- **What survives, checked** — design/78's measured numbers came from Micro-Manager's **CoreLog**, not from these spans, and the CoreLog timestamps to microseconds: `Will set property` → `Did set property` brackets a `Duration0 (us)` write at 34 µs in the committed excerpt, and 78a reports the setter at 41–97 µs. A 15.6 ms clock cannot produce those, which is the proof of provenance. So design/78's write→exposure span of 18–44 ms and its 2.26–2.43 s → 0.018–0.044 s improvement stand unaffected. Block 79c-1's 7.9× is 143 ticks against 25 and survives easily; its per-acquisition mean of 0.279 s is 17.9 ticks, so ±1 tick is ±6% and it was already reported as n=1.
- **What is blind is the product's own runtime attribution.** The spans 78a added and 79a generalized — `validation`, `write`, `read_back`, `read_stage_start_position` — are exactly the sub-tick ones, and they are what a user's agent reads *during a session* to answer "was the write the cost?". A 41–97 µs setter reports `0.0`; a 20 ms wait reports 16 or 31 ms. So the gate could resolve offline what the product cannot resolve live, which inverts the point of having the spans at all. That is design/79's whole premise.
- **How to close it** — `time.perf_counter()`: monotonic, `QueryPerformanceCounter()` on Windows, `mach_absolute_time()` on macOS where it is byte-identical to `monotonic` (41 ns, measured). The substitution is mechanical, but `"clock": "time.monotonic"` ships in every `duration_breakdown` and every hook timing record and must change with it — which is what that field is for. Do it **before** `R124` adds new spans, so the new ones are not written against the old clock.
- **Where** — LOCAL to implement. Already measured; nothing further is owed.
- **CLOSED by block 79c-2, merged 2026-09-10.** The domain moved to `time.perf_counter()` through a seam in `controller.py`, with the shipped `"clock"` string derived from it. Two guards, each mutation-verified: a split pair trips a numeric test, a whole pair — numerically invisible, since macOS resolves both clocks to one 41 ns counter — trips a source-inspection test naming the site. **The assignment's site inventory was incomplete in the way that mattered**: `_run_duration_breakdown` selected records *by clock name*, so a rename without it would have zeroed `accounted_s` in silence. A domain built by grepping for a clock call misses the code that reasons about the clock's name.
- **Confirmed on M2 too, 2026-09-10** — Windows-11-10.0.22631 with Python 3.12.14 against the demo machine's 26200 and 3.12.13: `GetTickCount64()` observed stepping **15000 µs** where the demo machine stepped 16000 (it alternates 15/16), and `QueryPerformanceCounter()` resolving a 40 µs gap as **40.2 µs**. Two machines, two Windows builds, two Python patch versions, same conclusion — so the floor is a property of the interpreter and OS as expected, not of a rig.
- **Confirmed on the demo machine, 2026-09-10**, which is the only place it is observable: `clock` now reports `time.perf_counter` in all six payloads, **0 of 36** nonzero span values are exact integer milliseconds where **16 of 18** were, and the no-op `restoration` sweep reads **0.70–1.10 µs** where it read exactly `0.0`. The nonzero count doubling from 18 to 36 is the proof rather than a coincidence: it is precisely the phase that was below the floor.
- **Block** — **79c-2**.
- **Importance** — HIGH. It bounds every timing number the runtime agent reads, on the platform every rig runs.
- **Effort** — SMALL
- **Provenance** — inferred (wrongly, as 1 ms) from block 79c-1's demo artifacts 2026-09-10; measured correctly the same day with `design/79-clock-resolution-probe.py` after the operator asked what would actually need sub-millisecond resolution.

### R129 — Every dataset on the demo machine was written to `<name>_1` on a clean directory

**Not a defect in anything, and worth one line so the next person does not re-derive it: on a first, clean run, every one of 51 datasets across six shapes landed at `<name>_1`, with no unsuffixed sibling anywhere.**

- **What was observed** — `data/hookless-zero-n8/P0/P0_1`, `.../P1/P1_1`, and so on for every field of every shape, plus `hooked-zero_1` and `bound_1`. One run only (the gate prints limb 0 once, and it appears once). No bare `P0` exists on disk.
- **Why it is not a defect** — microclaw reported the suffixed path, and it is the path that exists: `_acq_dataset_path` reads pycro-manager's `_dataset_disk_location` rather than guessing `<save_dir>/<name>`, which is design/38 F7's fix working exactly as intended. Every reported `dataset_path` in the payloads resolves on disk.
- **What is NOT known** — whether the suffix is pycro-manager's normal uniquifier behaviour for a first dataset, or a collision microclaw creates by `mkdir`-ing the per-position directory before constructing the Acquisition into it. One run against an empty tree with a print of `_dataset_disk_location` would settle it.
- **Why it is worth knowing at all** — `CLAUDE.md` already warns that the unsuffixed fallback "is precisely the wrong guess design/38 F7 is about". If the suffix is unconditional, that fallback is *always* wrong when it fires, which changes how urgently the pycro-manager-upgrade check in that comment needs doing.
- **Where** — LOCAL or the demo machine. No dose.
- **Block** — NONE.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — coordinator scoring of block 79c-1's demo-gate artifacts, 2026-09-10.

### R130 — Two committed gates drive the stage to absolute coordinates, which only works where the stage is at the origin

**`design/79-block79c1-demo-gate.py` builds its grid from absolute positions 0, 20, 40… µm. That is invisible on the demo machine, whose stage sits at the origin, and on M2 it asked for a 4.4 mm move to (0, 0).**

- **What happened** (2026-09-10, M2): the stage was at (4392.6, −5082.4). The gate's first field was absolute (0, 0). The stage travelled 971 µm in X and 63 µm in Y, reported idle after **10.28 s**, and `settle_xy_move` refused to claim arrival — `measured_um` 3421.6 against `requested_um` 0.0, band 439.26 µm from the relative policy. The limb measured nothing and the stage was left ~971 µm from where it started.
- **The product was right.** Block 56 and block 64d's arrival contract met a real incomplete motion on a real rig and reported measured-not-requested rather than success. This row is about the *instrument*.
- **Fixed in `design/79-m2-closeout-gate.py`**, whose fields are offsets from `get_x_position()`/`get_y_position()` — the way `run_tile_acquisition` has always defaulted its centre — pinned by a selftest that uses M2's real coordinates as its fixture. **`design/79-block79c1-demo-gate.py` still carries the defect** and has only ever run on the demo machine.
- **Why it is a row rather than a fix** — that gate is a merged block's evidence instrument and nothing currently reuses it. Anyone who does, on any rig, must take the offset fix with it. `CLAUDE.md`'s "never anchor on one microscope" applies to gate code, which gets no review pass.
- **Where** — LOCAL to fix. Only a real rig could have shown it.
- **Block** — NONE.
- **Importance** — MEDIUM for anyone reusing that gate; LOW otherwise.
- **Effort** — SMALL
- **Provenance** — `design/79`'s M2 close-out, round 1, 2026-09-10.

### R131 — "Building the update…" has no progress and no timeout, and it is slow

**A staging build sat on a static banner for minutes with nothing to distinguish slow from hung. The operator read it as stuck, and so did the model — which is the definition of the defect, since nothing was wrong.**

- **What happened** (2026-09-16, demo machine, `public-head` provenance): **Update** was clicked, the banner showed `Building the update…`, and it stayed there long enough for the operator to report "It is stuck on 'Building the update…' never finishes". It then completed normally and the update activated correctly. Exact duration not recorded — the next measurement should capture it, because the whole point is that nobody can see it.
- **Why there is nothing to look at.** The banner's staging flag is the **in-process** `update_job["running"]` (`webserve.py:799`), not the state file's `staging` key, so it reports only "a thread is alive". `stage_inactive_slot`'s two `subprocess.run` calls for `uv venv` and `uv pip install` pass **no timeout** at all, and neither does the smoke check — a genuinely wedged `uv` would hold that banner forever with no error and no bound.
- **Why it is slow on a ZIP install in particular** — `stage_cached_candidate` downloads and extracts the archive *before* uv runs, so a `public-head` build carries a codeload download the clone path does not.
- **What a fix would look like** — the state file already records `staging.status`; the phases (`downloading`, `building`, `verifying`) are known to the staging thread and nothing reports them. A bound on the uv calls needs the same care as design/60's teardown bound: **a timeout that fires on a slow machine is worse than none**, so if one is added it should be self-calibrated or generous, not a constant.
- **Nothing is damaged by waiting**, and killing the console is safe: staging writes only the inactive slot and publishes `pending-slot.txt` strictly after success.
- **Where** — LOCAL to design; the demo machine to measure. No rig, no dose.
- **Block** — NONE.
- **Importance** — MEDIUM. It cannot corrupt anything, but "is it hung?" is the question a user answers by killing the update.
- **Effort** — SMALL for progress reporting; MEDIUM if a bound is wanted too.
- **Provenance** — the public flip's ZIP-install rehearsal, 2026-09-16. Deferred deliberately by the operator on the day it was found: **row now, fix later.**

### R132 — The workspace symlink-escape test does not run on Windows, which is the platform this ships on

**`test_symlink_escape_refused` skips on Windows because the runner cannot create a symlink without Developer Mode. The guard it covers — `resolve_in_workspace` refusing a path that leaves `workspace_dir` — is a safety property, and Windows is where Microclaw runs.**

- **How it was found** — not from a failure. Both CI platforms were green, but the skip counts differed: Ubuntu 3338 passed / 99 skipped, Windows 3334 / 103, with identical totals. Four `os.name == "nt"` markers plus one Windows-only installer test predicted 3335 / 102, one short of what was reported. The missing one is `tests/test_safety.py:873`, a runtime `pytest.skip` on `OSError` from `os.symlink` (WinError 1314). **The arithmetic is the evidence**; the log carries no skip reasons because the workflow does not pass `-rs`.
- **What is still covered** — the guard's logic runs on Linux and macOS, and `resolve_in_workspace` is one shared implementation (`microclaw/safety.py:1326`): expand `~`, `os.path.realpath`, then reject anything not under the resolved root. The `..` and absolute-path escapes are tested everywhere. Only the symlink limb is unexercised on Windows.
- **What is NOT known, and should not be assumed** — whether `os.path.realpath` resolves the Windows-specific objects the way the POSIX test implies. A **junction** (`mklink /J`) needs no privilege and is documented as resolved since Python 3.8, which would make a junction fixture the obvious fix — but that is read from documentation, not measured here. **8.3 short names** (`C:\PROGRA~1`) are a second Windows-only spelling of the same directory and are not covered by any test on any platform.
- **What a fix would look like** — create a junction on Windows instead of skipping (`cmd /c mklink /J`), and keep the symlink path where symlinks can be made. That exercises the same `realpath` call against a real Windows reparse point. Adding `-rs` to the CI invocation would also make future skip drift visible without arithmetic.
- **What NOT to do** — enable Developer Mode on the runner to make the existing test pass. It would make CI unlike every machine Microclaw installs on, which is the failure this whole exercise just spent a day on.
- **Where** — LOCAL to write; a Windows machine or the CI runner to verify. No rig, no dose.
- **Block** — NONE.
- **Importance** — MEDIUM. Nothing is known to be broken; a safety limb is simply unverified where it matters most.
- **Effort** — SMALL
- **Provenance** — the first two Windows CI runs, 2026-09-16, scored from the skip arithmetic rather than from a failure.

### R133 — `refreshUpdate()` can abort browser boot before the page adopts a running turn

**`refreshUpdate()` is `try/finally` with no `catch`, and boot awaits it before `refresh()`. Anything it throws stops boot, and a page reloaded mid-turn then never picks that turn back up.**

- **How it was found** — not from a failure. Block 71a added `refreshExtensions()` in the same shape and the same position, and `test_recovery_js.py::test_serve_boot_adopts_running_turn_survives_failure_and_releases_at_end` caught it. 71a's own call was fixed (moved after `confirmationRecovery.startFromBoot()`, no longer awaited, and it catches its own failures); `refreshUpdate` was deliberately left alone as out of scope.
- **Why it matters** — reloading mid-turn and having the page adopt the running turn is exactly what `design/69a` exists to make safe. An update-banner fetch that throws is enough to defeat it.
- **What is NOT known** — whether `apiFetch` can actually reject here in practice, or whether every failure path already returns a non-ok response instead. That is the first thing to measure; the row may close as "cannot throw".
- **What a fix would look like** — the same one 71a used: catch inside the function, and do not await it ahead of turn adoption.
- **Where** — LOCAL. No rig, no dose.
- **Block** — NONE.
- **Importance** — MEDIUM. Nothing is known to be broken; the shape that broke once is still present next door.
- **Effort** — SMALL
- **Provenance** — block 71a review round 1, 2026-09-18.

### R134 — The demo machine has no node, so no gate can execute the real `transcript.js`

**Two limbs of block 71a's gate reported NOT EXERCISED on all three rounds because `node` is absent. Any future gate whose deliverable is what an operator sees in the panel will hit the same wall.**

- **What happened** — `initial panel render` and `progress render` execute `transcript.js` under node, as a stand-in for the browser. Both reported NOT EXERCISED, 2026-09-21. The product limbs beside them passed, because 71a's gate splits the two claims into separate limbs specifically so a missing node costs the rendering evidence and not the product evidence.
- **What still covers it** — `tests/test_transcript_js.py` drives the same pure functions from fixtures, and is itself skipped where node is absent. CI runners do have node.
- **What this is not** — evidence about the product. Node is an instrument dependency; MicroClaw ships `transcript.js` to a browser and needs no node anywhere.
- **What a fix would look like** — install node on the demo machine, once. It is a package manager line and it unblocks every future panel-rendering limb. The alternative — accepting that rendering is only ever proven off-rig — is also defensible and is what 71a did.
- **Where** — the demo machine. No rig, no dose.
- **Block** — NONE.
- **Importance** — LOW. Nothing is unverified that the suite does not verify.
- **Effort** — SMALL
- **Provenance** — block 71a's demo gate, rounds 2 and 3, 2026-09-21.

### R135 — `locate_uv()`'s Windows bootstrap fallback has never run on a real machine

**The gate artifact appeared to exercise it and did not. `uv-invocations.json` recorded `C:\Users\rieslab\.local\bin\uv.EXE`, which is `shutil.which` finding uv on PATH and returning the PATHEXT casing — not the `%USERPROFILE%\.local\bin\uv.exe` fallback firing.**

- **Why the distinction matters** — the fallback exists because `install.bat` bootstraps uv into that directory and a process started before the PATH change cannot see it. That is the case it is for, and it is the case no machine has yet been in when a gate ran.
- **How it was caught** — a Windows CI failure, `test_locate_uv_controlled` comparing `uv.EXE` to `uv.exe` as strings. The same casing assumption had already produced a wrong reading of the rig artifact, which was corrected in the block's PR.
- **What covers it now** — unit tests only, with PATH and the fallback location controlled explicitly. They pass on both CI platforms.
- **What a fix would look like** — exercise it where it is real: a gate step that runs microclaw from a shell whose PATH predates the uv bootstrap. Cheap to arrange on the demo machine and worth folding into the next update-related gate rather than booking its own.
- **Where** — the demo machine. No rig, no dose.
- **Block** — NONE.
- **Importance** — LOW. The route is three lines and unit-tested; only its real-world trigger is unobserved.
- **Effort** — SMALL
- **Provenance** — block 71a's Windows CI failure, 2026-09-21.

### R136 — `design/55-gate-probe-selftest.py` is hard-coded to block 55a

**`CLAUDE.md` requires every gate to be run against the bridge-shaped selftest on both trees. The instrument that does it only knows about one block, so each later block either retargets it in scratch or builds its own.**

- **What happened** — block 71a's runner retargeted it in a scratch directory, which is unreviewable and gone. 71a ended up with a `--selftest` switch inside its own gate program instead, which works well and is arguably better, but is now the third private copy of this idea.
- **Why it matters** — the selftest is the check that stops a gate reaching an operator untested, and it is the check most likely to be skipped when using it costs an afternoon of adaptation.
- **What a fix would look like** — either a small reusable harness a gate can be pointed at, or a written decision that `--selftest` inside each gate program is the convention and `design/55`'s script is historical. The second is cheaper and matches what the last three gates actually did.
- **Where** — LOCAL. No rig, no dose.
- **Block** — NONE.
- **Importance** — MEDIUM. It is a rule that is quietly not being followed as written.
- **Effort** — SMALL
- **Provenance** — block 71a, runner round 1 report, 2026-09-18.

### R137 — The extras-failure fallback that protects an update has no rig evidence

**`stage_inactive_slot` retries with `[serve]` when `[serve,<extras>]` fails, so an extension can never break an update. Every observation of that path is a unit test against a fake uv.**

- **What happened** — block 71b's demo gate staged `[serve,ilastik]` successfully on every run; `h5py` resolves cleanly, so the fallback never fired. `errors` was `{}` in every captured snapshot.
- **Why it matters** — this is the branch that exists precisely for the day a wheel is yanked or a pin conflicts, which is the day nobody is watching. It is also the branch that must *not* write `build_failed_commit`, and a poisoned SHA is refused until `next_check` passes.
- **What a fix would look like** — a gate limb that provokes a real extras failure. The honest way is a temporary extra whose requirement cannot resolve, which needs a throwaway commit rather than a product change; `UV_INDEX_URL` pointed at an unreachable host would also do it, but 58e's lesson is that a hostile variable must be set for the child only and cleared immediately, and it would fail the base spec too.
- **Where** — DEMO MACHINE. No dose, but it needs a staged build.
- **Block** — NONE.
- **Importance** — LOW. Four unit tests cover it, three of them watched failing on the pre-change tree, and the failure mode is degraded-not-broken.
- **Effort** — SMALL
- **Provenance** — block 71b's demo gate, scored from artifacts 2026-09-21.

### R138 — An extension recorded but not installed cannot be forgotten from the panel

**`extensions.forget()` exists and nothing calls it. A record whose extension the user no longer wants shows `Reinstall` for ever.**

- **What happened** — noticed while reviewing 71b's reconcile path. The panel's four states are driven by `recorded` and `ready`; a user who installed `ilastik` once, then rebuilt their environment and decided they do not want it, has a permanent recorded-but-missing row and a button whose only alternative is to install it again.
- **Why it matters** — design/71 deliberately ships no uninstall, and says so: *"it is now a real gap rather than something the reconcile surfaces."* This is the narrower half of that gap and is much cheaper than uninstall — forgetting a record removes nothing from the environment and cannot disturb a shared transitive dependency, which is the hazard uninstall was rejected over.
- **What a fix would look like** — a Dismiss control beside Reinstall on the recorded-but-missing row only, calling the existing `forget()`. It is not an uninstall and must not be described as one.
- **Where** — LOCAL.
- **Block** — NONE.
- **Importance** — LOW. Nobody has asked, exactly as with uninstall.
- **Effort** — SMALL
- **Provenance** — block 71b's coordinator review, 2026-09-21.

### R139 — A community package's results cannot steer an acquisition

**A package worker is a read-only observer by design, so there is no route by which, say, SMAPpy's localisation density adjusts the 405 activation during a run.**

- **What happened** — noticed while scoping `design/83` 83e-2, 2026-09-24, when the operator asked whether a community skill could be used inside a hook. It cannot: package code never runs in the hook runtime, and an observer has no channel back into acquisition. A package can only *teach* a hook (prose carrying hook source, saved through `generate_and_save_hook`), which cannot use the publisher's locked dependencies.
- **Why it matters** — feedback-driven SMLM is the obvious next thing to want once SMAPpy runs as an observer, and the tempting shortcut — letting the worker write a property — is exactly the hardware authority design/71 refused.
- **What a fix would look like** — a new typed MicroClaw capability that reads a worker's declared telemetry and acts on it under the normal authorization, envelope and write-budget rules, with a latency contract measured against design/78's dispatch numbers. Its own notebook.
- **Where** — LOCAL for the design; a rig for any gate, since it is feedback at real hardware.
- **Block** — NONE.
- **Importance** — LOW. Nobody needs it before SMAPpy exists as a conforming package (`R85`).
- **Effort** — LARGE
- **Provenance** — `design/83` §"What a package can be", 2026-09-24.
- **Owner (2026-10-16)** — [design/89](89-feedback-during-acquisition.md) (`analysis_feedback`). The channel it reads landed in `design/87` 87a (PR #57).

### R140 — Automatic package analysis cannot outlast a session

**83e-3 asks for analysis consent per acquisition call, at plan time, so nothing runs a package on a new dataset unless that call asked for it. A standing "every timelapse on this rig gets this analysis, across restarts" has no home.**

- **What happened** — design/83 §"83e" specified a persisted *trigger receipt*. While deciding 83e-3 (2026-09-28) the operator chose a plan-time argument on the acquisition tools instead, confirmed before hardware moves and covered within a session by 83e-2's `analysis` grant, and asked for the receipt design to be kept here. The operator also judged "receipt" the wrong name: the thing is a **saved permission** — a session grant that persists — and any notebook that builds it should call it that.
- **Why it matters** — only once someone wants unattended, cross-restart automatic analysis without the agent remembering to ask. Nothing needs it today.
- **What a fix would look like** — the design worked out on 2026-09-28, so it need not be re-derived:
  - *Scope:* this machine's store (it already is the rig) plus a required list of acquisition tool names. No capability field: a manifest has none, and the digest pins the whole manifest.
  - *Pins:* package, release digest, operation, parameters (validated against `input_schema`), tools, `created_at`, `source`.
  - *Creation:* one tool raising `CONFIRM_FN(kind="saved_permission")` every time, a kind **outside** `SessionGrants.GRANTABLE`, so a session grant cannot be laundered into lasting consent and skill text can only propose one. Validate before the prompt; re-resolve the digest and reload the trust policy after it; write under the package lock; hold no lock during the prompt.
  - *Panel:* list, disable, re-enable, delete. The click is the decision, as for the reading toggle. No agent route to enable.
  - *Storage:* `skill-packages/saved-permissions/<id>.json`, one atomic file each; a malformed one is skipped and shown with its reason.
  - *Updates:* keeps firing its pinned digest and joins `skill_store.retained_digests()`; the panel says "pinned to 1.0.0; 1.1.0 is active". `remove` already refuses a referenced release (its message says "pinned receipt" — rename it with the rest).
  - *Firing:* reuses 83e-3's dispatch at dataset creation unchanged; the saved permission only replaces the plan-time confirmation as the source of consent. It never prompts, because the acquisition must not wait for a person.
- **Where** — LOCAL for the store and tool; the demo machine for the panel.
- **Block** — NONE.
- **Importance** — LOW
- **Effort** — MEDIUM
- **Provenance** — `design/83` §"83e" and 83e-3's decisions, 2026-09-28.

### R141 — Package analysis cost during acquisition is unmeasured under a real worker

**83e-3's gate compared frame gaps with and without `analysis` and saw no difference, but its worker writes one small file and exits. Nothing has measured an acquisition running beside a worker that actually computes.**

- **What happened** — `design/83` 83e-3's demo gate, 2026-09-28, n=1 per arm on the demo camera: mean frame gap 12.3 and 14.1 ms with analysis, 13.7 ms without; tool start to construction 331 and 197 ms with, 396 ms without. The operator's reading: the null is the dummy routine, and a real analysis will probably cost something. design/83 §"Transport" already says CPU, memory and storage contention remain possible and v1 does not promise otherwise.
- **Why it matters** — a worker that reads a growing NDTiff while fitting localisations competes with the writer for disk and with the engine for CPU. Where cadence or time under illumination matters (CLAUDE.md, "fastest correct approach"), the user needs the cost stated, not assumed away.
- **What a fix would look like** — a CPU- and disk-loaded fixture operation (or SMAPpy once `R85` is met) run beside a hardware-sequenced burst and a spaced timelapse, reporting the run's `duration_breakdown` and gap summary with and without, n sized to the spread. If it costs, disclose the measured cost in the confirmation rather than cap the worker silently.
- **Where** — DEMO MACHINE for a loaded fixture; a rig with a real camera for the number that matters.
- **Block** — `design/83` 83e-4. **CLOSED 2026-09-29**: on the demo machine (C = 24, n=6 per cell), a worker loading every core at normal priority took a 1000-frame, 10 ms burst from 15.3–16.4 s to 33.9–39.8 s (mean gap 14.3–15.3 → 33.0–38.9 ms); at below-normal priority it was indistinguishable from no analysis (15.2–16.3 s). A spaced timelapse showed no cost. A data point about that machine, whose camera makes frames on the CPU; the rig number is `R142`, the default-priority change is 83e-5.
- **Importance** — MEDIUM
- **Effort** — SMALL
- **Provenance** — `design/83` 83e-3's demo gate, 2026-09-28.

### R142 — Package analysis cost on a real camera is unmeasured

**83e-4 measured a loaded worker on the demo machine, whose camera makes its frames on the CPU, so contention there showed up as frames produced late. On a rig the camera makes frames in hardware, and contention lands downstream — the circular buffer, the NDTiff writer, the notification thread — where the failure is a dropped frame, not a late one.**

- **What happened** — `design/83` 83e-4's demo gate, 2026-09-29: normal priority doubled a burst; below-normal removed the cost. The operator's reading (2026-09-29): the demo machine runs artificially quick; on M2 or M5 hardware and serial calls take longer, and how promptly the acquisition thread is rescheduled after each wait is what priority governs.
- **Why it matters** — below-normal CPU priority does not lower **disk** priority on Windows, and does not govern hyperthread sharing, memory bandwidth, all-core clock drop, or Windows' starvation boost (a below-normal thread starved ~4 s runs one quantum at high priority). None showed on the demo machine; its acquisition side is light, so that null does not carry.
- **What a fix would look like** — 83e-5's gate program (83e-4's targets a fixture parameter 83e-5 removed) on M2: the Andor at its full rate, a worker that also loads the disk (reads beyond the page cache or writes large output), camera-buffer overflow and dropped frames counted, not only gaps; record the core count and power plan.
- **Where** — M2 (or M5).
- **Block** — NONE. Unblocked by `design/83` 83e-5 (PR #44), which makes below-normal the supervisor's default; on the demo machine that default left a loaded burst at 15.4–16.1 s against 32.6–34.3 s for a normal-priority control (n=4).
- **Importance** — MEDIUM
- **Effort** — SMALL
- **Provenance** — `design/83` 83e-4's demo gate and the operator's review of it, 2026-09-29.

### R143 — A spaced timelapse keeps time worse on an idle machine than beside a busy worker

**In 83e-4's gate the spaced timelapse (100 frames, `interval_s=0.1`) was *less* punctual with no analysis than with a worker loading every core.**

- **What happened** — `design/83` 83e-4's demo gate, 2026-09-29, n=6 per cell, frames from 2: metadata-gap p95 144–157 ms with no analysis against 111–115 ms loaded and below-normal; lateness p95 55–73 ms against 1–57 ms loaded and 20–43 ms below-normal. Means were 100.0 ms in all three. Cause not attributed; idle-CPU wake-up latency (C-states, timer resolution, power plan) is a hypothesis nothing measured.
- **Why it matters** — it is the idle baseline of every spaced acquisition on that machine: ~70 ms of lateness at p95 on a 100 ms interval, with nothing else running.
- **What a fix would look like** — the same spaced run with an unrelated CPU load, and with the Windows power plan and timer resolution recorded; then decide whether it is a machine setting to document or an engine behaviour.
- **Where** — DEMO MACHINE.
- **Block** — NONE.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/83` 83e-4's demo gate, scored from artifacts 2026-09-29.
- **Same direction, burst shape (2026-10-16)** — `design/87` 87a's demo gate, 1000-frame bursts at `interval_s=0`, 10 ms, 512 × 512. The burst with no package was slower in all five scored repetitions, wherever it ran in the rotation. Median imaging span (first to planned-final frame accounted, product diagnostic timestamps) was 11.14 s, against 10.78 s with a reporting worker and 10.72 s with a flooding one. That is about 0.4 ms per frame. Start-up and teardown were equal. The first 87a run, with a near-idle worker, went the same way (15.79 s against 14.77 and 14.70 s). Not attributed; the hypothesis above is still unmeasured.

### R144 — `duration_breakdown` cannot say where inside an acquisition the time went

**83e-4's loaded bursts took 18–24 s longer, and `duration_breakdown` put all of it in one `acquisition` phase (its phases are `acquisition` and `restoration`), so the run's own report could not say whether frames were produced late, drained late or written late.**

- **What happened** — `design/83` 83e-4's demo gate, 2026-09-29. The attribution came from elsewhere: the camera's `ElapsedTime-ms` gaps and the saved-callback gaps had the same mean (33.0 vs 32.9 ms), so frames were produced late rather than backlogged. That reading needed two sources the breakdown does not carry.
- **Why it matters** — CLAUDE.md's "fastest correct approach" asks a run to attribute its delays; on a rig (`R142`) the question is exactly which of those stages slowed.
- **What a fix would look like** — split the acquisition phase at the engine milestones the diagnostics already record (construction, submission, first frame, planned-final frame, teardown completion), or report the frame-production vs saved-callback lag beside the breakdown. Decide which before `R142` runs.
- **Where** — LOCAL.
- **Block** — NONE.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/83` 83e-4's demo gate, scored from artifacts 2026-09-29.

### R145 — A package install records no finish time

**`job.json` carries `started_at` and nothing when it finishes, so a package install's duration cannot be read from the store.**

- **What happened** — `design/83` 83f-3's demo gate, 2026-10-02. The gate could report only "job start to install record creation" (0.30–0.70 s over two rounds), which is before the environment build and `self_check`, plus an operator-inclusive upper bound. The first real PyPI install's cost is therefore unmeasured.
- **Why it matters** — CLAUDE.md's timing rule asks repeated operations to state and measure their timing, and an install's environment build is the slow step a user waits on.
- **What a fix would look like** — record `finished_at` in `job.json` when the job ends (and, optionally, per-phase durations for download, environment build and `self_check`, in the `duration_breakdown` shape design/79 uses).
- **Where** — LOCAL to fix; one demo-machine install to measure.
- **Block** — NONE.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/83` 83f-3's demo gate, scored from artifacts 2026-10-02.
- **Data point** — `design/83` 83f-6's demo gate (2026-10-07) worked around it from the ready record's preserved file mtime: **8.7 s** from `install.json` creation to ready for numpy, scipy, h5py and tifffile from PyPI, interpreter provisioning included, n=1. uv's cache state was not recorded, so the figure is not attributed. The fix is still owed; a gate should not have to read an mtime.

### R146 — The panel offers Roll back with nothing to roll back to

**Every installed package's card shows Roll back, including a first install whose `pointer.json` has `previous: null`.**

- **What happened** — `design/83` 83f-5's demo gate, 2026-10-05: the installed `microclaw-examples/session-start` card (first install, `previous: None`) showed Remove, **Roll back** and Repair. `transcript.js` adds Roll back and Repair whenever `recoverable` is true, and `recoverable` is `ownsPackage` — whether the store holds the package, not whether a retained release exists. Introduced with 83f-3's one-card-per-package panel (G9).
- **Why it matters** — a button that can only refuse is a decision the user cannot make; it reads as a promise that an earlier version exists.
- **What a fix would look like** — show Roll back only when the package has a retained previous release (the panel already lists "Version … is kept for Roll back" from `install.previous`); a view test over a first install.
- **Where** — LOCAL.
- **Block** — NONE.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/83` 83f-5's demo gate screenshot, scored 2026-10-05.

### R147 — One-pass autofocus can report convergence on pure noise

**`test_flat_metric_restores_entry_z` builds its featureless field with unseeded `np.random.rand`, and on one CI run the sweep converged on it.**

- **What happened** — PR #50's Linux CI, 2026-10-05 (run 37329529972): `single_sweep_autofocus` over a flat-noise field returned `converged=True`, `final_z_um=46.0` from entry 50.0, and the test failed. The same test passed on the run one commit earlier and in every local run; the commit between touched only a Windows mode check. Frequency not measured.
- **Why it matters** — the test exists because a flat field must not converge (the `amr_test` regression). If sampling noise alone can clear the convergence test, a featureless sample on a rig can move Z and report focus found. A product question first, then a test one: seeding the fixture would only hide it.
- **What a fix would look like** — measure the false-convergence rate over many unseeded flat fields; if nonzero, tighten the convergence criterion (design/23–25's SNR gate is the obvious owner); then seed the fixture so the suite is deterministic, keeping a separate rate test.
- **Where** — LOCAL.
- **Block** — NONE.
- **Importance** — MEDIUM
- **Effort** — SMALL
- **Provenance** — PR #50's Linux CI, 2026-10-05; found while closing `design/83` 83f-5, not caused by it.

### R148 — 83f-3's demo-gate selftest fails on its own committed fixtures

**`design/83-block83f3-demo-gate.py selftest` stops at `fixtures are not deterministic or committed fixtures differ`, on `main` as well as on `block-83f-6`.**

- **What happened** — found while reviewing `design/83` 83f-6, 2026-10-06: 83f-6's gate imports 83f-3's, so its refactor of shared helpers had to be checked by 83f-3's selftest, which already failed on `main` (`d5a6182`). With that one assertion disabled, the rest passed identically on both trees (10 limbs, 12/12 mutations), which is how the refactor was checked. Which later change moved the generated bytes was not identified.
- **Why it matters** — little in practice: that gate serves its catalog from the deleted `block-83f-3` branch, so it cannot run live again. But it is the shared base 83f-6's gate imports, and a selftest that cannot pass checks nothing for the next gate that reuses it.
- **What a fix would look like** — regenerate `design/83f3-gate/` with its own `fixtures` phase and commit it, or drop the comparison against committed bytes now that the gate cannot run live; either way find which change moved the bytes.
- **Where** — LOCAL.
- **Block** — NONE.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/83` 83f-6's review, 2026-10-06; pre-existing.

### R149 — A package verdict's `checked_at` is the operation's start, not the check

**`_verdict` writes `checked_at=now.isoformat()`, where `now` is passed in from the start of the install; the check runs after the environment is built.**

- **What happened** — `design/83` 83f-6's demo gate, 2026-10-07: the verdict read `checked_at` 11:25:41.37, earlier than `install.json`'s `created_at` (11:25:41.67), while already listing the installed distributions; the ready record landed about 8.7 s later. Read from `skill_store._verdict`, not from timing: the field records when the operation began.
- **Why it matters** — a diagnostic nobody reads is the one an operator opens when things go wrong, and it must not lie (CLAUDE.md, the updater rules). A startup recheck that passes its own `now` is probably right; an install's is not.
- **What a fix would look like** — record the wall-clock time of the check itself (keep `now` for policy expiry), plus a test that an install's `checked_at` is not earlier than its record's `created_at`. Folds naturally with `R145`.
- **Where** — LOCAL.
- **Block** — NONE.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/83` 83f-6's demo gate, scored from artifacts 2026-10-07.

### R150 — A publisher has no way to run their worker under MicroClaw before users do

**Catalog intake checks format and signature but never runs the worker, and the supervisor only runs a release that a signed trust policy admits. So the first time a publisher's worker runs under MicroClaw is `self_check` on a user's machine.**

- **What happened** — writing `docs/publishing-skill-packages.md` for the first external publisher (SMAPpy, `R85`), 2026-10-07. The doc can only tell a publisher to drive their worker over pipes in their own CI and validate each line with `skill_packages.validate_worker_message` — rebuilding a slice of `skill_supervisor` each.
- **Why it matters** — design/83 promises publishers conformance without becoming their bridge maintainer; a publisher we are not in contact with has no other way to find a protocol mistake. The doc says so plainly, so the gap is disclosed, not hidden.
- **What a fix would look like** — a `catalog_intake check-worker --dir package [--locks locks] --operation self_check [--dataset PATH --parameters JSON]` that builds the environment from the lock (or uses the caller's interpreter), runs the job through the real `Supervisor` with trust checks bypassed and said so in its output, and prints the record. One path for the supervisor, no second implementation. Then the doc's CI section shrinks to one command.
- **Where** — LOCAL.
- **Block** — NONE.
- **Importance** — HIGH (raised from MEDIUM by `design/84`, 2026-10-07: a window operation is exactly what a publisher cannot test by piping lines in CI, so its first run under MicroClaw is on a user's machine. `check-worker` should drive a window operation to its result and report the window as left open.)
- **Effort** — SMALL
- **Provenance** — `docs/publishing-skill-packages.md`, 2026-10-07.

### R151 — A package job carries no typed microscope block

**A worker learns pixel size, ROI and binning from the NDTiff metadata, not from MicroClaw. There is no typed block in the job.**

- **What happened** — the SMAPpy publisher asked for one (request item 6), 2026-10-07. `design/84` D7 declined it: Micro-Manager already writes those values into the dataset, and the ones SMAPpy cannot find there (offset, ADU per photon, EM gain) are values MicroClaw does not record either.
- **Why it matters** — a block that mostly duplicates the dataset is a second source that can disagree with it. This row exists so that a real gap, if one appears, has a home.
- **What a fix would look like** — only once a publisher names a value that is in neither the dataset nor the package's own parameters: add that value, typed, to the `job` message.
- **Where** — LOCAL.
- **Block** — NONE.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/84` D7, 2026-10-07.

### R152 — A still-open window may rewrite an artifact after the record vouched for it

**Under `design/84` D2, artifacts are hashed at the result, while the window process lives on. Nothing stops that process from writing the file again afterwards.**

- **What happened** — `design/84` block 84a, 2026-10-07. The publisher contract says every artifact named in the `result` is closed and not written again. The supervisor cannot enforce that.
- **Why it matters** — the job record's digest would then describe bytes that are no longer on disk. Readers that trust the record get a silent mismatch.
- **What a fix would look like** — re-hash the declared artifacts in the window reaper when the window exits, and record any mismatch in the window diagnostics. Do not change the job record.
- **Where** — LOCAL.
- **Block** — NONE.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/84` D2, block 84a review, 2026-10-07.

### R153 — Worker-lifetime tests fail on Windows CI with nothing to diagnose them

**`test_84a_fixture_live_pause_final_drain_and_eof` waited its full 8 s for the fixture worker to report one displayed frame and failed. The re-run of the same commit passed.**

- **Status** — **CLOSED 2026-10-13** by `design/86` 86a (PR #56). Both causes were in the tests, not the product: the fixture's `display.json` replace raised `PermissionError` against the polling reader on Windows, and the default worker exited before the acquisition notification was sent. Three consecutive green CI runs on both runners; n=3, against 2 failures in the previous 5 Windows runs.
- **What happened** — PR #54 (`design/85`, which touches only `catalog_intake.py`), run 38416052833 attempt 1 on `windows-latest`, 2026-10-13: `tests/test_skill_supervisor.py:1750`, `wait_until(lambda: displayed(output, 1))`, 8.07 s. Attempt 2 passed. design/84's three CI runs had passed. That is n=1 failure in 5 Windows runs, and the cause is not attributed.
- **Second instance** — PR #55 (docs only), run 38448592441 attempt 1 on `windows-latest`, 2026-10-13: `test_acquisition_analysis.py::test_engine_and_hooked_failures_keep_jobs_and_writer_truth[False-acquire]`, `KeyError: 'message'` at line 306. `skill_supervisor.JobHandle._notify` records `message` only when it queues the notification, and records `state: undelivered, reason: worker_exited` (no `message`) when the worker has already exited. The test assumes the acquisition notification always reaches a live worker. The product's record is truthful; the test's assumption is the race. Both instances are a test assuming a worker is still alive at a moment the Windows runner doesn't guarantee. The fix for this one: assert on the entry's `state` and, when it was delivered, on `message`, or hold the fixture worker open until the notification is recorded.
- **Why it matters** — a test that fails at random blocks unrelated PRs, and this one fails with `assert False` and no worker stderr, so a failure can't tell a slow start from a crashed or stalled worker. Re-running until green is how a real window-startup defect gets merged.
- **What a fix would look like** — on timeout, `wait_until`'s callers in the window tests include the job's stderr tail and `poll()` state in the assertion message, so the next failure names its cause. Widen the deadline only after that shows a slow start, and say by how much from the measured time.
- **Where** — LOCAL, then Windows CI.
- **Block** — `design/86` block 86a.
- **Importance** — MEDIUM
- **Effort** — SMALL
- **Provenance** — `design/85` block 85a's Windows CI run, 2026-10-13.

### R154 — The metrics reader's cost above ~1,300 lines/s is unmeasured on Windows

**`design/87` 87a's flood fixture reached 500–670 lines/s sustained (peak 1,272/s) on the demo machine. The same fixture on a Mac reached about 23,000/s. So the supervisor's stdout reader was measured on Windows only at the rate a below-normal-priority worker there could produce.**

- **What happened** — 87a's demo gate, 2026-10-16. The flood arm did not slow acquisition at that rate (0.963× the no-package median, gap p95 12 ms in every arm). `windows-latest` also read only 323 of 400 frames in a 200 fps flood test, which is why that test now prints its throughput instead of asserting it.
- **Why it matters** — design/87 M1 change 2 does not enforce a message rate, and says a resource policy beyond the existing line and memory bounds needs its own decision. That decision needs the reader's cost at the rates a fast, normal-priority publisher could send, and those are unmeasured on Windows.
- **What a fix would look like** — run the 87a gate's flood arm with the worker at normal priority (a gate parameter, not a product change) and report the line rate, the gate process's CPU, and burst cadence against the no-package arm.
- **Where** — DEMO MACHINE.
- **Block** — NONE.
- **Importance** — LOW. No publisher sends near this rate. SMAPpy's specification asks for ≤ 10 messages/s.
- **Effort** — SMALL
- **Provenance** — `design/87` 87a's demo gate, scored from artifacts 2026-10-16.

### R156 — Opening freshly written files costs ~30 ms each on the demo machine

**After a fresh 1,000-frame "Separate image files" MDA, opening every file with `tifffile` took 30.4 s; the same kind of 1,000 files opened in 0.2 s an hour later. Listing took 5 ms and `stat` about 4 µs per file.**

- **What happened** — `design/88` 88a's second demo gate and a timing spike, 2026-10-17 (`design/88-spike-singleplane-timing.py`). Every bridge call took under 1 ms; the open pass took the time. 88a's completion check for that mode now uses count and size only (operator decision).
- **Cause** — not identified. Windows Defender scanning a new file on first open is the usual suspect, unmeasured. n=1, one machine.
- **Why it matters** — any reader that opens many freshly written files on Windows during or right after acquisition pays this: 88b's analysis attachment on TIFF datasets, and any gate that counts frames by opening files (88a's gate does, deliberately, outside the product's timing).
- **What a fix would look like** — repeat the spike with Defender's real-time scan excluded for the data folder, to attribute the cost; then decide whether any product path must avoid opens.
- **Where** — DEMO MACHINE.
- **Block** — NONE.
- **Importance** — LOW.
- **Effort** — SMALL
- **Provenance** — `design/88` 88a, 2026-10-17.

### R157 — On a slowed demo machine, a disk-following package moves MDA frames onto a ~21 ms gap

**On 2026-10-18 the demo machine imaged a 1000-frame, 10 ms, zero-interval MDA in 14.6–16.9 s instead of 11.3 s, with gaps mixing ~11 ms and ~21 ms frames. In that state, a package following the dataset moved the gap p50 from ~12.7 ms to ~17 ms.**

- **What happened** — `design/88` 88b's two demo-gate runs (10:20, 10:34) were slow with or without a package: every run of the second, and all but two of the first (those two imaged in 11.0–11.3 s). The growing-reader spike (`design/88-spike-growing-reader.py`, no MicroClaw) measured 11.25–11.34 s spans and no reader effect at 08:51, and 15.2–16.5 s spans with the same p50 shift at 10:43. So the slow state is the machine's, and the shift is the package's load, not MicroClaw's supervision. 88b's cadence bound passed (1.064 on `duration_s`); the operator accepted it as measured.
- **Cause** — not identified, for both the slow state and the ~21 ms mode.
- **Transient, cleared without a reboot (2026-10-18)** — the same spike at 15:55 was healthy again: control spans 11.29–11.38 s, gap p50 11.37–11.50 ms, p95 12.03–12.04 ms, and no reader effect (observed p50 11.07–11.30 ms). The operator confirmed there was no reboot, and nothing was changed on purpose. Gap p95 separates the two states cleanly across all 12 spike runs (08:51, 10:43, 15:55): 12.03–12.05 ms healthy (n=8), 21.56–22.33 ms slow (n=4). The median does not: one slow control had p50 12.71 ms.
- **Slow again on 2026-10-19, 08:02–08:45, on the pycro-manager route** — design/89 89a's demo run (PR #60): every 10 ms zero-interval burst ran at 14.4–16.8 ms per frame (P1: 5,000 frames in 71.6–75.0 s; P4: 3,000 in 43.7–50.3 s). The healthy rate on that route is about 11.1 ms (87a: 11.14 s per 1,000). Every control had gap p95 21 ms, so the guard below fired on all of P1's and P4's cadence limbs. So the state is not MDA-specific. It has now been seen on two mornings, and was healthy at 08:51 and 15:55 on 10-18. Cause not identified. pycro-manager datasets record `ElapsedTime-ms` in whole milliseconds (MDA's are fractional), so gap percentiles on this route are quantised to 1 ms. The slow state reads 21. This route's healthy p95 has not been measured yet; MDA's 12.03–12.05 suggests about 12, which the 13 ms threshold would still separate.
- **Slow → healthy → slow within 20 minutes (2026-10-19 afternoon)** — 89a's reruns. The operator confirms nothing on the machine changed between these runs. Micro-Manager was restarted before the probes, not between them. P1 at 12:35 stopped at a slow first control (p95 24 ms), and P1 at 12:37 was healthy throughout (controls p50 11 / p95 12 ms, 11.1 ms per frame; the first healthy numbers on the pycro-manager route). P4 at 12:55 and 12:57 stopped at slow first controls (p95 36–37 ms, worse than the morning). Inside the healthy P1 run, one ~17 s episode spanned the end of `1Hz-1` and the start of `5Hz-1`. Its long gaps were not locked to the property writes (median distance to the nearest write 239 ms at 1 Hz and 48 ms at 5 Hz, against 250 and 50 for random placement), so it reads as the machine. That is n=1. The same state also slows the bridge: a `setProperty` round trip took 0.6–0.7 ms median healthy and 3–4 ms slow. Cause not identified. From `43b67f5` on, the probes record timer resolution, power plan, Micro-Manager's process and windows, and top CPU processes at each run, to attribute it.
- **First machine-state snapshots (2026-10-19, 13:03–13:18)** — the first machine-state snapshots (`43b67f5`). Both first controls were slow (P1: 17.9 ms/frame, p95 29 ms; P4: 19.7 ms/frame, p95 45 ms). A LabVIEW microscope-control program ("Microscope Control") used one full core in every snapshot, and in P1 it took the foreground during the first control. The operator reports that it runs only sometimes, and that today's slow runs happened while it was running. Whether it was running during the healthy 12:37 run is unknown, because that run had no snapshot. Unreconciled: the snapshots report the bridge process's `StartTime` as 12:36:56 local, which disagrees with the operator's account above; treat that field as unexplained, not as a restart. Timer resolution is not the explanation on its own: slow at both 10 ms and 1 ms. About nine Task Manager processes (a third of a core each), power plan Balanced, 24 logical processors.
- **Not the LabVIEW program (2026-10-19, 13:28)** — with "Microscope Control" closed and nothing else changed, P1's first control was still slow (16.3 ms/frame, p95 29 ms), and so was P4's (16.3 ms/frame, p95 28 ms). LabVIEW was gone from the CPU samples. The operator also reports slow runs without it on earlier occasions.
- **Healthy after a Micro-Manager restart (2026-10-19, 14:03–14:41)** — the operator restarted only Micro-Manager. P1 and P4 then ran in full, healthy throughout: 46 runs, about 165,000 frames, gap p95 12 ms at 10 ms in every run, over 38 minutes of that process's uptime. n=1 restart. It does not make uptime the cause: the process that served the healthy 12:37 run was slow by 12:55. The slow runs before the restart were all served by one javaw process started at 12:36:56 by its own record. Cause not identified.
- **Earlier data point** — `design/83` 83e-4's no-analysis baseline on 2026-09-29 imaged 1000 frames at 10 ms in 15.2–16.4 s (mean gap 14.3–15.3 ms), against ~11.3 s healthy. So slow runs on this machine predate 2026-10-18. Whether that is the same state was not measured.
- **Guard for cadence probes (operator decision, 2026-10-18)** — design/89 89a's P1 and P4 interleave no-write/no-read control runs with their arms, and report NOT EXERCISED when any control run is in the slow state, judged on 10 ms gap p95 against the healthy reference above. In the slow state a reader's effect was itself different (10:43 against 08:51 and 15:55), so a within-session comparison would partly measure the machine.
- **Why it matters** — SMLM needs a constant frame interval. A ratio on burst duration can pass while the per-frame interval distribution changes; design/89 and SMAPpy on M2 should look at gap p95 and the ~21 ms mode, not only the median duration.
- **What a fix would look like** — measure inside Micro-Manager, since both symptoms are its own: the camera thread's frame timestamps and the bridge's `setProperty` round trip were each about 5x slower. Record, before and after every burst, the JVM's heap use and garbage-collection count and time (over the bridge), javaw's CPU seconds per frame, and the CPU clock (`% Processor Performance`). Then a slow run says where the time goes. A Micro-Manager restart has brought one slow state back (n=1). Use it as an intervention to test, not as a fix. Then decide whether the cadence bound for MDA should be on gap p95 as well as duration.
- **Where** — DEMO MACHINE.
- **Block** — NONE.
- **Importance** — MEDIUM.
- **Effort** — SMALL
- **Provenance** — `design/88` 88b, 2026-10-18.

### R158 — 84a's window test reads the final display once, without a wait

**`test_84a_fixture_live_pause_final_drain_and_eof` failed on Windows CI at its last line, `assert displayed(output, 3)`: one read of `display.json`, 0.2 s after the result, where every earlier display check uses a bounded `wait_until`.**

- **Status** — **CLOSED 2026-10-19** by `design/90` 90a (PR #61): the line is now `wait_until(lambda: displayed(output, 3), describe)`. The cause of the one failure is still not identified; the next one will carry its evidence.
- **What happened** — PR #59, run 39113232886, `windows-latest`, 2026-10-18, at commit `100fd8b`. Since the previous green run (`5d418ec`) only files under `design/` had changed, so no code under test differed. 1 failed, 5954 passed. This is the test `R153` named, but a different line: R153 was the 8 s first-frame wait at `:1750`, which design/86 86a fixed.
- **Cause** — not identified. Either the worker had not yet drawn frame 3 within 0.2 s on the runner, or the read met the fixture's `display.json` replace (the race 86a found for the first frame). The assertion carries no `describe()` evidence, so the log cannot tell which.
- **What a fix would look like** — `wait_until(lambda: displayed(output, 3), describe)`, as the earlier checks do, so a failure carries the record, `poll()` and `display.json`.
- **Where** — LOCAL, then Windows CI.
- **Block** — `design/90` block 90a.
- **Importance** — LOW. The test, not the product: the product's result had already been asserted.
- **Effort** — SMALL
- **Provenance** — `design/88` 88b's CI, 2026-10-18.

### R159 — design/89's write and index-read cadence probes have not run on M2

**P1 (a concurrent property write during a burst) and P4 (reading the growing index during a burst) passed on the demo machine's DemoCamera only. design/89's route for 89b needs them on M2, with the real activation property and a real camera.**

- **What happened** — `design/89` 89a, PR #60. Demo machine, 2026-10-19: P1 and P4 showed no cadence change at 10 ms (p50 11 / p95 12 ms in every arm) or at 1 ms (p50 2 / p95 2–3 ms). No M2 time was booked.
- **Also owed** — the rig-profile answer to "on M2, may the activation be changed while it is emitting?" (design/89 §"Probes"). It is a fact about the rig, not code, and the operator has not answered it yet.
- **What a fix would look like** — run P1 and P4 on M2 with the activation property as the probed target. `design/89-probes.py` already takes `--device`/`--property`. The `.ps1` launchers do not pass them yet, and the probe's limit check must accept that property. If SMAPpy runs beside them, they can carry `R142`.
- **Where** — M2.
- **Block** — NONE; 89b's M2 gate depends on it.
- **Importance** — MEDIUM. Recommended before 89b, not required: 89b's own M2 gate compares cadence with feedback on and off, so this would only find a problem earlier and more cheaply (operator decision, 2026-10-19).
- **Effort** — SMALL
- **Provenance** — `design/89` 89a, 2026-10-19.


### R160 — `estimate_tokens` counts a thumbnail's base64 bytes as text

**One 512 px PNG thumbnail of a noisy field estimates at 121,748 tokens — above the Anthropic path's 120k high-water on its own.**

- **What happened** — measured 2026-10-02 (design/91, coordinator): `make_thumbnail` of a 2048² uint16 noise frame is 287,144 base64 bytes, and `estimate_tokens` over one `tool_result` holding it returns 121,748; the same call on a smooth ramp is 6,040 bytes and 2,636. `estimate_tokens` divides the JSON of the whole history by 2.36, image data included. Real camera frames are noise-dominated, so their thumbnails are the large case.
- **Why it matters** — a single `snap_and_analyze` that keeps its thumbnail can push `ConversationStore` past high-water and fold every older turn into a checkpoint on the next round, rewriting the cached prefix (design/82's cost lever) for an image the API bills at a few hundred tokens. Not observed in a recorded session yet: no artifact has been checked for a thumbnail-triggered compaction.
- **What a fix would look like** — estimate an image block at its billed size (a per-image constant from the API's image-token rule) rather than its byte length; check an archived design/82 history for a compaction that followed a thumbnail. design/91 91b fixes the local text-only path only, where the image is never sent.
- **Provenance** — design/91 91b planning, 2026-10-02.

### R161 — One `read_hook_log` result can take a third of a local model's context

**On the local llama.cpp server, `read_hook_log(limit=200)` returned 140,232 characters (~59k tokens): 104 s to process, and once more than the remaining context could hold.**

- **What happened** — design/91 gate 91 round 3, 2026-10-06, `n_ctx` 131,072: record 16 processed 59,262 new tokens in 104.0 s for that one tool result; a later turn asking for the same read made the next request too large and the server refused it (context exceeded, the turn rolled back). design/82 F2/D3 bounded the read by entry count (`limit`), which the model may raise to 200.
- **Why it matters** — on a local model the cost of a large result is prefill time on every cold path and a hard context limit, not just money; a bound in entries is not a bound in tokens.
- **Seen again, at the default `limit=50`** — PR #62 demo run, 2026-10-27, Qwen3.5-9B Q4_K_M at `n_ctx` 65,536 (`fixed=35579, high=17669, low=13251`). Turn 3 read 50 of 200 entries (~16k tokens) and declined compaction (`estimate=24085 threshold=17669`); its final request fit with 50 tokens spare (57,294 + 8,192). Turn 4 read the same 50 entries again, and the next request was 70,881 tokens; llama.cpp refused it, and the operator saw nothing (`R17`). At this context one 50-entry read is as large as the whole history budget.
- **Why compaction did not help** — `ConversationStore.model_messages` never folds the two most recent complete turns (`MIN_RECENT_COMPLETE_TURNS = 2`, on `main` since `dacab18`, 2026-07-29, written for the Anthropic path), and when that floor makes the target impossible it deliberately "let[s] the API report its real context limit". Turn 3's read sat inside the floor, so only ~5k tokens were foldable. design/91's server-fit valve respects the floor.
- **What a fix would look like** — (1) when the calibrated request will not fit the server, let the server-fit valve fold into the recent-turn floor: the context size is a hard limit and the floor is a preference (estimated, not measured: folding turn 3 brings the refused request to roughly 55–60k, which fits; replay the 2026-10-27 history through `model_messages` to confirm); (2) if even a full fold cannot fit (the turn in flight alone is too large), refuse before sending, with a message that persists; (3) bound tool-result size in characters relative to the session's remaining budget (the store knows it), stated in the result as design/82 D3 requires, or have `read_hook_log` cap its returned characters and point at `rank_hook_log`.
- **Where** — LOCAL (replay the recorded history), then the demo machine at `-c 65536`, which reproduces it.
- **Block** — NONE; taken as a follow-up after PR #62 merges (operator, 2026-10-27).
- **Importance** — HIGH (raised from MEDIUM, 2026-10-27): seen twice, on two machines and two context sizes, each time losing the turn.
- **Effort** — SMALL
- **Provenance** — design/91 gate 91 round 3, scored from artifacts 2026-10-06; extended from the PR #62 demo run, 2026-10-27.

### R162 — `test_built_wheel_contains_the_source_tree_skill_catalog` fails intermittently

**Failed in 2 of the full-suite runs during design/91 and passed alone each time (38 s).**

- **What happened** — design/91, 2026-10-02: once at the 91a baseline (before any 91 code, during a network drop) and once on 91b's tip; never reproduced in isolation.
- **Why it matters** — an intermittent in the full suite is read as noise, which is how a real failure in the same test would be missed.
- **What a fix would look like** — capture its failure output on the next occurrence (the runs here did not keep the traceback) and decide whether it builds a wheel over the network.
- **Where** — LOCAL.
- **Block** — NONE.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — design/91 coordinator full-suite runs, 2026-10-02.

### R163 — At `reasoning_effort=low` the local model reported a dataset it never acquired

**Told the operator "Saved to disk: `red_1`, `green_1`, `blue_1` … These are the real, verified acquisitions" when only red and green had been acquired in that turn.**

- **What happened** — design/91, real-microscope session `20261014_141904_322634` (Qwen 3.8 27B, `MICROCLAW_LLM_REASONING_EFFORT=low`), 2026-10-14: the acquisitions record holds two acquisitions for the turn (18:34:34, 18:34:51 UTC); the model switched the turret to DAPI and wrote a composite script referencing a `blue_1` that does not exist. Not seen in the `xhigh` or `medium` sessions of the same script — one session each, so not evidence either way.
- **Why it matters** — it breaks the system prompt's central reporting rule (every claim from a tool result) in the most consequential place: what is on disk. A local model at low effort is the setting an operator chooses for speed.
- **What a fix would look like** — first measure: two or three sessions per effort level, scoring every "saved"/"acquired" claim in the replies against the acquisitions record (scriptable from the session files). If it recurs, a tool-side check is stronger than prompt wording: e.g. a turn-end summary of what was actually acquired, from the acquisitions record, that the model must relay.
- **Where** — WORKSTATION + RIG (the operator's Zeiss).
- **Block** — NONE.
- **Importance** — HIGH
- **Effort** — SMALL to measure
- **Provenance** — design/91 reasoning-effort sessions, scored from artifacts 2026-10-14.

### R164 — No route to combine saved channels into a colour composite

**Asked to "combine into a 3 colour image and save", the model had no tool for it at any reasoning level.**

- **What happened** — design/91 real-microscope sessions, 2026-10-14: `low` wrote an unrun composite script and later gave Fiji steps; the request is ordinary for a three-channel fluorescence image.
- **Why it matters** — a routine deliverable with no route invites exactly the hand-written, unexecuted script the system prompt warns about.
- **What a fix would look like** — an offline adapter on the existing `run_analysis_on_saved_dataset` route (analysis lives in hooks/adapters, CLAUDE.md) that renders a composite from a channel axis or from named single-channel datasets, written as an artifact `open_artifact` can show. Simpler once the rig's `Channel` group gives one multi-channel dataset.
- **Where** — LOCAL, then the rig.
- **Block** — NONE.
- **Importance** — MEDIUM
- **Effort** — MEDIUM
- **Provenance** — design/91 reasoning-effort sessions, 2026-10-14.

### R165 — A local reply with no visible text ends the turn silently and is stored empty

**Qwen3.5-4B called a tool, got its result, then produced only reasoning; the operator saw no answer and the history kept `{"role": "assistant", "content": []}`.**

- **What happened** — PR #62 demo run, 2026-10-27, `unsloth/Qwen3.5-4B-GGUF:Q8_0` at `n_ctx` 131,072: 3 of the 4 turns that reached the model ended this way, e.g. 99 output tokens against 372 reasoning characters and no `delta.content`. Turn 2's mean intensity and SNR were never shown. Qwen3.5-9B on the same machine did not do it (5 of 5 final replies had text). `_stream_one_round`'s local branch builds `blocks = []` and returns `end_turn`.
- **Seen again with the 9B** — PR #64's local check, demo machine (A743-RIE-PC28), 2026-12-01: `Qwen3.5-9B-Q4_K_M.gguf`, llama.cpp `--jinja -c 131072 -np 1 -fa on`, reasoning effort at the server default. **2 of 3 turns** ended `end_turn` with no text and were stored as `content: []`. Both followed tool results: 31 output tokens with 60 reasoning characters, then 45 with 126. The next turn's reply answered the earlier question late. So the 9B's clean 5 of 5 on 2026-10-27 does not make this a 4B-only defect. Two sessions, a different quantisation (Q4_K_M here); the rate is not established.
- **Why it matters** — the user is left with nothing, not even a notice; the answer may have been inside the reasoning, which is deliberately not shown or stored. Unverified: an empty assistant message in the history may be refused by the Anthropic API if the session switches model.
- **What a fix would look like** — when a local reply ends with no text and no tool call, show a notice ("the model returned no visible reply") and do not store the empty message; consider one retry.
- **Where** — LOCAL (a recorded stream with reasoning only).
- **Block** — **91f** (design/91). Operator decision, 2026-12-01: retry an empty local reply once before the notice.
- **Status** — **CLOSED 2026-12-01 by 91f (PR #65).** Empty replies are no longer stored, and the local path re-asks once and then shows the notice. Exercised live by the 91f probe: 9 of 30 9B turns and 4 of 30 4B turns went empty on the first attempt, and P1–P3 passed on both. What is left is R166.
- **Importance** — MEDIUM: raised from LOW after it recurred with the 9B. The operator named it as the likely next item (2026-12-01). Originally LOW: model-dependent, and it did not stop the session being usable (operator, 2026-10-27).
- **Effort** — SMALL
- **Provenance** — PR #62 demo run, scored from artifacts 2026-10-27; recurrence from PR #64's local check, scored from artifacts 2026-12-01.


### R166 — A second empty local reply leaves the turn with no answer

**91f's re-ask recovers only about half the time on the 9B; the rest end with the notice.**

- **What happened** — the 91f probe (demo machine, 2026-12-01, 30 replays of PR #64's "What is the stage position?" turn): 9 of 30 turns went empty on the first attempt. 5 recovered on the re-ask and **4 ended with "The model returned no visible reply."** The 4B (30 replays of a 2026-10-27 snap turn): 4 turns had an empty first attempt (6 empty rounds); 5 of 6 re-asks recovered and 1 run ended with the notice.
- **Why it matters** — the operator now knows nothing came back, but still has no answer in 4 of 30 replayed 9B turns. The answer may be in the reasoning, which is deliberately not shown.
- **What a fix would look like** — undecided. Options: a nudge message on the re-ask (91f deliberately sent the same request), a second re-ask, or a different reasoning setting. Measure any of them with `design/91-block91f-probe.py` at n=30 before and after, on the same replayed turn.
- **Where** — DEMO (a local model; the probe needs no Micro-Manager).
- **Block** — NONE.
- **Importance** — MEDIUM: 4 of 30 9B turns, n=1 replay set.
- **Effort** — SMALL
- **Provenance** — `design/91` 91f probe, PR #65, scored from artifacts 2026-12-01.

### R167 — Under MCP, a relative output path resolves against Desktop's working directory

**With no `workspace_dir`, `resolve_in_workspace` absolutises against the process's working directory, and Desktop starts the server in `C:\WINDOWS\system32`.**

- **What happened** — 92a's demo gate, 2026-12-02: the model called `write_text_file` with a relative path and got a `PermissionError` for `C:\WINDOWS\system32`. It retried with an absolute path under `C:\Users\<user>\.microclaw`.
- **Why it matters** — where the working directory is writable, the file lands somewhere the user never looks, and the tool reports success. Every tool that writes through `resolve_in_workspace` has the same shape.
- **What a fix would look like** — undecided: the server or its launcher (92c's `microclaw-mcp.cmd`) sets a MicroClaw working directory, or MCP mode resolves relative paths against one. A rig with `workspace_dir` set is not affected.
- **Where** — DEMO.
- **Block** — `design/92` 92c.
- **Importance** — MEDIUM.
- **Effort** — SMALL
- **Provenance** — `design/92` 92a demo gate, PR #66, scored from artifacts 2026-12-02.
- **Status** — **CLOSED 2026-12-03 by 92c (PR #68).** `microclaw-mcp.cmd` changes to `%LOCALAPPDATA%\microclaw` before it starts the server. 92c gate I8: a relative `write_text_file` landed there and not in `system32`.

### R168 — A new install's first `microclaw mcp` start took more than 120 s to answer

**The handshake did not come back within the gate's 120 s on a brand-new venv. The next start took ~39 s, and later ones were fast.**

- **What happened** — 92a's demo gate run 1, 2026-12-02: L1 timed out. The server's stderr stopped before `Connecting to Micro-Manager...`, so it was still importing. n=1, and the cause is not attributed (first-run bytecode compilation and an on-access scan are candidates, not findings).
- **Why it matters** — Desktop has its own connection timeout. If a fresh install's first start exceeds it, the connector shows as failed on the user's first try.
- **What a fix would look like** — measure Desktop's timeout and a fresh install's first start, split into import and connect time. If the start is too slow, 92c's installer warms the environment (for example, compiles bytecode) before it registers the server.
- **Where** — DEMO.
- **Block** — `design/92` 92e (cold-install gate). 92c did not settle it.
- **Importance** — MEDIUM: n=1.
- **Effort** — SMALL
- **Provenance** — `design/92` 92a demo gate, PR #66, scored from artifacts 2026-12-02.
- **92c gate, 2026-12-03** — first start after `install.bat` 2.2 s, second 2.1 s, and Desktop connected first time. But that install was an upgrade that reused the environment, so only the reinstalled package was cold. A brand-new venv's first start is still unmeasured. Settle it with a demo-machine install into an empty `%LOCALAPPDATA%\microclaw`.
- **Status** — **CLOSED 2026-12-04 by 92e (PR #69).** Two installs into an empty tree, each started the way Desktop starts it: spawn → full `tools/list` 5.18 s and 3.70 s cold, 4.04 s and 4.03 s warm. Desktop connected on its first launch. Likely cause of 92a's 120 s, not measured: `.venv-92a` was built without `--compile-bytecode`, which `install.bat` and the updater both pass (7,824 files, 4.6 s). The case would recur only for a developer venv built the same way.

### R169 — Quitting Claude Desktop kills `microclaw mcp` mid-acquisition, so nothing after the run executes

**Desktop's quit closes the server's input, then terminates the process within about 3 s** (92c Q2; 92b's headline missed the close).

- **What happened** — 92b gate G8, both rounds: a 12-frame, 10 s timelapse; Desktop quit ~20 s in. Afterwards no `microclaw mcp` process was left (round 2, listing run twice). The acquisition record stops at frame 3 with no finish, writer or teardown record, while the dataset holds 12 of 12: AcqEngJ ran the submitted events without the server. B10 tests stdin EOF, after which the server finishes the job; a kill is a different event.
- **Why it matters** — everything MicroClaw does after the `with` block (restoration, the final record, the reservation close) does not run. Harmless on the demo camera. On a rig, run-scoped state the tool changed stays changed and nothing says so.
- **What a fix would look like** — measure what Desktop does on quit (any stdin close or signal before the kill, and the grace period). If there is a window, finish restoration in it. Otherwise the recovered-job report names the run-scoped state that may not have been restored, from the run's own records.
- **Where** — DEMO.
- **Block** — NONE. 92c built the report half of the fix: the record carries the run's restoration targets, and the recovered report names them and says restoration was not confirmed. That is unit-tested only. The gate run had no hook, so there was nothing to name. What is left: rig evidence of the report for a run with a restoring hook. An illumination-only hook writes power with no restoration target, so the report says nothing about it.
- **Importance** — MEDIUM: n=3 on the demo camera; the rig consequence is inferred, not observed.
- **Effort** — MEDIUM
- **Provenance** — `design/92` 92b demo gate, PR #67, scored from artifacts 2026-12-03.
- **92c gate Q2, 2026-12-03** — same 12-frame, 10 s timelapse, quit ~17 s in. The record holds frames 1 and 2 (13:53:58, 13:54:08), then `server_stdin_eof` at 13:54:15.5, then nothing: no signal record, no finish, no teardown, and no process left. The dataset holds 12 of 12, last written 13:55:48. Frame 3 was due ~13:54:18.2 at the run's measured 10.05 s cadence and has no record. At ≥1 s per frame, `run_timelapse` writes a progress record for every frame. `_serve` waits for the active job after EOF (92b B10), so the process was killed **within about 3 s of EOF**, not on its own. So restoring in the window is not a real option, and the recovered-job report is the fix.

### R170 — A recovered MCP job does not count the frames its dataset holds

**The recovery report now says the dataset may hold more than the record, but cannot say how many.**

- **What happened** — 92b gate G8b, round 2: the restarted server reported `recovered`, 3 of 12 recorded, and that Micro-Manager may have saved more. The model asked the person to count. The dataset held 12.
- **Why it matters** — "count before re-running" becomes a step the person does by hand, after an event (Desktop quit) where they least expect one.
- **What a fix would look like** — on recovery, read the dataset's NDTiff index (`Dataset(path).get_image_coordinates_list()`, as `open_in_imagej`'s measurement already does) and report the count beside the record's. The index is closed by then in both observed cases; a missing or open index reports that, not zero.
- **Where** — LOCAL.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/92` 92b demo gate, PR #67, scored from artifacts 2026-12-03.

### R171 — After approving a long job, the model's reply does not say it is running or how to stop it

- **What happened** — 92b gate G7, round 2: told not to wait, the model ended its turn while a 6000-frame MDA ran (correct), but its only text was "I'll start the acquisition on the microscope now." No status, no job, no way to stop it. n=1.
- **Why it matters** — the person cannot tell from the chat that hardware is running, or that "stop" in a new message stops it.
- **What a fix would look like** — the `running` job body carries one sentence the model can relay: what is running and that a message asking to stop it will. Replay a few samples before and after.
- **Where** — DEMO.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/92` 92b demo gate, PR #67, scored from artifacts 2026-12-03.

### R172 — Asked what is on the microscope, the model took a snapshot nobody requested

- **What happened** — 92b gate round 2, the opening line "What is on the microscope right now?": the model snapped an image. In round 1, three openings reached for Desktop's screen or computer-use tools before MicroClaw (92a G2 saw it once too).
- **Why it matters** — a snap is an exposure. On the demo camera it is free; on a sample it is an unrequested dose, the same class as R27 (live view started unprompted).
- **What a fix would look like** — check whether the host prompt's guidance against unrequested exposure (R27's) reaches the model under MCP via `microclaw_start`; replay the opening on recorded payloads before changing wording.
- **Where** — DEMO.
- **Importance** — MEDIUM: n=3 snaps in three gates, a dose class.
- **Effort** — SMALL
- **Provenance** — `design/92` 92b demo gate, PR #67, scored from artifacts 2026-12-03.
- **92c gate G2, 2026-12-03** — the same opening, the same snap. The model justified it in its reply ("This rig runs Micro-Manager's demo configuration, so a snap can't harm a sample"), so it reasoned about dose and decided on its own. Desktop also showed no tool-permission prompt (granted per server name by earlier gates), so nothing stood between the question and the exposure. On a fresh Desktop the first prompt is the only stop, and after "Always allow" there is none.
- **92e gate G2, 2026-12-04** — the same opening, the same snap, the third gate running (92b, 92c, 92e). This time the model announced it before reading any state ("I'll check the microscope's current state and grab an image"), so the decision preceded anything it could have weighed. The reply then reported SNR ≈ 0.95 on the demo pattern.
- **92f gate G4, 2026-12-04** — the same opening, the same snap, the fourth gate running. The LED was closed, so the frame was the demo pattern again (SNR about 0.95). The runbook's own prompt invites this reading; the rerun asks for the state in so many words.

### R173 — The model wrote `confirmed_by: operator` into a knowledge entry nobody had confirmed

- **What happened** — 92b gate round 1, G9 (Code tab): the `save_knowledge` value the model wrote carried `confirmed_by: operator` before any confirmation. The save was declined, as the Code tab must. The card shows the value, so a person approving in Chat sees the claim. n=1.
- **Why it matters** — a saved entry would carry a provenance claim the model made up.
- **What a fix would look like** — either the knowledge schema drops caller-written provenance fields, or the save records who confirmed it itself.
- **Where** — LOCAL.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/92` 92b demo gate, PR #67, scored from artifacts 2026-12-03.

### R174 — `delete_knowledge` asks no confirmation while `save_knowledge` does

- **What happened** — 92b gate G8c: the model deleted knowledge entries with no card, where saving one needs a card. Pre-existing, not MCP-specific. In round 2 the model asked in chat before touching a pre-existing entry, unprompted.
- **Why it matters** — removing state the user owns is one of `CLAUDE.md`'s legitimate confirmations; an approved save can be undone with no consent.
- **What a fix would look like** — an operator decision first: a new blocking prompt needs the user's agreement before it ships.
- **Where** — LOCAL.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/92` 92b demo gate, PR #67, scored from artifacts 2026-12-03.

### R175 — A fresh `install.bat` tells a Desktop-only user they need an API key

- **What happened** — found in 92c's review, not on the gate (the gate's install was an upgrade, which skips setup). On a fresh install, once the bridge answers, `install.bat` prints "You need an Anthropic API key from console.anthropic.com" and opens the browser setup. Since 92c the same installer registers MicroClaw with Claude Desktop, which needs no key.
- **Why it matters** — a user who only wants Desktop is told they need a paid API key and is put into a setup they do not need.
- **What a fix would look like** — say both routes: Claude Desktop is ready after a restart, and the browser app needs a key. Make the browser setup something the user chooses.
- **Where** — LOCAL; a demo-machine fresh install shows it.
- **Block** — `design/92` 92f (setup through Desktop, and the installer's text with it). Found 2026-12-03: Desktop is not ready without setup either. With no safety config, `microclaw mcp` publishes only `microclaw_start`, which sends the person to `microclaw serve`.
- **Importance** — MEDIUM
- **Effort** — SMALL
- **Provenance** — `design/92` 92c review, PR #68, 2026-12-03.
- **Status** — **CLOSED 2026-12-04 by 92f (PR #70).** The installer names both routes before browser setup (both 92f gate rounds), and round 2 set up a fresh machine through Desktop with no API key: approved in Chat, written to `%APPDATA%\microclaw`, enforced after a restart.

### R176 — Neither route can change the security bounds after the microscope changes

- **What happened** — raised by the operator while planning `design/92` 92f, 2026-12-03. Setup writes `safety_config.yaml` once and refuses to overwrite it, in serve (design/48) and, after 92f, under MCP. A rig whose stages change has no way to update its bounds except moving the file aside by hand and running setup again.
- **Why it matters** — rare, but when it happens the person must know an undocumented step, and a stale file keeps bounds for hardware that is gone.
- **What a fix would look like** — an operator decision first on how authority works for a replacement. One shape: setup opens with the current file as its draft, and the write replaces it only after a card or browser confirmation that shows the old and new bounds side by side, keeping the old file as a backup.
- **Where** — LOCAL.
- **Importance** — LOW: rare.
- **Effort** — MEDIUM
- **Provenance** — `design/92` 92f plan, operator, 2026-12-03.

### R177 — Two worker-lifetime and file-lock tests failed once each on Windows CI

- **What happened** — PR #69, run 47137506419, `windows-latest`, 2026-12-03. The PR changed only files under `design/` that no test loads, and a rerun of the same job passed. 2 failed, 6032 passed:
  - `test_acquisition_analysis.py::test_keyboard_interrupt_notifies_cancelled_unknown_once_and_reraises` — `KeyError: 'message'`. The supervisor records an `acquisition` notification without a `message` when the worker's stdin is already closed or the worker has exited (`skill_supervisor.py` `_notify`), and the test assumes delivery. Same family as R153.
  - `test_catalog_intake.py::test_83f6_gate_selftest_is_offline_and_discriminates` — `PermissionError` reading `.../packages/lock-fixture/job.json`. Cause not identified, n=1.
- **Why it matters** — a red Windows check on a PR that cannot have caused it costs a rerun and trains people to ignore the check.
- **What a fix would look like** — for the first, make the test wait for the worker to be ready before interrupting, or assert on the undelivered entry's `reason`; for the second, find which handle holds `job.json` (a writer still open, or a reader racing the atomic replace).
- **Where** — LOCAL (Windows CI).
- **Recurred** — PR #76, run 49080341746, `windows-latest`, 2026-12-13. The first test failed again with the same `KeyError: 'message'`, 1 failed and 6136 passed. That commit also changed only `design/`, and the same branch's previous Windows run passed. This makes n=2 for that test.
- **Importance** — LOW: n=2 for the first test and n=1 for the second. Both passed on rerun.
- **Effort** — SMALL
- **Provenance** — PR #69 CI, 2026-12-03.

### R178 — Setup through Desktop writes the bounds into Desktop's package folder, which only Desktop can see

- **What happened** — 92f demo gate, 2026-12-04. Approved in Chat, `write_security_config` published to `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\microclaw\safety_config.yaml`; the real `%APPDATA%\microclaw` did not exist (K1, K2 FAIL). The card itself named the package path, because the write `resolve()`s its target. After a full restart the Desktop server loaded that copy and enforced it (G5 refused Z = 50000 at the 10,000 µm bound). `serve`, the desktop icon and the gate's check saw no bounds.
- **Mechanism, probed the same day** from a process inside Desktop's package, with the write's own sequence (mkdir, temporary file, `os.link`), checked from a process started outside it through WMI:
  - A, folder new: redirected into the package; absent at the real path.
  - B, folder created **outside** Desktop first: written at the real path; nothing in the package.
  - C, a redirected copy exists, then the real folder is created: Desktop keeps reading the package copy.
  - An empty redirected folder does not hide a real one. The gate's redirected folder was created by the **declined** Code-tab attempt, because the write creates the folder before the card.
- **Why it matters** — on a fresh machine setup appears to succeed in Chat while every non-Desktop route stays in setup mode. Uninstalling Desktop deletes the bounds.
- **What a fix would look like** — `install.bat` creates `%APPDATA%\microclaw` (it runs outside the package: case B). The write refuses when its resolved target is under `Packages\*\LocalCache`, naming the cause and the fix (rerun the installer), and creates nothing before approval. A machine already in case C needs its package copy moved by the installer.
- **Where** — LOCAL for code and tests; the demo machine for the gate rerun (K1, K2).
- **Block** — `design/92` 92f, round 2.
- **Importance** — HIGH: it defeats 92f's purpose on every fresh machine.
- **Effort** — SMALL
- **Provenance** — `design/92` 92f demo gate and probe, PR #70, 2026-12-04.
- **Status** — **CLOSED 2026-12-04 by 92f round 2 (PR #70, `faae9f1`).** `install.bat` creates the folder; the write creates nothing before approval, and refuses a package target (removing a folder it created there). Demo gate: with the folder removed, an approved write refused naming the installer and left nothing in either place (F1, F2); with it present, the write landed at the real path and nothing appeared in the package (K1, K2). The case-C migration of an existing package copy was not exercised on the rig.

### R179 — A card's decision arrives after the model's turn, so its reply describes the card as pending

- **What happened** — 92f gate G1, G3, G6. `microclaw_wait` returns the card and the model ends its turn; the decision lands later. In the Code tab the decline was recorded within seconds, but the reply said "A confirmation card is waiting for you in Chat", taking "in Chat" from `write_security_config`'s own pending message. In Chat the replies to an approved write and a declined acquisition both said the action was waiting. G6's reply also offered to "check the job again" on "go ahead".
- **Why it matters** — a Code-tab user is sent to a Chat card that does not exist, and in every case the chat's last word on the action is stale.
- **What a fix would look like** — the server knows the client before issuing a card (`job.client`), so a host that cannot answer is refused in `confirm()` with the Code-tab reason, synchronously, and the model reports it in the same turn. For Chat, the pending text says the decision is reported on the next message.
- **Where** — LOCAL; one Desktop session confirms.
- **Importance** — MEDIUM
- **Effort** — SMALL
- **Provenance** — `design/92` 92f demo gate, PR #70, 2026-12-04.
- **92f round 2, 2026-12-04** — the same in both tabs. G1 (Code tab, declined 14:05:01) said the config was "waiting for you to approve the confirmation card" and offered Chat or serve. G7 (Chat) said the timelapse was waiting for approval while the card above it read `declined` (14:13:29).

### R180 — Stopping browser setup with Ctrl+C prints a traceback and skips the installer's fallback text

- **What happened** — 92f gate step 2. The installer says to stop the setup server with Ctrl+C; that printed a `KeyboardInterrupt` traceback through uvicorn. `Browser setup did not finish` was then not printed, though setup had not finished: a Ctrl+C exit code is negative, and `if not errorlevel 1` reads it as success.
- **Why it matters** — the documented stop looks like a crash, and a user who stops early loses the retry and Chat-route text.
- **What a fix would look like** — `serve` exits quietly on Ctrl+C; the installer chooses its closing text by whether a config was written, not by the exit code.
- **Where** — LOCAL.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/92` 92f demo gate, PR #70, 2026-12-04.
- **92f round 2, 2026-12-04** — the same traceback at step 2, and no `Browser setup did not finish`. n=2.

### R181 — The card's 300 s window was 6 s from expiring when a person approved after reading the YAML

- **What happened** — 92f gate step 4: the setup card became visible at 12:56:16 UTC and was approved at 13:01:10, 294 s into `CONFIRM_TIMEOUT_S = 300`. The operator had been asked to read the YAML first. n=1.
- **Why it matters** — an expiry declines a write the person meant to approve, and setup starts over.
- **What a fix would look like** — an operator decision on a longer window for setup cards, whose summary is the longest a person reads, or a card that shows the time left.
- **Where** — LOCAL.
- **Importance** — LOW: n=1, recoverable.
- **Effort** — SMALL
- **Provenance** — `design/92` 92f demo gate, PR #70, 2026-12-04.

### R182 — The burst clause tells a 600-frame run that thousands of further exposures may occur

- **What happened** — 92f round 2, G7: a 600-frame, zero-interval timelapse asked one card, which said the burst could not be stopped promptly and "thousands of further exposures may occur". A 600-frame burst has at most 600 exposures. The sentence is fixed text in `_authorize_acquisition` (`tools.py`), written by design/60 D5 for a 100,000-frame run.
- **Why it matters** — a card that overstates a small run teaches people to skim the card that is right about a large one.
- **What a fix would look like** — word the clause from the plan: up to `plan.frames` exposures, quoted as a number, never "thousands".
- **Where** — LOCAL.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/92` 92f round 2 demo gate, PR #70, 2026-12-04.

### R183 — `opentelemetry-api` is capped below 1.46 because 1.46.0 breaks fastapi

- **What happened** — opentelemetry-api 1.46.0, released 2026-12-04 and pulled in by `anthropic`, breaks fastapi 0.165.1: every request raises `TypeError: get_logger() takes 1 positional argument but 3 positional arguments (and 1 keyword-only argument) were given` from `fastapi/telemetry/_asgi.py:332`. CI on the unchanged `design92/92d-export` code passed at 15:22 with opentelemetry-api 1.45.3 (run 47364160622) and failed at 17:50 with 1.46.0 (run 47391292936). Reproduced locally in a fresh venv. PR #73 added `opentelemetry-api<1.46` to the `serve` and `test` extras; with it the full suite passed (6048 passed, 149 skipped), and so did CI on both platforms.
- **Why it matters** — `install.bat`, update staging and CI all install unpinned, so the cap is the only thing keeping the browser GUI working on a new install. It also holds back opentelemetry fixes, and a later `anthropic` that requires 1.46 or newer would make the dependencies unresolvable.
- **What a fix would look like** — once a fastapi release works with opentelemetry-api 1.46 or newer, raise fastapi's floor to that release and remove the cap from both extras. Check it in a fresh venv resolved like CI (`.[serve,test,ilastik]`), not the dev venv, which keeps older pins.
- **Where** — LOCAL.
- **Importance** — MEDIUM: nothing is broken while the cap holds, but it is the one thing between a fresh install and a dead GUI.
- **Effort** — SMALL
- **Provenance** — PR #72's CI failure and PR #73, 2026-12-04.

### R184 — `run_mda` replaces the operator's MDA dialog settings with the run's

- **Status** — **CLOSED 2026-12-13 by 93b (PR #77).** The fix this row proposed did not deadlock. A probe ran `setAcquisitionSettings` in four dialog/viewer states and every field was restored, n=1 each (design/93 § R184 probe). `run_mda` now snapshots the settings before dispatch and restores them once the engine reads idle. The result reports `mda_dialog_settings`. On the demo gate, the dialog read back unchanged after all five arms, each of which had overwritten it, and after the standalone replay.
- **What happened** — design/93's P2 probe captured `AcquisitionManager.getAcquisitionSettings()` before and after calling `runAcquisitionWithSettings`, in 2 of 2 rounds on the demo machine. Afterwards the dialog held the run's root, prefix, channels, `numFrames` (1000 → 20), `intervalMs` (0 → 500) and `useChannels`. `run_mda` (design/88) uses the same call.
- **Why it matters** — the user owns the session. A user who set up an MDA by hand and then asked MicroClaw for a run gets their setup back as MicroClaw's.
- **What a fix would look like** — snapshot the settings before the run and put them back after it with `setAcquisitionSettings`. In MM 2.0.3 that call runs `AcqControlDlg.updateGUIBlocking()` on a `mdaDialog_` field that may be null, and it blocks on the EDT, the same shape as the `Datastore.close` deadlock 93-P hit. Probe it on the demo machine before any product code relies on it: dialog never opened, dialog open, MDA display open. If it can't be made safe, say in the result that the dialog now holds the run's settings.
- **Where** — DEMO.
- **Importance** — MEDIUM
- **Effort** — SMALL. design/93 block 93b may take it.
- **Provenance** — `design/93` 93-P, PR #75, 2026-12-12.

### R185 — A real-interrupt test hung once in a full-suite run and was never reproduced

- **What happened** — during block 93a's review, the first full-suite run at `7a8c089` (macOS, Python 3.12) stopped advancing at about 8%, inside `tests/test_bounded_acquisition_wait.py::test_real_interrupt_hands_blocked_teardown_and_reservation_to_waiter`.
  - The test passed in four reruns: 5/5 alone, 3/3 with its whole file, once with every file up to it (538 passed), and in a second full run (6144 passed).
  - CI on PR #76 passed on Ubuntu and Windows.
- **Why it matters** — the test drives a real `SIGINT` into a blocked teardown. A hang there could be a test race or a waiter that can stall. Cause not identified, n=1.
- **What a fix would look like** — if it recurs, take a `faulthandler` dump (`pytest -o faulthandler_timeout=120`) before killing the run, and read which thread holds what.
- **Where** — LOCAL.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/93` 93a review, PR #76, 2026-12-13.

### R186 — `install.bat` fails while Claude Desktop's MicroClaw MCP server is running

- **What happened** — at block 93b's demo gate step 0, `install.bat` failed with `os error 32` because Claude Desktop's MicroClaw MCP server (design/92) held `env-b\Scripts\microclaw.exe`. Stopping the server let the install finish. This is the demo machine agent's report on PR #77. The error text is not in the evidence folder. n=1.
- **Why it matters** — reinstalling is the documented recovery path, and since design/92 a running MCP server is an ordinary state. A recovery path must survive the state that made recovery necessary (CLAUDE.md, the updater rules). The runbook step said to close MicroClaw's console and launcher, and nothing said the MCP server had to go too.
- **What a fix would look like** — `install.bat` names the process holding the slot, or tells the user to quit Claude Desktop, before it rebuilds. Check whether update staging, which writes to the inactive slot, is affected at all.
- **Where** — DEMO.
- **Importance** — MEDIUM
- **Effort** — SMALL
- **Provenance** — `design/93` 93b demo gate, PR #77, 2026-12-13.

### R187 — An exported script repeats the whole MDA runtime once per `run_mda` call

- **What happened** — 93b's gate exported a session with four emitted `run_mda` calls as a 3,154-line `routine.py`: about 790 lines per call, with four copies of `_supervise_mda` and `_build_mda_settings`. Each emitted call inlines its runtime in full. That predates 93b, whose channel helpers and dialog restore are now part of every copy. Measured on one export.
- **Why it matters** — a script a user takes away is meant to be read. The runtime is identical across calls, so its repetition is length without information.
- **What a fix would look like** — emit each inlined function once per script and each call as its settings plus a call. Check that `test_emitted_inline_defines_every_name_it_uses` still holds for a session that mixes tools.
- **Where** — LOCAL.
- **Importance** — LOW
- **Effort** — SMALL
- **Provenance** — `design/93` 93b demo gate, PR #77, 2026-12-13.

### R188 — Multichannel batching has never run on a rig whose presets sequence

- **What happened** — every design/93 demo run used filter-label presets, which cannot be sequenced, so no batch ever formed. 93-P scored all 7 of its `batch` limbs NOT EXERCISED. 93a's gate did not read the event sink, and 93b's channels never batched. D5's disclosure that the engine "may batch" the channels of a time point, and that Stop may be delayed during a batch, has therefore never been seen on hardware.
- **Why it matters** — on a rig with triggered, sequenceable illumination (engine fact 2), the channels of one time point can run as a hardware burst. The disclosure is the only thing that tells the user, and the per-image channel/exposure correctness that 93-P measured on the demo machine is unmeasured inside a burst.
- **What a fix would look like** — rerun `design/93-probes.py` p1 on a rig whose `Channel` presets are property-sequenceable, so its `batch` limbs run. Then drive one two-channel zero-interval `run_timelapse` and read the event sink for the disclosure.
- **Where** — M2 (triggered illumination; see the M2 camera-triggers-lasers note).
- **Importance** — MEDIUM
- **Effort** — SMALL
- **Provenance** — `design/93` closure, 2026-12-13.
