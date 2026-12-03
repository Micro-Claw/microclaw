"""Run design/92c-gate.py's `install` phase against the real MCP server over a fake rig.

  python design/92c-gate-selftest.py

Off Windows there is no cmd.exe, no Desktop config and no Win32_Process, so I2,
I3 and I7 must report NOT EXERCISED and I8 cannot tell System32 from the home;
the rest (launcher copy check, first start, tool list, the card round trip of a
confirmed write, the EOF record, stdout) run for real. The `stage` phase needs a
managed install and is not run here.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("s92b", HERE / "92b-gate-selftest.py")
s92b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s92b)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="92c-selftest-"))
    home = tmp / "local" / "microclaw"
    (home / "env-a").mkdir(parents=True)
    (home / "active-slot.txt").write_text("a\n", encoding="ascii")
    (home / "update-state.json").write_text("{}\n", encoding="utf-8")
    shutil.copy2(HERE.parent / "scripts" / "microclaw-mcp.cmd", home / "microclaw-mcp.cmd")
    launcher = tmp / "fake_server.py"
    launcher.write_text(s92b.LAUNCHER, encoding="utf-8")
    path = os.pathsep.join(p for p in os.environ.get("PATH", "").split(os.pathsep)
                           if not (Path(p) / "claude").exists())
    env = dict(os.environ, LOCALAPPDATA=str(tmp / "local"), XDG_DATA_HOME=str(tmp / "local"), PATH=path)
    env.pop("APPDATA", None)
    out = tmp / "evidence"
    code = subprocess.run([sys.executable, str(HERE / "92c-gate.py"), "install", "--out", str(out),
                           "--home", str(home), "--server", sys.executable, str(launcher), str(tmp)],
                          cwd=tmp, env=env).returncode
    want = {"I1": "PASS", "I2": "NOT EXERCISED", "I3": "NOT EXERCISED", "I4": "MEASURED", "I5": "PASS",
            "I6": "MEASURED", "I7": "NOT EXERCISED", "I8": "PASS", "I9": "PASS", "I10": "PASS"}
    got = {json.loads(l)["limb"][0].split()[0]: json.loads(l)["limb"][1]
           for l in (out / "limbs.jsonl").read_text(encoding="utf-8").splitlines()}
    wrong = {k: (v, got.get(k)) for k, v in want.items() if got.get(k) != v}
    print(f"gate exit {code} (nonzero is expected off Windows); evidence {tmp}")
    print("SELFTEST PASSED" if not wrong else f"SELFTEST FAILED: {wrong}")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
