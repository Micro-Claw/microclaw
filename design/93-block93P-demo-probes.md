# Block 93-P demo probes

On the demo machine, open Micro-Manager with the usual demo config and start
the pycro-manager server on port 4827. Close MicroClaw and leave the scope idle.
Open Windows PowerShell at the checkout containing these scripts. The launchers
use the installed MicroClaw slot's Python and select the first two Channel presets.

Run these commands one at a time.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File design\93-probe-p1.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File design\93-probe-p2.ps1
```

Send both output folders printed by the launchers, including `report.json`,
`probe.log`, CoreLog slices and saved datasets. The probes score their own results.
