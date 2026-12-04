"""Run the 92e gate and rollback against an installer fixture and 92b's fake rig."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("s92b", HERE / "92b-gate-selftest.py")
s92b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s92b)

# State transitions from install.bat's :migrate_layout, :write_managed, :finish
# and :installed_done, shortcut.install, and mcp_register.register.
INSTALLER = r'''
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

fixture = Path(__file__).parent
local, roaming = Path(os.environ["LOCALAPPDATA"]), Path(os.environ["APPDATA"])
home = local / "microclaw"
assert not home.exists(), "installer inherited a tree"
(home / "env-a").mkdir(parents=True)
(home / "active-slot.txt").write_bytes(b"a\r\n")
shutil.copyfile(Path.cwd() / "scripts" / "microclaw-mcp.cmd", home / "microclaw-mcp.cmd")
(home / "update-state.json").write_text("{}\n", encoding="utf-8")
(home / "microclaw.ico").write_bytes(b"fake icon")
(fixture / "desktop" / "Microclaw.lnk").write_bytes(b"fake managed shortcut")
folders = [
    roaming / "Claude",
    *(p / "LocalCache" / "Roaming" / "Claude" for p in (local / "Packages").glob("Claude_*")),
    *(local / "Claude-Data").glob("claude_*"),
]
for folder in folders:
    if not folder.is_dir():
        continue
    path = folder / "claude_desktop_config.json"
    config = {}
    if path.exists():
        original = path.read_bytes()
        config = json.loads(original.decode("utf-8-sig"))
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        with path.with_name(f"{path.name}.bak-{stamp}").open("xb") as backup:
            backup.write(original)
    # macOS stand-in for the Windows launcher command.
    config.setdefault("mcpServers", {})["microclaw"] = {
        "command": sys.executable, "args": [str(fixture / "fake_server.py"), str(home)],
    }
    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
if (fixture / "fail-install").exists():
    print("Install failed after modifying the tree, shortcut and registration")
    sys.exit(1)
print("Existing reviewed security bounds preserved. Setup is not repeated during an upgrade.")
'''


def limbs(log):
    return {parts[0]: status.strip() for line in log.splitlines()
            for status, parts in [(line[:14], line[14:].split())]
            if parts and status.strip() in {"PASS", "FAIL", "MEASURED", "INFO", "NOT EXERCISED"}}


def expect(log, expected):
    got = limbs(log)
    assert all(got.get(key) == value for key, value in expected.items()), (got, expected, log)


def scenario(fixture, fail=False, refuse_startup=False):
    local, roaming = fixture / "local", fixture / "roaming"
    root = local / "microclaw"
    desktop = fixture / "desktop"
    config = roaming / "Claude" / "claude_desktop_config.json"
    absent = (local / "Packages" / "Claude_fixture" / "LocalCache" /
              "Roaming" / "Claude" / "claude_desktop_config.json")
    absent.parent.mkdir(parents=True)
    (fixture / "system32").mkdir()
    originals = {
        root / "active-slot.txt": b"b\r\n",
        root / "prior-only.bin": b"\x00\xffprior install\r\n",
        root / "update-state.json": b'{"installed_commit":"prior"}\r\n',
        config: b'\xef\xbb\xbf{ "mcpServers": {}, "other": true }\r\n',
        desktop / "Microclaw.lnk": b"\x00original shortcut\xff",
        roaming / "microclaw" / "safety_config.yaml": b"reviewed: true\n",
    }
    for path, content in originals.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    old_backup = config.with_name(config.name + ".bak-20000101-000000-000000")
    unrelated = config.with_name(config.name + ".bak-operator")
    for path in (old_backup, unrelated):
        path.write_bytes(b"keep this backup")
    (fixture / "install.py").write_text(INSTALLER, encoding="utf-8")
    server = s92b.LAUNCHER
    if refuse_startup:
        # Keep the real server's refused-startup tool list and diagnostic.
        setup, main = server.rsplit("\nmain()", 1)
        server = setup + '\nmcp_server._startup = lambda args: (None, "selftest bridge startup refused")\nmain()' + main
    (fixture / "fake_server.py").write_text(server, encoding="utf-8")
    if fail:
        (fixture / "fail-install").touch()

    out = fixture / "evidence"
    env = dict(os.environ, PATH="", PYTHONPATH=str(HERE.parent), XDG_DATA_HOME=str(local),
               MICROCLAW_FROM_SHORTCUT="1")
    env.pop("PYTHONPROFILEIMPORTTIME", None)

    def invoke(phase, code, out_dir=out):
        result = subprocess.run(
            [sys.executable, str(HERE / "92e-gate.py"), phase, "--out", str(out_dir),
             "--selftest", str(fixture)],
            cwd=HERE.parent, env=env, capture_output=True, text=True, timeout=90,
        )
        log = (out_dir / "gate.log").read_text(encoding="utf-8")
        assert log.endswith(result.stdout), result
        assert result.returncode == code, (result, log)
        return log

    restored = {**{f"R{i}": "PASS" for i in (1, 2, 3, 4, 5, 7)}, "R6": "NOT EXERCISED"}
    log = invoke("run", int(fail or refuse_startup))
    expect(log, {**{f"P{i}": "PASS" for i in range(1, 6)}, "P6": "INFO", "P7": "INFO",
                 "S1": "PASS", "S2": "NOT EXERCISED", "S3": "PASS", "M0": "INFO"})
    marker = local / "microclaw.92e-in-progress"
    if fail:
        expect(log, {"C1A": "PASS", "C1B": "FAIL", "C1C": "FAIL", "C1D": "PASS",
                     **{f"C1{s}": "NOT EXERCISED" for s in "EFGHIJ"},
                     **{f"C2{s}": "NOT EXERCISED" for s in "ABCDEFGHIJ"}, **restored})
        assert "PHASE RESTORE PASSED" in log
    elif refuse_startup:
        expect(log, {"C1E": "MEASURED", "C1F": "FAIL", "C1G": "NOT EXERCISED",
                     "C1H": "MEASURED", "C1I": "FAIL", "C1J": "NOT EXERCISED", **restored})
        for limb in ("C1F", "C1I"):
            line = next(line for line in log.splitlines() if f" {limb} " in line)
            assert "4 tools at " in line and " s from spawn" in line, line
            assert "selftest bridge startup refused" in line, line
    else:
        expect(log, {f"C{i}{s}": "PASS" if s in "ABCD" else "MEASURED"
                     for i in (1, 2) for s in "ABCDEFGHIJ"})
        assert marker.exists() and absent.is_file()
        assert len(list(local.glob("microclaw.92e-aside-*"))) == 1
        assert len(list(local.glob("microclaw.92e-fresh1-*"))) == 1
        assert "import time:" in (out / "cycle-2-cold-stderr.log").read_text()
        assert "import time:" not in (out / "cycle-2-warm-stderr.log").read_text()
        refused = invoke("run", 1, fixture / "second-evidence")
        expect(refused, {"P5": "FAIL", "S1": "NOT EXERCISED"})
        assert marker.exists()
        # A separate start after run finished supplies the real server's
        # diagnostics record for the Desktop phase.
        subprocess.run(
            [sys.executable, str(fixture / "fake_server.py"), str(root)],
            cwd=fixture / "system32", env=env, stdin=subprocess.DEVNULL,
            capture_output=True, check=True, timeout=30,
        )
        expect(invoke("desktop", 1), {"D1": "FAIL", "D2": "PASS"})
        starts = json.loads((out / "desktop-server-start.json").read_text(encoding="utf-8"))
        assert len(starts) == 1 and starts[0]["record"]["type"] == "server_start", starts
        expect(invoke("restore", 0), restored)
        stale = fixture / "unmarked-evidence"
        (stale / "snapshot").mkdir(parents=True)
        refused = invoke("run", 1, stale)
        expect(refused, {"P5": "FAIL", "S1": "NOT EXERCISED"})
        assert f"No run is outstanding. Delete {stale.resolve()} or choose another --out." in refused
    assert "Nothing to restore." in invoke("restore", 0)
    assert all(path.read_bytes() == content for path, content in originals.items())
    assert sorted(p.name for p in root.iterdir()) == sorted(
        p.name for p in originals if p.parent == root)
    assert not absent.exists()
    assert set(fixture.rglob("*.bak-*")) == {old_backup, unrelated}
    assert old_backup.read_bytes() == unrelated.read_bytes() == b"keep this backup"
    assert not list(local.glob("microclaw.92e-*"))


def main():
    with tempfile.TemporaryDirectory(prefix="92e-selftest-") as directory:
        scenario(Path(directory) / "success")
        scenario(Path(directory) / "partial-failure", fail=True)
        scenario(Path(directory) / "startup-refusal", refuse_startup=True)
    print("SELFTEST PASSED")


if __name__ == "__main__":
    main()
