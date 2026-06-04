---
name: esp32-ai-led-provisioner
description: Provision a newly connected ESP32 AI LED device in this repository: detect the serial port and MAC address, assign or reuse a unique DEVICE_ID, update PlatformIO/BLE settings, then configure either Codex or Claude hooks as the user chooses, build, upload, and verify serial and BLE commands.
---

# ESP32 AI LED Provisioner

Use this skill when the user wants to prepare, flash, or configure a new ESP32
AI status light for this project.

Typical trigger phrases:

- "自动识别当前连接的 ESP32，分配 ID，烧录并更新 Claude 配置"
- "自动识别当前连接的 ESP32，分配 ID，烧录并配置 Codex"
- "当前设备是 desk3，烧录并测试"
- "帮我配置一台新的 esp32"
- "给这个 ESP32 换一个蓝牙 ID"

## Project Assumptions

Run from the repository root. The expected project files are:

- `platformio.ini`
- `src/main.cpp`
- `scripts/ai_led_ble.py`
- `scripts/claude_ai_led_hook.py`
- `DEVICE_MANAGEMENT.md`
- `settings.json`
- `requirements.txt`

If the user mentions VS Code, first confirm the current VS Code project path.
The canonical local project path is usually:

```text
~/Project/ai-led
```

## Required Behavior

Do not use Git branches to distinguish physical ESP32 devices. Keep one
codebase and assign a unique `DEVICE_ID` per device.

Before touching any hook configuration, ask the user which integration to
configure:

- `Codex`
- `Claude`

If the user does not specify one, ask explicitly once before proceeding.

Device rules:

- BLE name: `AI-LED-<DEVICE_ID>`
- BLE cache file: `~/.ai-led-ble-address-<DEVICE_ID>`
- Service UUID stays stable:
  `7d2f2a10-6c43-4a8f-9c71-4a47b0f3a001`
- Command characteristic UUID stays stable:
  `7d2f2a11-6c43-4a8f-9c71-4a47b0f3a001`

Default pins unless the user says otherwise:

- Green: GPIO `21`
- Yellow: GPIO `22`
- Red: GPIO `23`

This mapping avoids GPIO `2`, which is boot-sensitive on many ESP32 boards.

## Fast Path

First complete device provisioning with the bundled helper:

```bash
python3 .codex/skills/esp32-ai-led-provisioner/scripts/provision_device.py --auto
```

For a user-specified ID:

```bash
python3 .codex/skills/esp32-ai-led-provisioner/scripts/provision_device.py --device-id desk3
```

Then branch by integration choice:

For `Codex`, run:

```bash
.venv/bin/python init.py
```

For `Claude`, keep using the project helper, and only write
`~/.claude/settings.json` when the user explicitly asks:

```bash
python3 .codex/skills/esp32-ai-led-provisioner/scripts/provision_device.py --auto --update-global-claude
```

The helper updates project files only. Codex must still run build, upload, and
tests unless the user asks only for configuration.

## Manual Workflow

If the helper cannot be used, do this:

1. Inspect status:

```bash
git status --short
```

2. Ensure Python dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

3. Detect serial ports:

```bash
~/.platformio/penv/bin/pio device list
ls -l /dev/cu.* /dev/tty.*
```

4. Read the ESP32 MAC:

```bash
~/.platformio/penv/bin/python -m esptool --chip esp32 --port /dev/cu.usbserial-0001 read_mac
```

5. Reuse `DEVICE_ID` if MAC exists in `DEVICE_MANAGEMENT.md`; otherwise assign
   the next available ID, such as `desk3`, `desk4`, `desk5`.

6. Update or add a PlatformIO environment for the device:

```ini
[env:desk3]
extends = env:desk2
build_flags =
  -D DEVICE_ID=\"desk3\"
```

7. Ensure `src/main.cpp` supports:

```cpp
#ifndef DEVICE_ID
#define DEVICE_ID "unconfigured"
#endif

const char *DEVICE_NAME = "AI-LED-" DEVICE_ID;
```

8. Ensure BLE scripts pass `--device-id <DEVICE_ID>` and use
   `~/.ai-led-ble-address-<DEVICE_ID>`.

9. Ask which integration to configure:

   - If `Codex`, run:

```bash
.venv/bin/python init.py
```

   - If `Claude`, update project `settings.json`, and update
     `~/.claude/settings.json` only when explicitly requested.

10. Build:

```bash
~/.platformio/penv/bin/pio run -e <DEVICE_ID>
```

11. Upload:

```bash
~/.platformio/penv/bin/pio run -e <DEVICE_ID> -t upload --upload-port <PORT>
```

12. Verify serial commands:

```text
running
done
permission
off
```

Expected firmware replies:

```text
LED=green_breath
LED=success_chase
LED=blink_yellow
LED=off
```

13. Verify BLE commands:

```bash
.venv/bin/python scripts/ai_led_ble.py --device-id <DEVICE_ID> running
.venv/bin/python scripts/ai_led_ble.py --device-id <DEVICE_ID> done
.venv/bin/python scripts/ai_led_ble.py --device-id <DEVICE_ID> permission
.venv/bin/python scripts/ai_led_ble.py --device-id <DEVICE_ID> off
```

## Codex Hooks

If the user chooses `Codex`, install or refresh Codex hooks with:

```bash
.venv/bin/python init.py
```

Rules:

1. Run it from the repository root.
2. Treat this as the only required Codex hook setup step.
3. Report the printed install path and tell the user to run `/hooks` in Codex.
4. Do not modify `~/.claude/settings.json` on the Codex path.

## Claude Settings

If the user chooses `Claude`, keep the portable project-level `settings.json`
and only update the global file when the user explicitly asks:

```text
~/.claude/settings.json
```

Rules:

1. Read the existing JSON first.
2. Preserve unrelated fields.
3. Replace only the AI LED hook commands when possible.
4. Use absolute paths in global settings.
5. Validate with:

```bash
python3 -m json.tool ~/.claude/settings.json
```

## Final Response Checklist

Report:

- Project path
- Selected port
- ESP32 MAC
- `DEVICE_ID`
- BLE name
- Whether firmware build passed
- Whether upload passed
- Serial test result
- BLE test result
- Which integration was configured: `Codex` or `Claude`
- Whether Codex hooks were installed
- Whether global Claude settings were updated
