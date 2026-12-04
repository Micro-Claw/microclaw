# design/92 block 92d gate — export over MCP

**Machine: the demo machine**, clone `D:\Code\microclaw`, **Windows PowerShell
5.1**, **Claude Desktop** signed in, **Micro-Manager running** with the demo
config and its ZMQ server on. About **25 minutes**: one chat, then two
hands-off runs of about 3 minutes each. Only the demo camera acts, and the
datasets are small (two of 15 frames). Run every command in **one** ordinary
PowerShell window, **not** one started from inside Claude Desktop, and keep it
open to the end: later steps use `$py` from step 1.

What is under test: the MCP server now records each finished call, and
`export_session_script` turns that record into a standalone script. The chat
takes an image and a timelapse that outlasts one `microclaw_wait`. It exports
once **while the timelapse runs**: that script must leave the timelapse out
and name it. It exports again afterwards, and that script must contain the
timelapse once. Step 3 then runs it without Desktop, and it must take
**exactly one** new dataset of 15 frames.

## 1 — get the branch, install, prepare

Quit Claude Desktop fully (tray icon → **Quit**). Then:

```powershell
cd D:\Code\microclaw
git fetch origin
git checkout design92/92d-export
git pull
git merge-base --is-ancestor db6dc27 HEAD
if ($LASTEXITCODE -eq 0) { "PIN OK" } else { "STOP - wrong tree" }
.\install.bat
```

Press a key when the installer asks you to. It finds the bounds and skips
setup. Then:

```powershell
$mc = "$env:LOCALAPPDATA\microclaw"
$py = "$mc\env-$((Get-Content $mc\active-slot.txt).Trim())\Scripts\python.exe"
& $py -P design\92d-gate.py prepare --out block92d-evidence > block92d-prepare.log 2>&1
Get-Content block92d-prepare.log -Tail 6
```

Must end **PHASE PREPARE PASSED**. Copy the 6 lines.

| Limb | What it checks |
|---|---|
| P1 | the installed slot has 92d (if not, `install.bat` did not run on this branch) |
| P2 | `D:\Code\microclaw\block92d-data` is empty; the gate creates it |
| P3 | the bounds are `ready` and let the server write in that folder |

## 2 — the chat

Start Claude Desktop. If it asks permission for a tool, click **Always allow**,
and note that it asked. Open the **Chat** tab, start a **new chat**, and send
each message below on its own. Wait for each reply before sending the next.
If a confirmation card appears, click **Approve**.

```
Call microclaw_start, then take one image with snap_and_analyze and tell me its mean intensity.
```

**(G1)** Expected: a number. Then:

```
Use run_timelapse with n_frames 15, exposure_ms 10, interval_s 10, save_dir D:\Code\microclaw\block92d-data and name gate92d. When the call comes back saying the job is still running, first call export_session_script with output_path D:\Code\microclaw\block92d-data\during.py, and only then call microclaw_wait until the timelapse has finished. Tell me what the export said and how many frames the timelapse saved.
```

**(G2)** This takes about 3 minutes. Nothing happens for the first 100
seconds: the first call is waiting. Expected: the export says it covers
finished calls only and names the running `run_timelapse` job, then the
timelapse saves 15 frames. Then:

```
Call export_session_script with output_path D:\Code\microclaw\block92d-data\session.py and list the recorded calls it reports.
```

**(G3)** Expected: `snap_and_analyze` and `run_timelapse`, each with an id, and
**no** `microclaw_start`, `microclaw_wait` or `export_session_script`. Copy
the three replies.

## 3 — run the exported script without Desktop

Quit Claude Desktop fully (tray → **Quit**). Then:

```powershell
& $py -P design\92d-gate.py script --out block92d-evidence > block92d-script.log 2>&1
Get-Content block92d-script.log -Tail 4
```

About 3 minutes. The script prints its envelope and does not prompt. Must end
**PHASE SCRIPT PASSED**. It runs `session.py` once and only once: a second run
refuses.

## 4 — score, then zip

```powershell
& $py -P design\92d-gate.py verify --out block92d-evidence > block92d-verify.log 2>&1
Get-Content block92d-verify.log -Tail 9
```

Must end **PHASE VERIFY PASSED**. Copy the 9 lines.

| Limb | What it checks |
|---|---|
| M1 | Chat's timelapse ran once, saved 15 frames, and ran longer than one 100 s dispatch wait (from the server's own acquisition record) |
| E1 | `during.py` says it covers finished calls only, names the timelapse by that record's job id, leaves the timelapse out and keeps the snap |
| E2 | `session.py` names the server-process scope, contains the timelapse **once** and the snap, and no lifecycle or export call |
| X1 | `session.py` run standalone: exit 0, **exactly one** new dataset, 15 frames |
| X2 | Chat's own dataset holds 15 frames |

```powershell
Copy-Item block92d-*.log block92d-evidence\
$zip = Join-Path ([Environment]::GetFolderPath('Desktop')) "block92d-evidence.zip"
Compress-Archive -Force block92d-evidence\* $zip
"ZIP: $zip"
Remove-Item -Recurse -Force block92d-evidence, block92d-*.log, block92d-data
```

**Send back:** the zip, the tails from steps 1, 3 and 4, the replies G1–G3,
and whether Desktop asked for tool permission.
