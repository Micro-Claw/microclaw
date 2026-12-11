# Block 93-P demo probes

On the demo machine, open Micro-Manager with the usual demo config and start
the pycro-manager server on port 4827. Close MicroClaw and leave the scope idle.
Open Windows PowerShell and run these lines one at a time. The launchers use
the installed MicroClaw slot's Python and select the first two Channel presets.

```powershell
cd D:\Code\microclaw
git fetch origin
git checkout design93/93p-probes
git pull
powershell -NoProfile -ExecutionPolicy Bypass -File design\93-probe-p1.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File design\93-probe-p2.ps1
```

Allow roughly 1 minute for P1 and 2 minutes for P2. Send both output folders,
`%LOCALAPPDATA%\probe93-p1-<timestamp>` and `%LOCALAPPDATA%\probe93-p2-<timestamp>`,
including their reports, logs and saved datasets. The probes score their own results.
