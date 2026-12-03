import json
import subprocess

import pytest

from microclaw import mcp_register


@pytest.fixture
def managed_home(tmp_path, monkeypatch):
    home = tmp_path / "MicroClaw home"
    home.mkdir()
    (home / "update-state.json").write_text("{}", encoding="utf-8")
    (home / "active-slot.txt").write_text("a\n", encoding="utf-8")
    (home / "microclaw-mcp.cmd").touch()
    monkeypatch.setattr(mcp_register, "user_data_dir", lambda: home)
    monkeypatch.setenv("ComSpec", str(tmp_path / "Windows shell" / "cmd.exe"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setattr(mcp_register.shutil, "which", lambda name: None)
    return home


def test_desktop_registration_round_trip(managed_home, tmp_path, capsys):
    folders = [
        tmp_path / "roaming" / "Claude",
        tmp_path / "local" / "Packages" / "Claude_package" / "LocalCache" / "Roaming" / "Claude",
        tmp_path / "local" / "Claude-Data" / "claude_profile",
    ]
    config = {"setting": ["keep"], "mcpServers": {"other": {"command": "other.exe"}}}
    paths = []
    original = json.dumps(config).encode("utf-8-sig")
    for folder in folders:
        folder.mkdir(parents=True)
        path = folder / "claude_desktop_config.json"
        path.write_bytes(original)
        paths.append(path)
    assert mcp_register.desktop_config_paths() == paths
    assert mcp_register.register() == 0
    expected = {
        "command": str(tmp_path / "Windows shell" / "cmd.exe"),
        "args": ["/d", "/c", str(managed_home / "microclaw-mcp.cmd")],
    }
    for path in paths:
        written = json.loads(path.read_text(encoding="utf-8"))
        assert written == {**config, "mcpServers": {**config["mcpServers"], "microclaw": expected}}
        backup, = path.parent.glob(path.name + ".bak-*")
        assert backup.read_bytes() == original
    assert mcp_register.register(remove=True) == 0
    for path in paths:
        assert json.loads(path.read_text(encoding="utf-8")) == config
        assert len(list(path.parent.glob(path.name + ".bak-*"))) == 2
    output = capsys.readouterr().out
    for path in paths:
        assert f"Wrote MicroClaw to {path}" in output
        assert f"Removed MicroClaw from {path}" in output
    assert "Fully quit and reopen Claude Desktop" in output
    assert "claude was not found on PATH" in output


@pytest.mark.parametrize("invalid", [b'\xef\xbb\xbf{invalid', b"", b'{"mcpServers":[]}', b'{"setting":NaN}'])
def test_invalid_desktop_config_is_preserved_and_other_locations_still_work(
    managed_home, tmp_path, capsys, invalid,
):
    broken = tmp_path / "roaming" / "Claude" / "claude_desktop_config.json"
    healthy = tmp_path / "local" / "Claude-Data" / "claude_profile" / broken.name
    for path in (broken, healthy):
        path.parent.mkdir(parents=True)
    broken.write_bytes(invalid)
    assert mcp_register.register() == 1
    assert broken.read_bytes() == invalid
    assert f"Skipped {broken}" in capsys.readouterr().out
    assert "microclaw" in json.loads(healthy.read_text(encoding="utf-8"))["mcpServers"]


def test_claude_code_cli_dispatch_and_argv(managed_home, tmp_path, monkeypatch, capsys):
    from microclaw.__main__ import main

    monkeypatch.delenv("ComSpec")
    monkeypatch.setenv("SystemRoot", str(tmp_path / "Windows"))
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        assert kwargs["stdin"] == subprocess.DEVNULL
        assert kwargs["timeout"] > 0
        return subprocess.CompletedProcess(command, int(len(calls) == 1), "", "")

    monkeypatch.setattr(mcp_register.shutil, "which", lambda name: "claude.exe")
    monkeypatch.setattr(mcp_register.subprocess, "run", run)
    for extra in ([], ["--remove"]):
        monkeypatch.setattr("sys.argv", ["microclaw", "register-mcp", *extra])
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 0
    remove = ["claude.exe", "mcp", "remove", "--scope", "user", "microclaw"]
    assert calls == [
        remove,
        ["claude.exe", "mcp", "add", "--scope", "user", "microclaw", "--",
         str(tmp_path / "Windows" / "System32" / "cmd.exe"), "/d", "/c",
         str(managed_home / "microclaw-mcp.cmd")],
        ["claude.exe", "mcp", "get", "microclaw"],
        remove,
    ]
    output = capsys.readouterr().out
    assert "Claude Desktop was not found" in output
    assert "rerun install.bat or run microclaw register-mcp" in output


@pytest.mark.parametrize("missing", ["update-state.json", "active-slot.txt", "microclaw-mcp.cmd"])
def test_missing_managed_layout_refuses_registration(managed_home, capsys, missing):
    (managed_home / missing).unlink()
    assert mcp_register.register() == 1
    assert "install.bat" in capsys.readouterr().out


def test_claude_code_remove_skips_missing_entry(managed_home, monkeypatch, capsys):
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        assert kwargs["stdin"] == subprocess.DEVNULL
        assert kwargs["timeout"] > 0
        return subprocess.CompletedProcess(command, 1, "", "No MCP server found")

    monkeypatch.setattr(mcp_register.shutil, "which", lambda name: "claude.exe")
    monkeypatch.setattr(mcp_register.subprocess, "run", run)
    assert mcp_register.register(remove=True) == 0
    assert calls == [["claude.exe", "mcp", "get", "microclaw"]]
    assert "Skipped Claude Code (no MicroClaw entry)" in capsys.readouterr().out
