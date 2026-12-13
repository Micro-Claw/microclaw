# Microclaw — Claude Instructions

## What Microclaw is

Microclaw helps a user build **smart acquisition workflows for their own system
and their own samples**. It is an assistant to a microscopist's session, not a
replacement for it.

- **Never anchor on one microscope.** M5, M2, the Nikon, and the demo config are
  examples, not the target. Anything in `microclaw/` must work for a generic
  Micro-Manager installation, which may drive any hardware, any device labels,
  any config groups. Rig-specific facts belong in gate docs, design notes, and
  rig profiles.
- **Microclaw is easy to use.** Prefer the smaller surface, the shorter path,
  the fewer arguments. If a feature needs a paragraph of explanation before a
  user can call it, that is a design problem.
- **The user owns the session.** Microclaw must open mid-session, and more than
  once, without assuming it set the machine up or that it is the only client.
  It augments a workflow rather than determining one, and takes charge of the
  machine only when the user asks it to. Do not add exclusive locks, ownership
  claims, or "microclaw session" state that a second launch would trip over.
- **Image analysis lives in hooks.** Analysis runs as an acquisition hook so it
  travels with the acquisition. Do not write custom image-analysis code outside
  a hook; if analysis is needed somewhere else, that is a signal the hook
  contract needs extending, not a reason to fork the code path. **One narrow
  exception, from design/71 and design/83:** a community package's worker is a
  read-only *observer*, not a hook — out of process, reading a saved or growing
  dataset, writing only its reserved output directory, with no channel to
  change, slow or gate acquisition. It enters through
  `run_analysis_on_saved_dataset`'s package route (and 83e-3's triggers), never
  through the hook runtime. Feedback from it into acquisition would be a new
  typed capability (`R139`), not the package gaining hardware authority.
- **Everything must compile to a standalone pycro-manager script.** Every tool
  call and every hook has to work as a composite inside plain pycro-manager, so
  a user can walk away with a script that runs without Microclaw. Reject designs
  that depend on Microclaw-only runtime state to execute an acquisition.

  This is implemented: `export_session_script` (block 41b, merged 2026-08-06)
  walks the session record and emits each call through an `@emits` renderer that
  lives **next to the tool it emits, never in a registry**. Analysis is inlined
  from source with `inspect.getsource`, so the emitted `snr()` *is* the one that
  ran. **One** thing is not emittable and refuses with a reason rather than
  guessing: the offline mosaic, whose dependencies reach the package calibration
  module, so inlining would not be standalone. (`set_channel` was the second
  until block 41c; it now emits both routes — the recorded device/property
  effects for the authorization-map path, the `set_config` that ran for the
  map-less one — and raises `CannotEmit` only for a call with no recorded
  result.) A tool with no
  emitter emits `# NOT EMITTED: <tool>` and a loud `RuntimeError`; a plausible
  fabrication of a step is the defect being fixed, not a fallback. The emitted
  script must import nothing from `microclaw` and is parsed before it is
  written — an exporter that hands over a file which does not compile has
  already failed.

  **Adaptive runs emit the program, not the trace** (block 43h, merged
  2026-08-11). The old refusal said their events are chosen at runtime so there
  is nothing static to render; that is true of the tiles one run happened to
  visit and false as a rule about the rule that chose them. `run_adaptive_survey`,
  and `run_timelapse` / `run_zstack` **when a hook is attached** (block 43j,
  merged 2026-08-11, folded the two `run_adaptive_*` twins into them), emit the
  seed plan, the hook's exact source, and the decision loop — `_survey_event_stream`
  and
  `UntrustedHookAdapter` inlined with `inspect.getsource`, **never re-written in
  the emitter**, because design/24 and design/27 are written into that loop and a
  hand-copied copy that drifts reintroduces ghost exposures silently. `CannotEmit`
  survives for the narrow cases: an unrecoverable hook source, an unresolvable
  seed position, a hook reaching a capability the script has no equivalent for
  (`mm_plugin_analyzer`, whose `plugins.get_object(classpath)` constructs an
  arbitrary class and whose `check_plugin` reads a rig-configured runtime
  blocklist — authorization state, not source), and an authorized illumination
  envelope whose conversions are rig-configured.

  `autofocus_mm_plugin` emits the live accessor through a Studio-backed
  `mm.plugins` adapter, with the recorded motion token pinned by the portable
  guard. Its best-effort settings snapshot uses `java.lang.reflect.Array`;
  standalone runs print recorded and live opaque text and flag differences
  without refusing or prompting. Snapshot failures retain their reason.

  **The fixed-plan multiposition emitter also emits its hooks** (design/80 block
  80b, merged 2026-09-07): `autofocus_per_position`, `focus_feedback`,
  `intensity_adaptive` and `position_filter`, all through the same
  `_adaptive_hook_export` source extraction. Two things that block paid for.
  **The portable guard and the seed preflight belong to the *plan*, not to the
  hook**: they were gated on whether the hook's `__init__` takes a `guard`, so a
  `position_filter` grid emitted its XY moves and a nominal-Z `set_position` with
  no preflight at all — *laxer* than the tool it reproduces, which validates the
  whole seed plan for every hook. And **the emitted callback set must come from
  the same `getattr` triple the live runner selects by `hasattr`**, never
  enumerated per hook: `autofocus_per_position` defines only
  `post_hardware_hook_fn`, while the emitter attached only `image_process_fn`, so
  lifting the refusal alone would have constructed a hook the acquisition never
  calls — the run reports success and the frames are unfocused. An incomplete
  recorded envelope refuses at export time for the axes the program actually
  uses, derived by walking the inlined hook source for `check_z` rather than
  from a list of hook names. `snr_observer` keeps its pre-existing export with no
  new bound requirement.

  **A tool that takes a hook has two emitters, and the hookless one must not
  change.** `run_timelapse` and `run_zstack` route to `_emit_adaptive` only when
  `hook_strategy` is set, and to `_emit_acquisition` otherwise — a plain SMLM
  timelapse must not start emitting an adaptive runner. Two things 43j's gate
  proved worth stating: an emitter's fallbacks are the *tool's* defaults, not
  constants (its dataset-name fallback had been the literal `"adaptive"`, right
  for the deleted twins and silently wrong afterwards, so the live run and the
  standalone script wrote differently named datasets); and every argument the
  tool accepts must reach the emitted script, because `_emit_adaptive`'s
  non-survey branches carried no exposure at all until a folded tool brought one.

  **An exported script that compiles is not an exported script that works.**
  Block 52b (merged 2026-08-17) spent **three M5 rig trips on the export alone**,
  each dying for a different reason, and two of those survived compilation *and*
  every grep in the runbook. One: a recorded error containing a newline — every
  Micro-Manager bridge exception carries a Java stack trace — broke out of its
  `# SKIPPED` comment, so `ast.parse` refused the **whole session's** export;
  pre-existing, and it meant no session could be exported on a rig where a serial
  timeout is ordinary. Two: the emitted `SimpleNamespace(core=core)` had no
  `refresh_gui`, so the script died on its first property write. Every property
  export test compiled the script and none ran it. **Write the test that execs
  the emitted source against fakes and drives `pre_hardware_hook_fn` per event**
  (`test_emitted_property_run_actually_dispatches_its_writes`); it reproduces the
  second defect exactly. And `export_session_script` compiles *this session's*
  recorded calls, so an export gate step needs a run in front of it — a fresh
  session emits a 13-line stub.

  **An exported script must also restore on its failure path** (block 52c, merged
  2026-08-17). The live runner restores after the `with` block on both the
  success and the exception path; the emitted script restored only on success, so
  a standalone run that hit a bridge fault mid-sweep left the axis parked while
  its own printed envelope had promised `restore: "entry"`. Both emitters now
  share one restoration block that runs once, after the context exits, and
  reports a restoration failure without masking the acquisition error. The same
  block closed design/52 by exporting adaptive envelopes: a survey hook's
  hook-chosen targets are *not* in the emitted script — the rule is, and on M5
  none of the run's eight recorded target values appeared anywhere in it.

  **Exported scripts print their envelope and do not prompt** (operator decision,
  2026-08-17). `Type YES to continue:` was invisible under output redirection and
  a run carrying two envelopes asked twice; the bounds, budget, guard and
  read-back are what make the script safe, and running it is the consent. The
  print stays and carries the **bound**, because it is now the only disclosure.

  **If you add a helper to `image_analysis`, the exporter must inline it.**
  `test_emitted_inline_defines_every_name_it_uses`
  (`tests/test_session_script_export.py`) enforces this. It exists
  because block 13 added `snr_validity()` while 41b was in flight: both branches
  were green alone and, merged, every exported script raised `NameError` at
  runtime on the rig.

  **If you add a tool, decorate it** — `@emits`, `@emits_nothing` or `@refuses`.
  An undecorated tool collects the default refusal, which plants a
  `raise RuntimeError` in every exported script that recorded it. That is how
  43h's second gate died: `generate_and_save_hook` was undecorated, so a session
  that wrote the hook it then used killed its own script three lines before the
  adaptive program it had correctly emitted. **Block 47's demo gate produced the
  same failure a second time** — `set_roi`/`clear_roi` were undecorated, so
  restoring ROI as a typed capability produced sessions whose exported script
  died on line 17; both now emit their bare `core` call. **Block 52a caught the
  same shape a third time, before the gate rather than during it** —
  `move_named_stage` was undecorated while sitting on the gate path of the block
  about named-stage motion. **Every registered tool now carries exactly one
  marker** — design/63 block 63a, merged 2026-08-30, decided the last eleven
  (83 tools as of design/88 block 88a: 25 `@emits`, 55 `@emits_nothing`,
  3 `@refuses`) — and
  `test_every_registered_tool_has_exactly_one_export_decision` keeps it that
  way, so a twelfth cannot ship the way the first eleven did. Do not re-derive
  that count by hand; if you must, the three attributes are
  `_microclaw_emitter`, `_microclaw_emits_nothing` and
  `_microclaw_refusal_reason` — a probe that guesses `_microclaw_refuses`
  misses `@refuses`.

  **Decide the marker, never sweep it.** The eleven were not one problem: three
  had no hardware-routine effect, four owed a real emitter, and four owed a
  reason a standalone script cannot be written at all. Decorating a
  hardware-writing tool `@emits_nothing` would delete its write from every
  exported script *silently*, which is worse than the raise it replaces. And an
  emitter may only render what the record contains — three tools had to start
  reporting what they wrote (the shutter's triples, the EMU write's
  device/property, the centring loop's affine) before they could be emitted at
  all. A tool that reports a number should report where it sent it.

  **An emitted step must not be stricter than the tool it reproduces.** 63a's
  first round routed the emitted centring move through `settle_stage_move`, so
  the standalone script would have raised `StageMoveError` where the live tool —
  which only `wait_for_device`s and *reports* the residual — carried on. XY had
  no arrival contract then; **block 64d (design/68, merged 2026-08-31) gave it
  one**, per axis, and moved the emitted centring step to `settle_xy_move` at
  the same time as the tool — which is the shape 63a's rejection was asking for.
  **A new capability is not finished until it can appear in an exported
  script** — that is the lesson all three gates taught.

## Engineering principles

- **Choose the fastest correct approach.** Performance is part of correctness
  when cadence, feedback latency, or time under illumination affects the
  experiment. Compare supported native acquisition, configured plugins, and
  existing tools before building a custom loop. Keep LLM turns, global GUI
  refreshes, repeated discovery, and unrelated hardware reads out of per-frame
  control. Batch independent work and reuse valid discovery; preserve fresh
  safety checks, required settling, read-back, audit, restoration, and standalone
  export. Never silently relax frame synchronization or analysis coverage for
  speed. For changes affecting acquisition or repeated operations, state the
  timing contract, measure the relevant baseline and changed path, and attribute
  delays before declaring them unavoidable. When the cause has not been
  isolated, report measured timing, say the cost is not attributed, and name
  the measurement needed to investigate it. Tests must cover unnecessary work
  as well as successful results; rig gates must measure cadence and feedback
  latency where relevant. See design/78 and design/79.
  **Per-write GUI/EMU refresh is not required during acquisition** (operator
  decision, 2026-09-06). Prefer speed, keep users aware through inexpensive
  progress and write logs, and coalesce the GUI refresh after restoration.
  **A run reports one `duration_breakdown`** (design/79 block 79a, merged
  2026-09-08): every measured phase as a duration in one dict, `accounted_s`,
  and the residual named — because *surfaced* means "in the shape the reader
  already uses", not "present". A teardown span reported as two absolute
  timestamps under its own key was ignored in two of three replay samples and
  read in three of three once it joined the others. It carries **no**
  pre-computed dominant phase, deliberately: naming the winner would turn the
  agent's job from comparing measurements into reading a label.

- **A confirmation is for something Microclaw is about to do on the user's
  behalf, where "no" changes what happens.** Every legitimate one in this
  codebase fits that: writing a safety config, clearing MM's position list,
  removing file entries, authorizing unattended hook illumination, allowing hook
  hardware control, running MMStudio's MDA. Each is irreversible or a real dose,
  each is state the user owns, and each has a meaningful decline -- *don't do
  it*. **Never gate on another package's normal behaviour**, which Microclaw
  neither causes nor can prevent: there the decline is not consent, it is only
  "cancel my experiment", and the thing happens anyway if the user says yes.
  Before adding one, ask what a "no" does. If the answer is "nothing, except
  abort the run", it is not a confirmation -- it is information, and information
  goes to the acquisition event sink.

  design/60 block 60b got this wrong in one token, `reasons` to
  `reasons or clauses`, and made a *disclosure* about NDTiff rolling to a second
  file into a blocking approval -- on a rollover that happens inside ndstorage
  regardless of the answer. Every zero-interval burst then stopped for consent,
  a 2-frame one included. **It got there because the clause had no output
  channel except `CONFIRM_FN`**, so "does the disclosure fire?" was implemented
  *and reviewed* as "was a confirmation raised?" — the test's observation
  channel silently became the definition of the behaviour. It passed the suite,
  a coordinator review and a demo gate. Give a disclosure somewhere to go that
  is not a prompt.

  And regardless: **a change that can stop a run and wait for a human needs the
  user's agreement before it ships, not after.** That is theirs, never the
  implementer's.

- **An opt-out must be sayable truthfully by every legitimate caller.** Before
  shipping an argument that lets someone past a refusal, ask what a caller who is
  *not* the failure case would have to write in it. design/74's D3 specified
  `focus_lock_probe_failure` — a non-empty account of a property probe that found
  no band — on the stated premise that this was "the only real case left". It was
  not: a microscopist who wants an image metric because it is the right
  instrument has no failed probe to describe, so the only way past was to assert
  something untrue, which the tool would then have written into the session
  record as a caller assertion. That is a **block wearing an opt-out's name**.
  The fix was to make the argument state *why the alternative is right for this
  call* rather than *what went wrong with the preferred one*. Operator
  correction, 2026-09-04, caught before merge and only because it was described
  to them in a sentence.
- **Fold into what exists.** Before writing a new function, look for the one
  that already does this or nearly does this, and extend it. Two functions that
  do almost the same thing is a defect, not a convenience.
- **Don't add layers.** No extra wrappers, validators, registries, or guard
  passes unless the existing architecture genuinely cannot express the behavior.
  Prefer using what is already there over introducing another indirection.
- **No legacy anchoring.** This program is in active development and owes no
  backward compatibility yet. Keep an old schema, hook shape, or call signature
  working only when it is nearly free; never contort a design for it, and never
  carry a compatibility shim that costs real code. Replacing the old thing
  outright is usually the right call — say so and do it.

## Design docs and agent prompts

- Keep design documents **short and to the point**. State the problem, the
  decision, and the evidence. Include code stubs where a stub says it faster
  than prose. The cost is context, not paper: a notebook loads into every
  coordinator session and every runner prompt that names one of its sections.
  So **cut prose, never measurements** — a document that is long because it
  records what was measured is doing its job; one that is long because it
  argues is not.
- **`design/` is for design, not for prompts.** A design doc states a problem
  and a decision. The instructions handed to an agent are working material and
  do not belong beside it.
- **Write agent runner prompts to a file in the scratchpad** before spawning the
  agent, so the exact instructions a runner received are recoverable while the
  block is live. Do not commit them. What survives the block is the *outcome* —
  the coordination notes in `design/prompts.md` (step 9), which are written after
  the fact and say what was learned, not what was asked.
- **Rig-gate runbooks are the exception and stay in `design/`, on the block's
  branch.** They are not runner prompts: the user checks that branch out on the
  rig and reads the runbook there, so step 4 of the block workflow requires them
  committed. Scratch is unreachable from the rig. **And a runbook is read
  standing up, while instrument time burns — that is where length genuinely
  costs.**

## The block workflow — authoritative

This is how every block of every implementation checklist runs, and **this
section owns the process**. Where a checklist, a design doc, or a recalled memory
disagrees with the ten steps below, this wins — say so and fix the other
document.

**Each design notebook is its own coordinator** (operator decision, 2026-09-02).
`design/NN-*.md` names its own blocks, its own gates and its own run ledger, and
a block is coordinated from the document that owns it — the shape design/48
through design/69a already used. There is no single active checklist.
`design/35-usability-and-pfs-checklist.md` was that until 2026-09-02 and is now
**closed to new items**: read it for the history of blocks 0–15 and for the
Track A/B/D record, but do not open a row in it.

**Carried-forward items go to `design/70-carried-forward-register.md`.** That
file is a register, not a coordinator: it holds the rows nobody owns yet, each
with its status, importance, where it can be settled (local, demo machine, or a
named rig), and the block that would close it. When a block finds something it
will not fix, the row goes there. When a row grows big enough to own blocks, it
becomes a new design notebook and the register points at it. Work the register
by importance **and** by ease — a row that settles locally or on the demo machine
is worth taking before a heavier one that needs instrument time.

When the user says "you are the coordinator" for a checklist, or asks to
continue one, run these steps. Do not compress them, and do not skip a step
because a block looks small.

1. **Coordinator owns the list.** Start from updated `main`, create the block's
   branch, record the start commit in the run ledger. The coordinator alone
   edits the checklist and ledger — on a branch, like any other change, and
   **committed before the next block is assigned** (a worktree sees committed
   history, not an editor buffer).
2. **Delegate the implementation.** Hand one block, its named design sections,
   and its acceptance evidence to an implementation agent in **its own git
   worktree**. Do not code the block inline. The implementer commits and
   reports; it never merges.

   **Write the runner prompt to the scratchpad, then launch the configured Codex
   runner automatically.** Use the project `codex-runner` skill, keep its job
   directory for the lifetime of the block, and run Codex in the assigned linked
   worktree — never in the coordinator checkout. The result file is a handoff,
   not evidence: review the diff and rerun the tests in step 3. If the runner is
   unavailable or its automatic approval review cannot authorize a required
   action, stop and report instead of doing the implementation inline.

   **Two things the runner still has not proved** (2026-08-24; rechecked after
   58a, 58b and 58c, 2026-08-27 — three blocks and seven revision turns have not
   produced either condition, so keep watching rather than deleting). A revision
   turn's automatic reviewer is *inherited* from the start turn's saved session,
   not established by the wrapper's `-c` declaration; no turn has yet made a
   revision actually request an escalation, so watch the first one that does and
   confirm it is answered rather than left hanging. And `--strict-config` guards
   the revise path only, so on a machine whose `config.toml` carries a field this
   Codex version rejects, revisions fail while starts keep working.

   **On CLI 0.152.0 the *start* turn's reviewer is confirmed live** (block 69a-1,
   2026-09-01): it refused the runner's attempt to retry a failing command with
   escalation, quoting the prompt's own no-network instruction back — a
   coordinator constraint enforced against the agent's workaround. That is three
   versions past the 0.149.1 the `codex-runner` skill documents, and
   `--strict-config` accepted this machine's config on the revise path. It does
   **not** answer the paragraph above: that question is about a *revision*
   requesting an escalation, and this was a start turn. Still open.

   **Provision the runner's worktree before you write its prompt.** A fresh
   worktree has no `.venv`, so `uv run pytest` resolves against `uv.lock`, reaches
   for PyPI, and dies — the runner sandbox has no network. Create the venv
   (`uv venv --python 3.12` then
   `uv pip install --python .venv/bin/python -e ".[serve,test,ilastik]"`), **run
   the suite in it yourself**, and hand over the command you ran —
   `.venv/bin/python -m pytest -q`, which does no resolution at all — together
   with the benign warning it prints, so the runner does not report it as a
   finding. Check `import microclaw` resolves to the *worktree's* tree, not the
   primary checkout's. This is *a literal command must be established, never
   guessed* (step 6) applied to a runner prompt rather than a rig runbook; block
   69a-1 lost its whole first turn to it, and the runner was right to stop.

   **But hand the runner the *targeted* command, not the whole suite. The full
   suite is the coordinator's job on return** (operator decision, 2026-09-08).
   A runner tests what it modified; step 3 already requires the coordinator to
   re-run everything and to disbelieve the reported count, so a runner's
   full-suite run buys nothing that the coordinator's own run does not.

   It is not free, and the size is the point. design/79 block 79a measured one
   revision turn at **6.2M input tokens** and the implementation turn at 5.0M —
   because the runner invoked the full suite **10 and 22 times** respectively
   inside a single turn. This suite takes ~4 minutes and prints ~3,000 lines,
   every line stays in the turn's context, and each later tool call re-sends all
   of it. One turn burned about **half a five-hour Codex window**. The prompt
   that caused it said `.venv/bin/python -m pytest -q` with no scope, so the
   runner did the literal thing and ran everything, every time.

   So: name the test files the block touches (`.venv/bin/python -m pytest -q
   tests/test_<thing>.py`), say the coordinator owns the full run, and say that
   the watched-it-fail evidence in step 3 needs only the file under change — not
   a suite pass per test. Ask for one full-suite run at the very end only when
   the block plausibly reaches unrelated code, and treat even that as optional.

   **The coordinator's own tooling is code nobody reviews.** The wrapper scripts
   around `run-codex.sh` — waiters, retry loops, launchers — get no review pass,
   exactly like gate code, and they run unattended. Block 69a-2's launcher was
   derived from another job's with `sed` and shipped two defects, both caught
   only by printing the patched file back: `start` **refuses** a job directory
   that already holds a `session-id`, so a retry loop must clear it between
   attempts, while `revise` **requires** one and must not — deriving either from
   the other inverts that; and a stale prompt filename survived the substitution,
   which would have fed the wrong file to the runner. Print the file after
   patching, enumerate every path it names, and check that the ones which must
   exist do. Never trust the `sed`.

   **And check the launcher can be stopped.** In POSIX `sh` a `trap ... TERM`
   handler *returns and execution continues*, so `trap 'rmdir "$lock"' TERM`
   makes a waiter survive `kill`, drop its lock, and launch anyway. design/78's
   07:00 chain did exactly that on 2026-09-08: it outlived its kill, held no
   lock to stop it, and started a redundant runner turn 80 minutes later that
   burned most of a credit window. The handler must `exit`. The wider lesson is
   about the selftest, not the trap — that launcher had been exercised against a
   stub for retry, locking, ordering and failure isolation, and **not once for
   whether it could be stopped**. A launcher you cannot stop is a launcher that
   will run at the worst possible moment.

   **A long wait before launching work must outlive the session.** A
   `run_in_background` Bash task, `Monitor` and `CronCreate` are all
   session-scoped and die with it — measured: a tracked waiter was killed at 52
   minutes, well before its window. Put the wait and the launch in a script
   started with `nohup` and **verify it reparented** (`ps -o pid,ppid` showing
   PPID 1); layer the session-scoped mechanisms on top only as notification.
   Give it an atomic `mkdir` lock so a second launcher stands down rather than
   double-starting, and a give-up hour. And a usage window opens *late*: 69a-1's
   first attempt fired at 19:25:02 against a limit that said "try again at 7:25
   PM" and was refused, so retry on a usage-limit error — and only on that,
   because any other failure is a real handoff failure that must stop for the
   coordinator instead of being buried under eleven more attempts.

   **What three blocks did show**: turns get killed mid-flight — five so far. A
   turn that dies *early* is discarded; one that dies *at the end*, with its
   edits landed, is preserved, committed by the coordinator with a message
   saying plainly that it is unreviewed, and handed to the next turn with that
   said in writing. Verify it yourself before believing any of it.
3. **Review what comes back.** Read the diff, not the summary. Re-run the suite
   yourself rather than accepting the reported count. Return findings to the
   implementer and repeat 2–3 until the code is right. Rejecting an
   otherwise-green implementation is normal and has caught real defects. Send
   concrete findings back through the same `codex-runner` session; do not use
   "last session", because another block or interactive run may be newer.

   **A test written after the code is not evidence until you have watched it
   fail.** Check out the pre-fix tree (`git checkout <before> -- microclaw/`),
   run the new test, confirm it fails *for the stated reason*, and restore.
   Block 52a spent three rig trips on a mechanism that had never once worked
   while its suite stayed green, because every test hand-built the input the
   engine actually strips and every fake ran callbacks the way we assumed. **A
   fake that encodes your assumption is not a test of it** — when a defect comes
   back from a rig, fix the fake before the code.
4. **Push the branch — code and runbook together.** The rig-gate runbook lives
   **on the block's branch**, not on `main`, because the user checks that branch
   out on the rig and the runbook must be in front of them for the whole run.
   Pin the implementation inside it with `git merge-base --is-ancestor <commit>
   HEAD`, never an exact tip hash, so amending the runbook cannot invalidate it.
   Push to `origin`. **Pushed, not just committed locally.**

   **Then open the pull request** (`gh pr create --base main`). The repository is
   public as of 2026-09-15 and nothing lands on `main` except through a PR. Open
   it here, at step 4, rather than at step 9: `.github/workflows/tests.yml` runs
   the suite on `ubuntu-latest` and `windows-latest` **for pull requests only**,
   so a PR opened at merge time would let an operator spend instrument time on a
   branch CI has never seen. The PR is also where the block's review lives, so
   findings from step 3 and results from step 6 belong in it.
5. **The user runs the gates** on M5, the demo machine, M2, or the Nikon. This
   is theirs. Never simulate rig evidence, and never treat a self-confirming
   probe as proof of a human boundary.
6. **The user returns the results. Score them from the artifacts, not from the
   verdict.** Read the hook log, the history JSONL, the dataset and the emitted
   script; compare numbers that should agree with each other. Block 52a's third
   gate passed every stated limb while carrying a defect that would have moved
   the stage mid-sweep — the only tell was a reported `last_known_um` that
   disagreed with the log's final achieved position. **A passing gate is a place
   to look for defects, not a reason to stop looking.** A step written as a
   criterion rather than a literal command is also a step that does not get run:
   52a's required restore limb was skipped on the very trip booked for it, while
   every lettered step around it ran. **A step must also name the *mechanism*
   under test, not the outcome** — 52b's mandatory limb asked an agent to "set
   `<stage>` `Position (um)`", it correctly used the named-stage route instead,
   and the refusal being gated never fired at all; the axis moved and the dose
   was spent for no evidence. An outcome-shaped step gets satisfied by the better
   route. And **a placeholder left in a literal command is a step that does not
   run**: 52c's export grep shipped as `Select-String -Pattern "<t2>", "<t3>"`
   with an instruction to substitute the run's values, was run verbatim, matched
   nothing, and "passed" — the block's strictest criterion produced no rig
   evidence at all and had to be checked off-rig afterwards. Write the command so
   that running it unedited either works or fails loudly.

   **A literal command must be established, never guessed.** The rule above asks
   for the exact line; it is not permission to invent one. A guessed command does
   not read as a guess — it reads as a deliberate instruction, so the operator
   assumes it is load-bearing and spends time on it. 62d shipped `py -3` for a
   machine that is a `uv` install, where that interpreter has none of microclaw's
   dependencies; the convention was already recorded and simply not applied. So
   check what is recorded, **run the prescribed line yourself** — which also tells
   you which benign output to warn about — and if you still cannot pin it down,
   ask. A gate's interpreter is part of its instrument. (design/62 F7 has the
   detail.)

   **Write a gate step from the gates that already ran on that machine, not from
   the design.** The runbook is the last thing written and the first thing a
   machine rejects, and every environment fact it needs has already been settled
   by an earlier gate that ran there. Block 69a's gate cost **four** operator
   round trips on its own step 0, and each one was a fact already in the repo:
   the capture form (`design/68`'s `> file 2>&1` after a warm-up, and
   `scripts/updater-launcher.ps1` / `design/58-block58e` launching a long-running
   `serve` with `Start-Process` and capturing *nothing*, because — as `CLAUDE.md`
   already said — **PowerShell does not capture a native child process's
   stdout**); that `microclaw serve` is silent under redirect until it dies,
   which is a standing register row from block 4d; and how to save a browser log,
   which `design/58-block58d` spells out with menu paths. Before writing a step,
   `grep design/*.md` for the command you are about to invent. Diagnosing from
   the error text instead is how four versions of one step get shipped, each
   fixing the symptom the last one exposed.

   Two corollaries that block also paid for. **Name the browser, the shell and
   the interpreter** — a gate whose deliverable is what an operator sees is as
   dependent on the browser as on the interpreter, and 69a's runbook gave Chrome
   menu paths to a machine that opens Firefox. And **an emulation is not an
   interruption**: Firefox's DevTools throttling does not apply to loopback, so
   an "go offline for 60 s" limb against `127.0.0.1` measured nothing and the
   countdown kept running throughout. Before asking an operator to break a
   transport, check that the mechanism you named can break *that* transport.

   **And if every step of a gate is a literal command, it is a program — ship it
   as one.** Block 58a's gate went out as seven copy-paste PowerShell blocks and
   came back reporting `BLOCK 58a DEMO GATE PASSED` over five failed limbs:
   pasted interactively, a `throw` ends the current pipeline, not the session, so
   every later block ran anyway. A runbook is for steps a human performs and
   judges — driving a session, watching an optic, deciding whether a field looks
   right. Steps that only compute belong in a script that runs them all, reports
   each **independently** (one refusal must not hide five untested limbs behind
   its cascade), and exits nonzero. Three more rules that block paid for: a limb
   that could not run its mechanism reports **NOT EXERCISED** and that is never a
   pass; a limb that *cannot fail* is not a criterion, so carry a control that
   fires — 58a's opt-out limb passed three rounds by opting out inside the
   24-hour interval, where the check would not have run anyway; and the script
   owns its own log, because PowerShell 5.1's `Start-Transcript` does not capture
   a native child process's stdout and the transcript came back empty twice.

   **A gate's operator prompts are part of its instrument, and they are the half
   nobody tests.** design/59 block 59b spent **four demo rounds and only one went
   to a product defect**: one prompt said "choose an existing demo-camera mode
   whose frames have no structure" instead of naming `Camera`/`Mode`/`Noise`, so
   that limb never ran; another asked "Which position reaches the camera?", which
   a microscopy agent reads as *stage* position — it answered about `Z` and
   `Aux Z` and never called `get_system_state`. Replay a driven session's opening
   against a recorded payload before the runbook ships; one sample finds both.
   **But weigh that against the operator's time, which is the real budget.**
   Applied without judgement it backfires: the same block then built a replay
   harness to avoid asking for one more three-minute session and cost more than
   the run it replaced — *"this is more gates than if you had just told me to redo
   session B."* Dry-run a prompt when the gate is long, repeated, or the operator
   is not standing at the rig. Otherwise ask for the session.

   **Do not tick a limb whose only rig observation was the failure.** 59b's
   session A exposed while holding a payload that named the routing device. The
   honest close-out is not a green tick and not a defect either: replaying that
   machine's own payload measured it at **20/24 correct, an 8% tail**, and the
   checklist row says so. A single gate session is a data point — and so is a
   single underpowered probe: two runs of the *same* wording gave 5/8 then 15/16.
   Size the sample before reading a difference, and say when a run measured
   nothing rather than reporting its null as a result.

   **And run that program against a bridge-shaped fake before you push it.** A
   gate is code, and handing an operator code nobody executed is the defect this
   workflow keeps paying for. The instrument already exists
   (`design/55-gate-probe-selftest.py`); design/59 is why it must be *bridge
   shaped*. Block 59a's gate reached the demo machine and every orientation limb
   came back `TypeError: 'mmcorej_StrVector' object is not iterable` — a `list()`
   over a Core collection, which works against every fake in the suite and fails
   on every rig. **A `MagicMock` would not have caught it**, because it hands
   back Python-friendly objects: the fake must return `size()`/`get(i)` vectors
   whose `__iter__` raises, and the selftest is run on **both** trees so its
   failure discriminates. Reproducing that rig trip off-rig afterwards took
   twenty lines and a minute. Settle off-rig everything a fake can settle; what
   reaches the operator is what needs the rig.

   **And the gate's own fake is the one nobody reviews.** design/60 block 60b's
   gate failed the single limb its rig trip existed for — a 4 GiB NDTiff
   crossing — because it globbed `NDTiffStack*.tif` while ndstorage writes
   `<name>_NDTiffStack*.tif`; the crossing had in fact been perfect. It survived
   the bridge-shaped selftest because **the fake wrote the filename the glob
   expected**. *A fake that encodes your assumption is not a test of it* applies
   to gate code exactly as it does to product code, and gate code gets no review
   pass. Write the fake from the dependency's source, not from your caller. That
   same gate also **required a `workspace_dir`, which is optional in the
   product** — so it reported six limbs NOT EXERCISED for a reason that said
   nothing about the code and made the operator edit a production safety config
   to run it: **a gate must not require configuration the product does not
   require.**

   **A FAIL is also scored from artifacts, not only a PASS.** That false-negative
   limb was settled off-rig from the `NDTiff.index` the operator sent when the
   4 GB `.tif`s were too large to copy — 8,256 of 8,256 frames, rollover at
   frame 8,114 against a disclosed bound of 8,192.

   **A limb that reports NOT EXERCISED as a machine limitation is a place to
   suspect the product.** That same 59a defect existed twice — raised in the
   gate, and *swallowed* in `calibration._config_mismatches`, whose
   `except Exception: return []` turns an unreadable collection into "this rig
   has no pixel-size configs". The gate would have reported "no pixel-size config
   has a dependency", which reads as a fact about the machine. An enumeration
   that fails must say so; an empty list is a statement, not a silence.

   **A limb must not score the block's own central workflow as a failure.**
   design/69a's round-4 gate reported
   `turn 995951c2: settled at 3, server finished at 15`, and the limb was written
   to read that as lost delivery. The HAR said otherwise: that stream was cut at
   the operator's **reload**, at exactly `max_seq 3`, and a page navigated away
   from mid-turn runs its `finally` on the way out and logs what it had applied.
   Reloading mid-confirmation is the workflow design/69a exists to make safe —
   its own gate was failing it. When a limb asserts equality, ask which
   *supported* operations break the equality, and report those instead of failing
   them; keep the assertions that nothing else explains (here: at least one turn
   delivered end to end, and no settle claiming a sequence the server never
   emitted).

   **A setup step skipped three times should be deleted, not repeated.** The same
   gate asked the operator to seed a recognizable marker so a payload-leak limb
   had something to look for. It was missed in rounds 2, 3 and 4 — through a
   rewrite that made it mandatory, moved it to its own numbered step and added a
   check that throws. The fix was to stop asking: the limb seeds itself from the
   session's own confirmation summaries, which the product already prints
   deliberately and which *are* the payload that must not leak. That is stronger
   evidence as well as no work — 100 `text_delta` events across 8 turns producing
   no event line, rather than one planted string's absence. **A gate that needs
   the operator to create its own subject is a gate looking in the wrong place**:
   prefer a check seeded from what the session produces anyway.
7. **Fix, sized to the finding.** Small corrections: do them yourself on the
   branch. Larger ones: back to a runner in a worktree, then validate its output
   as in step 3. Either way the fix is pushed to the same branch.
8. **The user re-tests.** Loop 5–8 until the gates pass.
9. **Reconcile the documentation on the branch, in the block's own PR.** Run the
   design gate the block names: reconcile the design docs to what was actually
   *measured*, close the ledger row, open the carried-forward rows the block
   found and tick the ones it closed, and write the coordination notes in
   `design/prompts.md`. All of it goes in the same pull request as the code.

   **Not a second PR afterwards** (operator decision, 2026-09-21: *"it would make
   sense to land the documentation in the pull request with the rest of the code.
   it's weird to add it now in a second pull request"*). Nothing forces the split
   — the gate has already run by now, so its measurements exist, and a reviewer
   reading the diff should see the evidence and the reconciliation beside the
   change they justify. The one fact that genuinely cannot exist yet is the merge
   commit SHA, so the ledger row cites the **PR number**, which is knowable the
   moment step 4 opens it.
10. **Merge the PR and clean up.** Merge through the pull request opened at step
    4 — never `git merge` into a local `main` and push it, which bypasses the PR
    and CI both. Confirm the merge landed (`gh pr view --json state,mergedAt`),
    then bring the local checkout back to it (`git checkout main && git pull`) and
    delete the branch locally *and* on `origin`. A block is not closed until
    `origin/main` carries the merge and the local `main` matches it — a merge that
    never left the machine is not done, and neither is one the machine never came
    back to. A cold session must be able to resume from the remote alone.

Standing rules that support the above: one worktree per concurrent agent, never
`git add -A`, never `pip install -e .` while another tree is live. Rig-facing
commands must be PowerShell/cmd-safe. Rig facts belong in gate docs, design
notes, and rig profiles — never in `microclaw/`.

## The pycro-manager acquisition engine — eleven contracts we got wrong

The first three were found on a rig by block 52a, the fourth by block 56, the
fifth by design/56, the sixth by design/55, the seventh by an operator's M2
dSTORM run, the eighth by block 75a's gate, the ninth by block 75b's, and the tenth by
block 77b's — each after a full green suite. The eleventh was read from AcqEngJ's
source by design/89 and confirmed on the demo machine by its probe P3 *before* any
design relied on the opposite.
The first five were missed because a test fake encoded our assumption instead of
the hardware's behaviour; the sixth because every test that could have caught it
supplied the one argument whose absence was the defect. Check code against these
before writing the fake, and check what the tests all happen to pass.

**And one step earlier than a misleading fake: a fixture that cannot reach the
code is not coverage of it.** Block 58a shipped a refusal guarded by
`remote_identity.startswith("github:")` while every clone fixture in the suite
used a `file:` remote. The branch was never executed — not once, through four
review rounds and 2216 green tests — and the demo machine refused the operator's
own clone on the first line. When a guard is conditional on the *shape* of its
input, ask which fixtures produce that shape, and write one that does.

- **A hook callback receives an event *or a list of events*.** When the engine
  hardware-sequences (an `interval_s=0` timelapse is exactly that shape), it
  passes the whole batch; pycro-manager's own tests assert it
  (`test_acquisition.py:421`, `:446`). Handle both, return the same shape, and
  treat a one-element list as ordinary. A **per-frame** hardware action cannot be
  honoured inside a multi-event batch — the burst runs with no software between
  exposures — so refuse it before the first exposure.

  **"Use a nonzero `interval_s`" was the wrong advice, and this contract used to
  give it.** A caller followed it on M5 at `interval_s = 0.0001` and the engine
  batched anyway, so the refusal arrived mid-acquisition quoting an instruction
  that caller had already obeyed. Read off `AcqEngJ-0.39.4` with `javap -c`
  (design/78, 2026-09-07): `AcquisitionEvent.fromJSON` truncates
  `min_start_time` to `Long` milliseconds with `d2l`,
  `getMinimumStartTimeAbsolute` only adds the run's start so it cancels, and
  `Engine.isSequencable` refuses a differing-t-index pair **only** when those
  millisecond deadlines differ. So two consecutive frames sequence exactly when

      int(k * interval_s * 1000.0) == int((k + 1) * interval_s * 1000.0)

  and at `time_interval_s == 0` `multi_d_acquisition_events` emits no
  `min_start_time` at all, which makes every pair sequencable — design/77b's
  finding from the Java side.

  **There is no safe threshold to quote.** Below 0.001 s every interval collides
  at frames 0 and 1 and everything above is clean over 2,000 frames, which reads
  as a 1 ms rule; at 200,000 frames `interval_s = 0.001` collides at frames
  **4006/4007**, because `4007 * 0.001 * 1000` truncates to 4006. Safety depends
  on the frame count as well as the interval, both are plan-time arguments, so
  **evaluate the predicate and refuse at plan time** — never compare against a
  constant and never write a millisecond threshold into a message, a parameter
  description or a skill. `design/78-sequencing-deadline-scan.py` reproduces
  both scans.

  **Observed on a running engine** (block 78b's demo gate, 2026-09-08): over
  4008 frames at `interval_s = 0.001`, AcqEngJ produced exactly one burst, at
  exactly frames 4006/4007, and the predicted collision set equalled the
  observed set over the whole run. Every shorter run at that interval was clean.
  The prediction is confirmed behaviour, not just arithmetic.
- **You cannot add a key to an event.** `event_to_json` / `event_from_json`
  serialise a **closed** key set (`axes`, `stage_positions`, `x`/`y`/`z`,
  `exposure`, `config_group`, `min_start_time`, `timeout_ms`, `camera`, `tags`,
  `properties`, `slm_pattern`, `special`); anything else is silently dropped on
  the way through. Identify an event by the `axes` it already carries — the one
  identity the engine must preserve, because the dataset is indexed by it — and
  never by a value you injected. Do not put a unique-per-event value *in* `axes`
  either: NDTiff readers enumerate the Cartesian product of axis values.
- **An event's `properties` are silently not applied inside a burst.**
  `Engine.isSequencable` never reads them, so per-event values that differ do
  not stop batching. The batch runs as one merged event whose property set is
  empty, so **no** value is applied, not even the first event's. Nothing
  refuses and nothing logs. Measured on the demo machine (design/89 P3,
  2026-10-19, one run per arm): a 50-frame zero-interval burst carrying 50
  different `Camera`/`TestProperty1` values ran as one camera sequence with
  **0 of 50** `setProperty` calls in the CoreLog. Every frame's metadata kept
  the entry value, and so did the final value. The same events spaced so they
  do not batch applied **20 of 20** values in order. A per-frame value inside
  a burst exists only as a device-side property sequence on a config preset
  (design/89 fact 4), and it needs its values before the burst starts. Never
  carry a per-frame value in event `properties` on a path that can batch.
  MicroClaw does not do this today. A path that ever does must refuse at plan
  time, using contract 1's predicate.
- **A device that is not busy is not a device that arrived.** `wait_for_device`
  returning, or `device_busy` reading false, says nothing about whether an axis
  reached the position you asked for — a stage that has not started moving yet is
  also not busy. Block 56 (merged 2026-08-19) made the single-axis move tools poll
  until the **measured** position is within tolerance **of the target** and
  stable, or raise a typed `StageMoveError`; success carries `measured_um`, never
  the requested value. **It did not reach every Z-moving path**, which is a
  standing trap: `autofocus.py` was folded in later by design/54 block 54e
  (merged 2026-08-19), and `hooks.py`'s focus-recovery jog, the tile path's
  per-position Z and `_emit_go_to_position` still move with a bare
  `core.set_position`. Before adding a Z move, check which of these it is.
  **XY was the same story one axis-pair over, and block 64d (design/68, merged
  2026-08-31) closed it**: `settle_xy_move` gates each axis on a band derived
  from *its own* displacement, because a 200 µm X move alongside a held Y must
  not hand Y a 20 µm band — which is exactly what a `hypot` gate over the pair
  does. Three sites took it (`move_stage_xy`, `MicroscopeController.set_xy`, the
  tile path's per-position XY); hook typed actions have no XY route. Measured on
  M2: an ordinary 20 µm move settled in **0.984 s**, and `measured_um`
  `[55.7, 225.6]` was not `requested_um` `[55.5, 225.7]` — the whole point.
  **A disconnected axis refuses before dispatch**: the pre-read raises, and the
  refusal carries `start_um: null`, `requested_um: null` for a relative move
  (never a fabricated coordinate), both bands at the floor and
  `arrival_unverifiable: true`. `start_um: null` is the *correct* report there,
  not a defect — a scorer that faults it is wrong about the hardware.
  On the Nikon a successful move reported
  `last_device_status: "busy"` after 0.89 s and ~18 polls — the loop out-waited a
  device that was still moving, which is exactly the point. The defect this
  replaced was a **premature read-back**: one immediate read after
  `wait_for_device` returned the pre-move position, and a 22.85 µm miss was
  reported as a success. **Reviewed bounds are not proof that an asynchronous
  device achieved or settled at its target**, and neither is a busy flag.

- **An asynchronous *reading* settles no faster than an asynchronous move, and a
  hand-driven loop hides that behind its own latency.** Block 56 established that
  a device which is not busy has not necessarily arrived; design/56 found the
  same thing one level up, in the reading. A status property read immediately
  after the axis parks can still be reporting the previous plane — the model
  round trip in a hand-driven loop was donating a second of settling nobody had
  asked for, and collapsing that loop into one tool call took it away.
  **A device's internal rate is not its property's update rate**: the Nikon PFS
  samples at 200 Hz, and a zero dwell still misread the edge of its capture band,
  because the reading arrives through Micro-Manager's adapter on the adapter's
  cadence. Measured — dwell 0 read the band as two planes and refused it, dwell
  500 ms read three and converged. Do not infer a refresh period from an
  operation timeout (`FullFocusTimeoutMs` times a *search*, not a read), and do
  not validate a dwell against a fake you wrote to embody your own assumption.
  Where the reading only has to be right *somewhere* inside a band, a late read
  is harmless; where it decides the band's edges, it is not — design/56 §9d sets
  the default by which of those two the caller asked for.

- **A guard is only as reachable as the object it lives on.** design/52's
  refusal for a hardware-sequenced batch is a method on
  `UntrustedHookAdapter`, and block 55a (merged 2026-08-26) found that no
  coordinator is constructed when no hook is attached — so a `hook_action_plan`
  or hardware envelope passed without `hook_strategy` was discarded in silence
  and the run reported success. Four sites had used `hook_strategy` as a proxy
  for "does this run move hardware"; it is not that predicate. Before putting a
  refusal on a coordinator, hook, or adapter, ask which callers construct one —
  and refuse in the tool if any caller does not. The capability set is
  `HOOK_CAPABILITY_ARGS` in `tools.py`; **add a new capability there first**, or
  the parameterized refusal matrix generates no case for it and it is silently
  unguarded.

- **The saved-frame callback arrives inside `__exit__`, not during
  `acquire()`.** Every fake in this suite fires `image_saved_fn` while
  `acquire()` runs. Real pycro-manager does the opposite, in **one identical
  ordering across 43 acquisitions on two rigs and two cameras** (block 75a's
  gate, 2026-09-05, the demo machine's DemoCamera and M2's Andor):
  `construction → event submission → mark_finished → first frame accounted →
  planned-final frame accounted → teardown completion`. So **a one-frame
  acquisition is almost entirely `await_completion()`** — 96.7% of it on the
  demo machine (158.8 ms of 164.1 ms) and 99.1% on M2 (275.3 ms of 277.8 ms),
  the same call design/60 measured at **95 minutes** and the call block 60a's
  bound was written for. Two consequences. Frame accounting happens on the
  thread `await_completion` joins, so **a bound or a phase must never be gated
  on the saved-frame callback**: if the notification path is what failed,
  `frames_accounted` is 0 and any predicate over it never fires — which is the
  defect design/75's first draft shipped. And an estimate built from exposure
  and `min_start_time` models none of this: `plan.estimated_duration_s` for one
  50 ms frame is 0.05 s against a measured 0.45 s worst case, so a runtime
  ceiling derived from it is not a bound on anything the run actually spends
  its time doing.

- **`Acquisition` is a dispatching constructor, so you cannot subclass it.**
  `pycromanager.Acquisition` is `acq_constructor.Acquisition`, whose `__new__`
  ignores `cls` and returns a `JavaBackendAcquisition` or, under pymmcore, a
  `PythonBackendAcquisition`. `class X(Acquisition)` therefore compiles, answers
  every reasonable question about itself — `inspect.getsource(X.__exit__)`
  included — and **is never instantiated**: every call returns the backend
  object, with your `__init__` and `__exit__` unused and no error anywhere.
  Block 75b's first demo gate injected a teardown hang that way and lost both of
  its blocked limbs; the artifacts, not the verdict, gave it away — the arm whose
  `image_saved_fn` was supposed to be dropped had **accounted a frame**. To
  intercept an acquisition, build the real object and patch the **returned
  type's** method, where the lookup actually lands. And the fake that hides this
  is the obvious one: an ordinary subclassable stand-in. A fake of `Acquisition`
  must dispatch the way the real one does, or it is testing your assumption
  rather than the engine.

- **`min_start_time` is resolved against the *acquisition's* start, so one
  acquisition cannot give two fields their own clocks.** `multi_d_acquisition_events`
  stamps `min_start_time = time_index * time_interval_s`, and AcqEngJ measures
  that from when the acquisition began — not from when the field did. Under
  `order="ptcz"` with a nonzero interval, field B's deadlines (0, 2, 4 s) are all
  already past by the time B starts, and **B bursts**. There is no static offset
  that fixes it, because a field's real start time is not knowable in advance.
  Block 77b's answer is one acquisition *per position* whenever `interval_s > 0`;
  measured on the demo machine, field B began 0.601 s after field A's last frame
  and then held 2.03 / 2.002 s gaps, spans 4.061 s against 4.033 s. The catch-up
  problem exists **only** when `interval_s > 0`: at zero interval the engine emits
  no `min_start_time` at all, so a single dataset with a `position` axis is safe
  and keeps working with `build_stage_coordinate_mosaic`.

  The other half, also measured there: **real AcqEngJ executes a position-axis
  event list in the order `multi_d_acquisition_events` emitted it**, so
  `order="ptcz"` really does finish each field's movie. Every order test in the
  suite reads a fake's frame list; that had never been observed. And the engine's
  own default is `"tpcz"` — time outer — so any path that builds a combined
  position/time event list and forwards no `order` silently interleaves. That is
  the whole incident: the same tool call, with and without a hook, took two
  different execution paths and produced two different temporal sequences.

- **`acquire()` only submits.** It returns an `AcquisitionFuture`; completion is
  awaited in `Acquisition.__exit__` (`mark_finished()` then `await_completion()`).
  Anything that must happen after the last frame — restoration, a final
  read-back, an exit report — belongs **after the `with` block**, not after the
  `acquire()` call. Getting this wrong moves hardware while frames are still
  being taken.

  **And a cancel is `abort()` *then* `mark_finished()`.** `abort()` clears the
  event queue, terminator included, so `await_completion` joins an event thread
  blocked in `get()` forever. `__exit__` does `mark_finished()` for you.
  Calling `abort()` and `await_completion()` by hand does not. design/24's
  spike A_10 found this, and `tools.py` puts the `None` itself. design/93's
  probe forgot it, and three demo rounds read the hang as an engine finding.

- **And that `__exit__` can never return.** The other half of the same contract,
  found by design/60 after an operator's 100,000-frame dSTORM run: the block you
  were told to put restoration *after* is a blocking call into third-party code
  with no deadline. `await_completion`'s `finally` joins four threads
  unconditionally, two of which exit only on a `data_sink_finished` notification
  that a dead notification thread will never send. The `timeout=2500` constructor
  argument is not a completion timeout — it is pyjavaz's object-construction
  timeout. Measured: **95 minutes of "MicroClaw is working…", the last 28 with
  the camera already idle**, and the session ended by killing Micro-Manager. Run
  teardown on a daemon waiter that owns restoration and reservation closure, and
  bound the foreground's wait (block 60a, merged 2026-08-28).

  **Bound it on a signal, not on a clock, and never on an estimate built for a
  different shape.** `plan_events` counts exposure and `min_start_time` only, and
  says so. That is excellent for a hardware-sequenced burst — 5,000 s planned
  against 5,175 s real on M2 — and badly wrong for a position-dominated run,
  where a 1,000-position tile scan at 10 ms plans 10 s. A ceiling derived from it
  would have declared healthy overnight runs dead. The trigger is quiet time
  **self-calibrated from the run's own frames**, `max(900, 5 × largest observed
  gap)`, because a fixed window fails too when a hook runs a focus search between
  frames. A device that is not busy is not a device that arrived; an estimate
  that fits one shape is not a bound on another.

- **A typed exception is only as good as the handlers between it and its
  boundary.** Block 60a returned four defects in review and **not one** was found
  by a runner's own tests. All four were the same shape: a broad
  `except Exception` sitting between a supervised acquisition and `execute_tool`,
  eating the typed `AcquisitionUnterminated`. Two closed a reservation the
  teardown waiter still owned; one flattened the failure into a per-position
  error and **kept acquiring**, with the session refusal powerless because it
  lives at `execute_tool`, outside the loop. When you add a typed exception that
  must survive to a boundary, the question is not "did I raise it" but **"who
  catches `Exception` between here and there"** — and the answer is a
  parameterized test over the marker that defines the boundary, asserting the
  observable effect (no further `Acquisition` constructed, counted), not a test
  per site. Fifteen tests passed while three tools were broken, because every one
  drove a locally defined tool in a one-entry registry: a fixture that cannot
  reach the real tool's error handling is not coverage of it.

## Rules the updater block paid for

Generic, from design/58. The Windows layout details live in that document.

- **A cache computed against the previous install is not evidence about this
  one.** `last_success` was written by exactly one function, due once every 24
  hours, and nothing cleared it — so for a whole day after an update the state
  file still named the commit that had just become the running one, both readers
  handed it back, and staging it rebuilt the *other* slot at the same SHA.
  Measured on three machines: **both slots built at the same commit.** Same
  family as the two below — a device that is not busy is not a device that
  arrived; a marker's existence is not health. Whenever state records the result
  of comparing A to B, a change in B must invalidate it **at the transition**,
  not at the next scheduled recomputation. And a diagnostic nobody reads is the
  one an operator opens when things go wrong: it must not lie either.
- **A recovery path must survive the state that made recovery necessary.**
  Reinstalling is the documented way out of a broken update, and `install.bat`
  did not retract `pending-slot.txt` — so a slot staged but never restarted was
  activated on the very next launch and overwrote the `installed_commit` the
  installer had just written. The reinstall was discarded by exactly the
  leftovers it was run to clear. Ask what the failure leaves behind, then check
  the recovery against it.
- **Score a green gate from its artifacts, and audit the instrument as hard as
  the product.** design/58's offline gate passed every limb while scoring "the
  app started" on a new `launcher.log` line — which `updater-launcher.ps1`
  writes ten statements *before* `Start-Process`. It would have passed a
  launcher that logged its intent and spawned nothing: this document's own rule,
  reproduced inside the tool written to check it. Score startup on a marker the
  subject writes about itself, carrying that start's nonce. And derive a number
  the report does not state: the proof that the cache fix worked was not the
  banner clearing, it was `last_attempt` landing 24.5 hours before `next_check`
  was due.

- **Only the thing outside both slots may write the thing outside both slots.**
  When code can be replaced and rolled back, whatever selects *which* copy runs
  must be written by something that is never itself replaced. A staged copy that
  can rewrite its own launcher can strand the machine, and a rollback then lands
  on a launcher written by the version being rolled back.
- **A marker's existence is not health.** Proof that new code started is a
  freshly written marker carrying a nonce the supervisor generated *for this
  start*, after deleting any previous one. A file that is merely present proves
  the previous run, and a check that accepts it will report a dead version as
  healthy. The same shape as the engine contract above: *a device that is not
  busy is not a device that arrived*, and — measured on the demo machine — **an
  interpreter that exists is not an interpreter that runs**, because a
  trampoline whose target is gone is still a file. Test by executing, not by
  `exists()`.
- **The operator's shell is production state, and "session-scoped" is not a
  containment argument.** 58e's failure phase set
  `UV_INDEX_URL=https://127.0.0.1:1/unreachable` in the gate's own PowerShell
  session — never `setx`, which felt safe — but that session is the window the
  operator runs the whole gate from, so the next `install.bat` inherited it and
  failed three times with an error naming the URL and nothing else. Set a
  hostile variable for the **child process only** and remove it from the session
  the instant the child is spawned; clear a stale one on entry to every other
  phase. And where a tool's failure can be caused by an environment override,
  **have the tool name the variable**, not just quote the URL back.
- **A gate must not leave production state pointing into its own evidence
  folder.** Block 5b's gate redirected uv's Python install directory into a
  throwaway fixture; the environment recorded that path permanently and the demo
  machine's install broke three weeks later when the fixture was deleted.
  Nothing in the suite could have caught it. If a gate redirects an environment
  variable that something durable will write down, it has planted a delayed
  failure — and the gate should check the property afterwards.
- **A subprocess inherits stdin even when you capture its output, and no test
  can have a console.** `subprocess.run(capture_output=True)` redirects stdout
  and stderr only. The desktop launcher exports `MICROCLAW_FROM_SHORTCUT=1`, so
  a CLI the server spawns registers the `Press Enter to close this window...`
  handler and blocks **after** printing its answer — measured on the demo
  machine at 0.66 s with stdin closed and a hang with an inherited console,
  which made staging impossible on every desktop launch. Pass `stdin` explicitly
  for any tool you invoke, and never let a machine-readable mode register a
  pause. The suite cannot catch this: a test runner has no console to inherit,
  so the guard is asserted on the *argument*, deliberately.
- **A log line announcing an action is not the action.** 58e's gate waited for
  the launcher's new log entry and snapshotted immediately — but the launcher
  writes that line *before* it spawns the child, so the startup-health marker
  could not exist yet, and two rounds read the empty marker as a product
  failure. Wait for the thing itself, keyed to that attempt's own nonce.
  Relatedly: **once a gate activates a staged slot it is testing the other
  build**, so a phase that asserts on a feature of the code under test must
  return to it first — and a scorer must report NOT EXERCISED, never FAIL, on
  evidence that predates the field it reads.
- **An installer and an updater that build the same application must build it
  the same way.** `install.bat` installed `.[serve]`; `stage_inactive_slot`
  installed the bare source, so every staged slot lacked fastapi and uvicorn and
  the desktop icon — which runs nothing but `serve` — could not start after an
  update. Two independent spellings of "install this program" will diverge, and
  the one nobody watches is the one that runs unattended on a user's machine.
  **And prove the built thing starts before anything points at it**: the design
  had specified that smoke check from the beginning and the code never had it,
  so a slot that could not import its own web server was published as pending.
- **When you shell out to another version of your own program, its stdout is
  untrusted framing.** `classify_config_with_slot` runs the *candidate* slot's
  CLI — by definition code that predates whatever was just fixed — and demanded
  that its whole stdout be JSON. A version still registering the exit pause
  printed `Press Enter to close this window...` after its JSON, because
  `input()` writes its prompt before it reads, and the update was reported
  unbuildable. Closing the child's stdin had turned a hang into corrupted
  output. Parse the payload out of the stream; never require the stream to be
  the payload.
- **A record that some earlier attempt failed is not a record of this one.**
  58e's staging route skipped writing its error whenever a *cached* refusal
  matched the commit being staged, so after one legitimate refusal every later
  failure of that commit vanished — no error, no status, `staging` frozen on
  "running". Raise a typed exception for the case you mean to special-case; do
  not re-read shared state and infer it. The same shape bites gates: **clearing
  one of two poison keys is clearing neither**, and a phase that breaks state
  deliberately must put it back rather than leave it for the next phase.
- **When a gate fails twice for reasons its own artifacts cannot explain, stop
  running the gate and write a probe.** A gate is built to score a working
  mechanism, and every phase of one drags a full setup behind it; two rig trips
  went to a defect that a one-minute, state-free script found immediately
  (`design/58-block58e-spike.py`). Relatedly, **a setup step's cost is paid on
  every retry, and retries are the normal case** — 58e's `Prepare` was copying
  two Python environments to a network-redirected folder each time.
- **When a block inserts a step *before* an existing one, test the state it
  hands over.** 58c's first gate died because migration moved `env` to `env-a`
  and the next subroutine then asked `uv venv` to create `env-a`, which refuses
  an existing environment. Both subroutines were correct; their composition was
  not, and 26 structural tests over the same file all passed.

## Debugging checklist

Before proposing code changes to fix pytest failures, import errors, or
unexpected "unrecognised arguments" / plugin-loading errors, ask:

> "Have you reinstalled the package recently? (`pip install -e .`)"

A stale or broken editable install has caused confusing errors that looked
like conftest loading problems but were actually just a missing package.

## Micro-Manager ZMQ bridge (pyjavaz)

Never call `JavaClass("some.Class")` directly for **static** access. pyjavaz
caches every static-class shadow under one key (`"java.lang.Class"`), so the
first class wrapped in the process wins and later ones silently expose *its*
static methods — an order-dependent bug that passes in isolation and fails in a
full run (`AttributeError: 'java_lang_Class' object has no attribute '<method>'`).

Route all static `JavaClass` through `controller._new_static_java_class(port,
classpath)`, which evicts the colliding cache key first. `JavaObject`
(instances) is unaffected. See design/12 for the full trace.

A Java **array** is a third shape, and the drain that handles a collection does
not read it. `AutofocusMethod.getPropertyNames()` returns `String[]`, which
pyjavaz delivers as an ordinary `_JavaObjectShadow`: `_deserialize` routes a
non-primitive array through `unserialized-object`, `deserialize_array` converts
primitive arrays only, and `_JavaClassFactory.create` gives the shadow just the
methods and fields the server reported — for an array, `java.lang.Object`'s, and
none. So there is no `iterator()`, no `length`, no `__len__` and no
`__getitem__`, and `_drain_java_iterable` raises
`AttributeError: '[Ljava_lang_String;' object has no attribute 'iterator'`.
Read one through `java.lang.reflect.Array.getLength`/`get`, wrapped by
`_new_static_java_class`. **`java.util.Arrays.asList` does not work** — measured
on M2, `Incorrect arguments. Expected java.lang.Object[]`, because pyjavaz's
argument matching will not resolve a `String[]` shadow to the varargs
`Object[]`. This cost design/80 a rig trip, and it cost one because the probe's
four fakes all returned a *collection* for that call: written from our caller,
which is what `_drain_java_iterable` consumes, rather than from `bridge.py`.
`design/80-block80c-probe-selftest.py` holds an array-shaped fake written the
right way — reuse it rather than reaching for a `MagicMock`, which hands back
Python-friendly objects and hides both shapes. Both failures were reproduced
verbatim on the demo machine on 2026-09-07, so this is **n=2**, not one rig's
story.

**A value read over the bridge is locale-formatted text, and coercing it is a
machine-dependent crash.** The same OughtaFocus setting reads
`FFTLowerCutoff(%) = '2,5'` on the demo machine and `'2.5'` on M2 — one value,
two JVM locales. `float('2,5')` raises, so any coercion works on one machine and
dies on the other. Carry such values as opaque text end to end, and compare them
textually: block 80c's emitted envelope prints the recorded and live snapshots
and flags a difference, which correctly flags a locale change as a difference
rather than pretending to understand it.

Field access and method access use **different naming conventions** over the
bridge. A Java object's **public fields** keep their raw camelCase name —
`sp.numAxes`, NOT `sp.num_axes` (the snake_case version silently returns wrong
data / drops axes; it does not error). Static **methods**, by contrast, are
snake_cased — `create2_d`, `create1_d`. So: fields = camelCase, methods =
snake_case.

**An enum constant is not on a static shadow, and an enum value read back is
not its name.** A static shadow carries the class's static *methods* only, so
`Datastore$SaveMode`'s exposes `value_of` and `values` and no `ND_TIFF`; use
`value_of("ND_TIFF")`. An enum returned by a call is an object shadow whose
`str()` is Python's repr, **with a memory address that differs on every read**;
record or hash `.name()`. Both measured on the demo machine (design/88 88a,
2026-10-17). The first cost a full gate run that failed every MDA, and the
second would have made every preview token unique. Both survived the suite
because the fake had an `ND_TIFF` attribute and a friendly `__str__`.

**A Micro-Manager call can open a modal dialog on the thread serving the
bridge, and then every bridge call waits for a human.** `runAcquisitionWithSettings`
asks "Directory not found. Create it?" for any root it cannot write, and shows
modal errors for low disk (`usable < 1.25 × image bytes`) and a failed
`mkdirs`, returning a null datastore. It hung Micro-Manager twice in one day.
Create and check whatever MM would ask about *before* the call (design/88 E1).

**The same goes for a Studio call that waits on a display.** `Datastore.close()`
on an MDA datastore with its display open deadlocked MM 2.0.3's EDT
(`DefaultDatastore.close` → `DisplayController.requestToClose` →
`canCloseViewer` → `close`). The bridge stopped answering and MM had to be
restarted (design/93 93-P, 2026-12-12). Never close an MDA datastore over the
bridge. To know when it is written, poll the files after freeze. Treat any call
that ends in `updateGUIBlocking` or `invokeAndWait` as the same risk until a
probe has run it. `setAcquisitionSettings` has been run that way (design/93
93b): it restored the settings in four dialog/viewer states, n=1 each, and
`run_mda` now calls it after the engine reads idle.

**Never read `is_alive()` after a `Thread.join` that Ctrl-C can interrupt.** On
CPython 3.12 an interrupted `join` releases the live thread's state lock and
marks it stopped. 88a's supervisor returned mid-run because of it. Wait on an
`Event` the worker sets in its `finally` instead. Both acquisition
supervisors now do (design/90 90a): `_wait_acquisition_completion` waits on
the event and the pending-acquisition record carries it, never the `Thread`.
