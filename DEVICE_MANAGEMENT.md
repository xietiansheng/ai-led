# ESP32 Device Management

This project uses one firmware codebase for multiple ESP32 AI status lights.
Devices are separated by `DEVICE_ID`, not by Git branches.

## Core Rule

Do not create one Git branch per ESP32 device.

Use Git branches only for code versions or feature work. Use PlatformIO
environments and `DEVICE_ID` values for physical devices. This keeps firmware
fixes and script changes in one codebase, while every device still has a unique
BLE name and local cache file.

## Device Identity

Each physical ESP32 must have:

| Field | Rule | Example |
| --- | --- | --- |
| `DEVICE_ID` | Short ASCII ID, lowercase preferred | `desk2` |
| BLE name | `AI-LED-<DEVICE_ID>` | `AI-LED-desk2` |
| BLE cache file | `~/.ai-led-ble-address-<DEVICE_ID>` | `~/.ai-led-ble-address-desk2` |
| BLE service UUID | Stable across all devices | `7d2f2a10-6c43-4a8f-9c71-4a47b0f3a001` |
| BLE command UUID | Stable across all devices | `7d2f2a11-6c43-4a8f-9c71-4a47b0f3a001` |

The service and characteristic UUIDs stay the same because the device name and
cache file already separate instances. Only change UUIDs when intentionally
creating a different device class.

## Device Registry

Codex should maintain this table when new ESP32 devices are flashed.

| DEVICE_ID | ESP32 MAC | BLE name | Notes |
| --- | --- | --- | --- |
| `desk2` | `cc:db:a7:2e:24:9c` | `AI-LED-desk2` | Current flashed test device |

When a connected ESP32 MAC is not in the table, Codex should assign a new short
ID. Prefer deterministic available IDs such as `desk3`, `desk4`, `desk5`; if no
context is available, generate a short random ASCII ID such as `test01`.

## PlatformIO Environments

Prefer one environment per device:

```ini
[env:desk2]
platform = espressif32
board = esp32doit-devkit-v1
framework = arduino
monitor_speed = 115200
upload_speed = 115200
board_build.flash_mode = dio
build_flags =
  -D DEVICE_ID=\"desk2\"

[env:desk3]
extends = env:desk2
build_flags =
  -D DEVICE_ID=\"desk3\"
```

Build and upload a specific device:

```bash
/Users/mario.xie/.platformio/penv/bin/pio run -e desk2
/Users/mario.xie/.platformio/penv/bin/pio run -e desk2 -t upload --upload-port /dev/cu.usbserial-0001
```

If the project has only one environment, Codex may update that environment's
`build_flags` directly. For five or more devices, use named environments.

## Codex Workflow For A Connected Device

When the user says "current device" or asks Codex to prepare a newly connected
ESP32, Codex should follow this workflow:

1. Classify task complexity according to `AGENTS.md`.
2. Inspect the currently opened VS Code project and confirm the project path.
3. List serial ports:

```bash
/Users/mario.xie/.platformio/penv/bin/pio device list
ls -l /dev/cu.* /dev/tty.*
```

4. Select the ESP32 upload port, usually a CP210x or CH340 USB serial device.
5. Read or capture the ESP32 MAC. The upload log prints a `MAC:` line. If
   firmware is already flashed, Codex can also use an esptool read command:

```bash
/Users/mario.xie/.platformio/penv/bin/python -m esptool --chip esp32 --port /dev/cu.usbserial-0001 read_mac
```

6. Look up the MAC in the Device Registry.
7. If found, reuse its `DEVICE_ID`.
8. If not found, assign an unused `DEVICE_ID`, update the Device Registry, and
   use that ID for firmware, BLE scripts, and Claude settings.
9. Build firmware for the selected device.
10. Upload firmware to the selected port.
11. Verify serial commands at least:

```text
running
done
permission
off
```

12. Verify BLE commands with the selected ID:

```bash
.venv/bin/python scripts/ai_led_ble.py --device-id <DEVICE_ID> running
.venv/bin/python scripts/ai_led_ble.py --device-id <DEVICE_ID> done
.venv/bin/python scripts/ai_led_ble.py --device-id <DEVICE_ID> permission
.venv/bin/python scripts/ai_led_ble.py --device-id <DEVICE_ID> off
```

## Firmware Requirements

Firmware must support compile-time device IDs:

```cpp
#ifndef DEVICE_ID
#define DEVICE_ID "desk2"
#endif

const char *DEVICE_NAME = "AI-LED-" DEVICE_ID;
```

The serial boot log should print the resolved BLE name:

```text
BLE READY: AI-LED-desk2
BOOT OK
```

## BLE Script Requirements

`scripts/ai_led_ble.py` must support:

```bash
--device-id <id>
--name <ble-name>
--address <ble-address-or-uuid>
```

The default device ID may point to the most recently configured local device,
but every automation should pass `--device-id` explicitly.

Never use a shared BLE cache file such as:

```text
~/.ai-led-ble-address
```

Always use:

```text
~/.ai-led-ble-address-<DEVICE_ID>
```

## Claude Settings Workflow

The project may include a portable `settings.json` file for distribution. For
local machine installation, Codex may also update the global Claude Code config:

```text
~/.claude/settings.json
```

Rules for global settings updates:

1. Read the existing JSON first.
2. Preserve unrelated fields.
3. Merge or replace only the AI LED hook entries.
4. Use explicit `--device-id <DEVICE_ID>` in every hook command.
5. Validate the file after editing:

```bash
python3 -m json.tool ~/.claude/settings.json
```

Recommended hook commands:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": ".venv/bin/python scripts/ai_led_ble.py --device-id desk2 off"
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": ".venv/bin/python scripts/ai_led_ble.py --device-id desk2 working_breathe"
          }
        ]
      }
    ],
    "PermissionRequest": [
      {
        "hooks": [
          {
            "type": "command",
            "command": ".venv/bin/python scripts/ai_led_ble.py --device-id desk2 attention"
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": ".venv/bin/python scripts/ai_led_ble.py --device-id desk2 success_chase"
          }
        ]
      }
    ],
    "StopFailure": [
      {
        "hooks": [
          {
            "type": "command",
            "command": ".venv/bin/python scripts/ai_led_ble.py --device-id desk2 error"
          }
        ]
      }
    ],
    "SessionEnd": [
      {
        "hooks": [
          {
            "type": "command",
            "command": ".venv/bin/python scripts/ai_led_ble.py --device-id desk2 off"
          }
        ]
      }
    ]
  }
}
```

When writing to `~/.claude/settings.json`, absolute script paths are safer for
global use because Claude Code may not run from this project directory. Portable
project files can use relative paths.

## User Shortcut

For future requests, the user can say either:

```text
当前设备是 desk3，烧录并测试
```

or:

```text
自动识别当前连接的 ESP32，分配 ID，烧录并更新 Claude 配置
```

Codex should then identify the port, read the MAC, choose or reuse the
`DEVICE_ID`, update project files, upload firmware, run serial and BLE tests,
and update or generate Claude settings as requested.
