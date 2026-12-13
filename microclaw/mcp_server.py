"""MicroClaw's low-level stdio MCP server."""

import asyncio
import hashlib
import json
import os
import queue
import signal
import sys
import threading
import uuid
from contextlib import ExitStack, contextmanager, suppress
from copy import deepcopy
from datetime import datetime, timezone
from itertools import count

import anyio
from mcp import types
from mcp.os.win32.utilities import rebind_std_handle_to_fd
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from microclaw.conversation import AcquisitionDiagnosticWriter, AuditLog, confirmation_record
from microclaw.mcp_cards import (
    APP_ONLY_META, APP_TOOLS, CARD_CLIENT, CARD_HTML, CARD_MIME, CARD_TOOL_META, CARD_URI,
    Card, card_call,
)
from microclaw.paths import default_safety_config, user_data_dir

START_TOOL = "microclaw_start"
DESKTOP_RESTART = "To continue, quit Claude Desktop fully and open it again."
SETUP_RESTART = {
    "restart_required": True,
    "message": f"The security config is present. {DESKTOP_RESTART}",
}
INSTRUCTIONS = (
    "Call microclaw_start first in each conversation to get MicroClaw's operating "
    "guidance and current microscope state. Call it again to refresh that context."
)
JOB_WAIT_S = 100.0
FINISHED_JOB_LIMIT = 16
# Issue to visible, which includes the model's delay before microclaw_wait:
# 2.35-16.0 s in Desktop Chat (92b gate, n=6). A longer bound only delays the
# decline of a card nobody can see.
CARD_HANDSHAKE_TIMEOUT_S = 60.0
UI_EXTENSION = "io.modelcontextprotocol/ui"

# Tool schemas and export markers describe the call and its export semantics.
# Neither establishes whether a tool uses the bridge. Unknown tools default to
# bridge admission; these implementations work with a guard and no controller.
OFFLINE_TOOLS = frozenset({
    "analysis_job_status", "calibrate_snr_threshold",
    "delete_knowledge", "describe_hook",
    "export_dataset_as_tiff", "export_session_script", "generate_and_save_hook",
    "get_current_datetime",
    "get_knowledge", "inspect_artifacts", "list_hooks", "load_skill",
    "rank_hook_log", "read_hook_from_file", "read_hook_log", "run_analysis_on_saved_dataset",
    "save_knowledge", "search_skill_catalog", "validate_positions", "write_text_file",
})


def _needs_bridge(name, arguments):
    if name == "save_knowledge" and arguments.get("category") == "devices":
        # Device entries consume live-validation inventory, and optical-path
        # entries also resolve the camera identity over the bridge.
        return True
    if name == "rank_hook_log" and arguments.get("position_list_path"):
        return True
    return name not in OFFLINE_TOOLS


def _config_stamp(path):
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _config_appeared(setup):
    config, baseline = setup
    current = _config_stamp(config.path)
    return current is not None and current != baseline


def _startup(args):
    from microclaw.authorization import RigAuthorizationError
    from microclaw.session_startup import (
        CONNECTION_DIAGNOSTIC, MicroManagerConnectionError, MicroscopeController,
        classify_safety_config, connect_live_rig,
    )
    from microclaw.setup_tools import enumerate_rig, initialize_setup_draft

    restart = "Then quit Claude Desktop fully and open it again."
    try:
        default = args.safety_config is None
        original = _config_stamp(default_safety_config()) if default else None
        result = classify_safety_config(args)
        if result.can_start_live_validation:
            return connect_live_rig(args.port, result.parsed), None, None
        if default and result.classification in {"missing", "blocked"}:
            ctrl = MicroscopeController(port=args.port, guard=None)
            if not ctrl.is_connected():
                raise MicroManagerConnectionError(CONNECTION_DIAGNOSTIC)
            initialize_setup_draft(
                ctrl, enumerate_rig(ctrl.core), may_write=result.classification == "missing",
            )
            # A blocked file already present at launch permits read-only setup.
            # A new or repaired file requires a fresh startup and validation.
            baseline = original if result.classification == "blocked" else None
            return (ctrl, None), None, (result, baseline)
        problem = (f"No safety config at {result.path}."
                   if result.classification == "missing" else
                   f"The safety config at {result.path} is invalid or unreviewed.")
        diagnostic = (
            f"{problem} Repair the file or correct the --safety-config path in the "
            "Claude Desktop launcher. To set up the default config in Chat, remove "
            f"--safety-config. {restart}"
        )
    except MicroManagerConnectionError as exc:
        diagnostic = f"{exc}\nStart Micro-Manager and enable its ZMQ server. {restart}"
    except RigAuthorizationError as exc:
        diagnostic = (
            f"{exc}\nReview the rig and its security bounds. Repair the config to match "
            "the live rig, or move the default file aside to run setup again in Chat. "
            f"{restart}"
        )
    except Exception as exc:
        diagnostic = (
            f"Could not validate the safety config or connect to the live rig: {exc}\n"
            f"Check the config and the Micro-Manager connection. {restart}"
        )
    return None, diagnostic, None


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


def _result(value, *, structured=None, is_error=False):
    if isinstance(value, dict):
        value = json.dumps(value, default=str)
    return types.CallToolResult(
        content=_content(value), structured_content=structured, is_error=is_error,
    )


def _mcp_tool(name, description, fields=None, meta=None):
    fields = fields or {}
    return types.Tool(name=name, description=description, meta=meta, input_schema={
        "type": "object",
        "properties": {field: {"type": kind} for field, kind in fields.items()},
        "required": list(fields),
    })


CARRIED_PROGRESS = ("frames_accounted", "frames_planned", "dataset_path", "count_unit")
STOP_NOTE = ("The run did not stop: this tool does not check Stop while it acquires, "
             "or it had already finished.")


def _carry(previous, record):
    # Finish and teardown records omit the count and path the last progress
    # record carried (92b gate, G5/G7); keep them so the model is told what was saved.
    previous = previous or {}
    return {**{key: previous[key] for key in CARRIED_PROGRESS if key in previous}, **record}


def _recover_acquisition(directory):
    # The controller's unterminated-acquisition flag is process-local.
    # Recovery uses the existing durable acquisition lifecycle records.
    for path in sorted(directory.glob("*_acquisitions.jsonl"), reverse=True):
        latest = None
        with path.open(encoding="utf-8") as file:
            for line in file:
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if record.get("tool_call_id"):
                    same = latest and latest["tool_call_id"] == record["tool_call_id"]
                    latest = _carry(latest if same else None, record)
                    if not same:
                        restoration_targets = []
                    if "restoration_targets" in record:
                        restoration_targets = record["restoration_targets"]
        if latest:
            message = ("Recovered acquisition diagnostics from another process. "
                       "Check the dataset and microscope for the final outcome.")
            if latest.get("type") != "acquisition_teardown_completion":
                # The server ended before the run did. Micro-Manager holds the
                # submitted events and can finish them unsupervised, so the last
                # record undercounts what was saved (92b gate, G8: 3 recorded, 12 saved).
                message = ("The MicroClaw server that ran this acquisition ended before the "
                           "acquisition did. Micro-Manager may have kept acquiring after that, "
                           "so the dataset can hold more frames than this record shows, up to "
                           "all of them. Count the frames in the dataset before offering to "
                           "re-run any part of it. Restoration after the run was not confirmed.")
                if restoration_targets:
                    targets = []
                    for target in restoration_targets:
                        name = target["device"]
                        if "property" in target:
                            name += "." + target["property"]
                        targets.append(f"{name} (restore: {target['restore']})")
                    message += " Run-scoped restoration targets: " + ", ".join(targets) + "."
            return {
                "job_id": latest["tool_call_id"], "status": "recovered",
                "progress": latest, "awaiting_confirmation": False, "message": message,
            }
    return None


class _Job:
    def __init__(self, name, arguments, client, ui, bridge, order):
        self.order = order
        self.id = uuid.uuid4().hex
        self.name = name
        self.arguments = arguments
        self.client = client
        self.ui = ui
        self.bridge = bridge
        self.cancel = threading.Event()
        self.lock = threading.Lock()
        self.changed = asyncio.Event()
        self.card = None
        self.progress = None
        self.progress_count = 0
        self.disclosures = []
        self.done = False
        self.result = None
        self.error = None
        self.stop_honoured = False
        self.decline_reason = None

    def status(self):
        status = "finished" if self.done else "running"
        with_card = self.card is not None and not self.cancel.is_set()
        body = {"status": status, "job_id": self.id, "tool": self.name,
                "progress": self.progress, "awaiting_confirmation": with_card}
        if self.disclosures:
            body["disclosures"] = self.disclosures
        if self.cancel.is_set():
            body["stop_requested"] = True
            body["stop_honoured"] = self.honoured_stop() if self.done else None
            if body["stop_honoured"] is False:
                body["stop_note"] = STOP_NOTE
        return body

    def honoured_stop(self):
        if self.stop_honoured:
            return True
        try:
            payload = json.loads(self.result) if isinstance(self.result, str) else None
        except json.JSONDecodeError:
            return False
        return isinstance(payload, dict) and (
            payload.get("outcome") == "cancelled" or payload.get("cancelled") is True
        )

    def final(self, *, stopping, onboarding):
        if self.error is not None:
            if self.name == START_TOOL:
                raise self.error
            return _result({"error": str(self.error), "job_id": self.id}, is_error=True)
        if stopping:
            return _result({"stop_requested": False, "stop_honoured": False, **self.status()})
        if self.name == START_TOOL:
            return _result(onboarding(self.result))
        result = self.result
        extras = {"job_id": self.id}
        if self.decline_reason:
            extras["confirmation"] = self.decline_reason
        if self.cancel.is_set():
            extras["stop_honoured"] = self.honoured_stop()
            if not extras["stop_honoured"]:
                extras["stop_note"] = STOP_NOTE
        progress = self.progress or {}
        count = progress.get("frames_accounted")
        count_key = "images_accounted" if progress.get("count_unit") == "images" else "frames_accounted"
        if isinstance(count, int):
            extras[count_key] = count
        if self.disclosures:
            extras["disclosures"] = self.disclosures
        if isinstance(result, str):
            try:
                payload = json.loads(result)
            except json.JSONDecodeError:
                payload = None
            if isinstance(payload, dict):
                if count_key in payload:
                    extras.pop(count_key, None)   # the tool's own count wins
                return _result(payload | extras)
            result = [{"type": "text", "text": result}]
        return _result([*result, {"type": "text", "text": json.dumps(extras, default=str)}])


async def _serve(args, stdin, stdout):
    from microclaw import agent, tools
    from microclaw.setup_tools import SETUP_FIRST_MESSAGE, SETUP_TOOL_REGISTRY, SETUP_TOOL_SCHEMAS
    from microclaw.tools_schema import TOOLS

    loop = asyncio.get_running_loop()
    work = queue.Queue()
    worker_context = threading.local()
    active = {}
    dispatch_order = count()
    call_record = []
    waiting = {}
    cached_state = "Unavailable until the first idle microclaw_start or get_system_state call."
    config_key = os.path.normcase(os.path.normpath(
        os.path.expanduser(args.safety_config or str(default_safety_config()))
    ))
    key = hashlib.sha256(f"{args.port}:{config_key}".encode()).hexdigest()[:24]
    directory = user_data_dir() / "mcp" / key
    cards = directory / "cards"
    stem = datetime.now().strftime("%Y%m%d_%H%M%S_%f") + "_" + uuid.uuid4().hex
    audit = AuditLog(directory / f"{stem}_microclaw_confirmations.jsonl")
    recovered = _recover_acquisition(directory)
    acquisition_audit = AuditLog(directory / f"{stem}_microclaw_acquisitions.jsonl")
    finished = {}

    normal_tools = tuple(schema["name"] for schema in TOOLS)
    setup_tools = tuple(schema["name"] for schema in SETUP_TOOL_SCHEMAS)
    schemas = {
        schema["name"]: types.Tool(
            name=schema["name"], description=schema["description"],
            inputSchema=schema["input_schema"],
        )
        for schema in [*TOOLS, *SETUP_TOOL_SCHEMAS]
    }
    def retire_setup(ctrl, setup):
        capability = ctrl._microclaw_setup_write_capability
        if _config_appeared(setup):
            capability.consumed = True
        if capability.consumed and not active:
            ctrl._microclaw_setup_draft = None
        return capability.consumed

    start_tool = _mcp_tool(START_TOOL, INSTRUCTIONS)
    lifecycle = [
        _mcp_tool("microclaw_wait", "Wait for a job. If it needs approval, the person answers in the card.",
                  {"job_id": "string"}, CARD_TOOL_META),
        _mcp_tool("microclaw_jobs", "Show the active job and the last finished job."),
        _mcp_tool("microclaw_stop", "Request Stop for a job and report the observed outcome.",
                  {"job_id": "string"}),
        _mcp_tool("microclaw_answer", "Answer a visible confirmation.",
                  {"card_id": "string", "nonce": "string", "approve": "boolean"}, APP_ONLY_META),
        _mcp_tool("microclaw_card_status", "Read the current confirmation decision.",
                  {"card_id": "string"}, APP_ONLY_META),
        _mcp_tool("microclaw_card_event", "Report that a confirmation card received its result.",
                  {"card_id": "string", "event": "string"}, APP_ONLY_META),
    ]

    def confirm(summary, kind="action", subject=None, *, grant_metadata=None):
        job = getattr(worker_context, "job", None)

        def decided(decision, confirmation_id, identity):
            record = audit.append(confirmation_record(
                summary=summary, kind=kind, subject=subject, decision=decision,
                confirmation_id=confirmation_id, identity=identity,
                job_id=job.id if job else None,
                tool_call={"name": job.name, "arguments": job.arguments} if job else None,
            ))
            print("[microclaw] Confirmation audit: " + json.dumps(record, sort_keys=True), file=sys.stderr)
            return decision == "approved"

        if job is None:
            return decided("declined: No MCP job owns this confirmation.", uuid.uuid4().hex, "unknown")

        card = Card(cards, summary, CARD_HANDSHAKE_TIMEOUT_S)
        identity = job.client
        with job.lock:
            if job.cancel.is_set():
                decision = "declined:stopped"
            elif not job.ui:
                decision = (
                    f"declined: This host cannot show a MicroClaw confirmation ({identity}). "
                    "Use Claude Desktop's Chat tab, or use `microclaw serve`."
                )
            else:
                job.card = card
                decision = None
                loop.call_soon_threadsafe(job.changed.set)
        if decision is None:
            try:
                decision = card.wait()
                if decision in {"approved", "declined"}:
                    identity = CARD_CLIENT
            finally:
                with job.lock:
                    job.card = None
        if decision == "declined:stopped":
            job.stop_honoured = True
        if decision.startswith("declined:"):
            job.decline_reason = decision.partition(":")[2].strip()
        return decided(decision, card.id, identity)

    def finish(job, result, error):
        nonlocal cached_state
        if job.name in {START_TOOL, "get_system_state"} and error is None:
            cached_state = result
        active.pop(job.id)
        rig, _, setup = startup.result()
        if setup and rig[0]._microclaw_setup_write_capability.consumed:
            rig[0]._microclaw_setup_draft = None
        job.result = result
        job.error = error
        if not setup and job.name not in {START_TOOL, "export_session_script"}:
            content = job.result if error is None else json.dumps({"error": str(error)})
            if isinstance(content, list):
                # Export reads the text result. Keep image data on the job for MCP replies.
                content = [block for block in content if block["type"] != "image"]
            call_record.append((job.order, job.id, job.name, job.arguments, content))
        job.done = True
        finished[job.id] = job
        if len(finished) > FINISHED_JOB_LIMIT:
            del finished[next(iter(finished))]
        job.changed.set()

    def update(job, event):
        job.progress = _carry(job.progress, event)
        job.progress_count += 1
        if event.get("type") == "acquisition_disclosure":
            job.disclosures.append(event)
        job.changed.set()

    def execute(job, rig, setup=None, *, records=None, mcp_running_jobs=None):
        worker_context.job = job
        result, error = None, None
        try:
            if setup:
                ctrl, guard = rig
                capability = ctrl._microclaw_setup_write_capability
                if capability.consumed or _config_appeared(setup):
                    capability.consumed = True
                    result = json.dumps(SETUP_RESTART)
                    return
                result = tools.execute_tool(
                    job.name, job.arguments, ctrl, guard,
                    registry=SETUP_TOOL_REGISTRY, setup_mode=True, cancel=job.cancel,
                )
                if job.name == "write_security_config":
                    payload = json.loads(result)
                    if payload.get("restart_required") and "error" not in payload:
                        payload["message"] = f"Security bounds are saved. {DESKTOP_RESTART}"
                    elif capability.consumed or _config_appeared(setup):
                        capability.consumed = True
                        payload.update(SETUP_RESTART)
                    result = json.dumps(payload)
                return
            result = tools.execute_tool(
                "get_system_state" if job.name == START_TOOL else job.name,
                deepcopy(job.arguments), *(rig if job.bridge else (None, rig[1])),
                cancel=job.cancel, records=records, mcp_running_jobs=mcp_running_jobs,
                acquisition_event_sink=lambda event: loop.call_soon_threadsafe(update, job, event),
                acquisition_diagnostic_writer=writer,
                acquisition_session_id=stem, tool_call_id=job.id,
            )
        except Exception as exc:
            # execute_tool normally returns errors. Keep the worker alive if
            # dispatch itself fails, and let the waiting request see the error.
            error = exc
        finally:
            del worker_context.job
            loop.call_soon_threadsafe(finish, job, result, error)

    startup = loop.create_future()

    def bridge_worker():
        rig, diagnostic, setup = _startup(args)
        loop.call_soon_threadsafe(startup.set_result, (rig, diagnostic, setup))
        while (job := work.get()) is not None:
            execute(job, rig, setup)

    thread = threading.Thread(target=bridge_worker, name="microclaw-mcp-bridge")
    tools.CONFIRM_FN = confirm

    def onboarding(state):
        prompt = "\n\n".join(block["text"] for block in agent._system_blocks(host=True))
        return f"{prompt}\n\n## Current system state\n\n{state}"

    def stop(job):
        with job.lock:
            if not job.done:
                try:
                    if job.card is not None:
                        job.card.decide("declined:stopped")
                finally:
                    job.cancel.set()

    async def wait(ctx, job, *, show_card=False, stopping=False):
        seen = 0
        if ctx.request_id is not None and not stopping:
            waiting[ctx.request_id] = job
        interrupted = False
        try:
            with anyio.move_on_after(JOB_WAIT_S):
                while True:
                    job.changed.clear()
                    if ctx.meta and job.progress_count != seen:
                        seen = job.progress_count
                        await ctx.session.report_progress(seen, message=json.dumps(job.progress, default=str))
                    if job.done:
                        return job.final(stopping=stopping, onboarding=onboarding)
                    with job.lock:
                        card = job.card
                        if card is not None and not job.cancel.is_set() and not stopping:
                            if (not card.issued or (show_card and not card.delivered)) and card.issue():
                                body = job.status()
                                body.update(
                                    status="awaiting_confirmation",
                                    awaiting_confirmation=True,
                                    message="Call microclaw_wait now. The confirmation card appears in Chat only as "
                                            "that call's result; until then the person has nothing to answer.",
                                )
                                content = None
                                if show_card:
                                    card.delivered = True
                                    content = {"card_id": card.id, "nonce": card.nonce, "summary": card.summary}
                                return _result(body, structured=content)
                    await job.changed.wait()
            body = job.status()
            if stopping:
                body["message"] = "Stop requested. Call microclaw_wait for the outcome."
            return _result(body)
        except asyncio.CancelledError:
            # The dispatcher may cancel the request before it delivers the
            # peer's notification to middleware. Keep this entry for that
            # notification. EOF has no notification and must not Stop.
            interrupted = True
            raise
        finally:
            if not interrupted:
                waiting.pop(ctx.request_id, None)

    async def observe_cancel(ctx, call_next):
        if ctx.method == "notifications/cancelled":
            request_id = (ctx.params or {}).get("requestId")
            job = waiting.pop(request_id, None) if isinstance(request_id, (str, int)) else None
            if job is not None:
                stop(job)
        return await call_next(ctx)

    async def dispatch(ctx, name, arguments):
        client_params = ctx.session.client_params
        client = client_params.client_info.name if client_params else "unknown host"
        if name in APP_TOOLS:
            return _result(card_call(cards, name, arguments, client))
        if name == "microclaw_jobs":
            last = next(reversed(finished.values()), None)
            return _result({
                "active": next((j.status() for j in active.values() if j.bridge),
                               next((j.status() for j in active.values()), None)),
                "active_jobs": [j.status() for j in active.values()],
                "last_finished": last.status() if last else recovered,
            })
        if name in {"microclaw_wait", "microclaw_stop"}:
            job_id = arguments.get("job_id")
            job = active.get(job_id) or finished.get(job_id)
            if job is None:
                if name == "microclaw_wait" and recovered and recovered["job_id"] == job_id:
                    return _result(recovered)
                raise ValueError(f"Unknown job {job_id!r}. Call microclaw_jobs.")
            stopping = name == "microclaw_stop"
            if stopping:
                stop(job)
            return await wait(ctx, job, show_card=not stopping, stopping=stopping)

        rig, diagnostic, setup = await asyncio.shield(startup)
        if diagnostic:
            if name == START_TOOL:
                return _result(diagnostic)
            raise ValueError(f"{name} is unavailable. Call {START_TOOL} for the startup diagnostic.")
        if setup:
            if retire_setup(rig[0], setup):
                return _result(SETUP_RESTART)
            config, _ = setup
            if name == START_TOOL:
                blocks = agent._system_blocks(setup_mode=True, host=True)
                first = SETUP_FIRST_MESSAGE
                if config.classification == "blocked":
                    first += (
                        f"\n\nAn existing security config at {config.path} is invalid or "
                        "unreviewed. Setup cannot overwrite or delete it. Move it aside or "
                        f"repair it deliberately. {DESKTOP_RESTART}"
                    )
                return _result("\n\n".join([*(block["text"] for block in blocks), first]))
            if name == "write_security_config" and not rig[0]._microclaw_setup_write_capability.enabled:
                return _result({"error": "SETUP REFUSAL: The existing security config "
                                         "must be moved aside or repaired deliberately. "
                                         + DESKTOP_RESTART})
        if not setup and name != START_TOOL and name not in normal_tools:
            raise ValueError(f"Unknown tool {name!r}.")
        bridge_job = next((job for job in active.values() if job.bridge), None)
        bridge = bool(setup) or _needs_bridge(name, arguments)
        if bridge_job and bridge:
            if name == START_TOOL:
                return _result(onboarding(cached_state))
            return _result({"error": f"The bridge is busy with job {bridge_job.id}. Call microclaw_wait.",
                            "job_id": bridge_job.id})
        capabilities = ctx.session.client_capabilities
        ui = bool(capabilities and UI_EXTENSION in (capabilities.extensions or {}))
        export_context = {}
        if not setup and name == "export_session_script":
            # Dispatch and finish run on this event loop. With no await here,
            # both snapshots describe the same point in the job lifecycle.
            records = []
            for _, call_id, tool, inputs, content in sorted(call_record):
                records.extend([
                    {"role": "assistant", "content": [
                        {"type": "tool_use", "id": call_id, "name": tool,
                         "input": deepcopy(inputs)},
                    ]},
                    {"role": "user", "content": [
                        {"type": "tool_result", "tool_use_id": call_id, "content": content},
                    ]},
                ])
            export_context = {
                "records": records,
                "mcp_running_jobs": [{"tool": j.name, "job_id": j.id} for j in active.values()],
            }
        job = _Job(name, arguments, client, ui, bridge, next(dispatch_order))
        active[job.id] = job
        if bridge:
            work.put(job)
        else:
            # Offline tool bodies get no controller. They can run even if a
            # hardware call is in progress or waiting for the person.
            threading.Thread(
                target=execute, args=(job, rig), kwargs=export_context, name="microclaw-mcp-offline",
            ).start()
        return await wait(ctx, job)

    async def list_tools(_ctx, _params):
        rig, _, setup = await asyncio.shield(startup)
        names = normal_tools if rig else ()
        if setup:
            ctrl, _ = rig
            retired = retire_setup(ctrl, setup)
            names = setup_tools
            if retired or not ctrl._microclaw_setup_write_capability.enabled:
                names = [name for name in names if name != "write_security_config"]
        return types.ListToolsResult(tools=[start_tool, *(schemas[name] for name in names),
                                           *(lifecycle if rig else lifecycle[3:])])

    async def call_tool(ctx, params):
        arguments = params.arguments or {}
        schema = next((tool.input_schema for tool in lifecycle if tool.name == params.name), None)
        if schema:
            for field, info in schema["properties"].items():
                expected = {"string": str, "boolean": bool}[info["type"]]
                if not isinstance(arguments.get(field), expected):
                    raise ValueError(f"{field} must have type {info['type']}.")
        return await dispatch(ctx, params.name, arguments)

    async def list_prompts(_ctx, _params):
        return types.ListPromptsResult(prompts=[types.Prompt(name="start", description=INSTRUCTIONS)])

    async def get_prompt(ctx, params):
        if params.name != "start":
            raise ValueError(f"Unknown prompt {params.name!r}.")
        result = await dispatch(ctx, START_TOOL, {})
        return types.GetPromptResult(messages=[
            types.PromptMessage(role="user", content=result.content[0]),
        ])

    async def list_resources(_ctx, _params):
        return types.ListResourcesResult(resources=[
            types.Resource(uri=CARD_URI, name="MicroClaw confirmation", mime_type=CARD_MIME),
        ])

    async def read_resource(_ctx, params):
        if str(params.uri) != CARD_URI:
            raise ValueError(f"Unknown resource {params.uri!s}.")
        return types.ReadResourceResult(contents=[
            types.TextResourceContents(
                uri=CARD_URI, mime_type=CARD_MIME, text=CARD_HTML,
                meta={"ui": {"prefersBorder": True}},
            ),
        ])

    server = Server(
        "MicroClaw", instructions=INSTRUCTIONS,
        on_list_tools=list_tools, on_call_tool=call_tool,
        on_list_prompts=list_prompts, on_get_prompt=get_prompt,
        on_list_resources=list_resources, on_read_resource=read_resource,
    )
    server.middleware.append(observe_cancel)
    with _observe_stdio(stdin, acquisition_audit) as observed_stdin:
        writer = AcquisitionDiagnosticWriter(acquisition_audit)
        thread.start()
        try:
            async with stdio_server(stdin=observed_stdin, stdout=stdout) as (read, write):
                await server.run(read, write, server.create_initialization_options())
        finally:
            # Keep the worker and diagnostic writer alive after EOF. A host that
            # terminates the process can still interrupt the underlying run.
            work.put(None)
            while active:
                job = next(iter(active.values()))
                job.changed.clear()
                await job.changed.wait()
            await asyncio.to_thread(thread.join)
            writer.close()


@contextmanager
def _observe_stdio(stdin, audit):
    previous = {}

    def observe(kind, message=None, **fields):
        at = datetime.now(timezone.utc).isoformat()
        if message:
            with suppress(Exception):
                print(f"{at} MCP {message}", file=sys.stderr, flush=True)
        # A default signal handler can exit the process immediately. Append
        # and fsync through the same audit log before chaining.
        with suppress(Exception):
            audit.append({"type": kind, "at": at, "pid": os.getpid(), **fields})

    async def lines():
        async for line in stdin:
            yield line
        observe("server_stdin_eof", "stdin EOF")

    def on_signal(signum, frame):
        handler = previous[signum]
        try:
            name = signal.Signals(signum).name
            observe("server_signal", f"received {name}", signal=name)
        finally:
            if callable(handler):
                handler(signum, frame)
            elif handler == signal.SIG_DFL:
                signal.signal(signum, handler)
                signal.raise_signal(signum)

    try:
        # Install inside asyncio.run so SIGINT chains to its usual handler.
        for name in ("SIGBREAK", "SIGINT", "SIGTERM"):
            signum = getattr(signal, name, None)
            if signum is not None:
                previous[signum] = signal.getsignal(signum)
                signal.signal(signum, on_signal)
        observe("server_start")
        yield lines()
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)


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
