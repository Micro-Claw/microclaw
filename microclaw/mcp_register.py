"""Register the managed stdio launcher with Claude's per-user clients."""

import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from microclaw.conversation import atomic_write_text
from microclaw.paths import user_data_dir
from microclaw.updates import ACTIVE_SLOT_NAME, STATE_NAME


def desktop_config_paths() -> list[Path]:
    """Every Claude Desktop config location on this machine."""
    found = []
    appdata, local = os.environ.get("APPDATA"), os.environ.get("LOCALAPPDATA")
    if appdata and (Path(appdata) / "Claude").is_dir():
        found.append(Path(appdata) / "Claude" / "claude_desktop_config.json")
    if local:
        roaming = (pkg / "LocalCache" / "Roaming" / "Claude"
                   for pkg in sorted((Path(local) / "Packages").glob("Claude_*")))
        profiles = sorted((Path(local) / "Claude-Data").glob("claude_*"))
        found.extend(folder / "claude_desktop_config.json"
                     for folder in (*roaming, *profiles) if folder.is_dir())
    return found


def _invalid_constant(value: str) -> None:
    raise ValueError(f"{value} is not valid JSON")


def _launcher_command(launcher: Path) -> list[str]:
    comspec = os.environ.get("ComSpec")
    cmd = Path(comspec) if comspec else None
    if cmd is None or not cmd.is_absolute():
        cmd = Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "cmd.exe"
    return [str(cmd), "/d", "/c", str(launcher)]


def register(*, remove: bool = False) -> int:
    home = user_data_dir().resolve()
    launcher = home / "microclaw-mcp.cmd"
    if not all(path.is_file() for path in (home / STATE_NAME, home / ACTIVE_SLOT_NAME)):
        print(f"MCP registration requires a managed MicroClaw installation at {home}. Run install.bat.")
        return 1
    if not remove and not launcher.is_file():
        print(f"MCP launcher is missing at {launcher}. Rerun install.bat.")
        return 1

    command, *args = _launcher_command(launcher)
    paths = desktop_config_paths()
    if not paths:
        print("Claude Desktop was not found. To register later, rerun install.bat or run microclaw register-mcp.")
    failed = False
    for path in paths:
        try:
            try:
                original = path.read_bytes()
            except FileNotFoundError:
                original = None
            config = {}
            if original is not None:
                config = json.loads(original.decode("utf-8-sig"), parse_constant=_invalid_constant)
            if not isinstance(config, dict) or not isinstance(config.get("mcpServers", {}), dict):
                raise ValueError("the config and its mcpServers must be JSON objects")
            if remove:
                if "microclaw" not in config.get("mcpServers", {}):
                    print(f"Skipped {path} (no MicroClaw entry).")
                    continue
                del config["mcpServers"]["microclaw"]
            else:
                config.setdefault("mcpServers", {})["microclaw"] = {
                    "command": command, "args": args,
                }
            updated = json.dumps(config, indent=2, allow_nan=False) + "\n"
            if original is not None:
                stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                with path.with_name(f"{path.name}.bak-{stamp}").open("xb") as backup:
                    backup.write(original)
            atomic_write_text(path, updated)
            print(f"{'Removed MicroClaw from' if remove else 'Wrote MicroClaw to'} {path}")
        except (OSError, ValueError) as exc:
            failed = True
            print(f"Skipped {path} ({exc}).")
    if paths:
        print("Fully quit and reopen Claude Desktop for the change to take effect.")

    claude = shutil.which("claude")
    if claude is None:
        print("Skipped Claude Code (claude was not found on PATH).")
    else:
        try:
            options = dict(stdin=subprocess.DEVNULL, timeout=30, capture_output=True, text=True)
            if remove:
                result = subprocess.run([claude, "mcp", "get", "microclaw"], **options)
                if result.returncode:
                    print("Skipped Claude Code (no MicroClaw entry)")
                    return int(failed)
            result = subprocess.run([claude, "mcp", "remove", "--scope", "user", "microclaw"], **options)
            if not remove:
                # The preliminary removal can fail on a first install. The add
                # result tells us whether the requested entry is now registered.
                result = subprocess.run(
                    [claude, "mcp", "add", "--scope", "user", "microclaw", "--", command, *args],
                    **options,
                )
            if result.returncode:
                raise ValueError((result.stderr or result.stdout).strip() or f"exit {result.returncode}")
            print(f"{'Removed MicroClaw from' if remove else 'Wrote MicroClaw to'} Claude Code (user scope).")
        except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
            failed = True
            print(f"Skipped Claude Code ({exc}).")
    return int(failed)
