# Block 93a demo gate

Use Windows PowerShell 5.1 and Firefox. Leave Micro-Manager open with the usual
demo config and the bridge on port 4827. Allow about 1–3 minutes for Measure,
2–5 minutes for Session, and a few seconds for Verify. These are estimates.
Installation time varies.

## 0. Install the branch

~~~powershell
cd D:\Code\microclaw
git fetch origin
if ($LASTEXITCODE -ne 0) { throw 'fetch failed' }
git checkout design93/93a-channels
if ($LASTEXITCODE -ne 0) { throw 'checkout failed' }
git pull --ff-only origin design93/93a-channels
if ($LASTEXITCODE -ne 0) { throw 'pull failed' }
git merge-base --is-ancestor 75e98da HEAD
if ($LASTEXITCODE -ne 0) { throw 'WRONG TREE - stop' }
.\install.bat
if ($LASTEXITCODE -ne 0) { throw 'install failed' }
~~~

The gate uses the installed slot interpreter. If the launcher says
NOT EXERCISED and names step 0, install the branch before retrying. Close
MicroClaw's console and launcher windows after installation. Keep
Micro-Manager open.

## 1. Measure

~~~powershell
.\design\93-block93a-demo-gate.ps1 -Phase measure
~~~

Keep MicroClaw closed and leave Micro-Manager alone. The program acquires the
five arms, exports their recorded calls, replays the standalone script, and
tries a second copy with one recorded preset definition altered. It prints
“RECORDED: measure” once the evidence is captured. Verify scores the arms.
If Micro-Manager opens a dialog during Measure, leave it open and send its
text and the evidence.

The gate uses the configured workspace if present, or MicroClaw's user-data
directory. It prints the datasets directory and evidence directory. The stage,
exposure and preset remain where the last acquisition left them.

## 2. Session

~~~powershell
.\design\93-block93a-demo-gate.ps1 -Phase session
~~~

Launch MicroClaw from its desktop icon when prompted and start a fresh chat in
Firefox. Paste the printed S1 line, including the preset names and directory
already filled in. Approve the acquisition and wait for the reply before
typing DONE. Then paste the printed S2 line, which opens the dataset's TIFF stack
file, and answer YES, NO or NOWINDOW about the window that opened. The answer is recorded verbatim for R71 and is
informational. Type STOP to abandon a prompt.

## 3. Verify and send evidence

~~~powershell
.\design\93-block93a-demo-gate.ps1 -Phase verify
~~~

Verify reads the captured files and scores each limb independently. PASS is
required for every scored limb. FAIL and NOT EXERCISED both make Verify exit
nonzero. Send the entire printed Evidence folder, including the gate log,
per-arm JSON observations, session history, replay sources and output,
and verify.json. Keep the datasets available for inspection.
