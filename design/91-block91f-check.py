"""Block 91f check: empty local replies in the newest session in a folder.

    .venv\\Scripts\\python.exe design\\91-block91f-check.py --session .

Reads the newest *_microclaw_usage.jsonl and its *_microclaw_history.jsonl.
An "empty" call is one that ended end_turn with no visible text and no tool
call (text_characters == 0). Limbs, each reported on its own:

  L1  no assistant message in the history is empty
  L2  every empty call was re-asked once, in the same turn and round
  L3  no round was asked more than twice, and no round was re-asked after a
      reply that had text or a tool call

L2 and L3 report NOT EXERCISED when the model produced no empty reply this
session; that is not a pass. Read-only: never contacts the server.
Exit status: 0 if nothing failed, 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import OrderedDict
from pathlib import Path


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
        kind = block.get("type") if isinstance(block, dict) else None
        if kind == "tool_use":
            return False
        if kind == "text" and str(block.get("text", "")).strip():
            return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--session", default=".",
                        help="folder holding *_microclaw_usage.jsonl and *_microclaw_history.jsonl")
    args = parser.parse_args()
    folder = Path(args.session)
    usages = sorted(folder.glob("*_microclaw_usage.jsonl"), key=lambda p: p.stat().st_mtime)
    if not usages:
        print(f"NOT EXERCISED - no *_microclaw_usage.jsonl in {folder.resolve()}")
        return 1
    usage_path = usages[-1]
    history_path = usage_path.with_name(usage_path.name.replace("_usage.jsonl", "_history.jsonl"))
    records = load(usage_path)
    print(f"{usage_path.name}: {len(records)} model calls")
    print("model:", ", ".join(sorted({str(r.get("model")) for r in records})))
    if not records or any("text_characters" not in r for r in records):
        print("NOT EXERCISED - usage records carry no text_characters: "
              "this session ran on a tree without block 91f (check step 1's PIN line)")
        return 1
    if any("turn_id" not in r for r in records):
        print("NOT EXERCISED - usage records carry no turn_id: this session was not run "
              "through `microclaw serve`")
        return 1

    turn_numbers: dict[str, int] = {}
    groups: "OrderedDict[tuple, list[dict]]" = OrderedDict()
    print(f"{'turn':>4} {'round':>5}  {'stop':<10} {'out tok':>7} {'reasoning':>9} {'text':>6}")
    for record in records:
        turn = turn_numbers.setdefault(record["turn_id"], len(turn_numbers) + 1)
        empty = record.get("stop_reason") == "end_turn" and record["text_characters"] == 0
        record["_empty"] = empty
        groups.setdefault((turn, record.get("iteration")), []).append(record)
        print(f"{turn:>4} {record.get('iteration')!s:>5}  {record.get('stop_reason')!s:<10} "
              f"{record.get('output_tokens') or 0:>7} {record.get('reasoning_characters') or 0:>9} "
              f"{record['text_characters']:>6}" + ("  EMPTY" if empty else ""))

    failed = False

    # L1 - the history holds no empty assistant message.
    if not history_path.exists():
        print(f"L1 NOT EXERCISED - {history_path.name} not found")
    else:
        history = load(history_path)
        bad = [i for i, m in enumerate(history) if is_empty_assistant(m)]
        if bad:
            failed = True
            print(f"L1 FAIL - {len(bad)} empty assistant message(s) in the history "
                  f"(record numbers {bad})")
        else:
            assistants = sum(1 for m in history if m.get("role") == "assistant")
            print(f"L1 PASS - {assistants} assistant messages in the history, none empty")

    # L2 - each empty call was followed by one re-ask of the same round.
    empties = [(key, calls) for key, calls in groups.items() if calls[0]["_empty"]]
    not_retried = [key for key, calls in empties if len(calls) < 2]
    recovered = sum(1 for _, calls in empties if len(calls) >= 2 and not calls[1]["_empty"])
    double = sum(1 for _, calls in empties if len(calls) >= 2 and calls[1]["_empty"])
    if not empties:
        print("L2 NOT EXERCISED - the model gave no empty reply this session")
    elif not_retried:
        failed = True
        print(f"L2 FAIL - {len(not_retried)} empty call(s) were not re-asked "
              f"(turn, round): {not_retried}")
    else:
        print(f"L2 PASS - {len(empties)} empty call(s), each re-asked once: "
              f"{recovered} re-ask(s) gave a reply, {double} came back empty again "
              f"(the notice should have shown {double} time(s))")

    # L3 - no round asked more than twice, and no re-ask after a non-empty reply.
    over = [key for key, calls in groups.items() if len(calls) > 2]
    spurious = [key for key, calls in groups.items() if len(calls) == 2 and not calls[0]["_empty"]]
    if over or spurious:
        failed = True
        print(f"L3 FAIL - asked more than twice: {over}; re-asked after a real reply: {spurious}")
    elif not empties:
        print("L3 NOT EXERCISED - no re-ask happened")
    else:
        print("L3 PASS - every re-ask followed an empty call, and none was asked a third time")

    print("RESULT:", "FAIL" if failed else "no failures (read NOT EXERCISED lines as untested)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
