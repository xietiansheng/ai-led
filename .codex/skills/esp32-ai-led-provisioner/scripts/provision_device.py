#!/usr/bin/env python3
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


SERVICE_UUID = "7d2f2a10-6c43-4a8f-9c71-4a47b0f3a001"
COMMAND_UUID = "7d2f2a11-6c43-4a8f-9c71-4a47b0f3a001"
DEFAULT_PIO = Path.home() / ".platformio/penv/bin/pio"


def main() -> int:
    args = parse_args()
    root = repo_root()
    pio = find_pio()
    ensure_project(root)
    ensure_venv(root)

    port = args.port or detect_port(pio)
    mac = args.mac or read_mac(pio, port)
    registry = read_registry(root / "DEVICE_MANAGEMENT.md")
    device_id = args.device_id or registry.get(mac) or next_device_id(registry.values())

    update_platformio(root / "platformio.ini", device_id)
    update_device_registry(root / "DEVICE_MANAGEMENT.md", device_id, mac)
    write_project_settings(root / "settings.json", device_id)

    if args.update_global_claude:
        write_global_claude_settings(root, device_id)

    print(json.dumps({
        "project": str(root),
        "port": port,
        "mac": mac,
        "device_id": device_id,
        "ble_name": f"AI-LED-{device_id}",
        "service_uuid": SERVICE_UUID,
        "command_uuid": COMMAND_UUID,
        "global_claude_updated": args.update_global_claude,
    }, indent=2))
    return 0


def parse_args():
    parser = argparse.ArgumentParser(description="Prepare this AI LED project for one ESP32 device.")
    parser.add_argument("--auto", action="store_true", help="Detect port and MAC, then assign/reuse DEVICE_ID.")
    parser.add_argument("--device-id", help="Explicit DEVICE_ID to use.")
    parser.add_argument("--port", help="ESP32 serial port, e.g. /dev/cu.usbserial-0001.")
    parser.add_argument("--mac", help="Known ESP32 MAC address.")
    parser.add_argument("--update-global-claude", action="store_true")
    return parser.parse_args()


def repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def find_pio() -> str:
    configured = os.environ.get("PIO_BIN")
    if configured:
        path = Path(configured).expanduser()
        if path.exists():
            return str(path)
        raise SystemExit(f"PIO_BIN points to a missing file: {path}")

    pio = shutil.which("pio")
    if pio:
        return pio

    if DEFAULT_PIO.exists():
        return str(DEFAULT_PIO)

    raise SystemExit(
        "PlatformIO was not found. Install PlatformIO, add pio to PATH, "
        "or set PIO_BIN=~/.platformio/penv/bin/pio."
    )


def ensure_project(root: Path) -> None:
    required = [
        "platformio.ini",
        "src/main.cpp",
        "scripts/ai_led_ble.py",
        "scripts/claude_ai_led_hook.py",
        "requirements.txt",
    ]
    missing = [path for path in required if not (root / path).exists()]
    if missing:
        raise SystemExit(f"Missing required project files: {', '.join(missing)}")


def ensure_venv(root: Path) -> None:
    python = root / ".venv/bin/python"
    if not python.exists():
        run(["python3", "-m", "venv", ".venv"], cwd=root)
    run([str(root / ".venv/bin/python"), "-m", "pip", "install", "-r", "requirements.txt"], cwd=root)


def detect_port(pio: str) -> str:
    output = run([pio, "device", "list"])
    matches = re.findall(r"(/dev/cu\.[^\s]+).*?(?:CP210|CH340|USB|UART)", output, flags=re.S)
    if matches:
        return matches[-1]
    fallback = sorted(Path("/dev").glob("cu.usb*"))
    if fallback:
        return f"/dev/{fallback[-1].name}"
    raise SystemExit("No ESP32 serial port found.")


def read_mac(pio: str, port: str) -> str:
    python = Path(pio).parent / "python"
    output = run([str(python), "-m", "esptool", "--chip", "esp32", "--port", port, "read_mac"])
    match = re.search(r"MAC:\s*([0-9a-fA-F:]{17})", output)
    if not match:
        raise SystemExit(f"Could not read ESP32 MAC from esptool output:\n{output}")
    return match.group(1).lower()


def read_registry(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    registry = {}
    for line in path.read_text().splitlines():
        match = re.match(r"\|\s*`([^`]+)`\s*\|\s*`?([0-9a-fA-F:]{17})`?\s*\|", line)
        if match:
            registry[match.group(2).lower()] = match.group(1)
    return registry


def next_device_id(existing_ids) -> str:
    used = set(existing_ids)
    for number in range(1, 100):
        candidate = f"desk{number}"
        if candidate not in used:
            return candidate
    raise SystemExit("Could not allocate a DEVICE_ID.")


def update_platformio(path: Path, device_id: str) -> None:
    text = path.read_text()
    if f"[env:{device_id}]" in text:
        return
    base = re.search(r"^\[env:([^\]]+)\]", text, flags=re.M)
    if not base:
        raise SystemExit("platformio.ini does not contain any [env:*] section.")
    if "build_flags" not in text:
        path.write_text(text.rstrip() + f"\nbuild_flags =\n  -D DEVICE_ID=\\\"{device_id}\\\"\n")
        return
    path.write_text(
        text.rstrip()
        + f"\n\n[env:{device_id}]\nextends = env:{base.group(1)}\nbuild_flags =\n  -D DEVICE_ID=\\\"{device_id}\\\"\n"
    )


def update_device_registry(path: Path, device_id: str, mac: str) -> None:
    if not path.exists():
        path.write_text(
            "# ESP32 Device Management\n\n"
            "## Device Registry\n\n"
            "| DEVICE_ID | ESP32 MAC | BLE name | Notes |\n"
            "| --- | --- | --- | --- |\n"
        )
    text = path.read_text()
    if mac.lower() in text.lower() or f"`{device_id}`" in text:
        return
    row = f"| `{device_id}` | `{mac.lower()}` | `AI-LED-{device_id}` | Auto-provisioned device |\n"
    marker = "| DEVICE_ID | ESP32 MAC | BLE name | Notes |"
    if marker not in text:
        path.write_text(text.rstrip() + "\n\n## Device Registry\n\n" + marker + "\n| --- | --- | --- | --- |\n" + row)
        return
    lines = text.splitlines(keepends=True)
    insert_at = None
    for index, line in enumerate(lines):
        if line.startswith("| `") and "AI-LED-" in line:
            insert_at = index + 1
    if insert_at is None:
        for index, line in enumerate(lines):
            if line.startswith("| --- | --- | --- | --- |"):
                insert_at = index + 1
                break
    lines.insert(insert_at or len(lines), row)
    path.write_text("".join(lines))


def write_project_settings(path: Path, device_id: str) -> None:
    path.write_text(json.dumps(settings_payload(".venv/bin/python scripts/claude_ai_led_hook.py", device_id), indent=2) + "\n")


def write_global_claude_settings(root: Path, device_id: str) -> None:
    path = Path.home() / ".claude/settings.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            payload = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            raise SystemExit(f"Cannot update invalid JSON at {path}: {exc}") from exc
    else:
        payload = {}
    script = f"{root / '.venv/bin/python'} {root / 'scripts/claude_ai_led_hook.py'}"
    payload["hooks"] = settings_payload(script, device_id)["hooks"]
    path.write_text(json.dumps(payload, indent=2) + "\n")
    run(["python3", "-m", "json.tool", str(path)])


def settings_payload(command_prefix: str, device_id: str):
    commands = {
        "SessionStart": "off",
        "UserPromptSubmit": "working_breathe",
        "PermissionRequest": "attention",
        "Stop": "success_chase",
        "StopFailure": "error",
        "SessionEnd": "off",
    }
    return {
        "hooks": {
            event: [{"hooks": [{"type": "command", "command": f"{command_prefix} --device-id {device_id} {command}"}]}]
            for event, command in commands.items()
        }
    }


def run(command: list[str], cwd: Path | None = None) -> str:
    result = subprocess.run(command, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if result.returncode != 0:
        raise SystemExit(result.stdout)
    return result.stdout


if __name__ == "__main__":
    raise SystemExit(main())
