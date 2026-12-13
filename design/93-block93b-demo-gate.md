# Block 93b demo gate

Use Windows PowerShell 5.1 and Firefox. Keep Micro-Manager 2.0.3 open with
the demo config and its bridge on port 4827.

Run every phase in a real PowerShell window, not in an agent shell inside the
Claude desktop app. That app virtualizes `%LOCALAPPDATA%`, so the evidence
is invisible to the next phase. Quit Claude Desktop before step 0: its
MicroClaw MCP server holds the slot's `microclaw.exe`, and `install.bat`
fails (R186).

## 0. Install the branch

~~~powershell
cd D:\Code\microclaw
git fetch origin
if ($LASTEXITCODE -ne 0) { throw 'fetch failed' }
git checkout design93/93b-mda-channels
if ($LASTEXITCODE -ne 0) { throw 'checkout failed' }
git pull --ff-only origin design93/93b-mda-channels
if ($LASTEXITCODE -ne 0) { throw 'pull failed' }
git merge-base --is-ancestor ac38236 HEAD
if ($LASTEXITCODE -ne 0) { throw 'WRONG TREE - stop' }
.\install.bat
if ($LASTEXITCODE -ne 0) { throw 'install failed' }
~~~

Close MicroClaw's console and launcher windows after installation. Keep
Micro-Manager open. The launcher resolves the active installed slot and runs
its Python with `-I`. If it reports NOT EXERCISED at the installed feature
probe, repeat step 0.

## 1. Measure

~~~powershell
.\design\93-block93b-demo-gate.ps1 -Phase measure
~~~

Leave Micro-Manager alone and keep MicroClaw closed. The gate runs three
two-channel MDAs across the three save modes, a no-channel control, and a
two-channel MDA cancelled through the tool's Stop event. It snapshots the
dialog and ledger around each arm. The gate exports the recorded session and
replays the four completed datasets. The replay ends at the expected refusal
for the cancelled arm. A second script changes one recorded preset effect and
must refuse before creating a dataset directory.

The launcher prints the evidence directory. The gate also prints the dataset
directory, under the configured workspace or MicroClaw's user-data directory.
If Micro-Manager opens an unexpected modal dialog, leave it visible and send
its text and the evidence captured so far.

## 2. Session

~~~powershell
.\design\93-block93b-demo-gate.ps1 -Phase session
~~~

When prompted, open MicroClaw from its desktop icon and start a fresh chat in
Firefox. Paste the printed S1 line into the **Firefox chat**. Approve the
acquisition and wait for the reply. Type `DONE` in the **PowerShell gate
console**. Type `STOP` in the gate console to abandon the prompt.

The selftest exercises the S1 history and confirmation capture with a
synthetic tool call. The natural-language prompt has not been dry-run with a
model.

## 3. Verify and send evidence

~~~powershell
.\design\93-block93b-demo-gate.ps1 -Phase verify
~~~

Run Verify on the demo machine with the datasets available. It scores each
limb independently and writes `verify.json`. Every scored limb must PASS for
exit zero. Send the entire printed evidence folder, including `gate.log`,
per-arm JSON, captured history and confirmation audits, replay scripts and
output, and `verify.json`. Keep the datasets available for inspection.
