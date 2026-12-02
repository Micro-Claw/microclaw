# design/92 — MicroClaw as an MCP server

**Status: plan, 2026-12-02.** Decisions D3 and D4 change how a person is asked
and how a run is stopped, so they need operator agreement before 92a starts.

## Problem

Today MicroClaw runs its own agent loop (`microclaw serve`) and needs an API key
or a local model. Someone with a Claude subscription should be able to drive
the microscope from **Claude Desktop** instead. Desktop is the expected host,
and Claude Code is the second. MicroClaw becomes a local MCP server that
the host launches. The host owns the account, so MicroClaw never sees a login
or a token. `serve` stays as it is, for API keys and local models. MCP is an
experimental alternative to MicroClaw's own loop, not a replacement for it.

## What Desktop does (probe, demo machine, 2026-12-02)

`design/92-mcp-probe.py`, Desktop Store build 18.19841. The Chat tab and the Code
tab were each run once (n=1). Scored from `microclaw-mcp-probe.jsonl`: the image
counts and codewords in the replies match the log.

| Need | Chat | Code tab |
|---|---|---|
| Elicitation (a question to the person, not the model) | **absent**: not declared; `-32601 Method not found` ×2 | **absent**, same |
| Long call | model gives up at **140 s**; server work cancelled at **180.0 s** | not measured |
| Progress token | **never sent** | sent on every call |
| Stop button | `cancelled` reaches the server at **18.1 s** | not measured |
| Image result (2048², 18.7 kB and 2.47 MB PNG) | seen, counts right (8, 8) | seen, count right (3) |
| Server `instructions` (6,388 chars) | **not delivered** | **cut at ~4,096 chars** (filler line 47 spans 4057–4139) |
| Tool descriptions | deferred: names only until the model loads a tool | same |
| MCP prompt `start` (36 K chars) | "+" menu attaches it as a file; both codewords right | **no slash command** |
| Tool permission | Desktop asks per tool (Allow once / Always allow, R3) | — |

Four facts that shape the design:
1. **The Chat model runs in the cloud.** Its tools are named `mcp__remote-devices__…`,
   and the 140 s limit is the device bridge (`Device '…' did not respond within
   140s`).
2. **After a timeout the work keeps running.** The first 240 s wait still had
   16 s left when the model's next call began, so the two overlapped.
3. **Chat and the Code tab share one server process** (pid 52144 served both).
4. **The Store build reads its config from `%LOCALAPPDATA%\Claude-Data\claude_<id>`**
   (fixed on the branch, `dae06d1`). That folder has no `logs`, so whether the
   180 s cancel comes from the bridge or from Desktop is **not attributed**.

## Decisions

### D1 — entry point: `microclaw mcp`, registered by the installer

`microclaw mcp` is a stdio server over the 83 tools in `tools_schema.TOOLS`,
dispatched through `tools.execute_tool`. Nothing is reimplemented. The stdio
stream belongs to JSON-RPC, so **all of MicroClaw's own output goes to stderr**:
`sys.stdout` is rebound before any import that prints.

The host launches the server, so the registered command must survive updates.
**Only `install.bat` writes it** (design/58's rule): a `microclaw-mcp.cmd` beside
`updater-launcher.ps1`, which selects the active slot with the launcher's own
`activate_pending` and runs that slot's Python **in the foreground**. It must not
use `Start-Process`: the host owns the stdio pipes. Registration writes every
Desktop config the machine has (`%APPDATA%\Claude`, the MSIX `LocalCache`, and
`Claude-Data\claude_*`, which is the probe's `desktop_config_paths`). It also
registers with Claude Code when `claude` is on PATH. `mcp` joins the extras that
**both** `install.bat` and `stage_inactive_slot` install.

Every tool description fits Claude Code's 4,096-char cap (longest:
`run_adaptive_survey` at 2,116 chars), so no tool needs a change for this.

### D2 — the system prompt is the result of a `start` tool

Tool results are the only channel that reached the model in both tabs. So:
- `microclaw_start` returns `agent._system_blocks()` as text (~36 K chars, ~9 K
  tokens, under Claude Code's 25 K-token output cap), followed by a short
  system-state summary.
- `instructions` is one paragraph, well under 4,096 chars: *call
  `microclaw_start` before any other MicroClaw tool*. The tool's name and
  description say the same thing, because Chat drops `instructions` and shows
  only tool names.
- The same text is also published as the MCP prompt `start`, for the Chat "+"
  menu.
- The first hardware tool called in a process where `microclaw_start` has not
  run refuses once, naming `microclaw_start`. The check is per process, not per
  conversation, because the two tabs share a process (fact 3). It cannot be per
  conversation.
- **Owed in 92a:** an audit of `SYSTEM_PROMPT` for text about MicroClaw's own
  loop (browser confirmations, compaction, the Stop button). Under MCP that text
  is false, so it gets a host variant, never a second prompt.

### D3 — confirmations open a window on the microscope PC *(needs agreement)*

Neither tab supports elicitation, so in MCP mode `tools.CONFIRM_FN` is a **Tk
yes/no window on the microscope PC**. It reuses serve's decision record and
`SESSION_GRANTS`, and it defaults to deny when the window is closed or the
deadline passes. The model gets only the outcome and has no way to approve.
Desktop's own per-tool permission (fact R3) is **not** a confirmation: it gates
calling a tool, not a specific action, and "Always allow" removes it.

There is one channel for every host, Claude Code included, even though Claude
Code supports elicitation. Two channels would mean two paths to review and test.
Tk under a uv-managed Python was verified on the demo machine by design/84b, but
in a fixture interpreter. **92a's gate must show it from the slot's Python.**

Rejected for now: an MCP Apps approval card. Chat declares
`io.modelcontextprotocol/ui`, but it was not probed, and in Chat it would render
in a cloud conversation rather than on the instrument.

### D4 — long calls return a job; a host cancel detaches *(needs agreement)*

A Chat call cannot outlive 140 s, and an acquisition can take hours. Every tool
call runs on a worker thread:
- The MCP handler waits **100 s**. If the call is not done, it returns
  `{"status": "running", "job_id", "progress"}`, using the progress text the
  event sink already produces.
- `microclaw_wait(job_id)` blocks up to 100 s more and returns the result or a
  new snapshot. `microclaw_stop(job_id)` sets the same cancel that serve's Stop
  button sets.
- **A host cancellation detaches; it never stops hardware.** The 180 s cancel
  arrived with nobody pressing anything, so a cancel does not mean "the person
  wants this stopped".
- **One job at a time.** While a job runs, every tool except
  `microclaw_wait`, `microclaw_stop` and `microclaw_start` refuses with the
  job id. Fact 2 shows a retry landing on a run that is still going. This is a
  guard on in-flight hardware, not a session lock: a second launch is a second
  process and trips over nothing.
- When the host sends a progress token (the Code tab), the same progress also
  goes out through `report_progress`.

### D5 — images, the session record and export: no new mechanism

Image blocks the loop already returns become MCP `ImageContent`; both tabs saw
them, at up to 2.47 MB. One server process keeps one session record, so
`export_session_script` works unchanged. It covers everything both tabs did in
that process, which is fact 3, and is said in the export header.

## Blocks

- **92a — the server.** D1 without registration, plus D2–D5. Tests drive the real
  stdio server with the `mcp` SDK client: a host without elicitation, a call
  that outlives 100 s, a host cancel that must not stop the worker, a second
  call during a job, start-first refusal, images. Gate on the demo machine,
  Desktop Chat:
  - `microclaw_start`
  - a snap with an image
  - a confirmation declined, then approved, in the Tk window
  - a 5-minute timelapse through `microclaw_wait`
  - `microclaw_stop`
  - export
- **92b — install and update.** `microclaw-mcp.cmd`, registration and removal in
  `install.bat`, and the extras in both builders. Gate: a fresh install, a
  Desktop restart, a call, then an update to the other slot and a call that
  runs the new slot.

## Run ledger

| Block | Branch | Start | PR | Status |
|---|---|---|---|---|
| probe | `design92/mcp-probe` | `493d9ce` | — | measured 2026-12-02 |
| 92a | — | — | — | waiting on D3/D4 agreement |
| 92b | — | — | — | after 92a |
