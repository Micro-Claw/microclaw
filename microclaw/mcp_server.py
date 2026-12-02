"""MicroClaw's low-level stdio MCP server.

In 92a a cancelled call's thread keeps running until the tool returns, and the next call waits for it. 92b's jobs replace this.
"""

import asyncio
import json
import os
import sys
import threading
from contextlib import ExitStack

import anyio
from mcp import types
from mcp.os.win32.utilities import rebind_std_handle_to_fd
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

START_TOOL = "microclaw_start"
INSTRUCTIONS = (
    "Call microclaw_start first in each conversation to get MicroClaw's operating "
    "guidance and current microscope state. Call it again to refresh that context."
)
# design/92: export reads the session's tool-call records, which this server
# does not keep yet (its own block). Refused rather than published broken: an
# export from an empty record would hand the user a script that omits the run.
EXPORT_REFUSED = (
    "export_session_script is not available over MCP yet: this server does not "
    "keep the session record the export is built from. Use `microclaw serve` to "
    "export a standalone script."
)
CONFIRMATION_DECLINED = (
    "This host cannot show a MicroClaw confirmation yet, so it was declined. "
    "Use `microclaw serve` for this step."
)


def _startup(args):
    from microclaw.authorization import RigAuthorizationError
    from microclaw.session_startup import (
        MicroManagerConnectionError, classify_safety_config, connect_live_rig,
        restricted_setup_diagnostic,
    )

    restart = "Then restart the MCP server."
    setup = f"Run `microclaw serve` once to set this machine up. {restart}"
    try:
        result = classify_safety_config(args)
    except Exception as exc:
        return None, f"Could not validate the safety config: {exc}\n{setup}"
    if not result.can_start_live_validation:
        diagnostic = restricted_setup_diagnostic(result)
        return None, f"`microclaw serve` startup diagnostic:\n{diagnostic}\n{setup}"
    try:
        return connect_live_rig(args.port, result.parsed), None
    except MicroManagerConnectionError as exc:
        return None, f"{exc}\nStart Micro-Manager and enable its ZMQ server. {restart}"
    except RigAuthorizationError as exc:
        return None, f"{exc}\nReview the rig and its security bounds in `microclaw serve`. {restart}"
    except Exception as exc:
        return None, f"Could not validate the live rig: {exc}\nCheck the Micro-Manager connection and rig configuration. {restart}"


def _content(result):
    if isinstance(result, str):
        return [types.TextContent(type="text", text=result)]
    blocks = []
    for block in result:
        if block["type"] == "image":
            source = block["source"]
            blocks.append(types.ImageContent(
                type="image", data=source["data"], mimeType=source["media_type"],
            ))
        else:
            blocks.append(types.TextContent(type="text", text=block["text"]))
    return blocks


async def _serve(args, stdin, stdout):
    from microclaw import agent, tools
    from microclaw.tools_schema import TOOLS

    schemas = {
        schema["name"]: types.Tool(
            name=schema["name"], description=schema["description"],
            inputSchema=schema["input_schema"],
        )
        for schema in TOOLS
    }
    # This MCP-layer tool has no TOOL_REGISTRY entry and needs no export marker.
    start_tool = types.Tool(
        name=START_TOOL, description=INSTRUCTIONS, inputSchema={"type": "object"},
    )
    lock = asyncio.Lock()
    declined = threading.Event()

    def decline_confirmation(summary, kind="action", subject=None, *, grant_metadata=None):
        print(f"[microclaw] Declined confirmation ({kind}): {summary}", file=sys.stderr)
        declined.set()
        return False

    def execute(name, arguments, rig, cancel):
        declined.clear()
        if name == START_TOOL:
            prompt = "\n\n".join(block["text"] for block in agent._system_blocks(host=True))
            state = tools.execute_tool("get_system_state", {}, *rig, cancel=cancel)
            return f"{prompt}\n\n## Current system state\n\n{state}"

        result = tools.execute_tool(name, arguments, *rig, cancel=cancel)
        if declined.is_set():
            # The tool's own decline message stays as it is; the reason it was
            # declined is added beside it, never spliced into the tool's fields.
            try:
                payload = json.loads(result) if isinstance(result, str) else None
            except ValueError:
                payload = None
            if isinstance(payload, dict):
                payload["confirmation"] = CONFIRMATION_DECLINED
                return json.dumps(payload)
            note = {"type": "text", "text": CONFIRMATION_DECLINED}
            return [*result, note] if isinstance(result, list) else f"{result}\n{CONFIRMATION_DECLINED}"
        return result

    async def dispatch(name, arguments):
        rig, diagnostic = await asyncio.shield(startup)
        if diagnostic:
            if name == START_TOOL:
                return diagnostic
            raise ValueError(f"{name} is unavailable. Call {START_TOOL} for the startup diagnostic.")
        if name != START_TOOL and name not in schemas:
            raise ValueError(f"Unknown tool {name!r}.")
        if name == "export_session_script":
            return json.dumps({"error": EXPORT_REFUSED})

        cancel = threading.Event()
        async with lock:
            worker = asyncio.get_running_loop().run_in_executor(
                None, execute, name, arguments, rig, cancel,
            )
            try:
                return await asyncio.shield(worker)
            except asyncio.CancelledError:
                cancel.set()
                # Keep the lock until the worker has finished with the bridge.
                with anyio.CancelScope(shield=True):
                    await worker
                raise

    async def list_tools(_ctx, _params):
        rig, _ = await asyncio.shield(startup)
        return types.ListToolsResult(tools=[start_tool, *(schemas.values() if rig else ())])

    async def call_tool(_ctx, params):
        result = await dispatch(params.name, params.arguments or {})
        return types.CallToolResult(content=_content(result))

    async def list_prompts(_ctx, _params):
        return types.ListPromptsResult(prompts=[types.Prompt(name="start", description=INSTRUCTIONS)])

    async def get_prompt(_ctx, params):
        if params.name != "start":
            raise ValueError(f"Unknown prompt {params.name!r}.")
        result = await dispatch(START_TOOL, {})
        return types.GetPromptResult(messages=[
            types.PromptMessage(role="user", content=types.TextContent(type="text", text=result)),
        ])

    server = Server(
        "MicroClaw", instructions=INSTRUCTIONS,
        on_list_tools=list_tools, on_call_tool=call_tool,
        on_list_prompts=list_prompts, on_get_prompt=get_prompt,
    )
    tools.CONFIRM_FN = decline_confirmation
    async with stdio_server(stdin=stdin, stdout=stdout) as (read, write):
        # The handshake can complete while Micro-Manager is still connecting.
        startup = asyncio.create_task(asyncio.to_thread(_startup, args))
        await server.run(read, write, server.create_initialization_options())


def run_stdio(args):
    """Claim the process's stdio for MCP before starting the rig or any tools."""
    with ExitStack() as stack:
        stdin_fd = os.dup(0)
        stdin = stack.enter_context(os.fdopen(stdin_fd, "r", encoding="utf-8"))
        stdout_fd = os.dup(1)
        stdout = stack.enter_context(os.fdopen(stdout_fd, "w", encoding="utf-8", newline="\n"))
        os.set_inheritable(stdin_fd, False)
        os.set_inheritable(stdout_fd, False)
        if sys.platform == "win32":
            import msvcrt

            msvcrt.setmode(stdin_fd, os.O_BINARY)
            msvcrt.setmode(stdout_fd, os.O_BINARY)

        # The SDK receives the wire explicitly. Leave stdio diverted for any
        # remaining shutdown output and for the lifetime of inherited handles.
        os.dup2(2, 1)
        with open(os.devnull, "rb") as null:
            os.dup2(null.fileno(), 0)
        if sys.platform == "win32":
            rebind_std_handle_to_fd(0)
            rebind_std_handle_to_fd(1)

        asyncio.run(_serve(args, anyio.wrap_file(stdin), anyio.wrap_file(stdout)))
