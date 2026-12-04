"""Exercise the low-level MCP server over the SDK's subprocess transport."""

import ast
import asyncio
from contextlib import asynccontextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import anyio
import pytest

from microclaw import agent


LAUNCHER = r"""
import builtins
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import numpy as np

from microclaw import config, credentials, knowledge_manager, paths, session_startup, shortcut, skill_store, tools
from microclaw.__main__ import main
from microclaw.authorization import RigAuthorizationError
from microclaw.image_analysis import image_content
from microclaw.safety import SafetyConstraints, StageConstraints

case, directory = sys.argv[1:]
directory = Path(directory)
os.environ["XDG_DATA_HOME"] = str(directory / "data")
os.environ["LOCALAPPDATA"] = str(directory / "data")
from microclaw import mcp_cards, mcp_server
mcp_server.JOB_WAIT_S = 2 if case == "cancel" else 0.3
mcp_server.CARD_HANDSHAKE_TIMEOUT_S = 0.8 if case == "handshake" else 8
if case == "visible-timeout":
    mcp_cards.CONFIRM_TIMEOUT_S = 0.75
path = directory / "bounds.yaml"
setup = case.startswith("setup-")
if setup:
    paths.default_safety_config = config.default_safety_config = lambda: path
    mcp_server.default_safety_config = paths.default_safety_config
if case == "setup-blocked":
    path.write_text("[invalid", encoding="utf-8")
knowledge_manager.KNOWLEDGE_PATH = directory / "knowledge.yaml"
knowledge_manager.KNOWLEDGE_PATH.write_text("samples: {test_sample: {medium: water}}", encoding="utf-8")
skill_store.discovery_text = lambda: "Test publisher skill discovery."

def unexpected(*args, **kwargs):
    raise AssertionError("MCP attempted to load or write local credentials")

credentials.load_api_key = unexpected
credentials.save_api_key = unexpected

def unexpected_input(*args, **kwargs):
    (directory / "input-called").touch()
    raise AssertionError("MCP called input()")

builtins.input = unexpected_input

def unexpected_pause():
    (directory / "pause-registered").touch()

shortcut.pause_on_exit = unexpected_pause

real_validate = config.validate_safety_config

def validate(path):
    if setup or case in {"missing", "invalid"}:
        return real_validate(path)
    return config.ConfigValidationResult(
        Path(path),
        SimpleNamespace(constraints=SafetyConstraints(
            workspace_dir=str(directory),
            stage=StageConstraints(x_min=-10, x_max=10, y_min=-10, y_max=10,
                                   z_min=-10, z_max=10),
        )),
        case != "blocked",
        (),
    )

config.validate_safety_config = validate
if case == "invalid":
    path.write_text("[invalid", encoding="utf-8")

class Controller:
    def __init__(self, *, port, guard):
        assert port == 9876
        assert (guard is None) == setup
        self.core = object()
        (directory / "connected").touch()

    def is_connected(self):
        return case not in {"unreachable", "setup-unreachable"}

if setup:
    session_startup.MicroscopeController = Controller
    from microclaw import setup_tools
    setup_tools.enumerate_rig = lambda core: {
        "facts": {"core_device_assignments": {"focus": "Z"},
                  "devices": [{"label": "Z", "device_type": "StageDevice"}]},
    }

def controller_factory(port, parsed):
    return real_connect(port, parsed, controller_factory=Controller)

def validate_rig(ctrl, parsed, *, guard):
    assert isinstance(ctrl, Controller)
    assert guard._c is parsed.constraints
    (directory / "validated").touch()
    if case == "unauthorized":
        raise RigAuthorizationError("Test rig authorization refused.")

real_connect = session_startup.connect_live_rig
session_startup.connect_live_rig = controller_factory
session_startup.validate_live_rig = validate_rig

@tools.emits_nothing
def state(ctrl, guard):
    if case == "confirmation-without-job":
        with ThreadPoolExecutor(max_workers=1) as executor:
            approved = executor.submit(
                tools.CONFIRM_FN, "Confirm from a fresh thread", "test",
            ).result()
        return {"approved": approved}
    with (directory / "state-reads").open("a") as stream:
        stream.write("state\n")
    return {"x_um": 12.5}

@tools.emits(tools.snap_and_analyze._microclaw_emitter)
def snap(ctrl, guard):
    print("python stdout noise", flush=True)
    subprocess.run([sys.executable, "-c", "print('child stdout noise')"], check=True)
    result = image_content({"mean_intensity": 0.0, "min_snr": 17.25},
                           np.zeros((4, 4), dtype=np.uint8))
    if case == "export-record":
        result.append({"type": "text", "text": "additional snap detail"})
    return result

@tools.emits(tools.run_mda._microclaw_emitter)
def slow_mda(ctrl, guard, settings=None):
    with (directory / "acquisition-calls").open("a") as stream:
        stream.write("run_mda\n")
    tools._emit_acquisition_diagnostic(
        {"type": "acquisition_progress", "frames_accounted": 1,
         "dataset_path": "test-acquisition"}, lifecycle=True, acknowledge=True,
    )
    (directory / "call-started").touch()
    cancel = tools._ACQUISITION_EVENT_CONTEXT.cancel
    until = time.monotonic() + 10
    while not (directory / "release-worker").exists() and time.monotonic() < until:
        if cancel.is_set():
            (directory / "cancel-seen").touch()
        time.sleep(0.01)
    (directory / "worker-ended").touch()
    outcome = "cancelled" if cancel.is_set() and case == "cancel" else "completed"
    # Like run_mda's real finish record: an outcome and no frame count.
    tools._emit_acquisition_diagnostic(
        {"type": "acquisition_finished", "outcome": outcome}, lifecycle=True, acknowledge=True,
    )
    result = {"outcome": outcome}
    if settings is not None:
        result["resolved_settings"] = {"root": str(directory / "resolved-mda")}
    return result


@tools.emits(tools.move_stage_xy._microclaw_emitter)
def move_xy(ctrl, guard, x_um, y_um):
    return {"x_um": x_um, "y_um": y_um}


tools.TOOL_REGISTRY["move_stage_xy"] = move_xy
tools.TOOL_REGISTRY["get_system_state"] = state
tools.TOOL_REGISTRY["snap_and_analyze"] = snap
tools.TOOL_REGISTRY["run_mda"] = slow_mda
real_execute = tools.execute_tool

def count_execute(name, *args, **kwargs):
    with (directory / "dispatches").open("a") as stream:
        stream.write(name + "\n")
    if case == "export-dispatch-error" and name == "snap_and_analyze":
        raise RuntimeError("dispatch failed\nsecond line")
    if case == "export-record" and name == "export_session_script":
        snap_result = kwargs["records"][1]["content"][0]["content"]
        assert snap_result == [
            {"type": "text", "text": '{"mean_intensity": 0.0, "min_snr": 17.25}'},
            {"type": "text", "text": "additional snap detail"},
        ], [block["type"] for block in snap_result]
    return real_execute(name, *args, **kwargs)

tools.execute_tool = count_execute
sys.argv = ["microclaw", "--port", "9876"]
if not setup or case == "setup-explicit":
    sys.argv += ["--safety-config", str(path)]
sys.argv += ["mcp"]
main()
"""


@asynccontextmanager
async def _client(tmp_path, case="ready", *, errors=None, name="test-host", ui=False,
                  cwd=None):
    from mcp import ClientSession, StdioServerParameters, types
    from mcp.client.stdio import stdio_client

    async def on_message(message):
        if errors is not None and isinstance(message, Exception):
            errors.append(str(message))

    async def on_elicitation(*args):
        (tmp_path / "elicitation-called").touch()
        raise AssertionError("MCP requested elicitation")

    params = StdioServerParameters(
        command=sys.executable,
        args=["-c", LAUNCHER, case, str(tmp_path)],
        cwd=cwd or Path(__file__).resolve().parents[1],
    )
    with (tmp_path / f"{name}.stderr.log").open("a", encoding="utf-8") as stderr:
        async with stdio_client(params, errlog=stderr) as (read, write):
            async with ClientSession(
                read, write, message_handler=on_message, elicitation_callback=on_elicitation,
                client_info=types.Implementation(name=name, version="1"),
                extensions={"io.modelcontextprotocol/ui": {}} if ui else None,
            ) as client:
                yield client


@pytest.fixture(autouse=True)
def require_mcp(request):
    if request.node.name != "test_serve_system_prompt_matches_base_commit":
        pytest.importorskip("mcp")


def test_serve_system_prompt_matches_base_commit():
    # sha256 of the UTF-8 SYSTEM_PROMPT in d97aff1, with its built-in skill catalog.
    expected = "ea25b64a6cd63e75abd967a4779bd2487a0681329b03207bb047c6ac73e2d99d"
    blocks = agent._system_blocks(setup_mode=False)
    assert hashlib.sha256(blocks[0]["text"].encode("utf-8")).hexdigest() == expected


def test_stdio_start_and_image_keep_stdout_parseable(tmp_path):
    from mcp import types
    from microclaw.tools_schema import TOOLS

    errors = []

    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, errors=errors) as client:
                init = await client.initialize()
                assert "Call microclaw_start first" in init.instructions
                assert len(init.instructions) < 1000
                tools = (await client.list_tools()).tools
                assert {tool.name for tool in tools} == {
                    "microclaw_start", "microclaw_wait", "microclaw_jobs", "microclaw_stop",
                    "microclaw_answer", "microclaw_card_status", "microclaw_card_event",
                    *(s["name"] for s in TOOLS),
                }
                assert all("cache_control" not in tool.model_dump() for tool in tools)
                text = (await client.call_tool("microclaw_start")).content[0].text
                assert text.startswith("You are MicroClaw")
                assert "test_sample" in text
                assert "this rig's profile is incomplete" in text
                assert 'save_knowledge(category="rig", key=<topic>)' in text
                assert "approves each save in a card" in text
                assert "Test publisher skill discovery" in text
                assert "Only the person can answer" in text
                assert "use Claude Desktop's Chat tab, or use `microclaw serve`" in text
                assert '## Current system state\n\n{"x_um": 12.5}' in text
                assert (await client.call_tool("microclaw_start")).content[0].text == text
                assert [prompt.name for prompt in (await client.list_prompts()).prompts] == ["start"]
                assert (await client.get_prompt("start")).messages[0].content.text == text
                result = await client.call_tool("snap_and_analyze")
                assert isinstance(result.content[0], types.TextContent)
                assert json.loads(result.content[0].text) == {"mean_intensity": 0.0, "min_snr": 17.25}
                assert isinstance(result.content[1], types.ImageContent)
                assert result.content[1].mime_type == "image/png"
                assert result.content[1].data.startswith("iVBOR")
                await client.send_ping()
                assert not errors, f"Non-JSON-RPC stdout: {errors}"

    asyncio.run(run())
    stderr = (tmp_path / "test-host.stderr.log").read_text(encoding="utf-8")
    assert "python stdout noise" in stderr
    assert "child stdout noise" in stderr


@pytest.mark.parametrize(("case", "diagnostic", "action", "connected", "validated"), [
    ("missing", "No safety config at", "--safety-config", False, False),
    ("blocked", "invalid or unreviewed", "--safety-config", False, False),
    ("invalid", "invalid or unreviewed", "--safety-config", False, False),
    ("unreachable", "Could not connect to Micro-Manager", "enable its ZMQ server", True, False),
    ("unauthorized", "Test rig authorization refused.", "Review the rig and its security bounds", True, True),
])
def test_startup_failures_allow_handshake(tmp_path, case, diagnostic, action, connected, validated):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, case) as client:
                assert (await client.initialize()).server_info.name == "MicroClaw"
                assert [tool.name for tool in (await client.list_tools()).tools] == [
                    "microclaw_start", "microclaw_answer", "microclaw_card_status", "microclaw_card_event",
                ]
                text = (await client.call_tool("microclaw_start")).content[0].text
                assert diagnostic in text
                assert action in text
                assert "quit Claude Desktop fully and open it again" in text

    asyncio.run(run())
    assert (tmp_path / "connected").exists() == connected
    assert (tmp_path / "validated").exists() == validated


def test_export_records_image_and_json_with_visible_job_ids(tmp_path):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, "export-record") as client:
                await client.initialize()
                start = await client.call_tool("microclaw_start")
                image = await client.call_tool("snap_and_analyze")
                state = _payload(await client.call_tool("move_stage_xy", {"x_um": 3, "y_um": 4}))
                args = {"output_path": "routine.py"}
                export = _payload(await client.call_tool("export_session_script", args))
                assert "error" not in export, export
                assert len(start.content) == 1
                assert "job_id" not in start.content[0].text
                snap_id = json.loads(image.content[-1].text)["job_id"]
                assert export["recorded_calls"] == [
                    {"tool": "snap_and_analyze", "tool_use_id": snap_id},
                    {"tool": "move_stage_xy", "tool_use_id": state["job_id"]},
                ]
                assert export["emitted_tool_use_ids"] == [snap_id, state["job_id"]]
                source = (tmp_path / "routine.py").read_text(encoding="utf-8")
                ast.parse(source)
                assert "MicroClaw MCP server process" in source.splitlines()[1]
                assert "across every conversation" in source.splitlines()[1]
                assert "compute_stats(image, min_snr=17.25)" in source
                assert source.index("# RECORDED TOOL: snap_and_analyze") < source.index(
                    "# RECORDED TOOL: move_stage_xy"
                )

    asyncio.run(run())


def test_export_selects_visible_job_id_and_refuses_unknown_id(tmp_path):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path) as client:
                await client.initialize()
                image = await client.call_tool("snap_and_analyze")
                await client.call_tool("move_stage_xy", {"x_um": 3, "y_um": 4})
                snap_id = json.loads(image.content[-1].text)["job_id"]
                args = {"output_path": "selected.py", "tool_use_ids": [snap_id]}
                selected = _payload(await client.call_tool("export_session_script", args))
                assert "error" not in selected, selected
                assert selected["emitted_tool_use_ids"] == [snap_id]
                source = (tmp_path / "selected.py").read_text(encoding="utf-8")
                assert "# SKIPPED: move_stage_xy — excluded by tool_use id selection" in source
                assert "core.set_xy_position" not in source
                args["tool_use_ids"] = ["unknown-job"]
                refused = _payload(await client.call_tool("export_session_script", args))
                assert "unknown tool_use id(s): unknown-job" in refused["error"]
                assert (tmp_path / "selected.py").read_text(encoding="utf-8") == source

    asyncio.run(run())


def test_export_while_job_runs_then_replays_finished_calls_in_dispatch_order(tmp_path):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path) as client:
                await client.initialize()
                await client.call_tool("microclaw_start")
                running = _payload(await client.call_tool("run_mda", {"settings": {
                    "n_frames": 1, "interval_s": 0, "exposure_ms": 5,
                }}))
                assert running["status"] == "running"
                job = {"job_id": running["job_id"]}
                clock = _payload(await client.call_tool("get_current_datetime"))
                await client.call_tool("microclaw_jobs")
                try:
                    first = _payload(await client.call_tool(
                        "export_session_script", {"output_path": "during.py"},
                    ))
                    assert "error" not in first, first
                    assert first["recorded_calls"] == [
                        {"tool": "get_current_datetime", "tool_use_id": clock["job_id"]},
                    ]
                    assert "finished calls only" in first["message"]
                    assert first["running_jobs"] == [{"tool": "run_mda", **job}]
                    source = (tmp_path / "during.py").read_text(encoding="utf-8")
                    ast.parse(source)
                    assert "finished calls only" in source
                    assert f"run_mda ({job['job_id']})" in source
                    assert "# RECORDED TOOL: run_mda" not in source
                finally:
                    (tmp_path / "release-worker").touch()
                await client.call_tool("microclaw_wait", job)
                await client.call_tool("microclaw_wait", job)
                second = _payload(await client.call_tool(
                    "export_session_script", {"output_path": "after.py"},
                ))
                assert second["recorded_calls"] == [
                    {"tool": "run_mda", "tool_use_id": job["job_id"]},
                    {"tool": "get_current_datetime", "tool_use_id": clock["job_id"]},
                ]
                assert "running_jobs" not in second
                assert second["emitted_tool_use_ids"] == [job["job_id"]]
                source = (tmp_path / "after.py").read_text(encoding="utf-8")
                assert source.count("# RECORDED TOOL: run_mda") == 1
                assert source.count("_mda_state = _supervise_mda(") == 1
                assert "resolved-mda" in source
                assert "finished calls only" not in source

    asyncio.run(run())


def test_export_skips_job_when_dispatch_raised(tmp_path):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, "export-dispatch-error") as client:
                await client.initialize()
                failed = await client.call_tool("snap_and_analyze")
                assert failed.is_error
                jobs = _payload(await client.call_tool("microclaw_jobs"))
                job_id = jobs["last_finished"]["job_id"]
                exported = _payload(await client.call_tool(
                    "export_session_script", {"output_path": "failed.py"},
                ))
                assert "error" not in exported, exported
                assert json.loads(failed.content[0].text)["job_id"] == job_id
                assert exported["recorded_calls"] == [
                    {"tool": "snap_and_analyze", "tool_use_id": job_id},
                ]
                assert exported["emitted_tool_use_ids"] == []
                assert exported["skipped_failed_calls"] == [{
                    "tool": "snap_and_analyze", "tool_use_id": job_id,
                    "reason": "the recorded call did not succeed: dispatch failed second line",
                }]
                source = (tmp_path / "failed.py").read_text(encoding="utf-8")
                ast.parse(source)
                assert "# SKIPPED: snap_and_analyze" in source
                assert "image = snap_to_numpy(mm)" not in source

    asyncio.run(run())


def test_confirmation_declines_without_input(tmp_path):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path) as client:
                await client.initialize()
                result = await client.call_tool("save_knowledge", {
                    "category": "samples", "key": "should_not_save", "value": {"medium": "oil"},
                })
                assert not (tmp_path / "input-called").exists(), "The stdin confirmation ran"
                payload = json.loads(result.content[0].text)
                assert "User declined to save" in payload["error"]
                assert "This host cannot show a MicroClaw confirmation" in payload["confirmation"]
                assert "Claude Desktop's Chat tab" in payload["confirmation"]
                assert "test-host" in payload["confirmation"]
                assert "should_not_save" not in (tmp_path / "knowledge.yaml").read_text(encoding="utf-8")

    asyncio.run(run())
    stderr = (tmp_path / "test-host.stderr.log").read_text(encoding="utf-8")
    assert "Confirmation audit:" in stderr
    assert not (tmp_path / "elicitation-called").exists()
    record, = _audit_records(tmp_path)
    assert record["decision"].startswith("declined:")
    assert record["kind"] == "knowledge"
    assert record["job_id"]
    assert record["tool_call"]["name"] == "save_knowledge"


def test_confirmation_without_mcp_job_is_declined_and_audited(tmp_path):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, "confirmation-without-job", ui=True) as client:
                await client.initialize()
                state = _payload(await client.call_tool("get_system_state"))
                assert state == {"approved": False, "job_id": state["job_id"]}

    asyncio.run(run())
    record, = _audit_records(tmp_path)
    assert record["job_id"] is None
    assert record["tool_call"] is None
    assert record["decision"] == "declined: No MCP job owns this confirmation."
    assert record["summary"] == "Confirm from a fresh thread"
    assert record["kind"] == "test"


def test_mcp_does_not_register_shortcut_pause(tmp_path):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, "missing") as client:
                await client.initialize()

    asyncio.run(run())
    assert not (tmp_path / "pause-registered").exists()


def _payload(result):
    assert not result.is_error, result
    return json.loads(result.content[0].text)


def _audit_records(directory):
    return [
        json.loads(line)
        for path in directory.rglob("*_confirmations.jsonl")
        for line in path.read_text(encoding="utf-8").splitlines()
    ]


async def _marker(directory, name):
    while not (directory / name).exists():
        await anyio.sleep(0.01)


SAVE = {"category": "samples", "key": "new_sample", "value": {"medium": "oil"}}


async def _issue_card(client, name="save_knowledge", arguments=SAVE):
    initial = _payload(await client.call_tool(name, arguments))
    assert initial["status"] == "awaiting_confirmation"
    assert "microclaw_wait" in initial["message"]
    job = {"job_id": initial["job_id"]}
    result = await client.call_tool("microclaw_wait", job)
    assert _payload(result)["status"] == "awaiting_confirmation"
    card = result.structured_content
    nonce = card["nonce"]
    assert all(nonce not in block.text for block in result.content if block.type == "text")
    return job, {"card_id": card["card_id"]}, nonce


async def _finish(client, job):
    while True:
        result = _payload(await client.call_tool("microclaw_wait", job))
        if result.get("status") != "running":
            return result


@pytest.mark.parametrize("wait_request", [False, True])
def test_host_cancel_sets_event_and_worker_keeps_running(tmp_path, wait_request):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, "cancel") as client:
                await client.initialize()
                call = asyncio.create_task(client.call_tool("run_mda"))
                await _marker(tmp_path, "call-started")
                if wait_request:
                    job_id = _payload(await call)["job_id"]
                    call = asyncio.create_task(client.call_tool("microclaw_wait", {"job_id": job_id}))
                    await anyio.sleep(0.05)
                call.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await call
                await _marker(tmp_path, "cancel-seen")
                running = _payload(await client.call_tool("microclaw_jobs"))["active"]
                try:
                    assert running["stop_requested"]
                    assert running["stop_honoured"] is None
                    assert not (tmp_path / "worker-ended").exists()
                    blocked = _payload(await client.call_tool("get_system_state"))
                    assert blocked["job_id"] == running["job_id"]
                finally:
                    (tmp_path / "release-worker").touch()
                finished = await _finish(client, {"job_id": running["job_id"]})
                assert finished["stop_honoured"] is True
                assert (tmp_path / "worker-ended").exists()

    asyncio.run(run())


def test_running_job_wait_admission_progress_and_restart(tmp_path):
    async def run():
        progress = []

        async def record_progress(count, total, message):
            progress.append(json.loads(message))

        with anyio.fail_after(20):
            async with _client(tmp_path) as client:
                await client.initialize()
                await client.call_tool("microclaw_start")
                running = _payload(await client.call_tool("run_mda", progress_callback=record_progress))
                assert running["status"] == "running"
                assert running["progress"]["frames_accounted"] == 1
                assert progress[0]["frames_accounted"] == 1
                job = {"job_id": running["job_id"]}
                blocked = _payload(await client.call_tool("get_system_state"))
                assert job["job_id"] in blocked["error"]
                devices = _payload(await client.call_tool("save_knowledge", {
                    "category": "devices", "key": "filter", "value": {"kind": "optical_path_position_map"},
                }))
                assert devices["job_id"] == job["job_id"]
                knowledge = await client.call_tool("get_knowledge", {"category": "samples"})
                assert "test_sample" in knowledge.content[0].text
                start = await client.call_tool("microclaw_start")
                assert '"x_um": 12.5' in start.content[0].text
                dispatches = (tmp_path / "dispatches").read_text(encoding="utf-8")
                waiter = asyncio.create_task(client.call_tool("microclaw_wait", job))
                with anyio.fail_after(0.24):
                    await anyio.sleep(0.04)
                    assert not waiter.done()
                    (tmp_path / "release-worker").touch()
                    # The tool reports no count; the job adds its last progress count.
                    assert _payload(await waiter) == {
                        "outcome": "completed", "frames_accounted": 1, **job,
                    }
                stopped = _payload(await client.call_tool("microclaw_stop", job))
                assert stopped["status"] == "finished"
                assert stopped.get("stop_honoured") is not True
                assert (tmp_path / "dispatches").read_text(encoding="utf-8") == dispatches
                assert (tmp_path / "state-reads").read_text(encoding="utf-8").splitlines() == ["state"]
                assert (tmp_path / "acquisition-calls").read_text(encoding="utf-8").splitlines() == ["run_mda"]
            async with _client(tmp_path) as restarted:
                await restarted.initialize()
                state = _payload(await restarted.call_tool("microclaw_jobs"))
                assert state["active"] is None
                assert state["last_finished"]["job_id"] == job["job_id"]
                assert state["last_finished"]["status"] == "recovered"
                assert state["last_finished"]["progress"]["dataset_path"] == "test-acquisition"
                # The last record is not a teardown: the server ended before the
                # run did, so Micro-Manager may have saved more than recorded.
                assert "ended before the acquisition did" in state["last_finished"]["message"]

    asyncio.run(run())
    assert not list(tmp_path.rglob("*_history.jsonl"))


@pytest.mark.parametrize("recorded", [True, False])
def test_interrupted_recovery_uses_the_run_submission_record(tmp_path, recorded):
    from microclaw.mcp_server import _recover_acquisition

    # _run_acquisition logs these targets with acquisition_event_submission,
    # before dispatch. Later progress records only carry counts and path.
    records = [{
        "type": "acquisition_event_submission", "tool_call_id": "older",
        "dataset_path": "old", "frames_planned": 5,
        "restoration_targets": [{"device": "OldStage", "restore": "entry"}],
    }]
    if recorded:
        records.append({
            "type": "acquisition_event_submission", "tool_call_id": "current",
            "dataset_path": "data", "frames_planned": 12,
            "restoration_targets": [{"device": "Light", "property": "Power", "restore": "entry"}],
        })
    records.append({
        "type": "acquisition_progress", "tool_call_id": "current", "phase": "acquiring",
        "dataset_path": "data", "frames_planned": 12, "frames_accounted": 3,
    })
    path = tmp_path / "x_microclaw_acquisitions.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in records), encoding="utf-8")
    message = _recover_acquisition(tmp_path)["message"]
    assert "Restoration after the run was not confirmed" in message
    assert "OldStage" not in message
    assert ("Light.Power (restore: entry)" in message) is recorded


@pytest.mark.parametrize("fail_write", [False, True])
def test_stdio_observer_logs_eof_and_chains_signals_on_stderr(tmp_path, capsys, monkeypatch, fail_write):
    import signal
    from datetime import datetime
    from microclaw import mcp_server
    from microclaw.conversation import AuditLog

    path = tmp_path / "test_acquisitions.jsonl"
    audit = AuditLog(path)
    handled = []

    def previous(signum, frame):
        if not fail_write:
            last = json.loads(path.read_text(encoding="utf-8").splitlines()[-1])
            assert last["type"] == "server_signal"
            assert last["signal"] == signal.Signals(signum).name
            assert last["pid"] == os.getpid()
        handled.append(signum)

    if fail_write:
        def fail(_record):
            raise OSError("disk unavailable")
        monkeypatch.setattr(audit, "append", fail)

    async def stdin():
        yield "request\n"

    async def serve():
        with mcp_server._observe_stdio(stdin(), audit) as lines:
            assert [line async for line in lines] == ["request\n"]
            for signum in observed:
                signal.raise_signal(signum)

    observed = [signal.SIGINT, signal.SIGTERM]
    if hasattr(signal, "SIGBREAK"):
        observed.append(signal.SIGBREAK)
    old = {signum: signal.signal(signum, previous) for signum in observed}
    try:
        asyncio.run(serve())
        assert all(signal.getsignal(signum) is previous for signum in observed)
    finally:
        for signum, handler in old.items():
            signal.signal(signum, handler)
    assert handled == observed
    output = capsys.readouterr()
    assert output.out == ""
    events = []
    for line in output.err.splitlines():
        stamp, event = line.split(" ", 1)
        assert datetime.fromisoformat(stamp).utcoffset() is not None
        events.append(event)
    assert events == ["MCP stdin EOF", *(f"MCP received {sig.name}" for sig in observed)]


def test_recovery_after_teardown_keeps_the_plain_message(tmp_path):
    from microclaw.mcp_server import _recover_acquisition

    records = [
        {"type": "acquisition_progress", "tool_call_id": "j", "frames_accounted": 12,
         "dataset_path": "d"},
        {"type": "acquisition_teardown_completion", "tool_call_id": "j"},
    ]
    (tmp_path / "x_microclaw_acquisitions.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    recovered = _recover_acquisition(tmp_path)
    assert recovered["status"] == "recovered"
    assert "ended before" not in recovered["message"]

    lifecycle = [
        {"type": "server_start", "at": "2026-12-03T10:00:00+00:00", "pid": 42},
        {"type": "server_stdin_eof", "at": "2026-12-03T10:01:00+00:00", "pid": 42},
        {"type": "server_signal", "signal": "SIGBREAK", "at": "2026-12-03T10:01:01+00:00", "pid": 42},
    ]
    (tmp_path / "x_microclaw_acquisitions.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in [lifecycle[0], *records, *lifecycle[1:]]),
        encoding="utf-8",
    )
    (tmp_path / "y_microclaw_acquisitions.jsonl").write_text(
        json.dumps({**lifecycle[0], "pid": 43}) + "\n", encoding="utf-8",
    )
    assert _recover_acquisition(tmp_path) == recovered


def test_progress_keeps_count_through_records_that_omit_it(tmp_path):
    # A cancelled MDA's finish and teardown records carry no count (92b gate,
    # G5); the job must still report the last one the progress carried.
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, "cancel") as client:
                await client.initialize()
                running = _payload(await client.call_tool("run_mda"))
                job = {"job_id": running["job_id"]}
                stop = asyncio.create_task(client.call_tool("microclaw_stop", job))
                await _marker(tmp_path, "cancel-seen")
                (tmp_path / "release-worker").touch()
                stopped = _payload(await stop)
                assert stopped["stop_honoured"] is True
                assert stopped["progress"]["frames_accounted"] == 1
                assert stopped["progress"]["type"] == "acquisition_finished"

    asyncio.run(run())


def test_stop_reports_when_worker_finishes_without_honouring_it(tmp_path):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path) as client:
                await client.initialize()
                running = _payload(await client.call_tool("run_mda"))
                job = {"job_id": running["job_id"]}
                stop = asyncio.create_task(client.call_tool("microclaw_stop", job))
                await _marker(tmp_path, "cancel-seen")
                (tmp_path / "release-worker").touch()
                stopped = _payload(await stop)
                assert stopped["status"] == "finished"
                assert stopped["stop_requested"] is True
                assert stopped["stop_honoured"] is False
                assert "did not stop" in stopped["stop_note"]
                assert (tmp_path / "worker-ended").exists()

    asyncio.run(run())


def test_stdio_eof_writes_diagnostic_file_and_leaves_stdout_empty(tmp_path):
    from datetime import datetime, timedelta

    with subprocess.Popen(
        [sys.executable, "-c", LAUNCHER, "ready", str(tmp_path)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        cwd=Path(__file__).resolve().parents[1], text=True, encoding="utf-8",
    ) as process:
        stdout, stderr = process.communicate(input="", timeout=20)
        assert process.returncode == 0, stderr
    assert stdout == ""
    assert "MCP stdin EOF" in stderr
    path, = tmp_path.rglob("*_microclaw_acquisitions.jsonl")
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [record["type"] for record in records] == ["server_start", "server_stdin_eof"]
    for record in records:
        assert record["pid"] == process.pid
        assert datetime.fromisoformat(record["at"]).utcoffset() == timedelta(0)
        assert "tool_call_id" not in record


def test_transport_eof_does_not_stop_job(tmp_path, monkeypatch):
    from mcp.client import stdio
    from mcp.shared.exceptions import MCPError

    processes = []
    spawn = stdio._create_platform_compatible_process

    async def capture_process(*args, **kwargs):
        process = await spawn(*args, **kwargs)
        processes.append(process)
        return process

    monkeypatch.setattr(stdio, "_create_platform_compatible_process", capture_process)

    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, "cancel") as client:
                await client.initialize()
                await client.list_tools()
                call = asyncio.create_task(client.call_tool("run_mda"))
                await _marker(tmp_path, "call-started")
                process, = processes
                await process.stdin.aclose()
                await anyio.sleep(0.1)
                (tmp_path / "release-worker").touch()
                try:
                    result = await call
                except MCPError as exc:
                    assert "Connection closed" in str(exc)
                else:
                    payload = _payload(result)
                    assert payload == {
                        "outcome": "completed", "frames_accounted": 1, "job_id": payload["job_id"],
                    }
                await _marker(tmp_path, "worker-ended")
                assert not (tmp_path / "cancel-seen").exists()

    asyncio.run(run())
    assert "MCP stdin EOF" in (tmp_path / "test-host.stderr.log").read_text(encoding="utf-8")


def test_confirmation_visible_and_answered_through_second_process(tmp_path):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, ui=True) as model, _client(
                tmp_path, "missing", name="claude-ai", cwd=tmp_path,
            ) as app:
                await model.initialize()
                await app.initialize()
                listed = {tool.name: tool for tool in (await model.list_tools()).tools}
                for tool in ("microclaw_answer", "microclaw_card_status", "microclaw_card_event"):
                    assert listed[tool].meta["ui"]["visibility"] == ["app"]
                uri = listed["microclaw_wait"].meta["ui"]["resourceUri"]
                resource, = (await app.read_resource(uri)).contents
                assert resource.mime_type == "text/html;profile=mcp-app"
                assert "microclaw_card_status" in resource.text

                job, card, nonce = await _issue_card(model)
                answer = {**card, "nonce": nonce, "approve": True}
                stored, = tmp_path.rglob(f'{card["card_id"]}.json')
                assert nonce not in stored.read_text(encoding="utf-8")
                assert "error" in _payload(await app.call_tool("microclaw_answer", answer))
                event = {**card, "event": "tool_result_received"}
                assert _payload(await app.call_tool("microclaw_card_event", event))["visible"]
                refused = _payload(await model.call_tool("microclaw_answer", answer))
                assert "Code tab" in refused["error"]
                assert _payload(await app.call_tool("microclaw_card_status", card)) == {
                    "decision": None, "visible": True,
                }
                assert _payload(await app.call_tool("microclaw_answer", answer)) == {"decision": "approved"}
                assert "error" not in await _finish(model, job)
                restored = _payload(await app.call_tool("microclaw_card_status", card))
                assert restored["decision"] == "approved"
                assert "error" in _payload(await app.call_tool("microclaw_answer", answer))
                record, = _audit_records(tmp_path)
                assert record["job_id"] == job["job_id"]
                assert record["tool_call"] == {"name": "save_knowledge", "arguments": SAVE}
                assert record["decision"] == "approved"

    asyncio.run(run())
    assert "new_sample" in (tmp_path / "knowledge.yaml").read_text(encoding="utf-8")
    assert not (tmp_path / "elicitation-called").exists()


@pytest.mark.parametrize("resolution", ["stop", "handshake", "code", "code-event", "visible-timeout"])
def test_confirmation_declined_and_late_click_refused(tmp_path, resolution):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, resolution, ui=True) as model, _client(
                tmp_path, resolution, name="claude-ai",
            ) as app:
                await model.initialize()
                await app.initialize()
                job, card, nonce = await _issue_card(model)
                if resolution in {"stop", "visible-timeout"}:
                    _payload(await app.call_tool("microclaw_card_event", {
                        **card, "event": "tool_result_received",
                    }))
                if resolution == "stop":
                    stopped = _payload(await model.call_tool("microclaw_stop", job))
                    assert stopped["stop_honoured"] is True
                elif resolution == "code":
                    _payload(await model.call_tool("microclaw_card_status", card))
                elif resolution == "code-event":
                    _payload(await model.call_tool("microclaw_card_event", {
                        **card, "event": "tool_result_received",
                    }))
                result = await _finish(model, job)
                assert "User declined" in result["error"]
                reason = {"stop": "stopped", "handshake": "did not appear",
                          "code": "Code tab", "code-event": "Code tab",
                          "visible-timeout": "timeout"}[resolution]
                assert reason in result["confirmation"]
                before = _payload(await app.call_tool("microclaw_card_status", card))["decision"]
                assert reason in before
                click = await app.call_tool("microclaw_answer", {**card, "nonce": nonce, "approve": True})
                assert "error" in _payload(click)
                after = _payload(await app.call_tool("microclaw_card_status", card))["decision"]
                assert before == after
                record, = _audit_records(tmp_path)
                assert record["job_id"] == job["job_id"]
                assert record["decision"] == after

    asyncio.run(run())
    assert "new_sample" not in (tmp_path / "knowledge.yaml").read_text(encoding="utf-8")

@pytest.mark.parametrize("case", ["setup-missing", "setup-blocked", "setup-explicit", "setup-unreachable"])
def test_desktop_setup_startup(tmp_path, case):
    from microclaw.setup_tools import SETUP_TOOL_SCHEMAS

    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, case) as client:
                await client.initialize()
                names = {tool.name for tool in (await client.list_tools()).tools}
                text = (await client.call_tool("microclaw_start")).content[0].text
                if case in {"setup-explicit", "setup-unreachable"}:
                    assert names == {"microclaw_start", "microclaw_card_status",
                                     "microclaw_card_event", "microclaw_answer"}
                    assert "quit Claude Desktop fully and open it again" in text
                    assert ("--safety-config" if case == "setup-explicit" else "ZMQ") in text
                    return
                expected = {schema["name"] for schema in SETUP_TOOL_SCHEMAS}
                if case == "setup-blocked":
                    expected.remove("write_security_config")
                    assert "invalid or unreviewed" in text
                    refused = _payload(await client.call_tool("write_security_config"))
                    assert "SETUP REFUSAL" in refused["error"]
                assert names == expected | {"microclaw_start", "microclaw_wait", "microclaw_jobs",
                                            "microclaw_stop", "microclaw_answer", "microclaw_card_status",
                                            "microclaw_card_event"}
                assert "Security bounds are not set" in text
                assert "Microclaw is in setup mode" in text
                refused = _payload(await client.call_tool("snap_and_analyze"))
                assert "hardware control is locked" in refused["error"]

    asyncio.run(run())
    if case == "setup-blocked":
        assert (tmp_path / "bounds.yaml").read_bytes() == b"[invalid"


@pytest.mark.parametrize("decision", ["approve", "decline", "code"])
def test_desktop_setup_write_card(tmp_path, decision):
    target = tmp_path / "bounds.yaml"

    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, "setup-missing", ui=True) as model, _client(
                tmp_path, "setup-missing", name="claude-ai",
            ) as app:
                await model.initialize()
                await app.initialize()
                for endpoint, position in (("low", 1), ("high", 2)):
                    result = _payload(await model.call_tool("record_proposed_stage_bound", {
                        "axis_id": "Z.z", "endpoint": endpoint, "position_um": position,
                    }))
                    assert "error" not in result
                result = _payload(await model.call_tool("set_proposed_acquisition_prompts", {
                    "confirm_above_frames": 500, "confirm_above_duration_s": 1200,
                }))
                assert "error" not in result
                job, card, nonce = await _issue_card(model, "write_security_config", {})
                assert not target.exists()
                answer = {**card, "nonce": nonce, "approve": decision != "decline"}
                if decision == "code":
                    event = await model.call_tool("microclaw_card_event", {
                        **card, "event": "tool_result_received",
                    })
                    assert "Code tab" in _payload(event)["decision"]
                    assert "Chat" in _payload(await model.call_tool("microclaw_answer", answer))["error"]
                else:
                    event = await app.call_tool("microclaw_card_event", {
                        **card, "event": "tool_result_received",
                    })
                    assert _payload(event)["visible"]
                    assert _payload(await app.call_tool("microclaw_answer", answer)) == {
                        "decision": {"approve": "approved", "decline": "declined"}[decision],
                    }
                result = await _finish(model, job)
                if decision != "approve":
                    assert "SETUP REFUSAL" in result["error"]
                    assert not target.exists()
                    return
                assert result["restart_required"]
                assert "quit Claude Desktop fully and open it again" in result["message"]
                saved = target.read_bytes()
                assert b"reviewed: true" in saved
                assert "error" in _payload(await app.call_tool("microclaw_answer", answer))
                for client in (model, app):
                    retry = _payload(await client.call_tool("write_security_config"))
                    assert retry["restart_required"]
                assert target.read_bytes() == saved

    asyncio.run(run())


def test_desktop_setup_retires_when_config_appears(tmp_path):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, "setup-missing") as client:
                await client.initialize()
                assert "error" not in _payload(await client.call_tool("list_stage_axes"))
                target = tmp_path / "bounds.yaml"
                target.write_bytes(b"written externally")
                result = _payload(await client.call_tool("review_security_config"))
                assert result["restart_required"]
                names = {tool.name for tool in (await client.list_tools()).tools}
                assert "write_security_config" not in names
                assert "snap_and_analyze" not in names
                assert "active" in _payload(await client.call_tool("microclaw_jobs"))
                target.unlink()
                assert _payload(await client.call_tool("write_security_config"))["restart_required"]

    asyncio.run(run())
