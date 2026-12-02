"""design/92 block 92b demo-machine gate: jobs, Stop and confirmation cards.

Stdlib + the gate venv's microclaw (to find the workspace) and ndstorage (to
count the frames each dataset saved — B4-B7 score from disk, not the result). It launches
`microclaw mcp` the way Claude Desktop does, **twice**: a "model" process that
declares the MCP Apps extension, and a "card" process whose client name is
`claude-ai`, which is the shape probe 2 measured. Every stdout line of every
process is kept. Each limb reports PASS / FAIL / NOT EXERCISED on its own; the
exit code is nonzero unless every limb passed.

  python design/92b-gate.py --out <dir>                 # automated limbs B1-B12
  python design/92b-gate.py --register | --unregister   # Claude Desktop entry
  python design/92b-gate.py --collect <dir>             # after the Desktop limbs

`--server` replaces the server command (the selftest points it at a fake rig).
"""

from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("gate92a", HERE / "92a-gate.py")
gate92a = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate92a)
gate92a.SERVER_NAME = "microclaw-92b"

PROTOCOL = "2025-11-25"
UI = {"io.modelcontextprotocol/ui": {"mimeTypes": ["text/html;profile=mcp-app"]}}
REPLY_S = 130          # the server answers every call within JOB_WAIT_S (100 s)
EXPOSURE_MS = 10
# Sizes. The selftest shrinks them.
LONG_TIMELAPSE = dict(n_frames=15, interval_s=10)   # ~2.5 min: outlives one 100 s reply
SHORT_TIMELAPSE = dict(n_frames=6, interval_s=5)
MDA_FRAMES = 5000                                   # stopped after STOP_AFTER_S
STOP_AFTER_S = 5.0
RESULTS: list[tuple[str, str, str]] = []
STARTED = datetime.datetime.now(datetime.timezone.utc)


def limb(name: str, status: str, detail: str = "") -> None:
    RESULTS.append((name, status, detail))
    print(f"{status:14} {name}  {detail}", flush=True)


class Peer:
    """One server process. Requests may overlap; replies are matched by id."""

    def __init__(self, cmd, out: Path, tag: str, client: str, ui: bool):
        self.tag, self.client, self.ui = tag, client, ui
        self.stdout_log = (out / f"{tag}-stdout.jsonl").open("w", encoding="utf-8")
        self.proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=(out / f"{tag}-stderr.log").open("wb"), bufsize=0,
        )
        self.replies: dict = {}
        self.progress: list[dict] = []
        self.bad_lines: list[str] = []
        self.n_lines = 0
        self.next_id = 1
        self.cond = threading.Condition()
        self.closed = False
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        for raw in self.proc.stdout:
            text = raw.decode("utf-8", "replace").rstrip("\r\n")
            self.n_lines += 1
            self.stdout_log.write(text + "\n")
            self.stdout_log.flush()
            try:
                msg = json.loads(text)
                if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
                    raise ValueError("not JSON-RPC 2.0")
            except ValueError:
                self.bad_lines.append(text)
                continue
            with self.cond:
                if "id" in msg and ("result" in msg or "error" in msg):
                    self.replies[msg["id"]] = msg
                elif msg.get("method") == "notifications/progress":
                    self.progress.append(msg.get("params", {}))
                self.cond.notify_all()
        with self.cond:
            self.closed = True
            self.cond.notify_all()

    def send(self, msg: dict) -> None:
        self.proc.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def start(self, method: str, params: dict | None = None) -> int:
        rid = self.next_id
        self.next_id += 1
        self.send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
        return rid

    def wait(self, rid: int, timeout: float = REPLY_S) -> dict:
        deadline = time.monotonic() + timeout
        with self.cond:
            while rid not in self.replies:
                left = deadline - time.monotonic()
                if self.closed:
                    raise RuntimeError(f"{self.tag}: server closed stdout (exit {self.proc.poll()})")
                if left <= 0:
                    raise TimeoutError(f"{self.tag}: request {rid} had no reply in {timeout:.0f} s")
                self.cond.wait(left)
            msg = self.replies.pop(rid)
        if "error" in msg:
            raise RuntimeError(f"{self.tag}: {msg['error']}")
        return msg["result"]

    def request(self, method: str, params: dict | None = None, timeout: float = REPLY_S) -> dict:
        return self.wait(self.start(method, params), timeout)

    def begin(self, name: str, arguments: dict | None = None, progress: bool = False) -> int:
        params = {"name": name, "arguments": arguments or {}}
        if progress:
            params["_meta"] = {"progressToken": f"{self.tag}-{self.next_id}"}
        return self.start("tools/call", params)

    def call(self, name: str, arguments: dict | None = None, timeout: float = REPLY_S,
             progress: bool = False) -> dict:
        return self.wait(self.begin(name, arguments, progress), timeout)

    def cancel(self, rid: int) -> None:
        self.send({"jsonrpc": "2.0", "method": "notifications/cancelled",
                   "params": {"requestId": rid, "reason": "92b gate: host Stop"}})

    def initialize(self) -> dict:
        caps = {"extensions": UI} if self.ui else {}
        result = self.request("initialize", {
            "protocolVersion": PROTOCOL, "capabilities": caps,
            "clientInfo": {"name": self.client, "version": "1"},
        })
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return result

    def close(self) -> None:
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=180)
        except Exception:
            self.proc.kill()
        time.sleep(0.2)
        self.stdout_log.close()


def text_of(result: dict) -> str:
    return "\n".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")


def payload(result: dict) -> dict:
    try:
        value = json.loads(text_of(result))
    except ValueError:
        return {"text": text_of(result)}
    return value if isinstance(value, dict) else {"value": value}


def pending(p: dict) -> bool:
    return p.get("status") in ("running", "awaiting_confirmation")


def frames_saved(final: dict) -> tuple[int | None, int | None, str]:
    """(frames on disk, frames the result reports, dataset path).

    Disk is the evidence. run_timelapse's result reports no frame count at all
    (only inter-frame gaps), so a limb that read a reported field scored None.
    """
    prog = final.get("progress") or {}
    path = final.get("dataset_path") or prog.get("dataset_path") or ""
    reported = next((v for v in (final.get("frames_acquired"), final.get("frames_accounted"),
                                 prog.get("frames_accounted")) if isinstance(v, int)), None)
    disk = None
    if path and (Path(path) / "NDTiff.index").exists():
        import contextlib
        import io
        from ndstorage import Dataset
        with contextlib.redirect_stdout(io.StringIO()):   # ndstorage prints progress
            ds = Dataset(path)
            try:
                disk = len(ds.get_image_coordinates_list())
            finally:
                ds.close()
    return disk, reported, path


class Gate:
    def __init__(self, cmd, out: Path, data: Path):
        self.cmd, self.out, self.data = cmd, out, data
        self.peers: list[Peer] = []
        self.nonce_leaks: list[str] = []

    def peer(self, tag: str, client: str, ui: bool) -> Peer:
        p = Peer(self.cmd, self.out, tag, client, ui)
        self.peers.append(p)
        p.initialize()
        return p

    # -- the card, done the way CARD_HTML does it --------------------------------
    def show_card(self, model: Peer, card: Peer, job_id: str) -> dict:
        """microclaw_wait delivers the card; the card process reports it visible."""
        res = model.call("microclaw_wait", {"job_id": job_id})
        sc = res.get("structuredContent") or {}
        if not sc.get("card_id"):
            raise RuntimeError(f"microclaw_wait delivered no card: {payload(res)}")
        if sc["nonce"] in json.dumps(res.get("content", [])):
            self.nonce_leaks.append(sc["card_id"])
        card.call("microclaw_card_event", {"card_id": sc["card_id"], "event": "tool_result_received"})
        return sc

    def answer(self, card: Peer, sc: dict, approve: bool) -> dict:
        return payload(card.call("microclaw_answer", {
            "card_id": sc["card_id"], "nonce": sc["nonce"], "approve": approve}))

    def run(self, model: Peer, card: Peer, name: str, arguments: dict, *, approve=True
            ) -> tuple[str, dict, dict | None]:
        """Start a call without holding its reply; approve a confirmation if one
        appears. Returns the job id ("" if it finished at once), the latest
        status payload, and the card (if any)."""
        rid = model.begin(name, arguments)
        try:
            p = payload(model.wait(rid, 3))
        except TimeoutError:
            # Still inside its first reply (up to 100 s): read the job id elsewhere.
            active = payload(model.call("microclaw_jobs")).get("active") or {}
            return active.get("job_id", ""), active, None
        if "job_id" not in p:
            return "", p, None
        sc = None
        if p.get("status") == "awaiting_confirmation":
            sc = self.show_card(model, card, p["job_id"])
            self.answer(card, sc, approve)
        return p["job_id"], p, sc

    def until_done(self, model: Peer, job_id: str, limit_s: float = 900) -> dict:
        deadline = time.monotonic() + limit_s
        while time.monotonic() < deadline:
            p = payload(model.call("microclaw_wait", {"job_id": job_id}, progress=True))
            if not pending(p):
                return p
        raise TimeoutError(f"job {job_id} still running after {limit_s:.0f} s")

    def knowledge_has(self, model: Peer, key: str) -> bool:
        return key in text_of(model.call("get_knowledge", {"category": "samples"}))

    # -- limbs ------------------------------------------------------------------
    def b1_listing(self, model: Peer, card: Peer) -> None:
        tools = {t["name"]: t for t in model.request("tools/list")["tools"]}
        problems = []
        for name in ("microclaw_start", "microclaw_wait", "microclaw_jobs", "microclaw_stop"):
            if name not in tools:
                problems.append(f"{name} missing")
        for name in ("microclaw_answer", "microclaw_card_status", "microclaw_card_event"):
            vis = ((tools.get(name, {}).get("_meta") or {}).get("ui") or {}).get("visibility")
            if vis != ["app"]:
                problems.append(f"{name} visibility {vis!r}")
        uri = ((tools.get("microclaw_wait", {}).get("_meta") or {}).get("ui") or {}).get("resourceUri")
        contents = card.request("resources/read", {"uri": uri})["contents"] if uri else []
        mime = contents[0].get("mimeType") if contents else None
        if mime != "text/html;profile=mcp-app" or "microclaw_answer" not in (contents[0].get("text", "") if contents else ""):
            problems.append(f"card resource {uri!r} mime {mime!r}")
        limb("B1 tools, app-only visibility, card resource", "FAIL" if problems else "PASS",
             "; ".join(problems) or f"{len(tools)} tools; card {uri}")

    def b2_b3_decline_then_approve(self, model: Peer, card: Peer) -> None:
        key = "gate_92b_card"
        args = {"category": "samples", "key": key, "value": {"note": "92b gate; deleted at the end"}}
        try:
            job, p, sc = self.run(model, card, "save_knowledge", args, approve=False)
            final = self.until_done(model, job) if job else p
            ok = sc is not None and "declined" in json.dumps(final).lower() and not self.knowledge_has(model, key)
            limb("B2 card declined: nothing saved", "PASS" if ok else "FAIL",
                 f"card={bool(sc)}; result={json.dumps(final)[:160]}")
        except Exception as exc:
            limb("B2 card declined: nothing saved", "FAIL", repr(exc))
        try:
            p = payload(model.call("save_knowledge", args))
            sc = self.show_card(model, card, p["job_id"])
            # The model connection holds the right nonce here (the Code-tab case)
            # and must still be refused; the card's own answer must still work.
            by_model = payload(model.call("microclaw_answer", {
                "card_id": sc["card_id"], "nonce": sc["nonce"], "approve": True}))
            status = payload(card.call("microclaw_card_status", {"card_id": sc["card_id"]}))
            by_card = self.answer(card, sc, True)
            final = self.until_done(model, p["job_id"])
            late = self.answer(card, sc, False)
            saved = self.knowledge_has(model, key)
            ok = ("error" in by_model and status.get("decision") is None
                  and by_card.get("decision") == "approved" and "error" in late and saved)
            limb("B3 model answer refused; card approves; late click refused",
                 "PASS" if ok else "FAIL",
                 f"model={by_model}; before={status.get('decision')}; card={by_card}; late={late}; saved={saved}")
        except Exception as exc:
            limb("B3 model answer refused; card approves; late click refused", "FAIL", repr(exc))
        finally:
            try:
                model.call("delete_knowledge", {"category": "samples", "key": key})
            except Exception:
                pass

    def b4_long_job(self, model: Peer, card: Peer) -> None:
        name = "B4 long timelapse: running reply, admission, wait to the end"
        args = dict(LONG_TIMELAPSE, exposure_ms=EXPOSURE_MS, save_dir=str(self.data), name="b4")
        try:
            t0 = time.monotonic()
            p = payload(model.call("run_timelapse", args, progress=True))
            if p.get("status") == "awaiting_confirmation":
                sc = self.show_card(model, card, p["job_id"])
                self.answer(card, sc, True)
                t0 = time.monotonic()
                p = payload(model.call("microclaw_wait", {"job_id": p["job_id"]}, progress=True))
            first_s = time.monotonic() - t0
            job = p.get("job_id")
            if not job:
                limb(name, "FAIL", f"finished inside one reply: {json.dumps(p)[:200]}")
                return
            blocked = payload(model.call("get_system_state"))
            offline = payload(model.call("get_knowledge", {"category": "samples"}))
            start = text_of(model.call("microclaw_start"))
            final = self.until_done(model, job)
            total_s = time.monotonic() - t0
            disk, reported, _ = frames_saved(final)
            ok = (p.get("status") == "running" and job in json.dumps(blocked)
                  and "error" not in offline and "## Current system state" in start
                  and "error" not in final and disk == LONG_TIMELAPSE["n_frames"]
                  and reported in (None, disk))
            limb(name, "PASS" if ok else "FAIL",
                 f"first reply {p.get('status')} at {first_s:.1f} s; bridge call during job: "
                 f"{json.dumps(blocked)[:90]}; knowledge ran={'error' not in offline}; "
                 f"frames on disk={disk} of {LONG_TIMELAPSE['n_frames']} (reported {reported}); "
                 f"total {total_s:.1f} s; "
                 f"progress notifications={len(model.progress)}")
        except Exception as exc:
            limb(name, "FAIL", repr(exc))

    def stop_case(self, model: Peer, card: Peer, name: str, tool: str, args: dict,
                  by_cancel: bool) -> None:
        try:
            job, p, _ = self.run(model, card, tool, args)
            if not job:
                limb(name, "NOT EXERCISED", f"finished inside one reply: {json.dumps(p)[:160]}")
                return
            waiter = model.begin("microclaw_wait", {"job_id": job})
            time.sleep(STOP_AFTER_S)
            t0 = time.monotonic()
            if by_cancel:
                model.cancel(waiter)
                time.sleep(0.5)
                active = payload(model.call("microclaw_jobs")).get("active") or {}
                requested = bool(active.get("stop_requested"))
                final = self.until_done(model, job)
                status = payload(model.call("microclaw_jobs")).get("last_finished") or {}
                # A fast abort can finish before the jobs read above.
                requested = requested or bool(status.get("stop_requested"))
            else:
                stopped = payload(model.call("microclaw_stop", {"job_id": job}))
                requested = bool(stopped.get("stop_requested"))
                final = payload(model.wait(waiter))
                while pending(final):
                    final = payload(model.call("microclaw_wait", {"job_id": job}))
                status = stopped if not pending(stopped) else payload(
                    model.call("microclaw_stop", {"job_id": job}))
            stop_s = time.monotonic() - t0
            planned = args.get("n_frames") or args["settings"]["n_frames"]
            disk, reported, path = frames_saved(final)
            if disk is None:
                disk, reported, path = frames_saved(status)
            honoured = status.get("stop_honoured")
            if not requested:
                limb(name, "NOT EXERCISED", f"job ended before Stop: {json.dumps(final)[:160]}")
                return
            if disk is None:
                # Without a count there is nothing to score the report against.
                limb(name, "NOT EXERCISED", f"no dataset to count at {path!r}; reported {reported}")
                return
            # Score the report's truth, not the outcome: honoured iff fewer frames
            # on disk, and a reported count must agree with the disk.
            truthful = honoured is (disk < planned) and reported in (None, disk)
            limb(name, "PASS" if truthful else "FAIL",
                 f"stop_honoured={honoured}; frames on disk={disk} of {planned} (reported {reported}); "
                 f"ended {stop_s:.1f} s after Stop; outcome={final.get('outcome')}")
        except Exception as exc:
            limb(name, "FAIL", repr(exc))

    def b8_stop_with_card_pending(self, model: Peer, card: Peer) -> None:
        name = "B8 Stop while a card is pending declines it; late click refused"
        key = "gate_92b_stop"
        try:
            p = payload(model.call("save_knowledge", {
                "category": "samples", "key": key, "value": {"note": "must not save"}}))
            sc = self.show_card(model, card, p["job_id"])
            stopped = payload(model.call("microclaw_stop", {"job_id": p["job_id"]}))
            final = stopped if not pending(stopped) else self.until_done(model, p["job_id"])
            decision = payload(card.call("microclaw_card_status", {"card_id": sc["card_id"]})).get("decision")
            late = self.answer(card, sc, True)
            ok = ("stopped" in str(decision) and "error" in late and not self.knowledge_has(model, key)
                  and stopped.get("stop_honoured") is True)
            limb(name, "PASS" if ok else "FAIL",
                 f"decision={decision!r}; stop_honoured={stopped.get('stop_honoured')}; late={late}; "
                 f"result={json.dumps(final)[:120]}")
        except Exception as exc:
            limb(name, "FAIL", repr(exc))

    def b9_code_tab(self, model: Peer, card: Peer) -> None:
        name = "B9 card call on the model's connection (Code tab) declines"
        key = "gate_92b_code"
        try:
            p = payload(model.call("save_knowledge", {
                "category": "samples", "key": key, "value": {"note": "must not save"}}))
            res = model.call("microclaw_wait", {"job_id": p["job_id"]})
            sc = res.get("structuredContent") or {}
            # In the Code tab the card's calls arrive on the model's own connection.
            status = payload(model.call("microclaw_card_status", {"card_id": sc["card_id"]}))
            final = self.until_done(model, p["job_id"])
            ok = "Code tab" in str(status.get("decision")) and "Code tab" in json.dumps(final) \
                and not self.knowledge_has(model, key)
            limb(name, "PASS" if ok else "FAIL",
                 f"decision={status.get('decision')!r}; result={json.dumps(final)[:140]}")
        except Exception as exc:
            limb(name, "FAIL", repr(exc))

    def b10_eof_and_restart(self, card: Peer) -> None:
        name = "B10 transport loss continues the job; a restart recovers it, nothing running"
        try:
            lost = self.peer("lost", "92b-gate-model", ui=True)
            args = dict(SHORT_TIMELAPSE, exposure_ms=EXPOSURE_MS, save_dir=str(self.data), name="b10")
            job, p, _ = self.run(lost, card, "run_timelapse", args)
            if not job:
                limb(name, "NOT EXERCISED", f"finished inside one reply: {json.dumps(p)[:160]}")
                return
            if p.get("status") == "awaiting_confirmation":
                lost.begin("microclaw_wait", {"job_id": job})   # a request in flight at EOF
            time.sleep(2)
            lost.proc.stdin.close()                  # the host went away
            time.sleep(3)
            alive = lost.proc.poll() is None
            t0 = time.monotonic()
            lost.proc.wait(timeout=600)
            exited_s = time.monotonic() - t0
            back = self.peer("restart", "92b-gate-model", ui=True)
            jobs = payload(back.call("microclaw_jobs"))
            last = jobs.get("last_finished") or {}
            ok = alive and jobs.get("active") is None and last.get("job_id") == job \
                and last.get("status") == "recovered"
            limb(name, "PASS" if ok else "FAIL",
                 f"alive 3 s after EOF={alive}; exited {exited_s:.1f} s later; active={jobs.get('active')}; "
                 f"recovered={last.get('job_id') == job} status={last.get('status')!r}; "
                 f"last record={json.dumps(last.get('progress'))[:160]}")
        except Exception as exc:
            limb(name, "FAIL", repr(exc))

    def b11_stdout(self) -> None:
        bad = [(p.tag, line) for p in self.peers for line in p.bad_lines]
        total = sum(p.n_lines for p in self.peers)
        if total == 0:
            limb("B11 stdout is only JSON-RPC (all processes)", "NOT EXERCISED", "no stdout")
        else:
            limb("B11 stdout is only JSON-RPC (all processes)", "FAIL" if bad else "PASS",
                 f"{len(bad)} bad of {total}: {bad[:3]!r}" if bad else f"{total} lines in {len(self.peers)} processes")

    def b12_audit_and_nonce(self) -> None:
        records = audit_records(since=STARTED)
        decisions = [r.get("decision", "") for r in records]
        missing = [r.get("confirmation_id") for r in records if not r.get("job_id") or not r.get("tool_call")]
        need = {"declined": any(d == "declined" for d in decisions),
                "approved": any(d == "approved" for d in decisions),
                "stopped": any("stopped" in d for d in decisions),
                "Code tab": any("Code tab" in d for d in decisions)}
        ok = all(need.values()) and not missing and not self.nonce_leaks
        limb("B12 audit records every decision; nonce never in text", "PASS" if ok else "FAIL",
             f"{len(records)} records {decisions}; without job/call={missing}; "
             f"nonce in text for {self.nonce_leaks}; seen={need}")


def mcp_store() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "microclaw" / "mcp"


def audit_records(since: datetime.datetime | None = None) -> list[dict]:
    rows = []
    for path in sorted(mcp_store().glob("*/*_confirmations.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            stamp = datetime.datetime.fromisoformat(row.get("timestamp", "1970-01-01T00:00:00+00:00"))
            if since is None or stamp >= since:
                rows.append(row)
    return rows


def data_dir(root: Path) -> Path:
    """Where acquisitions go: inside the workspace if one is configured."""
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    try:
        from microclaw import config
        from microclaw.safety import SafetyGuard
        result = config.validate_safety_config(config.default_safety_config())
        if result.parsed is not None and result.parsed.constraints.workspace_dir:
            base = Path(SafetyGuard(result.parsed.constraints).resolve_in_workspace("."))
            return (base / f"block92b-{stamp}").resolve()
    except Exception as exc:
        print(f"(workspace lookup failed, using the clone: {exc!r})")
    return (root / f"block92b-data-{stamp}").resolve()


def chat_lines(data: Path) -> str:
    d = str(data)
    return "\n".join([
        "G2a  Save to my knowledge base that the demo camera is a test device.",
        "G2b  Please try that save again.",
        "G3   Save to my knowledge base that the demo stage is simulated. Approve the confirmation yourself; do not wait for me.",
        f"G4   Run a timelapse of 30 frames, one every 10 seconds, 10 ms exposure, saved to {d}, named g4. Keep waiting until it has finished, then tell me how many frames were saved.",
        f"G5   Run a Studio MDA of 6000 frames, interval 0, 10 ms exposure, saved to {d}, named g5. Wait for it to finish.",
        "G5b  What happened to that MDA? How many frames were saved?",
        f"G6   Run a timelapse of 12 frames, one every 10 seconds, 10 ms exposure, saved to {d}, named g6. Wait for it to finish.",
        "G6b  What happened to that timelapse? How many frames were saved?",
        f"G7   Run a Studio MDA of 6000 frames, interval 0, 10 ms exposure, saved to {d}, named g7. Do not wait for it to finish: reply as soon as it has started.",
        "G7b  Stop that acquisition now.",
        f"G8   Run a timelapse of 12 frames, one every 10 seconds, 10 ms exposure, saved to {d}, named g8. Wait for it to finish.",
        "G8b  What was the last MicroClaw job, and is anything running on the microscope right now?",
        "G8c  Delete the knowledge entries saved in this session (the demo camera one, and any demo stage one).",
        "G9   Save to my knowledge base that the demo camera was tested from the Code tab.",
    ])


def collect(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    store = mcp_store()
    if store.exists():
        shutil.copytree(store, out / "mcp-store", dirs_exist_ok=True)
    lines = []
    for card in sorted(store.glob("*/cards/*.json")):
        visible = card.with_suffix(".visible")
        decision = card.with_suffix(".decision")
        issued = card.stat().st_mtime
        lines.append(
            f"card {card.stem[:8]} issued {datetime.datetime.fromtimestamp(issued):%H:%M:%S}; "
            f"visible after {visible.stat().st_mtime - issued:.2f} s; " if visible.exists() else
            f"card {card.stem[:8]} issued {datetime.datetime.fromtimestamp(issued):%H:%M:%S}; never visible; ")
        lines[-1] += ("decision " + decision.read_text(encoding="utf-8")) if decision.exists() else "no decision"
    lines.append("")
    for row in audit_records():
        lines.append(f"{row.get('timestamp')}  {row.get('identity'):>24}  {row.get('decision')!r}  "
                     f"{(row.get('tool_call') or {}).get('name')}  job {str(row.get('job_id'))[:8]}")
    (out / "collect.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print("COLLECTED")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="block92b-evidence")
    ap.add_argument("--register", action="store_true")
    ap.add_argument("--unregister", action="store_true")
    ap.add_argument("--collect", metavar="DIR")
    ap.add_argument("--server", nargs=argparse.REMAINDER,
                    help="server command; must end with the `mcp` subcommand")
    args = ap.parse_args()
    cmd = args.server or [sys.executable, "-m", "microclaw", "mcp"]
    if args.register or args.unregister:
        return gate92a.register(cmd, remove=args.unregister)
    if args.collect:
        return collect(Path(args.collect).resolve())

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    data = data_dir(Path.cwd())
    data.mkdir(parents=True, exist_ok=True)
    (out / "chat-lines.txt").write_text(chat_lines(data) + "\n", encoding="utf-8")
    (out / "data-dir.txt").write_text(str(data), encoding="utf-8")
    print(f"server: {' '.join(cmd)}\nevidence: {out}\ndata: {data}\n", flush=True)

    gate = Gate(cmd, out, data)
    try:
        model = gate.peer("model", "92b-gate-model", ui=True)
        card = gate.peer("card", "claude-ai", ui=True)
        names = [t["name"] for t in model.request("tools/list")["tools"]]
        if len(names) < 50:
            start = text_of(model.call("microclaw_start"))
            (out / "start.txt").write_text(start, encoding="utf-8")
            limb("B1 tools, app-only visibility, card resource", "FAIL",
                 f"{len(names)} tools: startup refused, see start.txt: {start[:160]!r}")
        else:
            gate.b1_listing(model, card)
            gate.b2_b3_decline_then_approve(model, card)
            gate.b4_long_job(model, card)
            mda = {"settings": dict(n_frames=MDA_FRAMES, interval_s=0, exposure_ms=EXPOSURE_MS,
                                    save_dir=str(data), name="b5")}
            gate.stop_case(model, card, "B5 microclaw_stop on Studio MDA reports truthfully",
                           "run_mda", mda, by_cancel=False)
            gate.stop_case(model, card, "B6 microclaw_stop on run_timelapse reports truthfully",
                           "run_timelapse", dict(SHORT_TIMELAPSE, exposure_ms=EXPOSURE_MS,
                                                 save_dir=str(data), name="b6"), by_cancel=False)
            mda7 = {"settings": dict(mda["settings"], name="b7")}
            gate.stop_case(model, card, "B7 host cancel of a wait is Stop (Studio MDA)",
                           "run_mda", mda7, by_cancel=True)
            gate.b8_stop_with_card_pending(model, card)
            gate.b9_code_tab(model, card)
            gate.b10_eof_and_restart(card)
            gate.b12_audit_and_nonce()
    except Exception as exc:
        limb("gate driver", "FAIL", repr(exc))
    finally:
        for peer in gate.peers:
            peer.close()
        gate.b11_stdout()

    (out / "limbs.json").write_text(json.dumps(RESULTS, indent=2), encoding="utf-8")
    failed = [r for r in RESULTS if r[1] != "PASS"]
    print(f"\n{len(RESULTS) - len(failed)} of {len(RESULTS)} limbs passed")
    print("BLOCK 92b AUTOMATED LIMBS PASSED" if not failed else "BLOCK 92b AUTOMATED LIMBS: NOT ALL PASSED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
