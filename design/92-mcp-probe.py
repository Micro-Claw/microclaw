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
import struct
import sys
import time
import zlib
from pathlib import Path

import anyio
from pydantic import BaseModel, Field

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.utilities.types import Image

PROBE_VERSION = "92-probe-1"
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
    print(json.dumps(checks, indent=2))
    print("SELFTEST OK")
    return 0


SERVER_NAME = "microclaw-probe"
MCP_PIN = "mcp==2.3.0"


def default_log_path() -> Path:
    return Path(os.environ.get("USERPROFILE") or Path.home()) / "microclaw-mcp-probe.jsonl"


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
    global _LOG_PATH
    ap = argparse.ArgumentParser()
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
