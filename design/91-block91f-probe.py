"""Block 91f probe: replay one recorded turn against a live local model, many times.

    .venv\\Scripts\\python.exe design\\91-block91f-probe.py --base-url http://127.0.0.1:8081 --api-key testkey --runs 30 --out block91f-probe

Finds the newest *_microclaw_history.jsonl in --session (default: here) that
holds an empty assistant message (one stored before block 91f), or the one
named by --history-id. It takes the first turn containing such a message and
replays that turn --runs times through Microclaw's real agent loop
(`run_agent_iter`) against the live server. Each run sends the history before
that turn, exactly as recorded, and the turn's own question. Tool calls are
not dispatched: each one gets the result recorded for that tool in that turn,
so nothing reaches Micro-Manager.

Reports, each on its own line:
  RATE  how often a first attempt came back empty (and how often a re-ask did)
  P1    every empty first attempt was re-asked once, in the same round
  P2    a re-ask that came back empty ended the turn with the notice
  P3    no run left an empty assistant message in its history

P1-P3 report NOT EXERCISED when no run produced an empty reply. Writes
<out>/probe.log (everything printed) and <out>/runs.jsonl (every usage record
and event). Exit status 0 if nothing failed, 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

NOTICE = "The model returned no visible reply."
RETRY = "The model returned no visible reply; asking once more."


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def is_empty_assistant(message: dict) -> bool:
    if message.get("role") != "assistant":
        return False
    content = message.get("content")
    if isinstance(content, str):
        return not content.strip()
    for block in content or []:
        if block.get("type") == "tool_use":
            return False
        if block.get("type") == "text" and str(block.get("text", "")).strip():
            return False
    return True


def is_prompt(message: dict) -> bool:
    content = message.get("content")
    if message.get("role") != "user":
        return False
    if isinstance(content, str):
        return True
    return not any(b.get("type") == "tool_result" for b in content or [])


def prompt_text(message: dict) -> str:
    content = message["content"]
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content if b.get("type") == "text")


def pick_turn(history: list[dict]):
    """Return (prefix, prompt, recorded results by tool name) for the first turn
    that holds an empty assistant message, or None."""
    starts = [i for i, m in enumerate(history) if is_prompt(m)] + [len(history)]
    for start, end in zip(starts, starts[1:]):
        turn = history[start:end]
        if not any(is_empty_assistant(m) for m in turn):
            continue
        names = {}
        for m in turn:
            if m.get("role") == "assistant" and isinstance(m.get("content"), list):
                for b in m["content"]:
                    if b.get("type") == "tool_use":
                        names[b["id"]] = b["name"]
        results: dict[str, list] = {}
        for m in turn:
            if m.get("role") == "user" and isinstance(m.get("content"), list):
                for b in m["content"]:
                    if b.get("type") == "tool_result" and b.get("tool_use_id") in names:
                        results.setdefault(names[b["tool_use_id"]], []).append(b.get("content"))
        return history[:start], prompt_text(history[start]), results, start
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--session", default=".", help="folder holding *_microclaw_history.jsonl")
    parser.add_argument("--history-id", default=None,
                        help="session id prefix, e.g. 20261027_153907_713434 (default: newest with an empty reply)")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--out", default="block91f-probe")
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    log_file = (out / "probe.log").open("w", encoding="utf-8")
    runs_file = (out / "runs.jsonl").open("w", encoding="utf-8")

    def say(text: str = "") -> None:
        print(text)
        log_file.write(text + "\n")
        log_file.flush()

    folder = Path(args.session)
    if args.history_id:
        candidates = sorted(folder.glob(f"{args.history_id}*_microclaw_history.jsonl"))
    else:
        candidates = sorted(folder.glob("*_microclaw_history.jsonl"),
                            key=lambda p: p.stat().st_mtime, reverse=True)
    chosen = None
    for path in candidates:
        try:
            picked = pick_turn(load(path))
        except (OSError, ValueError, KeyError, AttributeError) as exc:
            say(f"skipped {path.name}: {type(exc).__name__}: {exc}")
            continue
        if picked:
            chosen = (path, picked)
            break
    if chosen is None:
        say(f"NOT EXERCISED - no history in {folder.resolve()} "
            f"{'matching ' + args.history_id + ' ' if args.history_id else ''}holds an empty assistant message")
        return 1
    path, (prefix, prompt, recorded, start) = chosen
    say(f"history: {path.name}  (turn starting at record {start}, {len(prefix)} records before it)")
    say(f"question: {prompt!r}")
    say("recorded tools: " + (", ".join(f"{k} x{len(v)}" for k, v in recorded.items()) or "none"))

    # The server settings go to this process only; the operator's shell is untouched.
    os.environ["MICROCLAW_LLM_BASE_URL"] = args.base_url
    if args.api_key:
        os.environ["MICROCLAW_LLM_API_KEY"] = args.api_key
    os.environ.pop("MICROCLAW_LLM_REASONING_EFFORT", None)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from microclaw import agent  # noqa: E402

    say(f"microclaw: {agent.__file__}")
    off_script: list[str] = []

    def replay_tool(name, tool_input, *args_, **kwargs):
        queue = recorded.get(name)
        if not queue:
            off_script.append(name)
            return json.dumps({"error": f"probe: no recorded result for {name}"})
        return queue[0]

    agent.execute_tool = replay_tool

    first_empty = retried = recovered = notices = rounds_total = untracked = 0
    p1_fail, p2_fail, p3_fail = [], [], []
    models = set()
    say(f"{'run':>3} {'calls':>5} {'empties':>7} {'outcome':<8} {'out tok':>7} {'reason':>6} {'text':>5} {'s':>5}")
    for run in range(1, args.runs + 1):
        messages = json.loads(json.dumps(prefix))
        usage: list[dict] = []
        events: list[dict] = []
        began = time.perf_counter()
        try:
            for event in agent.run_agent_iter(prompt, None, None, messages, max_iterations=6,
                                              usage_sink=usage.append):
                if event["type"] != "text_delta":
                    events.append(event)
        except Exception as exc:  # report and continue: one failed run must not hide the rest
            events.append({"type": "probe_exception", "message": f"{type(exc).__name__}: {exc}"})
        seconds = time.perf_counter() - began
        runs_file.write(json.dumps({"run": run, "usage": usage, "events": events}, default=str) + "\n")
        runs_file.flush()
        models.update(str(r.get("model")) for r in usage)
        untracked += sum(1 for r in usage if "text_characters" not in r)

        empty = [r.get("stop_reason") == "end_turn" and r.get("text_characters") == 0 for r in usage]
        by_round: dict = {}
        for record, is_empty in zip(usage, empty):
            by_round.setdefault(record.get("iteration"), []).append(is_empty)
        last = events[-1] if events else {}
        outcome = {"done": "text" if str(last.get("reply", "")).strip() else "EMPTY", "error": "notice" if last.get("message") == NOTICE else "error",
                   "cancelled": "cancel", "probe_exception": "crash"}.get(last.get("type"), "?")
        retry_events = [e for e in events if e["type"] == "retry" and e.get("message") == RETRY]

        rounds_total += len(by_round)
        for rnd, flags in by_round.items():
            if flags[0]:
                first_empty += 1
                if len(flags) != 2:
                    p1_fail.append((run, rnd, len(flags)))
                else:
                    retried += 1
                    if flags[1]:
                        notices += 1
                        if outcome != "notice":
                            p2_fail.append((run, outcome))
                    else:
                        recovered += 1
            elif len(flags) > 1:
                p1_fail.append((run, rnd, "re-asked after a real reply"))
        if len(retry_events) != sum(1 for f in by_round.values() if f[0] and len(f) == 2):
            p1_fail.append((run, "retry events", len(retry_events)))
        # In memory the loop holds SDK block objects; compare them as the history file stores them.
        added = json.loads(json.dumps(messages[len(prefix):], default=lambda o: o.model_dump()))
        if any(is_empty_assistant(m) for m in added):
            p3_fail.append(run)
        final = usage[-1] if usage else {}
        say(f"{run:>3} {len(usage):>5} {sum(empty):>7} {outcome:<8} {final.get('output_tokens') or 0:>7} "
            f"{final.get('reasoning_characters') or 0:>6} {final.get('text_characters') or 0:>5} {seconds:>5.1f}")
        if outcome in ("error", "crash"):
            say(f"    {last.get('message')}")

    say(f"model: {', '.join(sorted(models)) or 'none'}")
    if untracked:
        say(f"NOT EXERCISED - {untracked} usage record(s) carry no text_characters: "
            "this tree predates block 91f, so empty replies cannot be counted (check the PIN line)")
        return 1
    if off_script:
        say(f"note: {len(off_script)} tool call(s) had no recorded result and got an error: "
            f"{sorted(set(off_script))}")
    say(f"RATE - {first_empty} of {rounds_total} rounds (over {args.runs} runs) came back empty "
        f"on the first attempt; {notices} of {retried} re-asks came back empty")
    failed = False
    if first_empty == 0:
        say("P1 NOT EXERCISED - no empty reply in any run")
        say("P2 NOT EXERCISED - no re-ask came back empty")
    else:
        if p1_fail:
            failed = True
            say(f"P1 FAIL - {p1_fail}")
        else:
            say(f"P1 PASS - {retried} empty first attempt(s), each re-asked once; {recovered} recovered")
        if notices == 0:
            say("P2 NOT EXERCISED - every re-ask had text")
        elif p2_fail:
            failed = True
            say(f"P2 FAIL - a second empty reply did not end with the notice: {p2_fail}")
        else:
            say(f"P2 PASS - {notices} second empty reply(ies), each ended with the notice")
    if p3_fail:
        failed = True
        say(f"P3 FAIL - empty assistant message kept in runs {p3_fail}")
    else:
        say("P3 PASS - no run kept an empty assistant message")
    say("RESULT: " + ("FAIL" if failed else "no failures (read NOT EXERCISED lines as untested)"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
