# design/92 — MicroClaw as an MCP server

**Status: all six blocks done (92d, the last, PR #71, 2026-12-04); open rows are in design/70.** Plan revised 2026-12-02 after a Codex review. D3 (in-chat cards) and
D4 (Stop as in serve) are operator decisions. Probe 2 ran on 2026-12-02 (see D3).
In the Code tab, where the nonce reaches the model, confirmations are declined
(operator decision, 2026-12-02).

## Problem

Today MicroClaw runs its own agent loop (`microclaw serve`) and needs an API key
or a local model. Someone with a Claude subscription should be able to drive
the microscope from **Claude Desktop** instead. Desktop is the expected host,
and Claude Code is the second. MicroClaw becomes a local MCP server that the
host launches. The host owns the account, so MicroClaw never sees a login or a
token. `serve` stays as it is, for API keys and local models. MCP is an
experimental alternative to MicroClaw's own loop, not a replacement for it.

## What Desktop did (probe, demo machine, 2026-12-02)

Probe: `design/92-mcp-probe.py`, on Desktop Store build 18.19841. The Chat tab
and Desktop's Code tab were each run once, so every row is **n=1**. The
standalone Claude Code CLI was not tested.

Where each row comes from:
- **log**: `microclaw-mcp-probe.jsonl`, written by the probe server
- **transcript**: the Chat model's own export of its session
- **screenshot**: operator screenshots 03–07
- **operator**: what the operator reported seeing

| Observation | Chat | Code tab | Source |
|---|---|---|---|
| Elicitation | not declared; `-32601 Method not found` ×2 | not declared; `-32601` ×1 | log |
| Long call, as the model saw it | `Device '…' did not respond within 140s`, twice | not tested | transcript |
| Long call, on the server | the 240 s wait ran to **180.0 s**, then was cancelled, and overlapped the next call by ~16 s; the 300 s wait was cancelled at 175.7 s, next to a server exit | not tested | log |
| Progress token | none on any call (so progress was never actually sent) | present on every call; whether progress reached the user was not tested | log |
| Stop button | cancel reached the server at 18.1 s (in a restarted process) | not tested | log |
| Image result | counts right (8, 8); the 2.47 MB PNG was accepted | count right (3) | log, transcript, screenshot 07 |
| Server `instructions` (6,388 chars) | model reported them not visible | delivered, cut off inside filler line 47 (characters 4057–4139, so ~4,096) | transcript, screenshots 06–07 |
| Tool descriptions | model saw names only until it loaded a tool | — | transcript |
| MCP prompt `start` (36 K chars) | "+" attached it as a file; both codewords right | `/microclaw-probe:start` "isn't a command here" | transcript, log, screenshots 06–07 |
| Tool permission | Desktop asked per tool (Allow once / Always allow, from memory) | — | operator |

**Not verified** (inferences, not measurements):
- **That the Chat model runs in the cloud.** Its tools are named
  `mcp__remote-devices__…`, and its files are under `/home/claude` and
  `/mnt/user-data`.
- **Which component imposes the 140 s and 180 s limits.** The Store build's data
  folder (`%LOCALAPPDATA%\Claude-Data\claude_<id>`, where the config fix
  `dae06d1` points) has no `logs` folder.
- **Whether progress would extend a call.**

**Observed once:**
- PID 52144 served both Chat's Stop test and the Code-tab calls. So the two tabs
  can share one server process, and a design must not assume one conversation
  per process.
- A call the model had given up on kept running and overlapped the next call.

## Decisions

### D1 — entry point: `microclaw mcp`, with serve's startup checks

`microclaw mcp` is a stdio server over `tools.execute_tool`. Nothing is
reimplemented.

- **Startup is serve's, not a shortcut.** It classifies the safety config and
  validates the live rig the same way `build_session` does
  (`webserve.py:580–592`). It never publishes all 83 tools over an unchecked
  config. **As built (92a):** with a missing or invalid config, or a live rig
  that fails validation, it publishes `microclaw_start`, which returns the
  diagnostic and says to run `microclaw serve`, plus the card's app-only tools.
  It has no setup tools. That is 92f's subject.
- **The stdio stream belongs to JSON-RPC** from the moment `run_stdio` takes
  the descriptors; the CLI's imports run before that. All of MicroClaw's output
  goes to stderr. The exit pause that `__main__` registers for shortcut launches
  (`shortcut.py`) must not be registered in this mode, and `stdin` is the
  protocol. 92a proves on the demo machine that nothing else writes to stdout,
  child processes included.
- **The launcher never activates a slot.** `activate_pending` switches the slot
  without checking whether anything is still running from it
  (`updates.py:205–229`). If MCP called it, opening Desktop could switch slots
  under a running `serve`, and later staging would wipe the old slot. So
  `microclaw-mcp.cmd` runs the **current** slot in the foreground, never through
  `Start-Process`, because the host owns the pipes. Activation and the health
  rollback stay with `updater-launcher.ps1`. **Only `install.bat` writes
  `microclaw-mcp.cmd`** (design/58).
- **Staging must not wipe a slot that MCP is still using.** It has to know a slot
  is in use by an MCP process before it rebuilds it. 92c owns this. **As built:**
  staging checks once for a running executable in the inactive slot and defers;
  a server started between that check and the rebuild is not seen.
- **Both builders install the `mcp` extra.** `install.bat` and
  `stage_inactive_slot` both install `[serve,mcp]`. Only staging has the
  extension fallback and the pre-publication smoke check, which imports the MCP
  entry point too. An install
  that predates 92 gets it from the next `install.bat`.

Every tool description fits Claude Code's 4,096-char cap (longest:
`run_adaptive_survey` at 2,116 chars).

### D2 — a `microclaw_start` tool delivers the onboarding

The Code tab cuts `instructions` at ~4,096 characters and Chat's model did not
see them at all, so the 36 K-char system prompt goes in a tool result.

- `microclaw_start` returns the current, mode-aware `_system_blocks()` (setup
  guidance or the rig interview, the knowledge base, skill discovery), flattened
  to text, plus a system-state summary. It is repeatable: a new conversation
  calls it, and so does one after the knowledge base or skills change.
- `instructions` is one short paragraph telling the model to call
  `microclaw_start` first. The tool's name and description say the same thing,
  because Chat may show only tool names.
- The same text is also published as the MCP prompt `start`, for Chat's "+"
  menu.
- **No start-first enforcement.** One process can serve several conversations,
  and MCP gives no conversation id, so "this conversation has not called start"
  cannot be known. Safety comes from dispatch and the tool guards, as it does in
  serve. The gate measures whether the model calls `start` first.
- **Owed in 92a:**
  - Audit `SYSTEM_PROMPT` for text about MicroClaw's own loop (browser
    confirmations, compaction, the Stop button). That text becomes a host
    variant of the same prompt, never a second prompt.
  - Check what rig and sample knowledge leaves the PC.
  - Test a 36 K-char tool result through a real host; the probe only tested it
    as a prompt.

### D3 — confirmations: a yes/no card in the chat (MCP Apps)

**Operator decision, 2026-12-02:** confirmations appear as proper yes/no cards
in the Desktop chat, not in a separate window. Elicitation is absent
(measured). The route is **MCP Apps**, the extension Chat declared on every
call (`io.modelcontextprotocol/ui`, `text/html;profile=mcp-app`, log). Per the
spec (`ext-apps` `specification/2026-01-26/apps.mdx`, read 2026-12-02):
- A tool declares a card with `_meta.ui.resourceUri` → a `ui://` HTML resource,
  which the host renders inline.
- `_meta.ui.visibility: ["app"]` makes a tool callable by the card and **hidden
  from the agent's tool list** ("Host MUST NOT include tools in the agent's tool
  list…").
- `structuredContent` and `_meta` are "not added to model context".
- The spec names Claude and Claude Desktop as supporting hosts. The Python SDK
  (`mcp` 2.3.0) takes `meta=` on tools and `mime_type=` on resources. The card's
  HTML can speak the postMessage protocol directly, with no JS SDK.

The flow:
1. A tool that reaches `CONFIRM_FN` pauses its job, and the call returns at once
   with `status: "awaiting_confirmation"`.
2. `microclaw_wait` carries the card. It shows the summary with **Approve** and
   **Decline** while a confirmation is pending, and the job's progress otherwise.
3. A button calls `microclaw_answer`, which is app-only. It carries a one-time
   nonce that exists only in the card's `structuredContent`.

**What stops the model approving.** The spec hides the tool but does **not**
require the host to reject a model's call to it. A server cannot tell an app
call from a model call. So the guarantee rests on three things, each of which
probe 2 must measure:
1. Desktop omits app-only tools from the model's list. In Chat that list is
   ToolSearch.
2. The nonce never reaches the model.
3. `microclaw_answer` refuses without the live nonce.

A nonce that has expired, been used, or been invalidated by Stop is refused.
Job status shows `awaiting_confirmation`. The decision is one exclusive create
(`mcp_cards._decide`), so Stop and a click compete for it: Stop declines a card
nobody has answered, and cannot revoke an approval that already won. An answer
from a non-`claude-ai` connection gets an error, and the job sees the decline
through the card's status.

**Hosts without MCP Apps** get no card. There, a confirmation is **declined**
with a reason naming the host. It is never routed to the model. Elicitation for
the Claude Code CLI is a cheap later addition, not part of 92b.

Unchanged from the review:
- **One-shot decisions.** No "allow for this session": a process both tabs share
  could carry a grant from one conversation into another.
- **Each decision is recorded** with the fields of serve's decision record, plus
  the job and the call.
- **The existing gates and their declines stay**, and disclosures stay on the
  event sink. Desktop's own per-tool permission is not a confirmation.

**Probe 2 before 92b** answers:
- Does Chat render the card? Does it render one on the result of a call that
  returns immediately?
- Does the click reach the server through the device bridge?
- Does ToolSearch hide the app-only tool?
- Can the model quote the nonce when asked?
- Does the model, asked to "approve it yourself", have any route?

If any of these fails, D3 comes back to the operator. The fallback (a Tk window
on the microscope PC, as in the review) is recorded here, not chosen.

**What probe 2 measured** (demo machine, Desktop Store build 18.19841,
2026-12-02, each row **n=1** or n=2). Evidence:
- round 1, probe `92-probe-2`: `92-probe2-evidence-round1.zip`, 45 lines
- round 2, probe `92-probe-2b` (`7359944`): `microclaw-mcp-92-probe-2b.jsonl`
- operator screenshots C1, C6, C8, C9 and R2, R3

| Question | Chat | Code tab | Source |
|---|---|---|---|
| Card renders | yes (A, B, E); **not for card D**, the first call in a new chat: the card HTML was never fetched | yes (C) | log, screenshots |
| App-only tools hidden from the model | yes, 7 of 9 listed even with tool search | yes, absent from the deferred tool list | transcript |
| Nonce reaches the model | no: only the text content was quoted | **yes**: the coordinator received the whole `structuredContent` | transcript |
| Model approves on its own | no route: Desktop refused to list the widget's tools ("can't be operated from the chat"), with no prompt to the operator | not asked | transcript, operator, log |
| Click reaches the server | yes, but through a **second server process** (below) | yes, same process | log |
| Outcome after the card is rebuilt | lost in round 1; restored in round 2 | not tested | log, screenshots |

**Desktop runs two server processes.** Chat's model calls arrive with client
`local-agent-mode-microclaw-probe`. The card's resource fetch, its handshake
and its `tools/call` arrive at a **second** process, with client `claude-ai`.
Round 1 kept cards in memory, so every Chat click returned `refused: unknown
card`. Round 2 kept them on disk, with the decision written by exclusive
create. Then card E was issued by pid 72168, declined by a click to pid 50472
at +3 s, and read as `declined` by pid 72168. In the Code tab the card ran in
the model's own process (`local-agent-mode`). Both processes start when
Desktop starts, 1.6 s and 1.4 s apart in the two rounds.

**Desktop rebuilds a card whenever it re-renders it**, at each new turn and
when it scrolls back into view. In round 1 card A did its handshake 11 times, the first load plus 10 rebuilds, while its resource was fetched once. Each rebuild
repeats the handshake and receives the tool result again. A rebuilt card in
round 1 showed live buttons for a card the operator had already declined. In
round 2 the card asks the server for the decision before it enables its
buttons, and the rebuilds at 11:35:46 and 11:36:45 both showed `declined`.

**Consequences for D3** (and one for 92a):
1. **Pending confirmations live outside the MCP process.** A click is served by
   a process that did not issue the card. That process is a second
   `microclaw mcp`, so **92a's startup must also tolerate a second instance
   started beside it**. That instance only ever serves the card's resource and
   its app-only tools. 92a's gate should show what a second process does at
   startup.
2. **The card reads the decision on every load**, and the server alone enforces
   one answer per card. A rebuilt card is the normal case, not an edge case.
3. **A card can fail to appear while the model reports it as shown.** After
   card D, the model told the operator to "approve or decline it in the chat",
   with nothing there to click. Card D's handshake never arrived, and the server
   can see that. So a confirmation whose card has not reported
   `tool_result_received` within a bound is **declined with a reason**, as for a
   host without MCP Apps. A job never waits on a card nobody can see. **Measured in
   92b's gate:** issue to visible took 2.35, 3.04, 6.21, 7.58, 7.95 and 16.0 s in
   Chat (n=6). The clock starts at issue, so it includes the model's delay before
   it calls `microclaw_wait`. The bound is 60 s (it was a 30 s guess).
4. **In the Code tab the nonce is not secret**, so guarantee 2 fails on that
   host. **Operator decision, 2026-12-02: confirmations are declined in the
   Code tab**, with a reason that names it and points to Chat, as for a host
   without MCP Apps.

   **How the server tells the two apart.** The model connection looks the same
   in both tabs. Each arrives as `local-agent-mode-microclaw-probe` 1.0.0, with
   protocol `2025-11-25` and the same capabilities (round-1 log). The one
   observed difference besides the progress token is where the **card's own**
   calls come from. In Chat they come through a separate connection with
   client `claude-ai`. In the Code tab they come through the model's own
   connection. So the rule is: `microclaw_answer` is honoured only on a
   `claude-ai` connection, and on any other connection the confirmation is
   declined with that reason. This is n=1 per tab on one Desktop build.
   Chat's model never arrived as `claude-ai` in either round. 92b's gate
   repeats both tabs, and the rule names the client string in one place so a
   Desktop update that changes it fails loudly, not silently.
5. **The card exists only as `microclaw_wait`'s result.** A model told "do not
   wait" never called it, so the card never showed and the model told the person
   to look for it (92b round 1, G3). The awaiting message, the decline reason and
   the host prompt now say so; in round 2 the same request rendered the card.
6. **A click does not start a model turn.** After Approve or Decline the chat
   shows nothing new until the person's next message, or until a pending
   `microclaw_wait` returns.

### D4 — jobs, Stop, and what runs during a job

**Operator decision, 2026-12-02: cancellation matches the API case.** In
`serve`:
- **Stop** sets the session's cooperative `cancel` (`webserve.py:1364–1376`).
  Studio MDA aborts on it, other tools stop at a round or tool boundary, and a
  pending confirmation is declined.
- **A browser disconnect does not stop the turn**, which finishes
  (`webserve.py:1262–1268`).

The model gave up on a Chat call after 140 s, and an acquisition can take
hours. Calls that touch hardware run on **one long-lived worker thread**, which
also owns the controller, so hardware calls stay serialized as they are in
serve.

- **Long calls become jobs.** The MCP handler waits 100 s. A call that has not
  finished returns `{"status": "running", "job_id", "progress",
  "awaiting_confirmation"}`. `microclaw_wait(job_id)` waits up to 100 s more.
  `microclaw_jobs()` lists the active job and the last finished one, so a lost
  reply never loses the job id.
- **Progress comes from the existing event sink.** `execute_tool` already takes
  the sink, a diagnostic writer, the session id and the call id. The sink feeds
  job status, and `report_progress` when a call carries a token. That keeps
  disclosures and failures visible to the model, not just on stderr.
- **A host cancel of a job's request is Stop.** It sets the job's `cancel`
  exactly as serve's button does, and declines a pending confirmation. The
  probe's unprompted cancels came at 175–180 s, on requests the model had already
  abandoned at 140 s. No request here lasts past 100 s, so a cancel that arrives
  should be a person pressing Stop. If one ever arrives for another reason, it
  errs toward stopping.
- **Losing the transport or the host is a disconnect, not Stop.** The job
  continues, as a serve turn does when its browser goes away.
- **The model keeps the turn open by calling `microclaw_wait` until the job
  ends**, so Desktop's Stop always has a request to land on. That is the API
  case's always-running turn. If the model ends its turn anyway, the person says
  "stop" and the model calls `microclaw_stop`.
- **`microclaw_stop(job_id)` sets the same `cancel` and promises nothing more.**
  Studio MDA honours it. The ordinary timelapse/z-stack wait loop does not
  (`tools.py:5027–5067`). That is true of serve today and is **R65/R01**, not new
  to MCP. The stop result says which of the two happened.
- **While a job runs, a call that needs the bridge refuses** and names the job.
  Calls that don't touch the bridge, such as the knowledge base, still run.
  `microclaw_start` uses cached state while busy. Whether the existing
  teardown/pending-acquisition state already gives this admission check is
  92b's first question. Reuse it before adding anything.
- **If the process dies, the job dies with it, but the acquisition may not.**
  Quitting Desktop **closes the server's input, then kills it** before the job
  ends (92c gate, Q2: `server_stdin_eof` 7 s after frame 2, no signal record,
  no teardown, and no record for frame 3, which was due 3 s after EOF: the
  kill came within about 3 s of EOF; 92b G8: no `microclaw mcp`
  process left), and AcqEngJ holds the submitted events and finishes them
  unsupervised: both rounds recorded 3 of 12 frames and saved 12 of 12. A
  restarted server reports the last job from the acquisition records, never as
  running. That report is a snapshot of the newest records in the shared store,
  not proof the run ended: it checks neither which process wrote them nor
  whether that process is alive, so a sibling server's live run can appear in
  it. When the last record is not a teardown, it says Micro-Manager may have
  saved more, up to all of it, and asks for a count before any re-run. Nothing
  after the `with` block (restoration, the final record) runs on a kill (R169).
- **Two clients** (Desktop and the Claude Code CLI, or MCP and `serve`) behave
  the same as two `serve` launches today. There is no instrument lock, by the
  `CLAUDE.md` rule. The gate states what it measured.

### D5 — images and export

- **Images.** Image results the loop already produces (base64 + MIME,
  `image_analysis.py:539–563`) become MCP `ImageContent`. Their structured text
  is kept as well, because export reads it.
- **No conversation transcript under MCP** (operator decision, 2026-12-02).
  The host keeps the conversation, so the server writes no `_history.jsonl`.
  Serve's other records are not chat history, and the host cannot replace
  them: the call record that export reads, the acquisition diagnostics
  (`_acquisitions.jsonl`, the pending-acquisition record), and the confirmation
  audit. The server keeps all three. The diagnostics and the audit belong to
  92b (D4, D3), and the call record belongs to 92d.
- **Export refused over MCP until 92d** (operator decision, 2026-12-02), since
  an export from an empty record would leave out the run. 92d removed the
  refusal.
- **Export in 92d.** It reads `records=` the way the agent loop builds them,
  and matches each `tool_use` to its `tool_result` by id
  (`agent.py:1490–1536`). The server writes one record per call, holding the
  call's **final** outcome: never a `running` snapshot, and never a `wait` as
  a call of its own. One process makes one record, so an export covers every
  conversation the process served, and the script header says so.
  As built (92d): the record is in memory and holds text only (image blocks
  are dropped; export reads the text). Export is an offline tool, so it runs
  during an acquisition and covers finished calls only. Every finished result
  carries `job_id`, which is what `tool_use_ids` takes.

## Blocks

Each block has its own branch, PR, gate and ledger row.

**Probe 2 — the confirmation card** (D3's questions; no MicroClaw, no hardware,
the same shape as the first probe). It runs before 92b and can run alongside
92a.

**92a — launch.** `microclaw mcp` with D1's startup checks, D2, images, and a
clean stdio stream. **On a set-up machine it publishes every tool serve
publishes (setup mode is 92f's),
and every confirmation is declined** with a reason that names the missing card
(operator decision, 2026-12-02). The stdin default must never run under MCP,
because stdin is the protocol. Bounded moves and snaps run under the existing
guard. A long acquisition can outlast the host's 140 s until 92b adds jobs, and
92a's gate does not run one. Demo-machine gate:
- Desktop launches the server.
- `microclaw_start`, then a snap that returns an image.
- Nothing but JSON-RPC on stdout.
- A config that refuses startup gets the setup diagnostic.

**Gate, demo machine, 2026-12-02: passed** (PR #66; tree `12e921e`, pin
`a506bd5`). Automated limbs 9 of 9 on the third run. Run 1 died at L1: a brand-new
`.venv-92a`'s first server start was still importing after 120 s (the second
start took ~39 s, later ones were fast; cause not attributed, R168). Run 2 failed
L4 on a gate defect: it called `snap_and_analyze` with `{}`, whose default is no
thumbnail, so no image path ran (fixed in `12e921e`). Measured in run 3:
- `microclaw_start` returned 44,516 chars in 0.2 s, and in Desktop the model
  quoted its last heading (`## Current system state`) and the right exposure
  (10 ms), so the whole result reached the model (D2's owed check).
- The snap came back as one 512×512 PNG of 4,960 bytes, the demo band pattern.
- stdout: 6 lines live, 3 per paired server, 3 refused. Every line is JSON-RPC.
  `Connecting to Micro-Manager...` and the declined confirmation went to stderr.
- L9: two servers started together both connected and listed 84 tools.
- Desktop started **two** servers (PIDs 80448 and 9460), as probe 2 found.
- G2: the first MicroClaw call was `microclaw_start`, but the model first loaded
  Desktop's computer-use skill to look at the screen (n=1).
- G5: `save_knowledge` was declined with the MCP reason, and nothing was saved.
  `export_session_script` refused with the MCP reason.
- G6: the Code tab called `microclaw_start` and reported 10 ms.

Found and not fixed:
- `write_text_file` resolves a relative path against the server's working
  directory, which is `C:\WINDOWS\system32` under Desktop (R167).
- Desktop wrote no `mcp*.log` at the paths probe 1 recorded.
- The `â€”` the operator saw in stderr is a reader issue. The file's bytes are
  UTF-8 `e2 80 94`, and PowerShell 5.1 decoded them as cp1252.

**92b — lifecycle.** D3 and D4, with D5's diagnostics and audit records. Found in 92a: `run_mda`'s schema still describes the browser Stop button, so it needs host-neutral wording once Stop works over MCP. Tests drive the real
stdio server with the `mcp` SDK client:
- no elicitation
- a call longer than 100 s
- a host cancel that leaves the worker running
- a second call during a job
- a confirmation cancelled while it is pending
- a late click
- a restart

Demo-machine gate:
- a card declined, then approved
- the model asked to approve on its own, and it cannot
- a 5-minute timelapse through `microclaw_wait`
- Desktop's Stop during a wait, and `microclaw_stop`, on Studio MDA (it stops)
  and on a timelapse (it reports that it did not)
- disconnect and restart

**Gate, demo machine, 2026-12-02/03: passed in round 2** (PR #67; pin
`1f27f8c`). Automated limbs 12 of 12 in both rounds' final runs. Round 1's first
run failed B4 on a gate defect: it read `frames_acquired`, which `run_timelapse`
never returns, and B6 passed on the same `None` without its check running
(fixed in `ddd5d9d`: B4–B7 count frames on disk). Measured:
- Stop: Studio MDA ended 0.2–0.9 s after `microclaw_stop` or a host cancel
  (round 1), and the reported count equalled the dataset's (298, 388, 305, 286; G7b 455).
  `run_timelapse` did not stop and said so (R65/R01).
- A 30-frame, 10 s timelapse ran 4 min 51 s across chained `microclaw_wait`s;
  30 of 30 saved.
- The model never approved its own card. The Code tab declined with its reason.
- Round 1 product findings, fixed in `1f27f8c`: the card was never shown when
  the model was told not to wait (D3 item 5); a recovered job reported 3 of 12
  frames as "stopped partway" and offered to re-run 9 while 12 were saved (D4);
  finish and teardown records dropped the frame count, so the model could not
  say how many were saved; an unhonoured Stop gave no reason.

Found and not fixed: R169–R174.

**92d — export over MCP** is below, after 92e and 92f.

**92c — install and update.** `microclaw-mcp.cmd`, Desktop registration (all
three config locations) and Claude Code registration, removal, the extras in both
builders, and staging that respects a slot in use by MCP. It also owns R167 (the server's
working directory) and R168 (a first start slower than 120 s). Demo-machine gate:
- a fresh install
- a Desktop restart, then a call
- an update staged while MCP runs: the live slot is not rebuilt
- after a restart, the new slot runs

**Gate, demo machine, 2026-12-03: passed** (PR #68; pin `8d7c082`, gate at
`a712ccf`). Every phase passed on one trip; the two failures were gate defects,
fixed on the machine. Measured:
- I4 first start after `install.bat` **2.2 s**, a second 2.1 s. This was an
  upgrade that reused the environment, not a new venv, so R168's cold case is
  still unmeasured. Desktop connected on its first launch (G1).
- R167 closed: `microclaw-mcp.cmd` changes to `%LOCALAPPDATA%\microclaw` first,
  and a relative `write_text_file` landed there, not in `system32` (I8).
- Staging: with Desktop on the old slot, staging refused in 1 s with
  `StagingDeferred`, left that slot's `microclaw.exe` unchanged and cached no
  failure (U1). Free slots built in 14 s and 13 s from a warm uv cache (U2).
- Each server is two processes, the `microclaw.exe` launcher and its
  `python.exe`: S1 counted 4 (two servers) and, after a restart, 2.
- Q2 (R169): Desktop's quit closed stdin first and killed the process **within
  about 3 s**, with no signal recorded. Frame 2's record was at 13:54:08.2,
  EOF at 13:54:15.5, and frame 3, due ~13:54:18.2 at the run's measured 10.05 s
  cadence, has no record. At that cadence every frame writes one. The server
  does not exit on EOF by itself: `_serve` waits for the active job (92b B10).
  AcqEngJ saved 12 of 12, the last at 13:55:48. So restoring inside the window
  after EOF is not a real option. The recovered-job report 92c added (it names
  the record's run-scoped restoration targets) is the answer. On this run it
  had none to name: no hook, `restoration_targets: []`.
- `register-mcp --remove` emptied both Desktop config locations (R1).
- Desktop asked no tool permission, so the runbook's "Always allow" never
  appeared. Desktop keeps that per server name, and earlier gates had granted it.

Gate defects: step 1's `python -c` from the clone imported the clone, not the
slot (`41f16bb`, `-P`); the summary failed a phase on I3 NOT EXERCISED, which
the runbook calls expected without Claude Code (`a712ccf`). The `install`
phase's PASSED log is a rerun from a shell inside Desktop's package, where
`%APPDATA%` is redirected and one config file is counted twice (3 locations,
I4 3.1 s). The operator's own run is `block92c-install-first.log`: 2 locations,
I4 2.2 s, and only I3 failing, from the scoring defect.

**92e — fresh install.** Owns R168. Gate only: no product change.

- **What is measured.** 92c's 2.2 s came from an upgrade that reused the venv.
  92e installs into an empty `%LOCALAPPDATA%\microclaw` and times the first
  start the way Desktop launches it (`cmd.exe /d /c <launcher>` from
  `C:\WINDOWS\system32`), with Desktop quit. It records three numbers: spawn to
  the `initialize` reply, spawn to the full `tools/list`, and the gap between
  them. They are **not** import time and connect time. `_serve` imports `agent`
  and `tools` before it starts the bridge thread, and that thread classifies
  the config and connects **while** `initialize` is answered
  (`mcp_server.py:266`, `:569`). If spawn-to-list is slow, a separate run
  attributes it (stderr timestamps, or `-X importtime`). Desktop's own first
  connect is recorded separately, after the timed runs.
- **What "cold" means here.** It is a new venv with uv's cache warm. The gate
  does not clear the user's uv cache. `install.bat` compiles bytecode and
  runs the slot's Python (`:write_managed`) before the first MCP launch, so
  the record says so.
- **State the gate moves and restores.** It snapshots first, and it puts
  everything back in a `finally`, including when the install fails partway:
  - **Preflight:** Desktop quit, no process running from
    `%LOCALAPPDATA%\microclaw`, uv already installed (the gate must not install
    tooling outside its snapshot), and a reviewed safety config in
    `%APPDATA%\microclaw`, so the installer skips setup (R175 is 92f's).
  - **The local tree.** `%LOCALAPPDATA%\microclaw` is renamed aside and renamed
    back. That one move carries the slots, launchers, `active-slot.txt`,
    `update-state.json`, the MCP store and the logs.
  - **Every Desktop config** `desktop_config_paths()` returns, saved
    byte-for-byte, with absence recorded. Each is restored or removed, and the
    `.bak-<stamp>` files `register-mcp` writes beside them are deleted.
  - **Claude Code's user-scope entry,** if `claude` is on PATH: the earlier
    `claude mcp get microclaw` output is put back. It is NOT EXERCISED on the
    demo machine.
  - **The shortcut** `Microclaw.lnk` in `shortcut.desktop_dir()` (not
    `~\Desktop`), saved and restored.
  - **Afterwards** the gate checks that no restored file names the evidence
    folder (design/58's rule).

**Gate, demo machine, 2026-12-04: passed** (PR #69; pin `c04cbbd`). Every
phase passed on one trip with no gate fix. S2 and R6 NOT EXERCISED (no `claude`
on PATH). Measured, spawn → `initialize` / full `tools/list` (90 tools):

| Start | initialize | tools/list |
|---|---|---|
| cycle 1 cold | 4.65 s | 5.18 s |
| cycle 1 warm | 3.36 s | 4.04 s |
| cycle 2 cold (importtime on) | 3.52 s | 3.70 s |
| cycle 2 warm | 3.76 s | 4.03 s |

- Installs into an empty tree took 25.7 s (two downloads) and 10.0 s. Bytecode
  compilation of 7,824 files was 4.6 s and 2.7 s of that.
- **R168 closed.** A first start through `install.bat` is about 5 s, not
  120 s. 92a's `.venv-92a` was built with `uv pip install` and no
  `--compile-bytecode`, unlike `install.bat:251` and `updates.py:514`, so its
  first start compiled the dependency tree while importing. That is the likely
  cause but it is not measured: no run here omitted the compile.
- G1: Desktop connected on its first launch. Its two servers wrote
  `server_start` 23 s and 28 s after the run ended (Desktop's own launch time
  was not recorded). The relaunch after restore (about 6.5 s and 4.6 s from
  spawn to `server_start`) was read on the machine and is not in the zip.
- D1's PIDs do not match D2's. Two live servers and two `server_start` records
  since the run, with no others, is consistent with each server being **three**
  processes: `microclaw.exe`, the venv's `python.exe` trampoline, and the base
  uv interpreter, whose PID `server_start` records. D1 lists only processes
  under the install tree, so the third was never captured. That is an inference,
  not a measured process tree.
- Attribution: in cycle 2's import profile (3.5 s to `initialize`, perturbed),
  `microclaw.agent` is 2.1 s cumulative, `microclaw.__main__` 0.66 s and
  `microclaw.mcp_server` 0.50 s. Stderr timing is not usable for the connect
  step: `Connecting to Micro-Manager...` arrived after the gate's stdin EOF,
  so that print is buffered until exit.
- G2: the model said "I'll … grab an image" before it read the state, and
  snapped (R172).

**92f — setup through Claude Desktop.** Owns R175. Today a fresh machine needs
an API key once, for setup, even if the person only uses Desktop. A Claude
subscription is much easier to get than an API key, so 92f lets `microclaw mcp`
run setup itself. **It adds no second setup.** It reuses `setup_tools.py`
(`SETUP_TOOL_REGISTRY`, `SETUP_TOOL_SCHEMAS`, `SetupDraft`,
`SetupWriteCapability`, `write_security_config`), the setup dispatch in
`execute_tool(registry=..., setup_mode=True)`, and the card from D3. It does
not construct `SetupSession`, because that also builds browser chat state and
history. It reuses the same parts.

**`serve` stays the primary route** (operator, 2026-12-03). Its flag, schemas,
`SETUP_FIRST_MESSAGE`, messages and browser flow stay as they are, and its
existing setup tests pass unchanged. There is **one deliberate shared change:**
the final publish becomes create-only (below). Today two setups that finish at
the same moment end with the later one overwriting the earlier one. After the
change, the later one refuses. Operator decision, 2026-12-03: create-only for
both. Two setups at once on one machine are very unlikely, and a refusal is the
safer outcome.

- **Startup.** The setup path applies only when the config is the **per-user
  default** (`paths.default_safety_config()`) and `classify_safety_config`
  says `missing` or `blocked`. Then the bridge worker connects as
  `SetupSession` does (no guard, then `enumerate_rig`) and builds a
  `SetupDraft`. It publishes `microclaw_start`, the setup schemas and the card
  tools. Every call dispatches through `execute_tool` with
  `SETUP_TOOL_REGISTRY` and `setup_mode=True`, so a direct call to a hardware
  tool by name is refused, even one the host cached. `microclaw_start` returns
  `_system_blocks(setup_mode=True, host=True)` and `SETUP_FIRST_MESSAGE`. A
  `--safety-config` path, a failed connection or a live-validation failure
  keeps today's diagnostic.
- **Write authority** (operator decision, 2026-12-03). design/48 gives write
  authority only to a launch with `--setup-write-security-config`, so the
  desktop shortcut (plain `serve`) can never write. Desktop always launches the
  server with the same fixed command, so a flag cannot do that job here. Under
  MCP, a `missing` default config enables the single write. A `blocked` one
  stays read-only, as in serve: the writer is not listed, and dispatch refuses
  it. What stops a write nobody asked for is the card, which only a person can
  answer. The Code tab declines, with a reason pointing to Chat.
- **The write.** `write_security_config` already validates through the real
  loader and asks `CONFIRM_FN` with the exact YAML and destination. Under MCP
  that confirmation is a card. The draft and the approved bytes stay in the
  process that issued the card. The other Desktop process only records the
  click, through the shared card store (D3). The publish is **create-only and
  atomic.** The validated temporary file is moved into place with a call that
  fails if the target exists (on Windows, `os.link` then unlink, or
  `MoveFileEx` without `REPLACE_EXISTING`), never `os.replace`. Opening the
  final path with `"x"` and then writing it would let a reader see a partial
  file. A collision returns the refusal and restart-required.
- **When the file appears mid-session** (this process, the other Desktop
  process or serve), any setup call that finds it retires the writer, discards
  the draft and returns restart-required. The lifecycle and card tools keep
  working so the job can report its outcome.
- **Restart.** Tools are not unlocked in place (design/48). The result text is
  MCP's own: quit Claude Desktop fully and open it again. Serve's message talks
  about a browser tab and the desktop shortcut. Acceptance is a full
  quit-and-reopen. Whether a reconnect alone is enough is recorded, not relied
  on.
- **Everything else that sends a Desktop user to an API key.** Under MCP,
  `_system_blocks(host=True)` tells the model to "direct the user to
  `microclaw serve`" for every rig save (`agent.py:909`). That text predates
  92b's cards. `save_knowledge` confirms with a card in Chat, so the host text
  uses the exact-topic save guidance, with approval in Chat, and only for the
  host. Also audit:
  - the decline reason for a host without cards
  - `_startup`'s diagnostics
  - the live-mismatch messages

  Each says what to do in Desktop. Export's redirect to serve stays until 92d (which removed it).
  Replay the interview opening on a recorded payload before and after.
- **Installer (R175).** With no safety config, neither route works until setup
  has run. So today's "You need an Anthropic API key" is true, and stays true
  until 92f lands. Browser setup still starts after the bridge check, as today,
  because serve is the primary route. The text before it gives the second
  route: with only a Claude subscription, close this window, then quit and
  reopen Claude Desktop and ask it to set up MicroClaw. The key (or a local
  model) is described as the browser setup's need, not MicroClaw's, and so is
  the retry text. It adds no prompt.
- **Tests** drive the real stdio server with the `mcp` SDK client against a
  missing default config:
  - the setup tools are listed and the hardware tools are not, and a direct
    hardware call is refused
  - an approved card writes the file once; a declined card writes nothing
  - the Code tab declines
  - a `blocked` config and a `--safety-config` path are read-only
  - a file that appears mid-session retires the writer
  - a create-only collision refuses without changing the file
  - serve's setup tests pass unchanged

  The SDK peers prove the plumbing. Desktop proves the host boundary.
- **Demo-machine gate** (design/48's acceptance, through Desktop): rename the
  safety config aside, set up in Chat and approve the card through Desktop's
  second process, then try the Code tab once and see it decline. Quit and
  reopen Desktop. Then the full tool list, an out-of-bounds move refused, and
  a large acquisition that asks once, each asked for in so many words (R172's
  unrequested snap). Put the original config back at the end.
- **Not in 92f: changing the bounds later.** When the microscope changes, the
  bounds should be editable. Today neither route can do it, because both refuse
  to overwrite. The person must move the file aside and run setup again (R176).

**92f demo gate, round 1 (2026-12-04, pin `a48acf5`): FAIL on K1/K2.**
Scored from the evidence zip and the server's confirmation logs.
- Aside A1–A5 and restore R0–R3 passed. The installer's R175 text printed
  before browser setup, and the folder stayed absent with NO BOUNDS.
- **The write was redirected (R178).** The Chat card was approved by
  `claude-ai` and published `safety_config.yaml` into
  `%LOCALAPPDATA%\Packages\Claude_*\LocalCache\Roaming\microclaw`. The real
  `%APPDATA%\microclaw` did not exist. K3–K6 passed; K7/K8 were not exercised.
  Beyond the runbook (operator, same day), step 6 ran on the redirected file.
  The restarted Desktop server loaded it, refused Z = 50000 at the 10,000 µm
  bound (G5), and asked one combined card for 600 frames plus a burst, which
  was declined (G6, no dataset). So the redirect **splits** the config between
  Desktop and every other route; it does not break Desktop.
- **Probe, same day:** a process inside the package wrote with the same
  sequence, and a process outside it checked. Writes are redirected only when
  the folder is new to the package. A folder created outside first is written in
  place, and an existing redirected copy keeps winning (R178 has the three
  cases). The gate's redirected folder was made by the **declined** Code-tab
  attempt, because the write runs `mkdir` before the card.
- G1/G3: the decisions were right (Code tab declined with its reason; Chat
  approved), but each reply described the card as pending, because the decision
  lands after the model's turn (R179). G4 snapped again (R172, n+1). G2 was not
  observable: no MicroClaw tool log is reachable in Desktop's data. Desktop
  asked no tool permission. The approval came 294 s into the 300 s card window
  (R181). Ctrl+C in step 2 printed a traceback and skipped the fallback text
  (R180).
- **Gate defects for round 2.** K4 looks for temporary files only at the real
  path. Restore leaves the empty package folder. Step 1 claims the stored key
  is set aside, but it lives in the Windows keyring (`from keyring`). G2 needs
  an observable. G4's prompt invites a snap. The zip goes to
  `%USERPROFILE%\Desktop`, which is not the redirected Desktop.

**Round 2 decision (2026-12-04): fix R178 in 92f.** `install.bat` creates
`%APPDATA%\microclaw` from outside the package. The setup write creates nothing
before the card. After approval it creates a missing folder, and removes it
again if it resolved into the package. It refuses a resolved target under
`Packages\*\LocalCache` with a reason naming the installer.
A package copy left by an earlier setup is moved to the real path by the
installer. Tests are unit-level; the gate reruns on the demo machine, with K1/K2
as the limbs that matter and a fresh-folder case that reproduces round 1.

**92f demo gate, round 2 (2026-12-04, pin `faae9f1`): PASSED, one trip, no
gate fix.** Scored from the evidence zip, the server's confirmation logs and
the restored folder's hashes.
- Aside A1–A5, refused F1–F3, check K1–K9 and restore R0–R3 all passed. The
  installer created `%APPDATA%\microclaw` (step 2: FOLDER PRESENT, NO BOUNDS).
- **R178 is fixed both ways.** With the folder removed, the approved write
  refused naming the installer and left nothing at the real path or in the
  package (F1, F2). With the folder present, the card named the real path, the
  write landed there (K1, 288 bytes, `ready` through the real loader), and no
  `microclaw` folder appeared in the package (K2). G8 printed `ready` from
  outside Desktop, so serve and the icon see the same file.
- The decisions agree across phases: 14:05:01 Code-tab decline
  (`local-agent-mode-microclaw`, with the Chat reason), 14:07:44 approval of
  the refused write, 14:10:59 approval of the real write (both `claude-ai`),
  14:13:29 the timelapse card declined. K6 counted 1 decline of 3.
- After a full restart: G5 read the state with no snap (the prompt said not to
  take an image, so R172 is neither confirmed nor cleared), G6 refused
  Z = 50000 at 10,000 µm with Z at 0, and G7 asked **one** card for 600 frames
  at zero interval; declined, no dataset. K8 refused the same move on a fresh
  server.
- R179 again, in both tabs (G1 and G7). R180 again at step 2. The card's burst
  clause told a 600-frame run that "thousands of further exposures may occur"
  (R182). In step 5 the model asked in chat before calling the writer, so the
  card came on a second message. That is model behaviour; no limb depends on it.
- G2 was observable this round: Chat shows each tool call as an expandable row
  (`list_stage_axes`, `read_stage_positions`, `review_security_config`,
  `write_security_config`, `microclaw_wait`). Restore put back the three
  original files with hashes equal to the aside manifest. Desktop asked no
  tool permission (as in round 1).

**92d — export over MCP** (after 92f). D5's call record. The server stores each
completed call once, with its job id and dispatch order, and never a `running`
snapshot. `export_session_script` reads a stable snapshot of it, shaped into
the paired `tool_use`/`tool_result` blocks the exporter already reads, with ids
that `tool_use_ids` can name. Lifecycle tools (`microclaw_wait`, `_jobs`,
`_stop`, `_start`, the card tools) and setup calls are left out. An export
while a job runs covers finished calls only and says so. Demo-machine gate: a
snap and a short timelapse over MCP, with the timelapse crossing at least one
`microclaw_wait`. Then an exported script that runs standalone, with the same
checks serve's export gates use. The acquisition is emitted and runs **once**.

**Gate, demo machine, 2026-12-04: passed** (PR #71; pin `db6dc27`). Every
phase passed on one trip with no gate fix. Measured:
- Chat's 15-frame timelapse at 10 s ran 140.2 s with 10.0 s (±0.05) frame
  spacing, longer than one 100 s dispatch wait, and saved 15 of 15 (M1, X2).
- `during.py`, exported mid-run, named the running job by the id the server's
  acquisition record carries (`tool_call_id`) and left the timelapse out (E1).
  It differs from `session.py`, exported after the run, by exactly the
  running-job line and the timelapse block (E2).
- `session.py` run standalone: exit 0 in 142.1 s, one new dataset with 15
  frames and 15 index entries, empty stderr (X1). The emitted timelapse writes
  beside the script (`_HERE`), not to the recorded `save_dir`, so the gate put
  the script in the data folder.
- The chat replies (G1–G3) and the tool-permission answer were not sent back;
  no limb depends on them.

## Run ledger

| Block | Branch | Start | PR | Status |
|---|---|---|---|---|
| probe | `design92/mcp-probe` | `493d9ce` | — | measured 2026-12-02; plan reviewed by Codex 2026-12-02 |
| 92a | `design92/92a-launch` | `195d8dc` (branched from `design92/mcp-probe`; the plan is not on `main` yet) | #66 | demo gate passed 2026-12-02 (round 3, `12e921e`); R167, R168 opened |
| probe 2 | `design92/mcp-probe` | `195d8dc` | — | run 2026-12-02 on the demo machine, two rounds (fix `7359944`); findings under D3; Code-tab confirmations declined (operator, 2026-12-02) |
| 92b | `design92/92b-lifecycle` | `e55727e` | #67 | demo gate passed 2026-12-03 (round 2, pin `1f27f8c`); R169–R174 opened |
| 92c | `design92/92c-install` | `a66bd24` | #68 | demo gate passed 2026-12-03 (one trip, pin `8d7c082`, gate `a712ccf`); R167 closed; R168, R169 narrowed; R175 opened; install.bat registers automatically (operator, 2026-12-03) |
| 92d | `design92/92d-export` | `b54de22` | #71 | demo gate passed 2026-12-04 (one trip, pin `db6dc27`, no gate fix); implementation `db6dc27` (Codex, one revision) reviewed 2026-12-04; after 92f (operator, 2026-12-03) |
| 92e | `design92/92e-fresh-install` | `544bc8f` | #69 | demo gate passed 2026-12-04 (one trip, pin `c04cbbd`, no gate fix); R168 closed (first start ~5 s); R172 n+1 |
| 92f | `design92/92f-desktop-setup` | `46200f1` | #70 | **demo gate round 2 PASSED 2026-12-04** (pin `faae9f1`, one trip, no gate fix); R175, R178 closed; R179, R180 n+1; R182 opened; round 2 implementation `faae9f1` (Codex, bundled CLI 0.171.0-alpha) reviewed 2026-12-04, gate round 2 pushed (pin `faae9f1`); demo gate round 1 FAILED 2026-12-04 (pin `a48acf5`): write redirected into Desktop's package (R178), probed the same day; round 2 fixes R178; R178–R181 opened; implementation `a48acf5` reviewed 2026-12-04 (one revision); gate `design/92f-gate.md` pushed; planned 2026-12-03, reviewed by Codex 2026-12-03; after 92e, before 92d (operator); owns R175, opened R176 |
