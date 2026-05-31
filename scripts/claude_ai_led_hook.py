#!/usr/bin/env python3
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BLE_SCRIPT = ROOT / "scripts" / "ai_led_ble.py"

EVENT_TO_COMMAND = {
    "SessionStart": "yellow",
    "UserPromptSubmit": "running",
    "Stop": "done",
    "Notification": "input",
    "PermissionRequest": "permission",
    "StopFailure": "error",
    "SessionEnd": "off",
}


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        payload = {}

    event = payload.get("hook_event_name") or payload.get("event")
    command = EVENT_TO_COMMAND.get(event)
    if command is None:
        return 0

    return subprocess.call([sys.executable, str(BLE_SCRIPT), command])


if __name__ == "__main__":
    raise SystemExit(main())
