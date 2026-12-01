# Block 91f probe — replay a turn that went empty, 30 times per model

**Machine: the demo machine (A743-RIE-PC28)**, clone `D:\Code\microclaw`,
**Windows PowerShell 5.1**. No browser, and Micro-Manager is not needed: tool
calls get the result recorded in the old session, so nothing reaches the
microscope. About **5 minutes per model**.

**Why this, not a third gate round.** Rounds 1 (9B) and 2 (4B) of
`91-block91f-check.md` gave 0 empty replies in 10 turns, so the retry was never
exercised. Before 91f, the same machine had empty replies in 2 of 3 turns with
the 9B (PR #64's check, 2026-12-01) and 3 of 4 with the 4B (2026-10-27). The
cause of the difference has not been identified. 91f does not change the
request; the old and new trees send byte-identical bodies. This probe takes a
turn that **did** go empty, as stored in that session's history, and replays it
30 times through Microclaw's real agent loop. It counts how often the model
answers empty, and exercises the retry each time it does.

## 1 — get the branch

```powershell
cd D:\Code\microclaw
git fetch origin
git checkout design91/91f-empty-reply
git pull
git merge-base --is-ancestor 22761be HEAD
if ($LASTEXITCODE -eq 0) { "PIN OK" } else { "STOP - wrong tree" }
```

## 2 — the 4B

Start llama.cpp with **Qwen3.5-4B Q8_0** exactly as for round 2 of the check
(port 8081, `--jinja -c 131072 -np 1 -fa on --api-key testkey`), then:

```powershell
cd D:\Code\microclaw
Invoke-RestMethod http://127.0.0.1:8081/health
.venv\Scripts\python.exe design\91-block91f-probe.py --history-id 20261027_153907_713434 --base-url http://127.0.0.1:8081 --api-key testkey --runs 30 --out block91f-probe-4b
```

The first lines name the history it replays, which must start
`20261027_153907_713434`, and the question it asks. Then comes one row per
run. The probe writes its own log; you don't need to redirect it.

## 3 — the 9B

Stop llama.cpp, start it with **Qwen3.5-9B Q4_K_M** (same flags, port 8081),
then:

```powershell
cd D:\Code\microclaw
Invoke-RestMethod http://127.0.0.1:8081/health
.venv\Scripts\python.exe design\91-block91f-probe.py --base-url http://127.0.0.1:8081 --api-key testkey --runs 30 --out block91f-probe-9b
```

With no `--history-id`, it picks the newest history that holds an empty reply.
That should be PR #64's check session from 2026-12-01, earlier than
`20261201_153527`. The `model:` line must name the 9B.

## 4 — read it

Each run prints a last block like:

```
RATE - <k> of <n> rounds (over 30 runs) came back empty on the first attempt; <j> of <k> re-asks came back empty
P1 ...   every empty first attempt was re-asked once
P2 ...   a second empty reply ended with the notice
P3 ...   no run kept an empty assistant message
```

A RATE of 0 is a result too. It means this replay doesn't reproduce the empty
reply on today's server.

## 5 — send

The folders `block91f-probe-4b` and `block91f-probe-9b` (`probe.log` and
`runs.jsonl` in each). Also send the exact llama.cpp command line you used for
each model.
