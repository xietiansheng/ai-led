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
| `running`, `start`, `working`, `working_breathe`, `green_breath` | Green breath |
| `done`, `stop`, `complete`, `success_chase` | Red / green / yellow chase, then off |
| `permission`, `permission_request`, `attention`, `input`, `need_input` | Yellow blink |
| `error`, `stop_failure`, `blink_red` | Red blink |
| `busy`, `blink_yellow` | Yellow blink |
| `red`, `green`, `yellow` | Solid color |
| `off` | All off |

## BLE Interface

- Device ID: `desk2`
- Device name: `AI-LED-desk2`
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
/Users/mario.xie/.platformio/penv/bin/pio run
```

Upload firmware:

```bash
/Users/mario.xie/.platformio/penv/bin/pio run -t upload --upload-port /dev/cu.usbserial-0001
```

If the serial port is busy, close PlatformIO Monitor or stop the process holding
`/dev/cu.usbserial-0001`.

## Manual Tests

USB serial command test:

```bash
/Users/mario.xie/.platformio/penv/bin/python - <<'PY'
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
.venv/bin/python scripts/ai_led_ble.py --device-id desk2 running
.venv/bin/python scripts/ai_led_ble.py --device-id desk2 done
.venv/bin/python scripts/ai_led_ble.py --device-id desk2 permission
.venv/bin/python scripts/ai_led_ble.py --device-id desk2 off
```

The BLE script caches the macOS CoreBluetooth address in
`~/.ai-led-ble-address-desk2` after the first successful scan.

## Claude Code Hook

The hook adapter is `scripts/claude_ai_led_hook.py`. It reads Claude Code hook
JSON from stdin and maps events to LED commands:

| Claude Code event | LED command |
| --- | --- |
| `SessionStart` | `off` |
| `UserPromptSubmit` | `working_breathe` |
| `PermissionRequest` | `attention` |
| `Stop` | `success_chase` |
| `StopFailure` | `error` |
| `SessionEnd` | `off` |

The project root includes `settings.json`, a portable Claude Code hook
configuration that uses project-relative commands. Copy or merge it into the
target machine's Claude Code settings after installing the Python dependencies.

## Troubleshooting

- If BLE scanning hangs on macOS, check System Settings -> Privacy & Security ->
  Bluetooth and allow the app that launches the script.
- If BLE does not find `AI-LED-desk2`, verify the serial boot log contains
  `BLE READY: AI-LED-desk2`.
- If upload fails with "port is busy", find the process with:

```bash
lsof /dev/cu.usbserial-0001 /dev/tty.usbserial-0001
```

- BLE adds substantial firmware size. Current build uses about 86% of the
  default ESP32 app flash partition.
