# AI LED

ESP32-based RGY status light for AI coding workflows. The device exposes a BLE
GATT characteristic and turns a red / green / yellow LED module into an external
state indicator for Claude Code or other local automation scripts.

## Hardware

- Board: ESP32 DOIT DevKit V1
- LED module: RGY + GND common-ground module
- Firmware framework: Arduino via PlatformIO

Current pin mapping:

| LED | ESP32 GPIO |
| --- | --- |
| Red | `2` |
| Green | `18` |
| Yellow | `23` |
| GND | `GND` |

Note: GPIO `2` works for the current prototype, but it is also a boot-sensitive
pin on many ESP32 boards. For a more permanent build, prefer moving red to a
less sensitive GPIO such as `19`, `21`, or `22`.

## Behavior

The firmware accepts the same status commands over BLE and USB serial.

| Command | Light |
| --- | --- |
| `running`, `start`, `working`, `yellow` | Yellow on |
| `done`, `stop`, `complete`, `green` | Green on |
| `input`, `need_input`, `notification`, `red` | Red on |
| `permission`, `permission_request`, `error`, `blink_red` | Red blink |
| `busy`, `blink_yellow` | Yellow blink |
| `off` | All off |

## BLE Interface

- Device name: `AI-LED`
- Service UUID: `7d2f2a10-6c43-4a8f-9c71-4a47b0f3a001`
- Command characteristic UUID: `7d2f2a11-6c43-4a8f-9c71-4a47b0f3a001`

Write a UTF-8 command string to the command characteristic.

## Setup

Install Python dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Build firmware:

```bash
/Users/xietiansheng/.platformio/penv/bin/pio run
```

Upload firmware:

```bash
/Users/xietiansheng/.platformio/penv/bin/pio run -t upload --upload-port /dev/cu.usbserial-0001
```

If the serial port is busy, close PlatformIO Monitor or stop the process holding
`/dev/cu.usbserial-0001`.

## Manual Tests

USB serial command test:

```bash
/Users/xietiansheng/.platformio/penv/bin/python - <<'PY'
import serial, time

with serial.Serial('/dev/cu.usbserial-0001', 115200, timeout=0.5) as ser:
    for command in ['running', 'done', 'permission', 'off']:
        ser.write((command + '\n').encode())
        ser.flush()
        time.sleep(1)
PY
```

BLE command test:

```bash
.venv/bin/python scripts/ai_led_ble.py running
.venv/bin/python scripts/ai_led_ble.py done
.venv/bin/python scripts/ai_led_ble.py permission
.venv/bin/python scripts/ai_led_ble.py off
```

The BLE script caches the macOS CoreBluetooth address in `~/.ai-led-ble-address`
after the first successful scan.

## Claude Code Hook

The hook adapter is `scripts/claude_ai_led_hook.py`. It reads Claude Code hook
JSON from stdin and maps events to LED commands:

| Claude Code event | LED command |
| --- | --- |
| `UserPromptSubmit` | `running` |
| `Stop` | `done` |
| `Notification` | `input` |
| `PermissionRequest` | `permission` |
| `StopFailure` | `error` |
| `SessionEnd` | `off` |

This machine is configured globally in `~/.claude/settings.json` to call the
hook asynchronously. If the project is moved, update the absolute script paths
in that file.

## Troubleshooting

- If BLE scanning hangs on macOS, check System Settings -> Privacy & Security ->
  Bluetooth and allow the app that launches the script.
- If BLE does not find `AI-LED`, verify the serial boot log contains
  `BLE READY: AI-LED`.
- If upload fails with "port is busy", find the process with:

```bash
lsof /dev/cu.usbserial-0001 /dev/tty.usbserial-0001
```

- BLE adds substantial firmware size. Current build uses about 86% of the
  default ESP32 app flash partition.
