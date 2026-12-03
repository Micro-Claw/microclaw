# Design 92e fresh-install gate

Use the **demo machine**, the clone at `D:\Code\microclaw`, and an ordinary
**Windows PowerShell 5.1** window opened outside Claude Desktop. Leave
**Micro-Manager running with the demo config and ZMQ on** (Tools → Options →
Run pycro-manager server on port 4827). Budget about **15 minutes** with a warm
uv cache. Allow several minutes per install and up to 10 minutes per MCP start.
The earlier 92c upgrade measured 2.2 s to first start with a reused venv. The
92a probe exceeded 120 s on a new venv.

## 1. Quit Desktop, pin the clone, and run

Quit Claude Desktop fully from its tray icon. Run this block and stop if it
reports an error.

```powershell
& {
    Set-Location D:\Code\microclaw
    git fetch origin
    if ($LASTEXITCODE -ne 0) { throw 'Fetch failed' }
    git checkout design92/92e-fresh-install
    if ($LASTEXITCODE -ne 0) { throw 'Checkout failed' }
    git merge-base --is-ancestor c04cbbd HEAD
    if ($LASTEXITCODE -ne 0) { throw 'STOP - wrong tree' }
    uv venv --clear .venv-92e --python 3.12
    if ($LASTEXITCODE -ne 0) { throw 'Gate venv creation failed' }
    & .\.venv-92e\Scripts\python.exe design\92e-gate.py run --out block92e-evidence
    if ($LASTEXITCODE -ne 0) { throw 'Run failed. Keep the evidence and use step 3.' }
}
```

The throwaway gate venv needs no package install. The gate writes
`block92e-evidence\gate.log`, both installer transcripts, and each server's
stdout and timestamped stderr. The cycle 2 cold stderr log contains the
import-time table, and its three times are marked as perturbed.

The installer receives NUL as stdin. The gate first runs `pause >nul` with
that same input and checks whether `cmd.exe` prints a sentinel within five
seconds. P7 records the result on this machine. The Mac selftest cannot
establish Windows `pause` behavior. The installer must print
`Existing reviewed security bounds preserved` in both cycles.

If the run stops partway, keep the evidence directory and run **restore**
from step 3 with Desktop quit. The gate attempts this automatically on a
failed run. If it reports an outstanding run from another evidence directory,
use the directory named in its message for restore.

## 2. Observe Desktop's first launch

Wait for **PHASE RUN PASSED**. Open Claude Desktop and check Settings →
Connectors. **G1** records whether Microclaw connected on this first launch.
In a new chat, send **What is on the microscope right now?** Record the reply
as **G2**. The demo exposure should be 10 ms. While Desktop is open, run:

```powershell
& .\.venv-92e\Scripts\python.exe design\92e-gate.py desktop --out block92e-evidence
```

## 3. Quit Desktop, restore, and collect

Quit Desktop fully from the tray. Run the block below. If restore fails, keep
the evidence and retry after resolving the reported limb. If Claude Code
requires manual recovery, use the saved `claude mcp get microclaw` output and
rerun restore to verify it.

```powershell
& {
    & .\.venv-92e\Scripts\python.exe design\92e-gate.py restore --out block92e-evidence
    if ($LASTEXITCODE -ne 0) { throw 'Restore failed. Keep the working copies.' }
    $zip = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'block92e-evidence.zip'
    Compress-Archive -Force block92e-evidence\* $zip -ErrorAction Stop
    $zip
    Remove-Item -Recurse -Force block92e-evidence, .venv-92e
}
```

Send the zip and your G1 and G2 observations.

| Limb | Evidence |
|---|---|
| P1–P2 | No `claude.exe` process (Desktop or Code) and no running executables under the install tree |
| P3–P4 | uv found by the installer lookup and safety config present |
| P5–P7 | No outstanding gate, bridge TCP reachable, NUL-stdin pause probe |
| S1–S3 | File snapshot, optional Claude Code query, prior install set aside |
| M0 | Cold-start conditions, including bytecode compilation and installer Python use |
| C1A–D, C2A–D | Empty tree, installer exit and duration, reviewed-config message, launcher present |
| C1E–G, C2E–G | Cold initialize time, full tool-list time (at least 50 tools), and gap |
| C1H–J, C2H–J | The same three measurements on the warm start |
| D1–D2 | Live MCP processes and `server_start` records after the timed runs |
| G1–G2 | First-launch Desktop connection and new-chat reply |
| R1–R2 | Desktop quit and trees idle, prior tree and active-slot restored |
| R3–R5 | Desktop config bytes, registration backup cleanup, shortcut bytes |
| R6–R7 | Optional Claude Code restore and absence of gate paths in restored configs and update state |

S2 and R6 report **NOT EXERCISED** if Claude Code is absent from PATH.
Desktop and the automated restore checks can still complete on that machine.
