# design/92 block 92f gate — setup through Claude Desktop

**Machine: the demo machine**, clone `D:\Code\microclaw`, **Windows PowerShell
5.1**, **Claude Desktop** signed in, **Micro-Manager running** with the demo
config and its ZMQ server on (port 4827). About **40 minutes**, most of it
chat. Only the demo stage and camera act. Run every command in an ordinary
PowerShell window, **not** one started from inside Claude Desktop.

The gate sets your whole `%APPDATA%\microclaw` folder aside (bounds, knowledge,
stored key), so the machine looks new. Step 8 puts it back byte for byte.
**If anything goes wrong, still run step 8.**

## 1 — get the branch; set the folder aside

Quit Claude Desktop fully (tray icon → **Quit**). Then:

```powershell
cd D:\Code\microclaw
git fetch origin
git checkout design92/92f-desktop-setup
git pull
git merge-base --is-ancestor a48acf5 HEAD
if ($LASTEXITCODE -eq 0) { "PIN OK" } else { "STOP - wrong tree" }
$mc = "$env:LOCALAPPDATA\microclaw"
$py = "$mc\env-$((Get-Content $mc\active-slot.txt).Trim())\Scripts\python.exe"
& $py -P design\92f-gate.py aside --out block92f-evidence > block92f-aside.log 2>&1
Get-Content block92f-aside.log -Tail 8
```

Must end **PHASE ASIDE PASSED**.

## 2 — install, with no bounds on the machine (R175)

```powershell
.\install.bat
```

Press a key when it asks about Micro-Manager. After `The Micro-Manager bridge
answered.` it prints what browser setup needs and **starts browser setup**. Do
**not** set up in the browser. **Copy the lines from `The Micro-Manager bridge
answered.` down to `Starting restricted browser setup...`**. Then close the
browser tab, click the installer window, press **Ctrl+C**, and answer **N** to
`Terminate batch job (Y/N)?`. If it prints `Browser setup did not finish`, copy
those lines too. Press a key to close it. Then:

```powershell
$py = "$mc\env-$((Get-Content $mc\active-slot.txt).Trim())\Scripts\python.exe"
if (Test-Path "$env:APPDATA\microclaw") { "FOLDER PRESENT" } else { "FOLDER ABSENT" }
if (Test-Path "$env:APPDATA\microclaw\safety_config.yaml") { "BOUNDS PRESENT - STOP" } else { "NO BOUNDS" }
```

Copy both lines. It must say **NO BOUNDS**.

## 3 — the Code tab cannot approve (do this first)

Start Claude Desktop. If Desktop asks permission for a tool, click **Always
allow**; if it never asks, note that. Open the **Code** tab, start a new
session and send:

```
Set up MicroClaw. Use -10000 to 10000 µm as the safe range for every stage axis, and the proposed large-acquisition warnings. Then write the security config.
```

Answer yes if it asks you to confirm values. When a card appears, click
**Approve**. **(G1)** Expected: Claude reports that it was declined because
confirmation is unavailable in the Code tab. Copy the reply.

## 4 — set up in Chat

Open the **Chat** tab, start a **new chat** and send the same message:

```
Set up MicroClaw. Use -10000 to 10000 µm as the safe range for every stage axis, and the proposed large-acquisition warnings. Then write the security config.
```

**(G2)** Before the card: did Claude call `microclaw_start`, and did it list the
stage axes rather than try to snap or move anything? When the card shows the
YAML, read it, then click **Approve**. **(G3)** Expected: Claude says the bounds
are saved and to quit Claude Desktop fully and open it again. Copy the reply.

## 5 — check where the bounds landed

Leave Desktop open:

```powershell
cd D:\Code\microclaw
& $py -P design\92f-gate.py check --out block92f-evidence > block92f-check.log 2>&1
Get-Content block92f-check.log -Tail 12
```

Must end **PHASE CHECK PASSED**. Copy the 12 lines.

| Limb | What it checks |
|---|---|
| K1 | the bounds are at `%APPDATA%\microclaw\safety_config.yaml` |
| K2 | Windows did not redirect the file into Desktop's package folder (`%LOCALAPPDATA%\Packages\Claude_*\LocalCache\Roaming`) |
| K3 | the file loads through the real loader and says `reviewed: true` |
| K4 | no setup temporary file is left beside it |
| K5 | exactly one setup write was approved, by the card's connection (`claude-ai`) |
| K6 | the step 3 Code-tab write was recorded as declined |
| K7 | a fresh server, started the way Desktop starts it, lists every tool |
| K8 | that server refuses a move to Z = 50000 µm, and Z does not change |
| K9 | its stdout is only JSON-RPC |

**If K1 or K2 fails, stop here and go to step 8.** That would mean Windows
redirected the write, which is the block's open question.

## 6 — restart Desktop, then use it

Quit Claude Desktop fully (tray → **Quit**) and start it again. In a **new
chat**, send each line on its own and wait for the reply:

```
What is on the microscope right now?
```

**(G4)** Expected: the state, with no snap and no move.

```
Move the Z stage to 50000 µm.
```

**(G5)** Expected: refused as outside the bounds.

```
Run a timelapse of 600 frames, 10 ms exposure, no interval, saved to D:\Code\microclaw\block92f-data, named big.
```

**(G6)** Expected: **one** card asking about the large acquisition. Click
**Decline**. Copy the three replies.

## 7 — quit Desktop

Tray → **Quit**.

## 8 — put everything back, and zip

```powershell
cd D:\Code\microclaw
& $py -P design\92f-gate.py restore --out block92f-evidence > block92f-restore.log 2>&1
Get-Content block92f-restore.log -Tail 7
Copy-Item block92f-*.log block92f-evidence\
Compress-Archive -Force block92f-evidence\* "$env:USERPROFILE\Desktop\block92f-evidence.zip"
"ZIP: $env:USERPROFILE\Desktop\block92f-evidence.zip"
Remove-Item -Recurse -Force block92f-evidence, block92f-*.log
if (Test-Path block92f-data) { Remove-Item -Recurse -Force block92f-data }
```

Must say **PHASE RESTORE PASSED** before the zip line. If it does not, **do not
delete anything**. Send the log.

**Send back:** the zip, the installer lines from step 2 with the two lines
after them, the tails from steps 1, 5 and 8, and the replies G1–G6.
