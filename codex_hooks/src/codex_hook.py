#!/usr/bin/env python3
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path


QUESTION_PATTERNS = (
    "request_user_input",
    "please confirm",
    "let me know",
    "请选择",
    "请确认",
    "请提供",
    "是否",
)
QUESTION_REGEX = re.compile(r"[?？]|请选择|请确认|请提供|是否|please confirm|let me know", re.I)


def parse_args():
    parser = argparse.ArgumentParser(description="Route Codex hook events to AI LED states.")
    parser.add_argument(
        "action",
        choices=[
            "idle",
            "working",
            "permission",
            "error",
            "done",
            "stop",
            "post-tool-use",
        ],
    )
    return parser.parse_args()


def script_dir() -> Path:
    return Path(__file__).resolve().parent


def emit_state(state: str) -> int:
    return subprocess.call([sys.executable, str(script_dir() / "ai_led.py"), "codex", state])


def load_payload():
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"_raw": raw}


def nested_exit_code_failed(value):
    if isinstance(value, dict):
        exit_code = value.get("exit_code")
        if isinstance(exit_code, int) and exit_code != 0:
            return True
        return any(nested_exit_code_failed(item) for item in value.values())
    if isinstance(value, list):
        return any(nested_exit_code_failed(item) for item in value)
    return False


def nested_strings(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from nested_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from nested_strings(item)
    elif isinstance(value, str):
        yield value


def waiting_for_user(payload) -> bool:
    flattened = " ".join(text.lower() for text in nested_strings(payload))
    if any(pattern in flattened for pattern in QUESTION_PATTERNS):
        return True

    last_message = payload.get("last_assistant_message")
    if isinstance(last_message, str) and QUESTION_REGEX.search(last_message):
        return True

    return False


def handle_stop() -> int:
    payload = load_payload()
    if waiting_for_user(payload):
        return emit_state("permission")

    result = emit_state("done")
    if result != 0:
        return result
    time.sleep(4)
    return emit_state("idle")


def handle_post_tool_use() -> int:
    payload = load_payload()
    if nested_exit_code_failed(payload):
        return emit_state("error")
    return 0


def main():
    args = parse_args()
    if args.action == "stop":
        return handle_stop()
    if args.action == "post-tool-use":
        return handle_post_tool_use()
    return emit_state(args.action)


if __name__ == "__main__":
    raise SystemExit(main())
