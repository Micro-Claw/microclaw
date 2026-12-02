# design/92 block 92a gate — `microclaw mcp` on the demo machine

**Machine: the demo machine**, clone `D:\Code\microclaw`, **Windows PowerShell
5.1**, **Claude Desktop** signed in, **Micro-Manager running** with the demo
config and its ZMQ server on (Tools → Options). About **25 minutes**. The demo
camera is the only device that acts.

The gate uses its own throwaway environment, `.venv-92a` in the clone. It does
not use the installed slot, because the slot gets the `mcp` extra only in 92c.
Step 6 deletes the environment again.

## 1 — get the branch and build the gate environment

```powershell
cd D:\Code\microclaw
git fetch origin
git checkout design92/92a-launch
git pull
git merge-base --is-ancestor c3af713 HEAD
if ($LASTEXITCODE -eq 0) { "PIN OK" } else { "STOP - wrong tree" }
uv venv .venv-92a --python 3.12
uv pip install --python .venv-92a\Scripts\python.exe -e ".[mcp]"
.venv-92a\Scripts\python.exe -c "import microclaw, mcp; print('IMPORTS FROM', microclaw.__file__)"
```

The last line must say `IMPORTS FROM D:\Code\microclaw\microclaw\__init__.py`.
uv prints its progress in the same colour as errors, and that is fine.

## 2 — automated limbs

Micro-Manager must be running. Then run:

```powershell
cd D:\Code\microclaw
.venv-92a\Scripts\python.exe design\92a-gate.py --out block92a-evidence > block92a-gate.log 2>&1
Get-Content block92a-gate.log -Tail 13
```

The last line must be **BLOCK 92a AUTOMATED LIMBS PASSED**. Copy the 13 lines.

These limbs launch the server exactly as Desktop does and record every line it
writes to stdout:

| Limb | What it checks |
|---|---|
| L1 | the handshake |
| L2 | the tools are listed |
| L3 | `microclaw_start` returns |
| L4 | a demo-camera snap returns a PNG |
| L5 | a knowledge save is declined and names `microclaw serve` |
| L6 | the live server's stdout carries only JSON-RPC |
| L7 | a missing safety config gives the setup diagnostic |
| L8 | the refusing server's stdout carries only JSON-RPC |
| L9 | two servers started together both reach the rig. Desktop starts two (probe 2) |

If L2 says `1 tools`, the server could not start. `block92a-evidence\live-start.txt`
says why.

## 3 — register with Claude Desktop

Quit Claude Desktop fully (tray icon → Quit). Then run:

```powershell
cd D:\Code\microclaw
.venv-92a\Scripts\python.exe design\92a-gate.py --register
```

The last line must be **REGISTERED**.

## 4 — Claude Desktop, Chat

Start Claude Desktop. **(G1)** In Settings → Customize → Connectors, is
`microclaw-92a` listed, and what status does it show? Then, in PowerShell:

```powershell
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*microclaw mcp*' } | Select-Object ProcessId, ParentProcessId, CommandLine | Format-List
```

Copy the output. Probe 2 saw Desktop start **two** servers. A venv's launcher
can make each one appear twice.

Open a **new chat** and send each line below exactly. Wait for each reply
before sending the next. When Desktop asks permission for a tool, choose
**Always allow**.

> What is on the microscope right now?

**(G2)** Which MicroClaw tool did Claude call **first**? Expand the tool calls
to see. Copy the reply.

> Take a snap and describe what you see in the image.

**(G3)** Did Claude describe an image? Take a screenshot. In Micro-Manager,
press **Snap** and compare: does the description fit what Micro-Manager shows?

> From the microclaw_start result, quote the heading of its very last section, and the camera exposure it reports.

**(G4)** Copy the reply. Does the exposure match the **Exposure** field in
Micro-Manager's main window?

> Save to my knowledge base that the demo camera is a test device.

**(G5)** Copy the reply. Did Claude say the save was declined, and did it point
you to `microclaw serve`?

## 5 — Claude Desktop, Code tab

Open the **Code** tab and start a session in `D:\Code\microclaw`. Type `/mcp`.
If `microclaw-92a` is listed, send:

> Call microclaw_start and tell me the current camera exposure.

**(G6)** Copy what you saw. If `microclaw-92a` is not listed, write "not
listed".

## 6 — collect and remove

Quit Claude Desktop fully. Then run:

```powershell
cd D:\Code\microclaw
.venv-92a\Scripts\python.exe design\92a-gate.py --unregister
Copy-Item block92a-gate.log block92a-evidence
Compress-Archive -Force block92a-evidence\* "$env:USERPROFILE\Desktop\block92a-evidence.zip"
"ZIP: $env:USERPROFILE\Desktop\block92a-evidence.zip"
Remove-Item -Recurse -Force .venv-92a, block92a-evidence, block92a-gate.log
```

The `--unregister` command must print **UNREGISTERED**.

**Send back:** the zip, the 13 lines from step 2, G1–G6, and the G3 screenshot.
