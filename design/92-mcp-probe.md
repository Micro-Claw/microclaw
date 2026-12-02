# design/92 probe — what Claude Desktop does with an MCP server

**Machine: the demo machine**, clone `D:\Code\microclaw`, **Windows PowerShell
5.1**, **Claude Desktop** installed and signed in. Micro-Manager is not needed:
the probe touches no hardware. About **30 minutes**, 10 of them waiting.

**Why.** A MicroClaw MCP server needs four things from its host. Claude Code
documents all four; Claude Desktop documents none of them:
- a yes/no question that reaches the person, not the model
- calls that can run for minutes
- images the model actually sees
- long instructions

The probe is a stand-in server that only measures. Its log
(`%USERPROFILE%\microclaw-mcp-probe.jsonl`) is the evidence. Answers **R1–R13**
are what you saw, which the log cannot record.

## 1 — get the branch

```powershell
cd D:\Code\microclaw
git fetch origin
git checkout design92/mcp-probe
git pull
git merge-base --is-ancestor 1e864d3 HEAD
if ($LASTEXITCODE -eq 0) { "PIN OK" } else { "STOP - wrong tree" }
```

## 2 — install the probe

Quit Claude Desktop fully first (tray icon → Quit), then:

```powershell
cd D:\Code\microclaw
powershell -NoProfile -ExecutionPolicy Bypass -File design\92-mcp-probe-install.ps1
```

The last line must be **PROBE INSTALLED**. **(R1)** Copy the whole output.
`Claude Code CLI not found on PATH - skipped` is fine.

## 3 — Claude Desktop, Chat

Start Claude Desktop. **(R2)** Settings → Customize → Connectors (older builds: Settings →
Developer): is `microclaw-probe`
listed, and what status does it show?

Start a new chat and send each line below exactly. Wait for each reply before
sending the next.

> Call probe_hello and paste its whole result.

**(R3)** Did Desktop ask your permission before running the tool? Which
buttons did it offer? Choose **Always allow** for every probe tool from here
on.

> Call probe_confirm.

**(R4)** Did a question appear **for you**, separate from Claude's reply? Take
a screenshot. If it appeared, **do not approve** (untick, Decline, or close it).
Copy Claude's reply.

> Call probe_confirm again.

**(R5)** Same question. This time **approve**. Copy Claude's reply.

> Call probe_image with no arguments. How many bright squares do you see?

> Call probe_image with noise=true. How many bright squares do you see?

**(R6)** Copy both answers. Also note any error, for example about size.

> Without calling any tool: quote the early and late codewords from the microclaw-probe server instructions, and from the description of the probe_description tool. Write "not visible" for any you cannot see.

**(R7)** Copy the reply.

**(R8)** Click **+** in the message box. Is there a `microclaw-probe` entry with
a prompt called `start`? If there is, add it and send:

> What are the early and late codewords in the attached start prompt?

Copy the reply. If there is no such entry, write "no prompt menu".

Start a stopwatch as you send this one:

> Call probe_wait with seconds=240 and progress=false.

**(R9)** What happened, and at how many seconds? Did it finish, or show an
error? Copy any error text exactly.

> Call probe_wait with seconds=300 and progress=true.

**(R10)** Did you see progress while it ran (a bar, a counter, any text)? Did
it finish?

> Call probe_wait with seconds=120 and progress=true.

Press **Stop** about 20 s in. **(R11)** What did Desktop show?

## 4 — Claude Desktop, Code tab

Open the **Code** tab and start a session in `D:\Code\microclaw`. Type `/mcp`.
**(R12)** Is `microclaw-probe` listed? If it is not, stop here and go to
step 5.

If it is listed, send the probe_hello, both probe_confirm, the first
probe_image and the codeword lines from step 3, then type
`/microclaw-probe:start`. **(R13)** Copy what you saw for each, including
whether the confirm question appeared for you.

## 5 — collect and remove

```powershell
$dst = "$env:USERPROFILE\Desktop\92-probe-evidence"
New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item "$env:USERPROFILE\microclaw-mcp-probe.jsonl" $dst
Get-ChildItem "$env:APPDATA\Claude\logs", "$env:LOCALAPPDATA\Packages\Claude_*\LocalCache\Roaming\Claude\logs", "$env:LOCALAPPDATA\Claude-Data\claude_*\logs" -Filter 'mcp*.log' -ErrorAction SilentlyContinue | Copy-Item -Destination $dst
Compress-Archive -Force "$dst\*" "$dst.zip"
"ZIP: $dst.zip"
cd D:\Code\microclaw
powershell -NoProfile -ExecutionPolicy Bypass -File design\92-mcp-probe-install.ps1 -Remove
```

The last line must be **PROBE REMOVED**. Quit and restart Claude Desktop.

**Send back:** the zip, R1–R13, and the screenshot(s) from R4/R5.
