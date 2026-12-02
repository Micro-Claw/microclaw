"""Exercise the low-level MCP server over the SDK's subprocess transport."""

import asyncio
from contextlib import asynccontextmanager
import hashlib
import json
from pathlib import Path
import sys

import anyio
import pytest

from microclaw import agent


LAUNCHER = r"""
import builtins
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import numpy as np

from microclaw import config, credentials, knowledge_manager, session_startup, shortcut, skill_store, tools
from microclaw.__main__ import main
from microclaw.authorization import RigAuthorizationError
from microclaw.image_analysis import image_content
from microclaw.safety import SafetyConstraints

case, directory = sys.argv[1:]
directory = Path(directory)
path = directory / "bounds.yaml"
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
    if case in {"missing", "invalid"}:
        return real_validate(path)
    return config.ConfigValidationResult(
        Path(path),
        SimpleNamespace(constraints=SafetyConstraints(workspace_dir=directory)),
        case != "blocked",
        (),
    )

config.validate_safety_config = validate
if case == "invalid":
    path.write_text("[invalid", encoding="utf-8")

class Controller:
    def __init__(self, *, port, guard):
        assert port == 9876
        assert guard is not None
        (directory / "connected").touch()

    def is_connected(self):
        return case != "unreachable"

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

def state(ctrl, guard):
    return {"x_um": 12.5}

def snap(ctrl, guard):
    print("python stdout noise", flush=True)
    subprocess.run([sys.executable, "-c", "print('child stdout noise')"], check=True)
    return image_content({"mean_intensity": 0.0}, np.zeros((4, 4), dtype=np.uint8))

def slow_execute(name, arguments, ctrl, guard, *, cancel):
    if name != "run_mda":
        return real_execute(name, arguments, ctrl, guard, cancel=cancel)
    (directory / "call-started").touch()
    if cancel.wait(10):
        (directory / "cancel-seen").touch()
        until = time.monotonic() + 10
        while not (directory / "release-worker").exists() and time.monotonic() < until:
            time.sleep(0.01)
    return '{"status": "worker returned"}'

def export(ctrl, guard, **kwargs):
    (directory / "export-called").touch()
    return {"script": "must not be reached over MCP"}

tools.TOOL_REGISTRY["get_system_state"] = state
tools.TOOL_REGISTRY["export_session_script"] = export
tools.TOOL_REGISTRY["snap_and_analyze"] = snap
real_execute = tools.execute_tool
tools.execute_tool = slow_execute
sys.argv = ["microclaw", "--port", "9876", "--safety-config", str(path), "mcp"]
main()
"""


@asynccontextmanager
async def _client(tmp_path, case="ready", *, errors=None):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def on_message(message):
        if errors is not None and isinstance(message, Exception):
            errors.append(str(message))

    params = StdioServerParameters(
        command=sys.executable,
        args=["-c", LAUNCHER, case, str(tmp_path)],
        cwd=Path(__file__).resolve().parents[1],
    )
    with (tmp_path / "stderr.log").open("w+", encoding="utf-8") as stderr:
        async with stdio_client(params, errlog=stderr) as (read, write):
            async with ClientSession(read, write, message_handler=on_message) as client:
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
                assert {tool.name for tool in tools} == {"microclaw_start", *(s["name"] for s in TOOLS)}
                assert all("cache_control" not in tool.model_dump() for tool in tools)
                text = (await client.call_tool("microclaw_start")).content[0].text
                assert text.startswith("You are MicroClaw")
                assert "test_sample" in text
                assert "this rig's profile is incomplete" in text
                assert "Test publisher skill discovery" in text
                assert "This host cannot show" in text
                assert '## Current system state\n\n{"x_um": 12.5}' in text
                assert (await client.call_tool("microclaw_start")).content[0].text == text
                assert [prompt.name for prompt in (await client.list_prompts()).prompts] == ["start"]
                assert (await client.get_prompt("start")).messages[0].content.text == text
                result = await client.call_tool("snap_and_analyze")
                assert isinstance(result.content[0], types.TextContent)
                assert json.loads(result.content[0].text) == {"mean_intensity": 0.0}
                assert isinstance(result.content[1], types.ImageContent)
                assert result.content[1].mime_type == "image/png"
                assert result.content[1].data.startswith("iVBOR")
                await client.send_ping()
                assert not errors, f"Non-JSON-RPC stdout: {errors}"

    asyncio.run(run())
    stderr = (tmp_path / "stderr.log").read_text(encoding="utf-8")
    assert "python stdout noise" in stderr
    assert "child stdout noise" in stderr


@pytest.mark.parametrize(("case", "diagnostic", "action", "connected", "validated"), [
    ("missing", "No safety config at", "once to set this machine up", False, False),
    ("blocked", "are not valid and reviewed", "once to set this machine up", False, False),
    ("invalid", "are not valid and reviewed", "once to set this machine up", False, False),
    ("unreachable", "Could not connect to Micro-Manager", "enable its ZMQ server", True, False),
    ("unauthorized", "Test rig authorization refused.", "Review the rig and its security bounds", True, True),
])
def test_startup_failures_allow_handshake(tmp_path, case, diagnostic, action, connected, validated):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, case) as client:
                assert (await client.initialize()).server_info.name == "MicroClaw"
                assert [tool.name for tool in (await client.list_tools()).tools] == ["microclaw_start"]
                text = (await client.call_tool("microclaw_start")).content[0].text
                assert diagnostic in text
                assert action in text
                assert "restart the MCP server" in text

    asyncio.run(run())
    assert (tmp_path / "connected").exists() == connected
    assert (tmp_path / "validated").exists() == validated


def test_export_session_script_refuses_over_mcp(tmp_path):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path) as client:
                await client.initialize()
                result = await client.call_tool("export_session_script", {})
                payload = json.loads(result.content[0].text)
                assert "not available over MCP" in payload["error"]
                assert "`microclaw serve`" in payload["error"]

    asyncio.run(run())
    assert not (tmp_path / "export-called").exists(), "the export tool ran over MCP"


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
                assert "`microclaw serve`" in payload["confirmation"]
                assert "should_not_save" not in (tmp_path / "knowledge.yaml").read_text(encoding="utf-8")

    asyncio.run(run())
    stderr = (tmp_path / "stderr.log").read_text(encoding="utf-8")
    assert "Declined confirmation (knowledge): Save knowledge samples/should_not_save" in stderr


def test_mcp_does_not_register_shortcut_pause(tmp_path):
    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path, "missing") as client:
                await client.initialize()

    asyncio.run(run())
    assert not (tmp_path / "pause-registered").exists()


def test_host_cancel_sets_event_and_waits_for_worker(tmp_path):
    async def wait_for_marker(name):
        while not (tmp_path / name).exists():
            await anyio.sleep(0.01)

    async def run():
        with anyio.fail_after(20):
            async with _client(tmp_path) as client:
                await client.initialize()
                call = asyncio.create_task(client.call_tool("run_mda"))
                await wait_for_marker("call-started")
                call.cancel()  # The SDK sends notifications/cancelled over stdio.
                with pytest.raises(asyncio.CancelledError):
                    await call
                await wait_for_marker("cancel-seen")
                next_call = asyncio.create_task(client.call_tool("get_system_state"))
                try:
                    await client.send_ping()
                    assert not next_call.done()
                finally:
                    (tmp_path / "release-worker").touch()
                result = await next_call
                assert json.loads(result.content[0].text) == {"x_um": 12.5}

    asyncio.run(run())
