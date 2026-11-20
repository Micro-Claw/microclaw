import json
import os
import threading
import time

import pytest

from microclaw.conversation import (
    AuditLog,
    ConversationStore,
    REDACTED,
    atomic_write_text,
    estimate_tokens,
    load_history,
    prune_transcripts,
)


def _turn(index, *, size=800, image=False):
    result = {"value_um": 1.2345, "artifact": {
        "kind": "tiff", "path": f"run-{index}.tif", "sha256": f"hash-{index}",
    }}
    content = [{"type": "text", "text": json.dumps(result)}]
    if image:
        content.append({"type": "image", "source": {
            "type": "base64", "media_type": "image/png", "data": "IMAGE-BYTES-SECRET",
        }})
    return [
        {"role": "user", "content": f"Use protocol {index}"},
        {"role": "assistant", "content": [{
            "type": "tool_use", "id": f"call-{index}", "name": "snap_and_analyze",
            "input": {"exposure_ms": 12.5},
        }]},
        {"role": "user", "content": [{
            "type": "tool_result", "tool_use_id": f"call-{index}", "content": content,
        }]},
        {"role": "assistant", "content": [{"type": "text", "text": "done " + "x" * size}]},
    ]


def test_jsonl_recovers_complete_records_before_torn_final_line(tmp_path):
    path = tmp_path / "history.jsonl"
    first = {"role": "user", "content": "hello"}
    path.write_text(json.dumps(first) + "\n" + '{"role":"assistant"', encoding="utf-8")
    loaded = load_history(path)
    assert loaded.messages == [first]
    assert loaded.warnings and "incomplete final" in loaded.warnings[0].lower()


def test_legacy_array_history_still_loads_unchanged(tmp_path):
    path = tmp_path / "old_microclaw_history.json"
    messages = [{"role": "user", "content": "µm"}]
    path.write_text(json.dumps(messages), encoding="utf-8")
    assert load_history(path).messages == messages
    assert load_history(path).warnings == []


def test_audit_redacts_credentials_but_keeps_images_and_scientific_values(tmp_path):
    path = tmp_path / "audit.jsonl"
    secret = "operator-token-which-must-not-survive"
    audit = AuditLog(path)
    audit.add_secret(secret)  # runtime-minted bearer/pairing tokens use this path
    audit.append({
        "role": "user",
        "content": [{
            "type": "text", "text": f"Bearer {secret}; value=6.022e23",
        }, {
            "type": "image", "source": {"type": "base64", "data": "IMAGEBYTES"},
        }],
    })
    raw = path.read_text(encoding="utf-8")
    assert secret not in raw
    assert REDACTED in raw
    assert "6.022e23" in raw
    assert "IMAGEBYTES" in raw


def test_llm_api_key_field_is_redacted():
    from microclaw.conversation import redact_credentials
    assert redact_credentials({"llm_api_key": "local-secret-value"})["llm_api_key"] == "[REDACTED]"


def test_atomic_write_interruption_leaves_previous_file_intact(tmp_path, monkeypatch):
    path = tmp_path / "history.json"
    path.write_text("previous", encoding="utf-8")

    def interrupted(_source, _target):
        raise OSError("simulated crash before replace")

    monkeypatch.setattr(os, "replace", interrupted)
    with pytest.raises(OSError, match="simulated crash"):
        atomic_write_text(path, "replacement")
    assert path.read_text(encoding="utf-8") == "previous"


def test_retention_default_keeps_everything_and_explicit_age_prunes(tmp_path):
    old = tmp_path / "20000101_microclaw_history.jsonl"
    old.write_text("{}\n", encoding="utf-8")
    os.utime(old, (1, 1))
    assert prune_transcripts(tmp_path, None, now=10_000_000) == []
    assert old.exists()
    assert prune_transcripts(tmp_path, 1, now=10_000_000) == [old]
    assert not old.exists()


def test_compaction_is_batched_stable_and_keeps_tool_pairs_together(tmp_path):
    secret = "remote-pairing-secret-value"
    history = _turn(0, image=True) + sum((_turn(i) for i in range(1, 5)), [])
    history[0]["content"] += " with " + secret
    store = ConversationStore(
        # The high-water mark has to clear the checkpoint's own fixed cost (the
        # contract text, totals and digest, now metered at 2.36 bytes/token)
        # plus the retained turns, or the next small turn re-trips it and the "stable prefix"
        # property this test exists to check is untestable. Production's 120k
        # default dwarfs that cost; these miniature budgets do not.
        AuditLog(tmp_path / "audit.jsonl", secrets=[secret]), high_water_tokens=2500,
        low_water_tokens=500,
    )
    first = store.model_messages(history)
    assert store.compaction_count == 1
    checkpoint = first[0]
    assert "EARLIER turns" in checkpoint["content"][0]["text"]
    assert "IMAGE-BYTES-SECRET" not in checkpoint["content"][0]["text"]
    assert secret not in checkpoint["content"][0]["text"]

    # A small new turn stays below the high-water trigger, leaving the cacheable
    # checkpoint prefix byte-for-byte stable.
    history.extend(_turn(5, size=10))
    second = store.model_messages(history)
    assert store.compaction_count == 1
    assert second[0] == checkpoint

    uses = {b["id"] for m in second for b in (m.get("content") or [])
            if isinstance(b, dict) and b.get("type") == "tool_use"}
    results = {b["tool_use_id"] for m in second for b in (m.get("content") or [])
               if isinstance(b, dict) and b.get("type") == "tool_result"}
    assert uses == results


def test_long_session_compacts_model_view_without_losing_audit(tmp_path):
    history = []
    store = ConversationStore(
        AuditLog(tmp_path / "long.jsonl"), high_water_tokens=2000,
        low_water_tokens=600,
    )
    for index in range(30):
        for message in _turn(index, size=200):
            history.append(message)
            store.append(message)
        store.model_messages(history)
    assert store.compaction_count > 0
    assert len(store.audit.records) == len(history) == 120
    assert len(load_history(tmp_path / "long.jsonl").messages) == 120
    assert estimate_tokens(store.model_messages(history)) < estimate_tokens(history)


def test_compaction_keeps_two_complete_recent_turns_when_budget_is_impossible():
    history = []
    for index in range(8):
        history.extend([
            {"role": "user", "content": f"turn {index}"},
            {"role": "assistant", "content": [
                {"type": "text", "text": "x" * 1200},
            ]},
        ])
    store = ConversationStore(
        AuditLog(None, enabled=False), high_water_tokens=1500, low_water_tokens=800,
    )

    view = store.model_messages(history)

    assert view[1:] == history[-4:]
    assert estimate_tokens(view) > store.low_water_tokens


def test_gate_shape_waits_until_a_whole_turn_fold_clears_high_water():
    def tool_turn(index, result_size=20):
        return [
            {"role": "user", "content": f"question {index}"},
            {"role": "assistant", "content": [{
                "type": "tool_use", "id": f"call-{index}", "name": "read",
                "input": {},
            }]},
            {"role": "user", "content": [{
                "type": "tool_result", "tool_use_id": f"call-{index}",
                "content": "x" * result_size,
            }]},
            {"role": "assistant", "content": [{"type": "text", "text": "done"}]},
        ]

    store = ConversationStore(AuditLog(None, enabled=False),
                              high_water_tokens=1000, low_water_tokens=750)
    history = []
    counts = []
    declined = []
    # Calling once after each completed round mirrors run_agent_iter's provider
    # seam. The huge tool result and then its protected recent turns stay whole.
    for index, size in ((0, 20), (1, 20), (2, 10000), (3, 20)):
        history.extend(tool_turn(index, size))
        store.model_messages(history)
        counts.append(store.compaction_count)
        declined.append(store.last_compaction_declined)
    assert counts == [0, 0, 0, 0]
    assert any(declined)

    history.extend(tool_turn(4, 20))
    compacted = store.model_messages(history)
    assert store.compaction_count == 1
    assert estimate_tokens(compacted) <= store.high_water_tokens
    assert compacted[0]["content"][0]["text"].startswith("Conversation checkpoint:")


@pytest.mark.parametrize("local", [True, False], ids=["local", "anthropic"])
def test_only_the_local_store_declines_a_fold_that_stays_over_high_water(local):
    history = []
    for index in range(8):
        history.extend([
            {"role": "user", "content": f"turn {index}"},
            {"role": "assistant", "content": [{"type": "text", "text": "x" * 1200}]},
        ])
    store = ConversationStore(AuditLog(None, enabled=False),
                              high_water_tokens=1500, low_water_tokens=800)
    if local:
        store.local_context_ceiling = 100_000  # The fit valve stays out of this case.
    view = store.model_messages(history)
    if local:
        assert view == history
        assert store.compaction_count == 0
    else:
        assert store.compaction_count == 1
        assert estimate_tokens(view) < estimate_tokens(history)
        assert estimate_tokens(view) > store.high_water_tokens


def test_tool_input_heavy_checkpoint_shrinks_history_meaningfully():
    history = []
    for index in range(12):
        history.extend([
            {"role": "user", "content": "decision " + "d" * 2000},
            {"role": "assistant", "content": [{
                "type": "tool_use", "id": f"call-{index}", "name": "save_hook",
                "input": {"script": "s" * 5000, "nested": {"notes": "n" * 3000}},
            }]},
            {"role": "user", "content": [{
                "type": "tool_result", "tool_use_id": f"call-{index}", "content": "{}",
            }]},
            {"role": "assistant", "content": [{"type": "text", "text": "saved"}]},
        ])
    store = ConversationStore(
        AuditLog(None, enabled=False), high_water_tokens=14000, low_water_tokens=10000,
    )

    view = store.model_messages(history)
    assert store.compaction_count == 1
    checkpoint_text = view[0]["content"][0]["text"]
    assert "ELIDED" in checkpoint_text
    assert estimate_tokens(view) < estimate_tokens(history) * 0.35


def test_structured_credential_named_payload_keeps_its_shape():
    from microclaw.conversation import redact_credentials

    value = {"authorization": {"mode": "categorical", "token": "public-value"}}
    assert redact_credentials(value) == value


def test_checkpoint_marks_its_contents_as_belonging_to_earlier_turns():
    """Regression for the live G1 finding.

    On the first compacted rig run the model answered "which values came from a
    tool call THIS turn?" by listing two tools it had called four turns earlier;
    the same prompt on an uncompacted run answered "none of them" correctly. A
    bare list of tool names in context reads as current activity, so every key
    that carries past activity has to say so in its own name, and the contract
    has to forbid answering a current-turn question from the block. This test
    cannot prove the model complies -- only that the framing is present.
    """
    from microclaw.conversation import _checkpoint

    history = [
        {"role": "user", "content": "measure the exposure"},
        {"role": "assistant", "content": [
            {"type": "tool_use", "id": "c0", "name": "get_exposure", "input": {}}]},
        {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "c0", "content": "{}"}]},
        {"role": "assistant", "content": [{"type": "text", "text": "10 ms"}]},
    ]

    text = _checkpoint(history)["content"][0]["text"]
    payload = json.loads(text.split("\n", 1)[1])

    # The tool is recorded, under a key that dates it.
    assert payload["completed_actions_in_earlier_turns"] == [
        {"tool": "get_exposure", "input": {}}
    ]
    assert "completed_actions" not in payload
    assert "user_decisions" not in payload
    for key in payload:
        assert key not in {"artifact_references", "hashes"}, key

    contract = payload["checkpoint_contract"]
    assert "EARLIER turns" in contract
    assert "NOT part of the current turn" in contract
    # The specific failure observed live: answering a current-turn question out
    # of the checkpoint instead of out of the visible messages.
    assert "current turn from this block" in contract


def test_acquisition_writer_coalesces_progress_without_dropping_lifecycle(tmp_path):
    from microclaw.conversation import AcquisitionDiagnosticWriter, AuditLog

    entered = threading.Event()
    release = threading.Event()

    class SlowFsyncAudit(AuditLog):
        def append(self, message):
            # AuditLog's real append performs write + flush + fsync. Blocking
            # immediately before it models that entire synchronous operation.
            entered.set()
            release.wait()
            return super().append(message)

    audit = SlowFsyncAudit(tmp_path / "acq.jsonl")
    writer = AcquisitionDiagnosticWriter(audit, capacity=8)
    lifecycle = [f"lifecycle-{index}" for index in range(6)]
    try:
        writer.submit({"type": "progress", "frame": 0})
        assert entered.wait(1)
        for frame in range(1, 30):
            writer.submit({"type": "progress", "frame": frame})
        for kind in lifecycle:
            writer.submit({"type": kind}, lifecycle=True)
    finally:
        release.set()
        writer.close()

    kinds = [record["type"] for record in audit.records]
    assert set(lifecycle).issubset(kinds)
    assert len([record for record in audit.records if record["type"] == "progress"]) < 30
    assert any(record.get("frame") == 29 for record in audit.records)


def test_acquisition_writer_acknowledges_fsync_and_bounds_blocked_writer(
    tmp_path, monkeypatch,
):
    from microclaw import conversation
    from microclaw.conversation import AcquisitionDiagnosticWriter, AuditLog

    path = tmp_path / "acq.jsonl"
    writer = AcquisitionDiagnosticWriter(AuditLog(path))
    assert writer.submit({"type": "timeout"}, lifecycle=True, acknowledge=True)
    assert json.loads(path.read_text(encoding="utf-8").strip())["type"] == "timeout"
    writer.close()

    entered = threading.Event()
    release = threading.Event()

    class BlockedFsyncAudit(AuditLog):
        def append(self, message):
            entered.set()
            release.wait()
            return super().append(message)

    monkeypatch.setattr(conversation, "DIAGNOSTIC_FLUSH_GRACE_S", 0.03)
    blocked = AcquisitionDiagnosticWriter(BlockedFsyncAudit(tmp_path / "blocked.jsonl"))
    fallbacks = []
    try:
        started = time.monotonic()
        assert not blocked.submit(
            {"type": "timeout"}, lifecycle=True, acknowledge=True,
            fallback=fallbacks.append,
        )
        elapsed = time.monotonic() - started
        assert entered.is_set()
        assert elapsed < 0.15
        assert fallbacks == [{"type": "timeout"}]
    finally:
        release.set()
        blocked.close()


def test_lifecycle_enqueue_and_close_are_bounded_when_audit_hangs(
    tmp_path, monkeypatch,
):
    from microclaw import conversation
    from microclaw.conversation import AcquisitionDiagnosticWriter, AuditLog

    entered = threading.Event()
    release = threading.Event()

    class HungAudit(AuditLog):
        def append(self, message):
            entered.set()
            release.wait()
            return super().append(message)

    monkeypatch.setattr(conversation, "DIAGNOSTIC_ENQUEUE_GRACE_S", 0.02)
    monkeypatch.setattr(conversation, "DIAGNOSTIC_CLOSE_GRACE_S", 0.03)
    fallbacks = []
    writer = AcquisitionDiagnosticWriter(HungAudit(tmp_path / "hung.jsonl"), capacity=1)
    assert writer.submit({"type": "lifecycle-0"}, lifecycle=True, fallback=fallbacks.append)
    assert entered.wait(1)
    assert writer.submit({"type": "lifecycle-1"}, lifecycle=True, fallback=fallbacks.append)
    started = time.monotonic()
    assert not writer.submit(
        {"type": "lifecycle-2"}, lifecycle=True, fallback=fallbacks.append,
    )
    assert time.monotonic() - started < 0.1
    assert fallbacks == [{"type": "lifecycle-2"}]

    started = time.monotonic()
    writer.close()
    assert time.monotonic() - started < 0.1
    assert {record["type"] for record in fallbacks} == {
        "lifecycle-0", "lifecycle-1", "lifecycle-2",
    }
    release.set()


@pytest.mark.parametrize("race", ["empty_after_full", "full_after_displace"])
def test_lifecycle_queue_races_never_escape_submit(monkeypatch, race):
    from microclaw import conversation
    from microclaw.conversation import (
        AcquisitionDiagnosticWriter, AuditLog, _DiagnosticItem,
    )

    writer = AcquisitionDiagnosticWriter(AuditLog(None, enabled=False))
    writer.close()
    writer._closed = False
    displaced = _DiagnosticItem(
        {"type": "displaced"}, lifecycle=True, fallback=lambda record: None,
    )

    class RacingQueue:
        def put_nowait(self, item):
            raise conversation.queue.Full

        def get_nowait(self):
            if race == "empty_after_full":
                raise conversation.queue.Empty
            return displaced

        def task_done(self):
            pass

        def put(self, item, timeout):
            raise conversation.queue.Full

    writer._queue = RacingQueue()
    monkeypatch.setattr(conversation, "DIAGNOSTIC_ENQUEUE_GRACE_S", 0.001)
    fallbacks = []
    assert writer.submit(
        {"type": "new"}, lifecycle=True, fallback=fallbacks.append,
    ) is False
    assert fallbacks == [{"type": "new"}]


def test_estimate_tokens_uses_measured_utf8_ratio():
    # Compact JSON is [{"role":"user","content":"é"}]: 32 UTF-8 bytes.
    assert estimate_tokens([{"role": "user", "content": "é"}]) == 22
