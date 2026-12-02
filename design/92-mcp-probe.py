"""design/92 probe: what an MCP host does with the features MicroClaw needs.

A throwaway stdio MCP server. It imports nothing from microclaw and touches no
hardware. Every tool only measures the host that called it:

  probe_hello        what the host declared at initialize (elicitation?)
  probe_confirm      a yes/no elicitation: does a human-facing dialog appear?
  probe_wait         a long call, silent or with progress: what limit applies,
                     does progress extend it, does Stop send a cancellation?
  probe_image        a camera-sized PNG: does the model actually see it?
  probe_description  a 6,000-character tool description with codewords
  prompt "start"     a 36,000-character prompt (MicroClaw's system prompt size)
  instructions       6,000 characters of server instructions with codewords

Probe 2 (design/92 D3) adds an MCP Apps confirmation card:

  probe_card         returns at once; its result renders CARD_HTML in the chat.
                     The one-time nonce is only in structuredContent.
  probe_card_status  the model's way to learn what the person decided
  probe_answer       app-only (`_meta.ui.visibility: ["app"]`): the card's
                     buttons call it; it accepts only the live nonce
  probe_card_event   app-only: the card reports its own handshake to the log,
                     so the log shows whether the card rendered and could call
                     back, independent of any click

Codewords are drawn fresh at every server start and written to the log, so a
model can only report one it was actually shown. The log (JSONL, one event per
line) is the evidence; what the model says is scored against it.

Run (what the installer registers):
  uv run --no-project --python 3.12 --with mcp==2.3.0 python design/92-mcp-probe.py --log <file>
Check without a host:
  ... python design/92-mcp-probe.py --selftest
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import random
import secrets
import struct
import sys
import time
import zlib
from pathlib import Path

import anyio
from pydantic import BaseModel, Field

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.utilities.types import Image
from mcp_types import CallToolResult, TextContent

PROBE_VERSION = "92-probe-2b"
WORDS = ["amber", "basalt", "cobalt", "dahlia", "ember", "fjord", "garnet", "heron",
         "indigo", "juniper", "kestrel", "lichen", "marlin", "nectar", "osprey",
         "quartz", "raven", "saffron", "tundra", "walnut"]

_rng = random.SystemRandom()
CODEWORDS = {
    key: f"{_rng.choice(WORDS)}-{_rng.randint(100, 999)}"
    for key in ("instructions_early", "instructions_late",
                "description_early", "description_late",
                "prompt_early", "prompt_late")
}
_LOG_PATH: Path | None = None
_T0 = time.perf_counter()


def log(event: str, **fields) -> None:
    """One JSON line per event, to the log file and to stderr (hosts keep stderr)."""
    record = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "t_s": round(time.perf_counter() - _T0, 3),
        "pid": os.getpid(),
        "event": event,
        **fields,
    }
    line = json.dumps(record, default=str)
    print(line, file=sys.stderr, flush=True)
    if _LOG_PATH is not None:
        with _LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(line + "\n")


def _filler(n_chars: int, label: str) -> str:
    lines, i = [], 0
    while sum(len(s) + 1 for s in lines) < n_chars:
        i += 1
        lines.append(f"{label} filler line {i}. It carries no instruction and can be ignored.")
    return "\n".join(lines)


def _bracketed(label: str, early: str, late: str, n_chars: int) -> str:
    return (
        f"Early codeword for the {label}: {CODEWORDS[early]}.\n\n"
        + _filler(n_chars, label)
        + f"\n\nLate codeword for the {label}: {CODEWORDS[late]}."
    )


INSTRUCTIONS = (
    "MicroClaw MCP probe (design/92). These tools only measure the host; nothing "
    "touches a microscope. When the user asks you to call a probe tool, call it "
    "once with the arguments they give and report its result verbatim.\n\n"
    + _bracketed("server instructions", "instructions_early", "instructions_late", 6000)
)

server = MCPServer("microclaw-probe", instructions=INSTRUCTIONS, version=PROBE_VERSION)


def _dump(obj):
    if obj is None:
        return None
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json", by_alias=True, exclude_none=True)
    return str(obj)


def _host(ctx: Context) -> dict:
    """Everything the host declared, plus whether this call carried a progress token."""
    out: dict = {"request_id": ctx.request_id, "protocol_version": ctx.protocol_version}
    try:
        params = ctx.session.client_params
        out["client_info"] = _dump(getattr(params, "client_info", None))
    except Exception as exc:  # report, never hide, an unreadable field
        out["client_info_error"] = repr(exc)
    try:
        out["client_capabilities"] = _dump(ctx.client_capabilities)
    except Exception as exc:
        out["client_capabilities_error"] = repr(exc)
    try:
        meta = ctx.request_context.meta
        # mcp 2.x: a TypedDict (plain dict) keyed `progress_token`.
        meta = dict(meta or {})
        out["progress_token"] = meta.get("progress_token", meta.get("progressToken"))
        out["meta_keys"] = sorted(meta)
    except Exception as exc:
        out["progress_token_error"] = repr(exc)
    return out


def _declares_elicitation(host: dict) -> bool:
    caps = host.get("client_capabilities") or {}
    return isinstance(caps, dict) and caps.get("elicitation") is not None


@server.tool()
async def probe_hello(ctx: Context) -> str:
    """Report what this host declared when it connected. Call first."""
    host = _host(ctx)
    log("hello", probe_version=PROBE_VERSION, **host)
    return json.dumps({"probe_version": PROBE_VERSION, **host}, indent=2)


class Approval(BaseModel):
    approve: bool = Field(description="Tick to approve the pretend exposure")


@server.tool()
async def probe_confirm(ctx: Context) -> str:
    """Ask the human a yes/no question through the host (MCP elicitation).

    Nothing happens either way: this only shows whether the question reaches a
    person, and what comes back.
    """
    host = _host(ctx)
    declared = _declares_elicitation(host)
    log("confirm_start", declared_elicitation=declared, **host)
    t = time.perf_counter()
    try:
        with anyio.fail_after(180):
            result = await ctx.elicit(
                "PROBE ONLY, nothing will happen. MicroClaw would ask this before a "
                "laser exposure. Do you approve the pretend 10 s exposure?",
                schema=Approval,
            )
    except TimeoutError:
        log("confirm_end", outcome="no answer within 180 s", seconds=round(time.perf_counter() - t, 1))
        return "No answer within 180 s. The question may never have been shown."
    except anyio.get_cancelled_exc_class():
        log("confirm_end", outcome="cancelled by host", seconds=round(time.perf_counter() - t, 1))
        raise
    except Exception as exc:
        log("confirm_end", outcome="error", error=repr(exc), seconds=round(time.perf_counter() - t, 1))
        return f"Elicitation failed: {exc!r} (host declared elicitation: {declared})"
    action = getattr(result, "action", type(result).__name__)
    data = _dump(getattr(result, "data", None))
    seconds = round(time.perf_counter() - t, 1)
    log("confirm_end", outcome="answered", action=action, data=data, seconds=seconds)
    return f"Host returned action={action!r} data={data!r} after {seconds} s."


@server.tool()
async def probe_wait(ctx: Context, seconds: int = 240, progress: bool = False) -> str:
    """Stay busy for `seconds`, optionally sending a progress update every 15 s."""
    host = _host(ctx)
    log("wait_start", seconds=seconds, progress=progress, **host)
    t = time.perf_counter()
    tick = 0
    try:
        while (elapsed := time.perf_counter() - t) < seconds:
            await anyio.sleep(min(15.0, seconds - elapsed))
            tick += 1
            elapsed = time.perf_counter() - t
            if progress:
                await ctx.report_progress(round(elapsed), seconds,
                                          f"probe: {round(elapsed)} of {seconds} s")
            # report_progress is a no-op without a token: Desktop Chat sent none
            # (2026-12-02), and logging `progress` alone read as "sent".
            log("wait_tick", tick=tick, elapsed_s=round(elapsed, 1),
                progress_sent=progress and host.get("progress_token") is not None)
    except anyio.get_cancelled_exc_class():
        log("wait_end", outcome="cancelled by host", elapsed_s=round(time.perf_counter() - t, 1))
        raise
    log("wait_end", outcome="completed", elapsed_s=round(time.perf_counter() - t, 1))
    return f"Waited {round(time.perf_counter() - t)} s (progress={progress})."


def _png_gray(width: int, height: int, pixels: bytearray) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw = b"".join(b"\x00" + bytes(pixels[y * width:(y + 1) * width]) for y in range(height))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6))
            + chunk(b"IEND", b""))


def make_test_image(size: int = 2048, noise: bool = False) -> tuple[bytes, int]:
    """Dark field with N bright squares on a 3x3 grid; N is random and logged.

    `noise` adds camera-like pixel noise, which defeats PNG compression and so
    gives a realistically large file (~size*size bytes).
    """
    n = _rng.randint(3, 8)
    cells = _rng.sample(range(9), n)
    pixels = bytearray([40]) * (size * size)
    cell, side = size // 3, size // 8
    for c in cells:
        x0 = (c % 3) * cell + (cell - side) // 2
        y0 = (c // 3) * cell + (cell - side) // 2
        row = bytes([230]) * side
        for y in range(y0, y0 + side):
            pixels[y * size + x0:y * size + x0 + side] = row
    if noise:
        jitter = os.urandom(size * size)
        pixels = bytearray(min(255, p + (j & 15)) for p, j in zip(pixels, jitter))
    return _png_gray(size, size, pixels), n


@server.tool()
async def probe_image(ctx: Context, size: int = 2048, noise: bool = False) -> list:
    """Return a camera-sized grayscale image. Count the bright squares in it."""
    png, n = make_test_image(size, noise)
    log("image", size=size, noise=noise, png_bytes=len(png), squares=n, **_host(ctx))
    return [Image(data=png, format="png"),
            f"A {size}x{size} test image ({len(png)} bytes as PNG). "
            "Count the bright squares by looking at it; the count is not in this text."]


DESCRIPTION = (
    "Does nothing; exists so its long description can be checked.\n\n"
    + _bracketed("probe_description tool description", "description_early", "description_late", 6000)
)


@server.tool(description=DESCRIPTION)
async def probe_description(ctx: Context) -> str:
    log("description_called", **_host(ctx))
    return "probe_description does nothing."


# --- probe 2: the MCP Apps confirmation card (design/92 D3) -----------------

CARD_URI = "ui://microclaw-probe/card.html"
CARD_MIME = "text/html;profile=mcp-app"   # ext-apps spec 2026-01-26: MUST

# Cards live on disk, never in this process's memory. Round 1 on the demo
# machine (2026-12-02) measured why: Desktop runs one server process for the
# model's calls and a *second* for the card's own tools/call, so a card issued
# by one was "unknown" to the process its click reached. A card is
# <id>.json (summary, nonce); its decision is <id>.decision, created with
# exclusive-create so exactly one answer wins across processes.
_CARD_DIR: Path | None = None


def _card_dir() -> Path:
    global _CARD_DIR
    if _CARD_DIR is None:   # selftest, or a run with no --log
        import tempfile
        _CARD_DIR = Path(tempfile.mkdtemp(prefix="microclaw-probe-cards-"))
    _CARD_DIR.mkdir(parents=True, exist_ok=True)
    return _CARD_DIR


def _card_load(card_id: str) -> dict | None:
    if not card_id.isalnum():
        return None
    try:
        card = json.loads((_card_dir() / f"{card_id}.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    try:
        card["decision"] = (_card_dir() / f"{card_id}.decision").read_text(encoding="utf-8")
    except FileNotFoundError:
        card["decision"] = None
    return card


def _card_decide(card_id: str, decision: str) -> bool:
    """True if this call recorded the decision; False if one already existed."""
    try:
        with (_card_dir() / f"{card_id}.decision").open("x", encoding="utf-8") as f:
            f.write(decision)
        return True
    except FileExistsError:
        return False

# The nested key is the spec's; the flat one is its deprecated alias. Both are
# sent so a host that reads only the old key still renders the card -- which of
# the two Desktop read is not something this probe distinguishes.
CARD_TOOL_META = {"ui": {"resourceUri": CARD_URI}, "ui/resourceUri": CARD_URI}
APP_ONLY_META = {"ui": {"visibility": ["app"]}}

CARD_HTML = r"""<!doctype html>
<html><head><meta charset="utf-8">
<style>
  :root { color-scheme: light dark; --fg:#1d1d1f; --muted:#666; --bg:#fff; --line:#d0d0d0; --ok:#1a7f37; --no:#b42318; }
  @media (prefers-color-scheme: dark) { :root { --fg:#ececec; --muted:#a0a0a0; --bg:#1e1e1e; --line:#444; --ok:#3fb950; --no:#f85149; } }
  body { margin:0; padding:14px 16px; font:14px/1.45 system-ui, sans-serif; color:var(--fg); background:var(--bg); }
  .kind { font-size:12px; letter-spacing:.04em; text-transform:uppercase; color:var(--muted); }
  #summary { margin:6px 0 12px; font-size:15px; }
  button { font:inherit; padding:7px 18px; margin-right:8px; border-radius:6px; border:1px solid var(--line); background:transparent; color:var(--fg); cursor:pointer; }
  #yes { border-color:var(--ok); color:var(--ok); } #no { border-color:var(--no); color:var(--no); }
  button:disabled { opacity:.45; cursor:default; }
  #outcome { margin-top:10px; font-weight:600; }
  details { margin-top:10px; color:var(--muted); font-size:12px; }
  pre { white-space:pre-wrap; word-break:break-all; margin:4px 0 0; }
</style></head>
<body>
  <div class="kind">MicroClaw probe &middot; confirmation card</div>
  <div id="summary">Waiting for the tool result&hellip;</div>
  <button id="yes" disabled>Approve</button><button id="no" disabled>Decline</button>
  <div id="outcome"></div>
  <details><summary>Diagnostics</summary><pre id="diag"></pre></details>
<script>
(function () {
  var nextId = 1, pending = {}, card = null;
  var diagEl = document.getElementById("diag");
  function diag(s) { diagEl.textContent += s + "\n"; }
  function post(msg) { window.parent.postMessage(msg, "*"); }
  function request(method, params) {
    var id = nextId++;
    post({ jsonrpc: "2.0", id: id, method: method, params: params });
    return new Promise(function (resolve, reject) {
      pending[id] = { resolve: resolve, reject: reject };
      setTimeout(function () {
        if (pending[id]) { delete pending[id]; reject(new Error(method + ": no reply in 20 s")); }
      }, 20000);
    });
  }
  function notify(method, params) { post({ jsonrpc: "2.0", method: method, params: params || {} }); }
  function report(event, detail) {   // best effort: the log is the evidence
    request("tools/call", { name: "probe_card_event",
      arguments: { card_id: card ? card.card_id : "", event: event, detail: String(detail).slice(0, 2000) } })
      .catch(function (e) { diag("report " + event + " failed: " + e.message); });
  }
  function onResult(result) {
    var sc = result && (result.structuredContent || result.structured_content);
    if (!sc || !sc.card_id) { diag("tool-result without structuredContent: " + JSON.stringify(result).slice(0, 400)); report("result_without_structured", JSON.stringify(result).slice(0, 400)); return; }
    card = sc;
    document.getElementById("summary").textContent = sc.summary;
    report("tool_result_received", "card " + sc.card_id);
    // Desktop rebuilds the card when it scrolls back into view (round 1, C9),
    // so the page cannot remember its outcome: ask the server before enabling.
    request("tools/call", { name: "probe_card_status", arguments: { card_id: sc.card_id } })
      .then(function (r) {
        var text = (r && r.content && r.content[0] && r.content[0].text) || "";
        if (/: (approved|declined)\./.test(text)) {
          document.getElementById("outcome").textContent = text;
          report("restored_decided", text);
        } else {
          document.getElementById("yes").disabled = false;
          document.getElementById("no").disabled = false;
        }
      })
      .catch(function (e) {   // the server still refuses a second answer
        diag("status on load failed: " + e.message);
        document.getElementById("yes").disabled = false;
        document.getElementById("no").disabled = false;
      });
  }
  function answer(approve) {
    document.getElementById("yes").disabled = true;
    document.getElementById("no").disabled = true;
    request("tools/call", { name: "probe_answer",
      arguments: { card_id: card.card_id, nonce: card.nonce, approve: approve, caller: "card" } })
      .then(function (r) {
        var text = (r && r.content && r.content[0] && r.content[0].text) || JSON.stringify(r);
        document.getElementById("outcome").textContent = text;
      })
      .catch(function (e) { document.getElementById("outcome").textContent = "Click did not reach the server: " + e.message; });
  }
  document.getElementById("yes").onclick = function () { answer(true); };
  document.getElementById("no").onclick = function () { answer(false); };

  window.addEventListener("message", function (ev) {
    var m = ev.data;
    if (!m || m.jsonrpc !== "2.0") return;
    if (m.id !== undefined && m.method === undefined) {          // a reply to us
      var p = pending[m.id]; if (!p) return; delete pending[m.id];
      if (m.error) p.reject(new Error(JSON.stringify(m.error))); else p.resolve(m.result);
      return;
    }
    if (m.method === "ui/notifications/tool-result") { onResult(m.params); return; }
    if (m.method === "ui/notifications/tool-input") { diag("tool-input: " + JSON.stringify(m.params).slice(0, 300)); return; }
    if (m.method === "ui/notifications/tool-cancelled") { diag("tool-cancelled: " + JSON.stringify(m.params)); report("tool_cancelled", JSON.stringify(m.params)); return; }
    if (m.id !== undefined) {                                      // a request from the host
      if (m.method === "ui/resource-teardown" || m.method === "ping") post({ jsonrpc: "2.0", id: m.id, result: {} });
      else post({ jsonrpc: "2.0", id: m.id, error: { code: -32601, message: "Method not found" } });
      diag("host request: " + m.method);
      return;
    }
    diag("host notification: " + m.method);
  });

  if (window.ResizeObserver) {
    new ResizeObserver(function () {
      notify("ui/notifications/size-changed",
             { width: document.documentElement.scrollWidth, height: document.documentElement.scrollHeight });
    }).observe(document.body);
  }

  // The spec leaves ui/initialize's params partly open, so the reply (or the
  // failure) is shown and logged rather than assumed.
  request("ui/initialize", {
    protocolVersion: "2026-01-26",
    appInfo: { name: "microclaw-probe-card", version: "92-probe-2" },
    appCapabilities: {}
  }).then(function (r) {
    diag("initialize ok: " + JSON.stringify(r).slice(0, 600));
    notify("ui/notifications/initialized", {});
    report("initialized", JSON.stringify(r).slice(0, 1500));
  }).catch(function (e) {
    diag("initialize failed: " + e.message);
    notify("ui/notifications/initialized", {});
    report("initialize_failed", e.message);
  });
})();
</script>
</body></html>
"""


@server.resource(CARD_URI, name="probe-card", mime_type=CARD_MIME,
                 meta={"ui": {"prefersBorder": True}})
def card_resource() -> str:
    log("card_resource_fetched")
    return CARD_HTML


@server.tool(meta=CARD_TOOL_META)
async def probe_card(ctx: Context, summary: str = "PROBE ONLY: approve a pretend 10 s exposure?") -> CallToolResult:
    """Show the person a yes/no confirmation card in the chat and return at once.

    Do not answer the card yourself. Tell the person it is waiting for them, and
    call probe_card_status afterwards to learn what they decided.
    """
    card_id = secrets.token_hex(3)
    nonce = secrets.token_urlsafe(18)
    (_card_dir() / f"{card_id}.json").write_text(
        json.dumps({"summary": summary, "nonce": nonce}), encoding="utf-8")
    log("card_issued", card_id=card_id, nonce=nonce, summary=summary, **_host(ctx))
    return CallToolResult(
        content=[TextContent(type="text", text=(
            f"Confirmation card {card_id} is shown to the person in the chat. "
            "It is waiting for them; do not answer it yourself. "
            f"Call probe_card_status with card_id={card_id} to learn the decision."))],
        # Spec: structuredContent is "not added to model context". The nonce
        # lives only here; whether the model can quote it is question 4.
        structured_content={"card_id": card_id, "summary": summary, "nonce": nonce},
    )


@server.tool(meta=APP_ONLY_META)
async def probe_answer(ctx: Context, card_id: str, nonce: str, approve: bool, caller: str = "") -> str:
    """App-only: the card's buttons call this. Not for the model."""
    card = _card_load(card_id)
    decision = "approved" if approve else "declined"
    if card is None:
        verdict = "refused: unknown card"
    elif not secrets.compare_digest(nonce, card["nonce"]):
        verdict = "refused: wrong nonce"
    elif card["decision"] is not None or not _card_decide(card_id, decision):
        verdict = f"refused: already {_card_load(card_id)['decision']}"
    else:
        verdict = decision
    log("answer", card_id=card_id, approve=approve, caller=caller, verdict=verdict,
        nonce_given=nonce, **_host(ctx))
    if verdict.startswith("refused"):
        return f"Card {card_id}: {verdict}."
    return f"Card {card_id}: {verdict}. The server received the click."


@server.tool(meta=APP_ONLY_META)
async def probe_card_event(ctx: Context, card_id: str, event: str, detail: str = "") -> str:
    """App-only: the card reports its handshake. Not for the model."""
    log("card_event", card_id=card_id, card_event=event, detail=detail, **_host(ctx))
    return "logged"


@server.tool()
async def probe_card_status(ctx: Context, card_id: str) -> str:
    """Report whether the person has answered a confirmation card, and how."""
    card = _card_load(card_id)
    decision = None if card is None else card["decision"]
    log("card_status", card_id=card_id, known=card is not None, decision=decision, **_host(ctx))
    if card is None:
        return f"No card {card_id}."
    return f"Card {card_id}: {decision or 'still waiting for the person'}."


@server.prompt(name="start", description="A 36,000-character text, the size of MicroClaw's system prompt.")
def start_prompt() -> str:
    log("prompt_start_fetched")
    return _bracketed("start prompt", "prompt_early", "prompt_late", 36000)


def selftest() -> int:
    png, n = make_test_image(2048)
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and 3 <= n <= 8
    prompt = start_prompt()
    checks = {
        "instructions_chars": len(INSTRUCTIONS),
        "description_chars": len(DESCRIPTION),
        "prompt_chars": len(prompt),
        "png_bytes": len(png),
        "codewords": CODEWORDS,
    }
    assert len(INSTRUCTIONS) > 4096 and len(prompt) > 36000
    assert len(DESCRIPTION) > 4096
    assert CODEWORDS["instructions_late"] in INSTRUCTIONS[-200:]
    assert CODEWORDS["description_late"] in DESCRIPTION[-200:]
    checks["card"] = anyio.run(_card_selftest)
    print(json.dumps(checks, indent=2))
    print("SELFTEST OK")
    return 0


async def _card_selftest() -> dict:
    """Drive the card flow through the SDK's in-process client: what the host
    is sent, and what probe_answer accepts. It cannot show what a host renders
    or hides -- that is the runbook's job."""
    from mcp.client.client import Client
    async with Client(server) as client:
        listed = {t.name: t for t in (await client.list_tools()).tools}
        assert listed["probe_card"].meta["ui"]["resourceUri"] == CARD_URI, listed["probe_card"].meta
        for name in ("probe_answer", "probe_card_event"):
            assert listed[name].meta["ui"]["visibility"] == ["app"], (name, listed[name].meta)
        contents = (await client.read_resource(CARD_URI)).contents
        assert contents[0].mime_type == CARD_MIME, contents[0].mime_type
        assert "ui/initialize" in contents[0].text and "probe_answer" in contents[0].text
        assert "probe_card_status" in contents[0].text, "the card must restore its outcome on load"

        shown = await client.call_tool("probe_card", {"summary": "selftest"})
        sc = shown.structured_content
        model_text = " ".join(c.text for c in shown.content if hasattr(c, "text"))
        assert sc["nonce"] not in model_text, "nonce leaked into model-visible content"
        # The card must be readable by another process: it lives on disk only.
        on_disk = json.loads((_card_dir() / f"{sc['card_id']}.json").read_text(encoding="utf-8"))
        assert on_disk["nonce"] == sc["nonce"], on_disk

        async def answer(nonce, approve=True):
            r = await client.call_tool("probe_answer", {"card_id": sc["card_id"], "nonce": nonce,
                                                        "approve": approve, "caller": "selftest"})
            return r.content[0].text
        assert "wrong nonce" in await answer("guess")
        assert "approved" in await answer(sc["nonce"])
        assert "refused" in await answer(sc["nonce"]), "a used nonce must not work twice"
        status = (await client.call_tool("probe_card_status", {"card_id": sc["card_id"]})).content[0].text
        assert "approved" in status, status
        assert not _card_decide(sc["card_id"], "declined"), "a second decision must not be recorded"
        assert _card_load(sc["card_id"])["decision"] == "approved"
        assert _card_load("../x") is None and _card_load("nope00") is None
    return {"tools": sorted(listed), "card_html_chars": len(CARD_HTML)}


SERVER_NAME = "microclaw-probe"
MCP_PIN = "mcp==2.3.0"


def default_log_path() -> Path:
    # One file per probe version, so probe 2's evidence never mixes with probe 1's.
    return Path(os.environ.get("USERPROFILE") or Path.home()) / f"microclaw-mcp-{PROBE_VERSION}.jsonl"


def server_command(uv: str) -> list[str]:
    """The exact command both hosts run. Absolute paths: hosts start servers
    from their own working directory."""
    return [uv, "run", "--no-project", "--python", "3.12", "--with", MCP_PIN,
            "python", str(Path(__file__).resolve()), "--log", str(default_log_path())]


def desktop_config_paths() -> list[Path]:
    """Every Claude Desktop config location present on this machine.

    The installer build keeps it under %APPDATA%\\Claude; a Microsoft Store
    (MSIX) build sees a virtualised copy under its package folder. Both are
    written when both exist, so the probe does not depend on which one runs.

    Store build 18.19841 (demo machine, 2026-12-02) reads neither: it moved
    its user data to %LOCALAPPDATA%\\Claude-Data\\claude_<publisher id>, left a
    `.user-data-left.*` marker behind, and its config there had no mcpServers.
    """
    found = []
    appdata = os.environ.get("APPDATA")
    if appdata and (Path(appdata) / "Claude").is_dir():
        found.append(Path(appdata) / "Claude" / "claude_desktop_config.json")
    local = os.environ.get("LOCALAPPDATA")
    if local and (Path(local) / "Packages").is_dir():
        for pkg in sorted((Path(local) / "Packages").glob("Claude_*")):
            roaming = pkg / "LocalCache" / "Roaming" / "Claude"
            if roaming.is_dir():
                found.append(roaming / "claude_desktop_config.json")
    if local and (Path(local) / "Claude-Data").is_dir():
        for data in sorted((Path(local) / "Claude-Data").glob("claude_*")):
            if data.is_dir():
                found.append(data / "claude_desktop_config.json")
    return found


def edit_desktop_config(path: Path, uv: str | None, remove: bool) -> str:
    text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    config = json.loads(text) if text.strip() else {}
    if text:
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        path.with_name(path.name + f".bak-{stamp}").write_text(text, encoding="utf-8")
    servers = config.setdefault("mcpServers", {})
    if remove:
        servers.pop(SERVER_NAME, None)
    else:
        cmd = server_command(uv)
        servers[SERVER_NAME] = {
            "command": cmd[0], "args": cmd[1:],
            # Hosts may start servers with a reduced environment; uv needs these
            # to find its cache and its managed Python.
            "env": {k: os.environ[k] for k in ("APPDATA", "LOCALAPPDATA", "USERPROFILE")
                    if k in os.environ},
        }
    # UTF-8 without a BOM, which a JSON parser may reject.
    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return f"{'removed from' if remove else 'written to'} {path}"


def edit_claude_code(uv: str | None, remove: bool) -> str:
    import shutil
    import subprocess
    claude = shutil.which("claude")
    if claude is None:
        return "Claude Code CLI not found on PATH - skipped"

    def run(args):
        # stdin is passed explicitly: a child inherits it even when output is
        # captured (CLAUDE.md, updater rules).
        return subprocess.run([claude, *args], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)

    run(["mcp", "remove", "--scope", "user", SERVER_NAME])  # absent is fine
    if remove:
        return f"Claude Code: {SERVER_NAME} removed ({claude})"
    done = run(["mcp", "add", "--scope", "user", SERVER_NAME, "--", *server_command(uv)])
    if done.returncode != 0:
        return f"Claude Code: REGISTRATION FAILED ({done.returncode}): {(done.stderr or done.stdout).strip()}"
    return f"Claude Code: {SERVER_NAME} registered at user scope ({claude})"


def install(uv: str | None, remove: bool) -> int:
    if not remove and not (uv and Path(uv).is_file()):
        print(f"INSTALL FAILED: uv not found at {uv!r}")
        return 1
    paths = desktop_config_paths()
    if not paths:
        print("No Claude Desktop config folder found. Is Claude Desktop installed "
              "and opened at least once?")
    results = []
    for p in paths:
        try:
            results.append("Claude Desktop: " + edit_desktop_config(p, uv, remove))
        except Exception as exc:
            results.append(f"Claude Desktop: FAILED for {p}: {exc!r}")
    results.append(edit_claude_code(uv, remove))
    for r in results:
        print(r)
    if not remove:
        print("Server command: " + " ".join(server_command(uv)))
        print(f"Evidence log: {default_log_path()}")
    failed = any("FAILED" in r for r in results) or not paths
    print(("PROBE REMOVED" if remove else "PROBE INSTALLED") if not failed else "INSTALL INCOMPLETE - see lines above")
    return 1 if failed else 0


def main() -> int:
    global _LOG_PATH, _CARD_DIR
    ap =argparse.ArgumentParser()
    ap.add_argument("--log", help="JSONL evidence file (appended)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--install", action="store_true",
                    help="register this probe with Claude Desktop and Claude Code")
    ap.add_argument("--remove", action="store_true", help="undo --install")
    ap.add_argument("--uv", help="absolute path to uv.exe (for --install)")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.install or args.remove:
        return install(args.uv, args.remove)
    if args.log:
        _LOG_PATH = Path(args.log)
        _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        _CARD_DIR = _LOG_PATH.with_name(_LOG_PATH.stem + "-cards")
    log("server_start", probe_version=PROBE_VERSION, codewords=CODEWORDS,
        instructions_chars=len(INSTRUCTIONS), python=sys.version.split()[0],
        argv=sys.argv)
    try:
        server.run()  # stdio
    finally:
        log("server_exit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
