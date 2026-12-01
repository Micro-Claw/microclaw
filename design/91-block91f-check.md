# Block 91f check — an empty local reply is retried once, then named

**Round 2 — Qwen3.5-4B.** Round 1 (9B, 2026-12-01, session
`20261201_153527_867447`) passed L1. L2/L3 were NOT EXERCISED: 5 of 5 turns
had text. The 4B left 3 of 4 turns empty on 2026-10-27, so this round uses it.
Steps 1–5 are unchanged.

**Machine: the demo machine (A743-RIE-PC28)**, clone `D:\Code\microclaw`,
**Windows PowerShell 5.1**, Micro-Manager open on the demo config. About
**10 minutes**. No exposures. The safety config is not touched.

What this checks (R165): when the local model ends a reply with reasoning but
no visible text, Microclaw asks once more instead of showing nothing. If the
second answer is empty too, you see **"The model returned no visible reply."**
Neither empty reply is saved to the history.

The model decides whether it gives an empty reply; we can't cause one. The 4B
did it in 3 of 4 turns on 2026-10-27. If none happens, the script says NOT EXERCISED. Send the folder
anyway.

## 0 — the model server

Start llama.cpp as for PR #64's local check (`--jinja -c 131072 -np 1 -fa on
--api-key testkey`, **port 8081**; 8080 is taken by `ApplicationWebServer`),
but load **`unsloth/Qwen3.5-4B-GGUF:Q8_0`**, the model of PR #62's
2026-10-27 run, instead of the 9B. Leave the reasoning setting at the server
default. From a second window:

```powershell
Invoke-RestMethod http://127.0.0.1:8081/health
```

Expect `status: ok`. Otherwise stop and send the output.

## 1 — get the branch

```powershell
cd D:\Code\microclaw
git fetch origin
git checkout design91/91f-empty-reply
git pull
git merge-base --is-ancestor 22761be HEAD
if ($LASTEXITCODE -eq 0) { "PIN OK" } else { "STOP - wrong tree" }
.venv\Scripts\python.exe -c "import microclaw; print(microclaw.__file__)"
```

The last line must print a path under `D:\Code\microclaw`.

## 2 — start Microclaw on the local model

```powershell
cd D:\Code\microclaw
$env:MICROCLAW_LLM_BASE_URL = 'http://127.0.0.1:8081'
$env:MICROCLAW_LLM_REASONING_EFFORT = ''
.venv\Scripts\python.exe -m microclaw serve
```

Open `http://127.0.0.1:8000` and enter the key `testkey` in the key chip.

## 3 — five questions

Send these one at a time. Wait for each reply, or for a notice, before sending
the next:

> What is the stage position?

> What exposure is the camera set to?

> What is the pixel size?

> What is the stage position now?

> Which config groups are there?

Watch the notices in the corner while you do this:

- **(O1)** How many times did **"The model returned no visible reply; asking
  once more."** appear?
- **(O2)** How many times did **"The model returned no visible reply."**
  appear?
- **(O3)** Which questions, if any, ended with no answer and no notice?

Then press **Ctrl+C** in the `serve` window.

## 4 — score it

```powershell
cd D:\Code\microclaw
New-Item -ItemType Directory -Force block91f-evidence-4b | Out-Null
.venv\Scripts\python.exe design\91-block91f-check.py --session . > block91f-evidence-4b\check.log 2>&1
Get-Content block91f-evidence-4b\check.log
Copy-Item (Get-ChildItem *_microclaw_usage.jsonl | Sort-Object LastWriteTime | Select-Object -Last 1) block91f-evidence-4b\
Copy-Item (Get-ChildItem *_microclaw_history.jsonl | Sort-Object LastWriteTime | Select-Object -Last 1) block91f-evidence-4b\
```

Step 4 also prints a `model` line. Check it names the 4B. The script prints one row per model call, with `EMPTY` marking an empty one,
then L1–L3. Expected: **L1 PASS**. If the model gave an empty reply, **L2 PASS**
and **L3 PASS**, with L2's notice count matching your O2.

## 5 — send

The `block91f-evidence-4b` folder and your answers to **O1–O3**.
