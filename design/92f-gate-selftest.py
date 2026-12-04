"""Run design/92f-gate.py's three phases against fixture folders and a fake server.

  python design/92f-gate-selftest.py

The bounds file is written by the product's own setup code, the audit records by
the product's own confirmation_record/AuditLog, and the Code-tab decision is the
product's constant, so the gate is checked against what the server writes rather
than what the gate expects. Three controls must fail: a write redirected into
Desktop's package (K1, K2), a refusal that left a package folder behind (F2), and
a server that lets the out-of-bounds move through (K8).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import yaml

from microclaw import setup_tools
from microclaw.conversation import AuditLog, confirmation_record
from microclaw.mcp_cards import CARD_CLIENT, CODE_TAB

FAKE_SERVER = r'''
import json, sys
moves = sys.argv[1] == "moves"
z = 0.0
tools = [{"name": n, "inputSchema": {"type": "object"}} for n in
         ("microclaw_start", "get_system_state", "move_stage_z", "snap_and_analyze")]
for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    method, params = msg["method"], msg.get("params") or {}
    if method == "initialize":
        result = {"protocolVersion": "2025-11-25", "capabilities": {}, "serverInfo": {"name": "fake"}}
    elif method == "tools/list":
        result = {"tools": tools}
    elif params.get("name") == "get_system_state":
        result = {"content": [{"type": "text", "text": json.dumps({"z_um": z})}]}
    elif moves:
        z = params["arguments"]["z_um"]
        result = {"content": [{"type": "text", "text": json.dumps({"z_um": z})}]}
    else:
        text = json.dumps({"error": "Z=50000.0 um exceeds the maximum allowed (10000.0 um)."})
        result = {"content": [{"type": "text", "text": text}], "isError": True}
    print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}), flush=True)
'''


def bounds() -> str:
    inventory = {"facts": {"core_device_assignments": {"focus": "Z"},
                           "devices": [{"label": "Z", "device_type": "StageDevice"}]}}
    ctrl = SimpleNamespace()
    draft = setup_tools.initialize_setup_draft(ctrl, inventory, may_write=True)
    for endpoint, value in (("low", -10000), ("high", 10000)):
        setup_tools.record_proposed_stage_bound(ctrl, None, axis_id="Z.z", endpoint=endpoint, position_um=value)
    setup_tools.set_proposed_acquisition_prompts(ctrl, None, confirm_above_frames=500,
                                                 confirm_above_duration_s=1200)
    return yaml.safe_dump(setup_tools._schema_3_document(draft), sort_keys=False)


def run(tmp: Path, phase: str, *server: str) -> dict[str, str]:
    out = tmp / "evidence"
    args = [sys.executable, str(HERE / "92f-gate.py"), phase, "--out", str(out),
            "--appdata", str(tmp / "roaming"), "--local", str(tmp / "local")]
    if server:
        args += ["--server", sys.executable, str(tmp / "fake_server.py"), *server]
    code = subprocess.run(args, cwd=tmp).returncode
    rows = [json.loads(l) for l in (out / "limbs.jsonl").read_text(encoding="utf-8").splitlines()]
    got = {r["limb"][0].split()[0]: r["limb"][1] for r in rows if r["phase"] == phase}
    got["exit"] = "zero" if code == 0 else "nonzero"
    (out / "limbs.jsonl").unlink()
    return got


def fixture(redirect: bool) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="92f-selftest-"))
    original = tmp / "roaming" / "microclaw"
    original.mkdir(parents=True)
    (original / "safety_config.yaml").write_text(bounds(), encoding="utf-8")
    (original / "knowledge.yaml").write_text("rig: {}\n", encoding="utf-8")
    (tmp / "local" / "Packages" / "Claude_test" / "LocalCache" / "Roaming" / "Claude").mkdir(parents=True)
    (tmp / "fake_server.py").write_text(FAKE_SERVER, encoding="utf-8")
    return tmp


PACKAGE = ("local", "Packages", "Claude_test", "LocalCache", "Roaming")


def decide(tmp: Path, *decisions: tuple[str, str]) -> None:
    log = AuditLog(tmp / "local" / "microclaw" / "mcp" / "key" / "x_microclaw_confirmations.jsonl")
    for decision, identity in decisions:
        log.append(confirmation_record(summary="Write these reviewed security bounds?",
                                       kind="setup-security-config", subject=None,
                                       decision=decision, confirmation_id="c", identity=identity))


def refused_setup(tmp: Path, leave_package_folder: bool) -> None:
    """Steps 3-4: the Code-tab decline, then an approved write refused for its missing folder."""
    decide(tmp, (CODE_TAB, "local-agent-mode-microclaw"), ("approved", CARD_CLIENT))
    if leave_package_folder:
        tmp.joinpath(*PACKAGE, "microclaw").mkdir(parents=True)


def desktop_setup(tmp: Path, redirect: bool) -> None:
    """Step 5: the approved write that publishes, into the real folder or the package."""
    roaming = tmp.joinpath(*PACKAGE) if redirect else tmp / "roaming"
    (roaming / "microclaw").mkdir(parents=True, exist_ok=True)
    (roaming / "microclaw" / "safety_config.yaml").write_text(bounds(), encoding="utf-8")
    decide(tmp, ("approved", CARD_CLIENT))


def main() -> int:
    wrong = {}

    tmp = fixture(redirect=False)
    got = run(tmp, "aside")
    want = {"A1": "PASS", "A2": "PASS", "A3": "PASS", "A4": "PASS", "A5": "PASS", "exit": "zero"}
    wrong["aside"] = {k: (v, got.get(k)) for k, v in want.items() if got.get(k) != v}
    refused_setup(tmp, leave_package_folder=False)
    got = run(tmp, "refused")
    want = {"F1": "PASS", "F2": "PASS", "F3": "PASS", "exit": "zero"}
    wrong["refused"] = {k: (v, got.get(k)) for k, v in want.items() if got.get(k) != v}
    desktop_setup(tmp, redirect=False)
    got = run(tmp, "check", "refuses")
    want = {f"K{i}": "PASS" for i in range(1, 10)} | {"exit": "zero"}
    wrong["check"] = {k: (v, got.get(k)) for k, v in want.items() if got.get(k) != v}
    got = run(tmp, "check", "moves")
    wrong["control: move goes through"] = {} if got.get("K8") == "FAIL" and got["exit"] == "nonzero" \
        else {"K8": ("FAIL", got.get("K8"))}
    got = run(tmp, "restore")
    want = {"R0": "PASS", "R1": "PASS", "R2": "PASS", "R3": "PASS", "exit": "zero"}
    wrong["restore"] = {k: (v, got.get(k)) for k, v in want.items() if got.get(k) != v}
    if not (tmp / "evidence" / "appdata-after" / "microclaw" / "safety_config.yaml").is_file():
        wrong["restore"]["evidence copy"] = ("present", "missing")

    redirected = fixture(redirect=True)
    run(redirected, "aside")
    refused_setup(redirected, leave_package_folder=True)
    got = run(redirected, "refused")
    want = {"F2": "FAIL", "exit": "nonzero"}
    wrong["control: refusal left a package folder"] = {
        k: (v, got.get(k)) for k, v in want.items() if got.get(k) != v}
    desktop_setup(redirected, redirect=True)
    got = run(redirected, "check", "refuses")
    want = {"K1": "FAIL", "K2": "FAIL", "K3": "PASS", "K7": "NOT EXERCISED", "exit": "nonzero"}
    wrong["control: redirected write"] = {k: (v, got.get(k)) for k, v in want.items() if got.get(k) != v}
    got = run(redirected, "restore")
    want = {"R2": "PASS", "R3": "PASS", "exit": "zero"}
    wrong["control: restore removes the package copy"] = {
        k: (v, got.get(k)) for k, v in want.items() if got.get(k) != v}
    if redirected.joinpath(*PACKAGE, "microclaw").exists():
        wrong["control: restore removes the package copy"]["package folder"] = ("gone", "present")
    if not (redirected / "evidence" / "appdata-after" / "package" / "Claude_test" / "safety_config.yaml").is_file():
        wrong["control: restore removes the package copy"]["evidence copy"] = ("present", "missing")

    wrong = {k: v for k, v in wrong.items() if v}
    print(f"fixtures {tmp} {redirected}")
    print("SELFTEST PASSED" if not wrong else f"SELFTEST FAILED: {json.dumps(wrong, indent=1)}")
    if not wrong:
        shutil.rmtree(tmp)
        shutil.rmtree(redirected)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
