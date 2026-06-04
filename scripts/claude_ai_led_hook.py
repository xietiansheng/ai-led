#!/usr/bin/env python3
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
AI_LED_SCRIPT = ROOT / "scripts" / "ai_led.py"
DEVICE_ID = "desk3"

EVENT_TO_COMMAND = {
    "SessionStart": "off",
    "UserPromptSubmit": "working_breathe",
    "PermissionRequest": "attention",
    "Stop": "success_chase",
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

    return subprocess.call(
        [sys.executable, str(AI_LED_SCRIPT), "--device-id", DEVICE_ID, command]
    )


if __name__ == "__main__":
    raise SystemExit(main())
