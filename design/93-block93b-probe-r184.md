# Block 93b R184 probe: can run_mda put the MDA dialog settings back?

About 3 minutes on the demo machine. It may hang Micro-Manager, which is the
risk being measured. If so, the probe stops itself after 20 s and says
`mm_may_need_restart: true`.

1. **Restart Micro-Manager** with the usual demo config. Start the
   pycro-manager server on port 4827. **Do not open the Multi-D Acq. window
   yet:** the first two arms need it never opened. Close MicroClaw.
2. In Windows PowerShell:

```powershell
cd D:\Code\microclaw
git fetch origin
git checkout design93/93b-mda-channels
git pull
powershell -NoProfile -ExecutionPolicy Bypass -File design\93-block93b-probe-r184.ps1
```

3. The probe asks three questions **in the same PowerShell window**. Answer
   each with `y` or `n` and Enter:
   - before arm B: open the Multi-D Acq. window and say whether it shows the
     original Count and Interval it prints;
   - after arms B and C: say whether that window still shows them.

   Two MDA viewer windows open during the run (arms D and C). Leave them open
   until the probe finishes.

Send the whole `%LOCALAPPDATA%\probe93b-r184-<timestamp>` folder: `report.json`,
`probe.log` and the four small datasets.
