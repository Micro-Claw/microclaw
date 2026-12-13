"""MCP Apps confirmations shared by the model and card server processes."""

import hashlib
import hmac
import json
import re
import secrets
import threading
import time
import uuid

from microclaw.conversation import CONFIRM_POLL_S, CONFIRM_TIMEOUT_S

CARD_CLIENT = "claude-ai"
CARD_URI = "ui://microclaw/confirmation.html"
CARD_MIME = "text/html;profile=mcp-app"
CARD_TOOL_META = {"ui": {"resourceUri": CARD_URI}, "ui/resourceUri": CARD_URI}
APP_ONLY_META = {"ui": {"visibility": ["app"]}}
APP_TOOLS = frozenset({"microclaw_card_status", "microclaw_card_event", "microclaw_answer"})
NO_CARD = ("declined: The confirmation card did not appear, so nothing was done. The card "
           "appears only as microclaw_wait's result; call it as soon as a confirmation is pending.")
CODE_TAB = "declined: Confirmation is unavailable in the Code tab. Open MicroClaw in Chat to answer the card."


class Card:
    def __init__(self, directory, summary, handshake_timeout):
        self.id = uuid.uuid4().hex
        self.nonce = secrets.token_urlsafe(32)
        self.directory = directory
        self.summary = summary
        self.issued = False
        self.delivered = False
        self.handshake_timeout = handshake_timeout
        self.unissued_deadline = time.monotonic() + handshake_timeout
        self.local_decision = None
        self.changed = threading.Event()
        self.lock = threading.Lock()

    def issue(self):
        with self.lock:
            if self.local_decision is not None:
                return False
            if not self.issued:
                self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                payload = {
                    "nonce_hash": _digest(self.nonce),
                    "handshake_deadline": time.time() + self.handshake_timeout,
                }
                (self.directory / f"{self.id}.json").write_text(json.dumps(payload), encoding="utf-8")
                self.issued = True
                self.changed.set()
            return True

    def decide(self, decision):
        with self.lock:
            if self.issued:
                _decide(self.directory, self.id, decision)
            elif self.local_decision is None:
                self.local_decision = decision
            self.changed.set()

    def wait(self):
        while True:
            self.changed.clear()
            with self.lock:
                if self.issued:
                    card = _status(self.directory, self.id)
                    if card["decision"]:
                        return card["decision"]
                else:
                    if self.local_decision is not None:
                        return self.local_decision
                    if time.monotonic() >= self.unissued_deadline:
                        self.local_decision = NO_CARD
                        return NO_CARD
            self.changed.wait(CONFIRM_POLL_S)


def _digest(nonce):
    return hashlib.sha256(nonce.encode()).hexdigest()


def _decision(directory, card_id):
    try:
        return (directory / f"{card_id}.decision").read_text(encoding="utf-8") or None
    except FileNotFoundError:
        return None


def _decide(directory, card_id, decision):
    # The model process and the app process compete on this same path.
    try:
        with (directory / f"{card_id}.decision").open("x", encoding="utf-8") as file:
            file.write(decision)
        return True
    except FileExistsError:
        return False


def _status(directory, card_id):
    card = json.loads((directory / f"{card_id}.json").read_text(encoding="utf-8"))
    decision = _decision(directory, card_id)
    try:
        visible = (directory / f"{card_id}.visible").stat().st_mtime
    except FileNotFoundError:
        visible = None
    deadline = card["handshake_deadline"]
    visible = visible if visible is not None and visible < deadline else None
    if decision is None:
        expired = NO_CARD if visible is None else "declined:timeout"
        expiry = deadline if visible is None else visible + CONFIRM_TIMEOUT_S
        if time.time() >= expiry:
            if _decide(directory, card_id, expired):
                decision = expired
            else:
                # An exclusive create whose process died before writing is
                # fail-closed. A complete decision always takes precedence.
                decision = _decision(directory, card_id) or expired
    return {**card, "visible": visible is not None, "decision": decision}


def card_call(directory, name, arguments, client):
    card_id = arguments["card_id"]
    if name == "microclaw_answer" and client != CARD_CLIENT:
        return {"error": CODE_TAB.partition(":")[2].strip()}
    if not re.fullmatch(r"[a-f0-9]{32}", card_id):
        return {"error": "Unknown confirmation card."}
    try:
        card = _status(directory, card_id)
    except FileNotFoundError:
        return {"error": "Unknown confirmation card."}
    if name == "microclaw_answer":
        if (card["decision"] is not None or not card["visible"]
                or not hmac.compare_digest(card["nonce_hash"], _digest(arguments["nonce"]))):
            return {"error": "Confirmation is closed, invisible, or the nonce is invalid."}
        decision = "approved" if arguments["approve"] else "declined"
        if not _decide(directory, card_id, decision):
            return {"error": "Confirmation already has a decision."}
        return {"decision": decision}
    if client != CARD_CLIENT:
        _decide(directory, card_id, CODE_TAB)
    elif name == "microclaw_card_event" and arguments["event"] == "tool_result_received":
        if card["decision"] is None:
            try:
                (directory / f"{card_id}.visible").touch(exist_ok=False)
            except FileExistsError:
                pass
    card = _status(directory, card_id)
    return {"decision": card["decision"], "visible": card["visible"]}


CARD_HTML = """<!doctype html>
<html><head><meta charset="utf-8">
<style>
  :root { color-scheme: light dark; }
  body { margin: 0; padding: 14px 16px; font: 14px/1.45 system-ui, sans-serif; }
  #summary { white-space: pre-wrap; overflow-wrap: anywhere; margin: 0 0 12px; }
  button { font: inherit; margin-right: 8px; padding: 7px 18px; }
  #outcome { margin-top: 10px; }
</style></head>
<body>
  <div id="summary">Waiting for the job&hellip;</div>
  <div id="buttons" hidden>
    <button id="yes" disabled>Approve</button><button id="no" disabled>Decline</button>
  </div>
  <div id="outcome" role="status"></div>
<script>
(() => {
  let nextId = 1, card;
  const pending = new Map(), el = id => document.getElementById(id);
  const post = message => window.parent.postMessage({jsonrpc: "2.0", ...message}, "*");
  function request(method, params) {
    const id = nextId++;
    return new Promise((resolve, reject) => {
      pending.set(id, {resolve, reject});
      post({id, method, params});
      setTimeout(() => {
        if (pending.delete(id)) reject(new Error("No response from the host."));
      }, 20000);
    });
  }
  async function call(name, args) {
    const result = await request("tools/call", {name, arguments: args});
    return JSON.parse(result.content[0].text);
  }
  function showDecision(result) {
    el("outcome").textContent = result.error || result.decision || "";
    const enabled = result.visible && !result.decision && !result.error;
    el("yes").disabled = el("no").disabled = !enabled;
  }
  async function onResult(result) {
    card = result.structuredContent || result.structured_content;
    el("yes").disabled = el("no").disabled = true;
    el("outcome").textContent = "";
    el("buttons").hidden = !card?.card_id;
    if (!card?.card_id) {
      const text = (result.content || [])
        .filter(block => block.type === "text").map(block => block.text).join("\\n");
      el("summary").textContent = text;
      try {
        const job = JSON.parse(text);
        if (job.status === "running") {
          const progress = job.progress || {};
          const frames = progress.frames_accounted;
          const planned = progress.frames_planned;
          const count = frames === undefined ? "" :
            (progress.count_unit === "images" ? "Images" : "Frames") + " accounted for: " + frames + (planned === undefined ? "" : " of " + planned);
          el("summary").textContent = [
            job.tool + " is running.", progress.message || progress.phase, count
          ].filter(Boolean).join("\\n");
        }
      } catch {
        // Final results can be plain text.
      }
      return;
    }
    const card_id = card.card_id;
    el("summary").textContent = card.summary;
    try {
      await call("microclaw_card_event", {card_id, event: "tool_result_received"});
      const status = await call("microclaw_card_status", {card_id});
      if (card?.card_id === card_id) showDecision(status);
    } catch (error) {
      el("outcome").textContent = error.message;
    }
  }
  async function answer(approve) {
    el("yes").disabled = el("no").disabled = true;
    try {
      showDecision(await call("microclaw_answer", {card_id: card.card_id, nonce: card.nonce, approve}));
    } catch (error) {
      el("outcome").textContent = error.message;
    }
  }
  el("yes").onclick = () => answer(true);
  el("no").onclick = () => answer(false);
  window.addEventListener("message", event => {
    const message = event.data;
    if (event.source !== window.parent || message?.jsonrpc !== "2.0") return;
    const {id, method, params, result, error} = message;
    if (method === "ui/notifications/tool-result") {
      onResult(params);
    } else if (method === "ui/notifications/tool-cancelled") {
      el("yes").disabled = el("no").disabled = true;
    } else if (id !== undefined && method === undefined) {
      const reply = pending.get(id);
      pending.delete(id);
      if (reply) {
        if (error) reply.reject(new Error(error.message));
        else reply.resolve(result);
      }
    } else if (id !== undefined) {
      if (method === "ui/resource-teardown" || method === "ping") post({id, result: {}});
      else post({id, error: {code: -32601, message: "Method not found"}});
    }
  });
  if (window.ResizeObserver) {
    new ResizeObserver(() => post({method: "ui/notifications/size-changed", params: {
      width: document.documentElement.scrollWidth, height: document.documentElement.scrollHeight
    }})).observe(document.body);
  }
  request("ui/initialize", {
    protocolVersion: "2026-01-26",
    appInfo: {name: "microclaw-confirmation", version: "1"},
    appCapabilities: {}
  }).catch(error => { el("outcome").textContent = error.message; })
    .finally(() => post({method: "ui/notifications/initialized", params: {}}));
})();
</script>
</body></html>
"""
