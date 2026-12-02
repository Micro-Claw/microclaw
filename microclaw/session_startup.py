"""Safety and connection checks shared by the browser and MCP entry points."""

from pathlib import Path

from microclaw import config
from microclaw.authorization import validate_live_rig
from microclaw.controller import MicroscopeController
from microclaw.safety import SafetyGuard


class MicroManagerConnectionError(RuntimeError):
    """Micro-Manager's bridge did not connect."""


CONNECTION_DIAGNOSTIC = (
    "Could not connect to Micro-Manager. "
    "Is the ZMQ server enabled in Tools → Options?"
)


def classify_safety_config(args):
    path = Path(args.safety_config) if args.safety_config else config.default_safety_config()
    return config.validate_safety_config(path)


def restricted_setup_diagnostic(result):
    if result.classification == "blocked":
        return (
            f"Existing security bounds at {result.path} are not valid and reviewed. "
            "Restricted setup will open, but it will not overwrite or delete that "
            "file. Move it aside or repair it deliberately, then restart setup."
        )
    if result.classification == "missing":
        return (
            f"No safety config at {result.path}, so restricted setup will open "
            "instead of a live session. Check the --safety-config path, or run "
            "setup to generate one."
        )
    return None


def connect_live_rig(port, parsed_safety, *, controller_factory=MicroscopeController):
    guard = SafetyGuard(parsed_safety.constraints)
    print("Connecting to Micro-Manager...")
    ctrl = controller_factory(port=port, guard=guard)
    if not ctrl.is_connected():
        raise MicroManagerConnectionError(CONNECTION_DIAGNOSTIC)
    validate_live_rig(ctrl, parsed_safety, guard=guard)
    return ctrl, guard
