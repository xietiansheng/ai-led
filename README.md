# AI LED

ESP32-based RGY status light for AI coding workflows. The device exposes a BLE
GATT characteristic and turns a red / green / yellow LED module into an external
state indicator for Codex or other local automation scripts.

## Hardware

- Board: ESP32 DOIT DevKit V1
- LED module: RGY + GND common-ground module
- Firmware framework: Arduino via PlatformIO

Current pin mapping:

| LED | ESP32 GPIO |
| --- | --- |
| Green | `21` |
| Yellow | `22` |
| Red | `23` |
| GND | `GND` |

This mapping avoids GPIO `2`, which is boot-sensitive on many ESP32 boards.

## Behavior

The firmware accepts the same status commands over BLE and USB serial.

| Command | Light |
| --- | --- |
| `running`, `start`, `working`, `working_breathe`, `green_breath` | Green breath |
| `done`, `stop`, `complete`, `success_chase` | Five red / green / yellow chase groups, then off |
| `permission`, `permission_request`, `attention`, `input`, `need_input` | Yellow blink |
| `error`, `stop_failure`, `blink_red` | Red blink |
| `busy`, `blink_yellow` | Yellow blink |
| `red`, `green`, `yellow` | Solid color |
| `off` | All off |

## BLE Interface

- Device ID: `desk3`
- Device name: `AI-LED-desk3`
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
~/.platformio/penv/bin/pio run
```

Upload firmware:

```bash
~/.platformio/penv/bin/pio run -t upload --upload-port /dev/cu.usbserial-0001
```

If the serial port is busy, close PlatformIO Monitor or stop the process holding
`/dev/cu.usbserial-0001`.

## Manual Tests

USB serial command test:

```bash
~/.platformio/penv/bin/python - <<'PY'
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
.venv/bin/python scripts/ai_led.py --device-id desk3 running
.venv/bin/python scripts/ai_led.py --device-id desk3 done
.venv/bin/python scripts/ai_led.py --device-id desk3 permission
.venv/bin/python scripts/ai_led.py --device-id desk3 off
```

The BLE script caches the macOS CoreBluetooth address in
`~/.ai-led-ble-address-desk3` after the first successful scan.

## Codex CLI

The primary local entrypoint is `scripts/ai_led.py`. It is designed for Codex
sessions and other direct local automation:

```bash
.venv/bin/python scripts/ai_led.py running
.venv/bin/python scripts/ai_led.py --device-id desk3 permission
.venv/bin/python scripts/ai_led.py test-ble --device-id desk3
```

By default, the CLI sends a single BLE command. The `test-ble` subcommand runs
the standard `running -> done -> permission -> off` verification sequence.

For Codex-oriented workflows, the CLI also exposes semantic states:

```bash
.venv/bin/python scripts/ai_led.py codex working
.venv/bin/python scripts/ai_led.py codex permission
.venv/bin/python scripts/ai_led.py codex done
.venv/bin/python scripts/ai_led.py codex idle
```

The default Codex mapping is:

| Codex state | LED command | Light |
| --- | --- | --- |
| `working` | `running` | Green breath |
| `permission` | `permission` | Yellow blink |
| `done` | `done` | Five red / green / yellow chase groups, then off |
| `idle` | `off` | All off |
| `error` | `error` | Red blink |

## Codex Hooks Installer

This repository includes an AI LED-specific Codex hooks installer. It copies the
runtime scripts into your local Codex directory so the hooks keep working even
if you later delete this project checkout.

Install:

```bash
python3 init.py
```

Uninstall:

```bash
python3 init.py --uninstall
```

What the installer changes:

- `~/.codex/custom-hooks/ai-led-hooks/`
- `~/.codex/hooks.json`
- Backup files created before config changes

After installation, open Codex and run `/hooks` to review and trust the
installed hooks.

The installed hooks use these LED meanings:

- `working`: green breath
- `permission`: yellow blink for both permission requests and waiting for your
  answer, confirmation, or selection
- `done`: five red / green / yellow chase groups, then off
- `idle`: off
- `error`: red blink

Repeat installs are designed to be safe. The installer updates the managed AI
LED hooks without overwriting unrelated user hooks.

If you need to recover from a bad install, restore the backup copy of
`~/.codex/hooks.json` that the installer prints during the operation.

## Claude Compatibility

The Claude compatibility adapter is `scripts/claude_ai_led_hook.py`. It reads
Claude Code hook JSON from stdin, maps events to LED commands, and forwards the
result to the unified CLI:

| Claude Code event | LED command |
| --- | --- |
| `SessionStart` | `off` |
| `UserPromptSubmit` | `working_breathe` |
| `PermissionRequest` | `attention` |
| `Stop` | `success_chase` |
| `StopFailure` | `error` |
| `SessionEnd` | `off` |

The project root includes `settings.json`, a portable Claude Code hook
configuration that invokes the compatibility adapter with project-relative
commands. It is kept for Claude users, but it is not required for Codex-based
workflows.

## Troubleshooting

- If BLE scanning hangs on macOS, check System Settings -> Privacy & Security ->
  Bluetooth and allow the app that launches the script.
- If BLE does not find `AI-LED-desk3`, verify the serial boot log contains
  `BLE READY: AI-LED-desk3`.
- If upload fails with "port is busy", find the process with:

```bash
lsof /dev/cu.usbserial-0001 /dev/tty.usbserial-0001
```

- BLE adds substantial firmware size. Current build uses about 86% of the
  default ESP32 app flash partition.
