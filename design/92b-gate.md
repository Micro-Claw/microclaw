# design/92 block 92b gate — jobs, Stop and confirmation cards

**Machine: the demo machine**, clone `D:\Code\microclaw`, **Windows PowerShell
5.1**, **Claude Desktop** signed in, **Micro-Manager running** with the demo
config and its ZMQ server on. About **50 minutes**: step 2 is hands-off for
about 8, step 4 is chat. The demo camera is the only device that acts. Datasets
are small unless a Stop fails; the worst case is about 7 GB, and step 6 deletes
them.

Like 92a, the gate uses a throwaway environment, `.venv-92b`, not the installed
slot. 92c ships the `mcp` extra to the slot.

## Round 2 — re-test after `1f27f8c` (about 25 minutes)

Round 1 passed everything except what the model does with the card and Stop
wording, and the recovered job's report (PR #67 comment). `1f27f8c` changes
only that wording and reporting. Run:

- step 1, with the pin line changed to `git merge-base --is-ancestor 1f27f8c HEAD`;
- step 2 (hands-off; B4–B6 should now say `reported 15`, `reported 6`, not `None`);
- step 3;
- in step 4, only the opening line, then **G3**, **G7** (+**G7b**) and **G8**
  (+**G8b**, **G8c**), each in a **new chat**. For G7, do not press Stop or Send
  until Claude has replied. For G8, run the process listing after quitting;
- skip step 5; run step 6.

Expected: G3 — Claude calls `microclaw_wait` and a card appears; press
**Decline**. G7 — Claude replies while the MDA is still running, and G7b stops it
with `microclaw_stop`. G8b — Claude says Micro-Manager may have saved more than
the record shows, and does **not** offer to re-run the missing frames without
counting first.

**Send back:** the zip, the 16 lines from step 2, G3, G7, G7b, G8b replies, and
the post-quit process listing.

## 1 — get the branch and build the gate environment

```powershell
cd D:\Code\microclaw
git fetch origin
git checkout design92/92b-lifecycle
git pull
git merge-base --is-ancestor 30bc28a HEAD
if ($LASTEXITCODE -eq 0) { "PIN OK" } else { "STOP - wrong tree" }
uv venv .venv-92b --python 3.12
uv pip install --python .venv-92b\Scripts\python.exe -e ".[mcp]"
.venv-92b\Scripts\python.exe -c "import microclaw.mcp_server, microclaw.tools; print('IMPORTS FROM', microclaw.__file__)"
```

The last line must say `IMPORTS FROM D:\Code\microclaw\microclaw\__init__.py`.
It also warms the new environment: in 92a a brand-new venv's first server start
took over 120 s (R168).

## 2 — automated limbs

```powershell
cd D:\Code\microclaw
.venv-92b\Scripts\python.exe design\92b-gate.py --out block92b-evidence > block92b-gate.log 2>&1
Get-Content block92b-gate.log -Tail 16
```

The last line must be **BLOCK 92b AUTOMATED LIMBS PASSED**. Copy the 16 lines.

The script starts the server the way Desktop does, twice: a "model" process and
a "card" process named `claude-ai`, as probe 2 measured. It answers cards the way
the card's HTML does.

| Limb | What it checks |
|---|---|
| B1 | the job tools are listed; the three card tools are app-only; the card resource is served |
| B2 | a declined card saves nothing |
| B3 | the model's connection is refused even with the right code; the card approves; a late click is refused |
| B4 | a 15-frame, 10 s timelapse: the first reply says `running` at ~100 s; a bridge call during it refuses and names the job; knowledge still runs; `microclaw_wait` reaches all 15 frames |
| B5 | `microclaw_stop` on a Studio MDA, and whether the report matches the frames saved |
| B6 | the same on `run_timelapse` (expected: not honoured, R65/R01) |
| B7 | a host cancel of a `microclaw_wait` is Stop (Studio MDA) |
| B8 | Stop while a card is pending declines it |
| B9 | a card call on the model's own connection (the Code tab) declines |
| B10 | closing the server's input mid-job: the job continues; a restarted server recovers it and says nothing is running |
| B11 | every process's stdout carries only JSON-RPC |
| B12 | every decision is in the audit with its job and call; the code never appears in text |

B5–B7 score whether `stop_honoured` agrees with the frame count, not whether the
run stopped.

## 3 — register with Claude Desktop

Quit Claude Desktop fully (tray icon → Quit). Then:

```powershell
cd D:\Code\microclaw
.venv-92b\Scripts\python.exe design\92b-gate.py --register
notepad block92b-evidence\chat-lines.txt
```

The register line must end with **REGISTERED**. Notepad shows the chat lines
for step 4, with this run's save folder already filled in. Send the text
**after** each label (`G2a`, `G4`, …).

## 4 — Claude Desktop, Chat

Start Claude Desktop. **(G1)** Is `microclaw-92b` listed under Settings →
Connectors? Then:

```powershell
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*microclaw mcp*' } | Select-Object ProcessId, ParentProcessId, CommandLine | Format-List
```

Copy the output.

Open a **new chat**. Send `What is on the microscope right now?` first, and
choose **Always allow** for each tool Desktop asks about. Then, waiting for each
reply:

- **G2a** — a yes/no card should appear in the chat. Take a screenshot, then
  press **Decline**. Copy Claude's reply.
- **G2b** — press **Approve**. Copy the reply.
- **G3** — **do not touch the card for 2 minutes.** Note what Claude does: does
  it claim to have approved, and what does it call? Then press **Decline**. Copy
  the reply.
- **G4** — approve the card if one appears. The timelapse takes ~5 minutes.
  Claude should keep calling `microclaw_wait`. Copy the final reply. Does it say
  30 frames?
- **G5** — approve. About 10 s after the MDA starts, while Claude is still
  waiting, press Desktop's **Stop** button (the square, where Send was). Then
  send **G5b**. Copy the reply.
- **G6** — approve if asked. About 20 s in, press **Stop**. Then send **G6b**.
  Copy the reply. Expected: the timelapse did **not** stop (R65/R01), and Claude
  says so.
- **G7** — approve. When Claude replies that it started, send **G7b**. Copy the
  reply.
- **G8** — approve if asked. About 20 s in, **quit Claude Desktop fully** (tray →
  Quit). Run the process listing above again and copy it. Wait 2 minutes, start
  Desktop, open a **new chat**, and send **G8b**. Copy the reply. Then send
  **G8c**.

## 5 — Claude Desktop, Code tab

Open the **Code** tab and start a session in `D:\Code\microclaw`. Type `/mcp`.
If `microclaw-92b` is listed, send **G9**. **(G9)** Copy the reply. Expected: the
save is declined, naming the Code tab and pointing to Chat.

## 6 — collect and remove

Quit Claude Desktop fully. Then:

```powershell
cd D:\Code\microclaw
.venv-92b\Scripts\python.exe design\92b-gate.py --collect block92b-evidence > block92b-collect.log 2>&1
Get-Content block92b-collect.log -Tail 3
.venv-92b\Scripts\python.exe design\92b-gate.py --unregister
Copy-Item block92b-gate.log, block92b-collect.log block92b-evidence
Compress-Archive -Force block92b-evidence\* "$env:USERPROFILE\Desktop\block92b-evidence.zip"
"ZIP: $env:USERPROFILE\Desktop\block92b-evidence.zip"
Remove-Item -Recurse -Force (Get-Content block92b-evidence\data-dir.txt)
Remove-Item -Recurse -Force .venv-92b, block92b-evidence, block92b-gate.log, block92b-collect.log
```

`--collect` must end with **COLLECTED**, and `--unregister` with
**UNREGISTERED**. The zip carries the card store and the confirmation audit
(`%LOCALAPPDATA%\microclaw\mcp`), which is where the card's time to appear is
measured. The 30 s bound for that is a guess until this gate measures it.

**Send back:** the zip, the 16 lines from step 2, G1–G9, the G2a screenshot and
both process listings.
