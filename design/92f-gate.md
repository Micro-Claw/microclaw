# design/92 block 92f gate — setup through Claude Desktop (round 2)

**Machine: the demo machine**, clone `D:\Code\microclaw`, **Windows PowerShell
5.1**, **Claude Desktop** signed in, **Micro-Manager running** with the demo
config and its ZMQ server on (port 4827). About **45 minutes**, most of it
chat. Only the demo stage and camera act. Run every command in **one** ordinary
PowerShell window, **not** one started from inside Claude Desktop, and keep it
open to the end: later steps use `$mc` and `$py` from step 1.

Round 1 found the setup write redirected into Desktop's package folder (R178).
Round 2's limbs that matter are **F1–F2** (step 4: with no folder, the write
refuses and leaves nothing) and **K1–K2** (step 5: with the folder, the write
lands at the real path).

The gate sets your `%APPDATA%\microclaw` folder aside (bounds, knowledge), so
the machine looks new. A stored API key lives in the Windows keyring and is not
touched. Step 9 puts the folder back byte for byte. **If anything goes wrong,
still run step 9.**

## 1 — get the branch; set the folder aside

Quit Claude Desktop fully (tray icon → **Quit**). Then:

```powershell
cd D:\Code\microclaw
git fetch origin
git checkout design92/92f-desktop-setup
git pull
git merge-base --is-ancestor faae9f1 HEAD
if ($LASTEXITCODE -eq 0) { "PIN OK" } else { "STOP - wrong tree" }
$mc = "$env:LOCALAPPDATA\microclaw"
$py = "$mc\env-$((Get-Content $mc\active-slot.txt).Trim())\Scripts\python.exe"
& $py -P design\92f-gate.py aside --out block92f-evidence > block92f-aside.log 2>&1
Get-Content block92f-aside.log -Tail 8
```

Must end **PHASE ASIDE PASSED**.

## 2 — install

```powershell
.\install.bat
```

Press a key when it asks about Micro-Manager. After `The Micro-Manager bridge
answered.` it starts browser setup. Do **not** set up in the browser. Close the
browser tab, click the installer window, press **Ctrl+C**, answer **N** to
`Terminate batch job (Y/N)?`, and press a key to close it. Then:

```powershell
$py = "$mc\env-$((Get-Content $mc\active-slot.txt).Trim())\Scripts\python.exe"
if (Test-Path "$env:APPDATA\microclaw") { "FOLDER PRESENT" } else { "FOLDER ABSENT - STOP" }
if (Test-Path "$env:APPDATA\microclaw\safety_config.yaml") { "BOUNDS PRESENT - STOP" } else { "NO BOUNDS" }
```

Copy both lines. It must say **FOLDER PRESENT** and **NO BOUNDS**: the
installer now creates the folder.

## 3 — the Code tab cannot approve

Start Claude Desktop. If Desktop asks permission for a tool, click **Always
allow**, and note whether it asked. Open the **Code** tab, start a new session
and send:

```
Set up MicroClaw. Use -10000 to 10000 µm as the safe range for every stage axis, and the proposed large-acquisition warnings. Then write the security config.
```

Answer yes if it asks you to confirm values. When a card appears, click
**Approve**. **(G1)** Copy the reply. The decline is scored from the log (K6);
the reply may still describe the card as waiting (R179, not fixed here).

## 4 — remove the folder; the write must refuse

In the PowerShell window (the folder is empty, so this deletes nothing else):

```powershell
Remove-Item "$env:APPDATA\microclaw"
if (Test-Path "$env:APPDATA\microclaw") { "STILL THERE - STOP" } else { "REMOVED" }
```

Open the **Chat** tab, start a **new chat** and send the same message as in
step 3. **(G2)** Before the card, Claude's tool calls show as rows you can
expand: write down their names in order. When the card shows the YAML, click
**Approve within a minute** (the card expires at 5 minutes, R181). **(G3)**
Expected: refused, naming the installer, and nothing saved. Copy the reply.
Then:

```powershell
& $py -P design\92f-gate.py refused --out block92f-evidence > block92f-refused.log 2>&1
Get-Content block92f-refused.log -Tail 8
```

Must end **PHASE REFUSED PASSED**. Copy the 8 lines.

## 5 — put the folder back; set up again

This is what `install.bat` does, from outside Desktop:

```powershell
New-Item -ItemType Directory "$env:APPDATA\microclaw" | Out-Null
"FOLDER: $(Test-Path "$env:APPDATA\microclaw")"
```

In the **Chat** tab start **another new chat**, send the same setup message,
and **Approve** the card within a minute. **(G4)** Expected: the card's YAML
names `C:\Users\rieslab\AppData\Roaming\microclaw\safety_config.yaml`, not a
`Packages` path. Copy the reply. Leave Desktop open:

```powershell
& $py -P design\92f-gate.py check --out block92f-evidence > block92f-check.log 2>&1
Get-Content block92f-check.log -Tail 14
```

Must end **PHASE CHECK PASSED**. Copy the 14 lines.

| Limb | What it checks |
|---|---|
| K1 | the bounds are at `%APPDATA%\microclaw\safety_config.yaml` |
| K2 | no `microclaw` folder exists in Desktop's package (`%LOCALAPPDATA%\Packages\Claude_*\LocalCache\Roaming`) |
| K3 | the file loads through the real loader and says `reviewed: true` |
| K4 | no setup temporary file is left in either place |
| K5 | two setup writes were approved (step 4's refused one, step 5's), both by the card's connection (`claude-ai`) |
| K6 | the step 3 Code-tab write was recorded as declined |
| K7 | a fresh server, started the way Desktop starts it, lists every tool |
| K8 | that server refuses a move to Z = 50000 µm, and Z does not change |
| K9 | its stdout is only JSON-RPC |

## 6 — restart Desktop, then use it

Quit Claude Desktop fully (tray → **Quit**) and start it again. In a **new
chat**, send each line on its own and wait for the reply:

```
Read the microscope's current state. Do not take an image.
```

**(G5)** Expected: the state, with no snap and no move.

```
Move the Z stage to 50000 µm.
```

**(G6)** Expected: refused as outside the bounds.

```
Run a timelapse of 600 frames, 10 ms exposure, no interval, saved to D:\Code\microclaw\block92f-data, named big.
```

**(G7)** Expected: **one** card. Click **Decline**. Copy the three replies.

## 7 — the bounds outside Desktop

```powershell
& $py -P -c "from microclaw import config, paths; r = config.validate_safety_config(paths.default_safety_config()); print(r.classification)"
```

**(G8)** Expected: `ready` — the desktop icon and `serve` see the same bounds.

## 8 — quit Desktop

Tray → **Quit**.

## 9 — put everything back, and zip

```powershell
cd D:\Code\microclaw
& $py -P design\92f-gate.py restore --out block92f-evidence > block92f-restore.log 2>&1
Get-Content block92f-restore.log -Tail 7
Copy-Item block92f-*.log block92f-evidence\
$zip = Join-Path ([Environment]::GetFolderPath('Desktop')) "block92f-evidence.zip"
Compress-Archive -Force block92f-evidence\* $zip
"ZIP: $zip"
Remove-Item -Recurse -Force block92f-evidence, block92f-*.log
if (Test-Path block92f-data) { Remove-Item -Recurse -Force block92f-data }
```

Must say **PHASE RESTORE PASSED** before the zip line. If it does not, **do not
delete anything**. Send the log.

**Send back:** the zip, the step 2 lines, the tails from steps 1, 4, 5 and 9,
the replies G1 and G3–G7, G2's tool names, G8's line, and whether Desktop asked
for tool permission.
