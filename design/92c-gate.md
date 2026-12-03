# design/92 block 92c gate — install, registration, update, quit

**Machine: the demo machine**, clone `D:\Code\microclaw`, **Windows PowerShell
5.1**, **Claude Desktop** signed in, **Micro-Manager running** with the demo
config and its ZMQ server on. About **30 minutes** (each update build took
~14 s with uv's cache warm, minutes without). The demo camera is the only device
that acts. Run the commands in an ordinary PowerShell window, **not** a shell
started from inside Claude Desktop: Windows redirects `%APPDATA%` inside
Desktop's package, so the gate would read one config file twice.

This is the first design/92 gate that tests the **installed** slot: no gate
venv. Every gate command runs the slot's own Python, through `$py`, which step 1
sets and steps 2–9 reuse. **If you open a new PowerShell window, rerun the
`$py` line from step 1 first.**

## 1 — get the branch, install

Quit Claude Desktop fully (tray icon → **Quit**). Then:

```powershell
cd D:\Code\microclaw
git fetch origin
git checkout design92/92c-install
git pull
git merge-base --is-ancestor 8d7c082 HEAD
if ($LASTEXITCODE -eq 0) { "PIN OK" } else { "STOP - wrong tree" }
.\install.bat
```

The installer ends with `[8/8] Registering Microclaw with Claude...` and lines
saying where it wrote the entry, then `Press any key`. **Copy those lines
from `[7/8]` to the end**, then press a key. Then:

```powershell
$mc = "$env:LOCALAPPDATA\microclaw"
$py = "$mc\env-$((Get-Content $mc\active-slot.txt).Trim())\Scripts\python.exe"
& $py -P -c "import microclaw, mcp; print('SLOT PYTHON', microclaw.__file__)"
```

The last line must name a file under `...\AppData\Local\microclaw\env-`. (`-P`
keeps the clone's own `microclaw\` folder, which is the current directory, off
the import path.)

## 2 — automated install limbs (Desktop still quit)

```powershell
cd D:\Code\microclaw
& $py design\92c-gate.py install --out block92c-evidence > block92c-install.log 2>&1
Get-Content block92c-install.log -Tail 14
```

The last line must be **PHASE INSTALL PASSED**. Copy the 14 lines. This runs
the command exactly as it is written in Desktop's config, from
`C:\WINDOWS\system32` the way Desktop starts it. **I4 is the first start
after install** (R168: 92a measured more than 120 s); run step 2 before anything
else starts the server.

| Limb | What it checks |
|---|---|
| I1 | `microclaw-mcp.cmd` in `%LOCALAPPDATA%\microclaw` is the branch's file |
| I2 | every Desktop config holds `microclaw` = `cmd.exe /d /c ...\microclaw-mcp.cmd` |
| I3 | Claude Code has it (NOT EXERCISED if `claude` is not installed; does not fail the phase, nor does I8's or R2's) |
| I4 | MEASURED: seconds from spawn to the first answer (R168) |
| I5 | the registered command serves the full tool list |
| I6 | MEASURED: a second start, for comparison |
| I7 | the server is the active slot's `microclaw.exe`, a child of the launcher |
| I8 | a relative `write_text_file` lands in `%LOCALAPPDATA%\microclaw`, not `system32` (R167); NOT EXERCISED if the safety config sets `workspace_dir` |
| I9 | closing the server's input leaves `server_start` + `server_stdin_eof` in its diagnostics file (the control for step 4) |
| I10 | stdout through `cmd.exe` is only JSON-RPC |

## 3 — Desktop, after a restart

Start Claude Desktop. **(G1)** Is `microclaw` listed under Settings →
Connectors, and did it connect on this first try? Then:

```powershell
cd D:\Code\microclaw
& $py design\92c-gate.py slot --out block92c-evidence > block92c-slot1.log 2>&1
Get-Content block92c-slot1.log -Tail 4
```

Must end **PHASE SLOT PASSED**. Open a **new chat** and send
`What is on the microscope right now?` (if Desktop asks permission for a tool,
**Always allow**; if it does not, note that). **(G2)**
Copy the reply. It should mention the 10 ms exposure.

## 4 — quit Desktop mid-acquisition (R169 measurement)

In a **new chat**, send:

```
Run a timelapse of 12 frames, one every 10 seconds, 10 ms exposure, saved to D:\Code\microclaw\block92c-data, named g4. Wait for it to finish.
```

Approve the card if one appears. **About 20 s after it starts, quit Claude
Desktop fully** (tray → Quit). Wait **2 minutes** (the demo camera finishes the
run on its own), then:

```powershell
cd D:\Code\microclaw
& $py design\92c-gate.py quit --out block92c-evidence > block92c-quit.log 2>&1
Get-Content block92c-quit.log -Tail 5
```

Must end **PHASE QUIT PASSED**. Copy the 5 lines. Q2 is the measurement: whether
Desktop closed the server's input or sent a signal before the process ended.

## 5 — stage an update with Desktop open

Start Claude Desktop and leave it open (its servers now run from the current
slot). Then:

```powershell
cd D:\Code\microclaw
& $py design\92c-gate.py stage --expect staged --out block92c-evidence > block92c-stage1.log 2>&1
Get-Content block92c-stage1.log -Tail 4
```

This builds the other slot for real (14 s on the demo machine). Must end **PHASE STAGE
PASSED** (U2).

## 6 — activate it, keeping Desktop open

**Leave Claude Desktop open.** Double-click the **Microclaw** desktop icon.
When the browser page has loaded, close the Microclaw console window. Then
rerun the `$py` line from step 1 (the active slot has changed):

```powershell
$py = "$mc\env-$((Get-Content $mc\active-slot.txt).Trim())\Scripts\python.exe"
"ACTIVE SLOT NOW $((Get-Content $mc\active-slot.txt).Trim())"
```

The slot letter must differ from the one in step 1.

## 7 — the update Desktop is in the way of

Desktop's servers still run from the **old** slot, which is now the inactive one.

```powershell
cd D:\Code\microclaw
& $py design\92c-gate.py stage --expect deferred --out block92c-evidence > block92c-stage2.log 2>&1
Get-Content block92c-stage2.log -Tail 4
```

Must end **PHASE STAGE PASSED** (U1: refused before touching the slot, the
slot's `microclaw.exe` unchanged, no build failure cached). Then quit Claude
Desktop fully, start it again, and:

```powershell
& $py design\92c-gate.py slot --out block92c-evidence > block92c-slot2.log 2>&1
Get-Content block92c-slot2.log -Tail 4
& $py design\92c-gate.py stage --expect staged --out block92c-evidence > block92c-stage3.log 2>&1
Get-Content block92c-stage3.log -Tail 4
```

Both must end **PASSED**: Desktop now runs the new slot, and the old one builds
once nothing uses it (13 s on the demo machine). Each server shows as two
processes, `microclaw.exe` and its `python.exe`.

## 8 — removal, then put it back

Quit Claude Desktop fully. Then:

```powershell
cd D:\Code\microclaw
& "$mc\env-$((Get-Content $mc\active-slot.txt).Trim())\Scripts\microclaw.exe" register-mcp --remove
& $py design\92c-gate.py removed --out block92c-evidence > block92c-removed.log 2>&1
Get-Content block92c-removed.log -Tail 4
& "$mc\env-$((Get-Content $mc\active-slot.txt).Trim())\Scripts\microclaw.exe" register-mcp
```

`removed` must end **PHASE REMOVED PASSED**. The last command registers it again.

## 9 — collect

Close the `g4` viewer window in Micro-Manager first: it holds the dataset's
`.tif` open and the last line cannot delete it.

```powershell
cd D:\Code\microclaw
& $py design\92c-gate.py cleanup --out block92c-evidence > block92c-cleanup.log 2>&1
Copy-Item block92c-*.log block92c-evidence
Compress-Archive -Force block92c-evidence\* "$env:USERPROFILE\Desktop\block92c-evidence.zip"
"ZIP: $env:USERPROFILE\Desktop\block92c-evidence.zip"
Remove-Item -Recurse -Force block92c-evidence, block92c-data, block92c-*.log
```

`cleanup` retracts the slot step 7 staged, so the next launch does not switch
to it.

**Send back:** the zip, the installer lines from step 1, the tails from steps
2, 4, 5 and 7, G1 and G2.
