# AGENTS.md

## Project Summary

This is a PlatformIO Arduino project for an ESP32 AI status light. The firmware
controls an RGY LED module and accepts status commands over both USB serial and
BLE. Local Python scripts send BLE commands and adapt Claude Code hook events to
LED states.

## Task Complexity Rules

Before acting, classify the task:

- L1 simple: clear, local, no design decision. Execute directly.
- L2 medium: output TODO, wait for confirmation, then execute.
- L3 complex: ask key questions once, output TODO, wait for confirmation.

Any uncertainty upgrades the task to L3.

## Important Files

- `src/main.cpp`: ESP32 firmware, LED state machine, serial command parser, BLE
  GATT service.
- `scripts/ai_led_ble.py`: macOS/Linux BLE command sender using `bleak`.
- `scripts/claude_ai_led_hook.py`: Claude Code hook adapter.
- `platformio.ini`: PlatformIO board and framework configuration.
- `requirements.txt`: Python runtime dependencies for local scripts.

## Commands

Build firmware:

```bash
/Users/xietiansheng/.platformio/penv/bin/pio run
```

Upload firmware:

```bash
/Users/xietiansheng/.platformio/penv/bin/pio run -t upload --upload-port /dev/cu.usbserial-0001
```

Install Python dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Send BLE command:

```bash
.venv/bin/python scripts/ai_led_ble.py done
```

Compile Python scripts:

```bash
.venv/bin/python -m py_compile scripts/ai_led_ble.py scripts/claude_ai_led_hook.py
```

## Development Notes

- Keep `.pio/`, `.venv/`, `__pycache__/`, and generated VS Code files out of
  Git.
- Preserve `.vscode/extensions.json`; it documents the PlatformIO extension
  recommendation.
- The global Claude Code hook config lives outside this repo at
  `~/.claude/settings.json`. Do not assume it exists on other machines.
- macOS BLE may require allowing the launching app in System Settings -> Privacy
  & Security -> Bluetooth.
- Avoid adding dependencies to the firmware unless needed; BLE already uses most
  of the default ESP32 app partition.
- GPIO `2` is acceptable for the current prototype but is boot-sensitive. Prefer
  another GPIO before making the hardware permanent.

## Verification Checklist

After firmware changes:

1. Run `pio run`.
2. Upload to the ESP32 if hardware behavior changed.
3. Test at least `running`, `done`, `permission`, and `off` over serial or BLE.

After Python script changes:

1. Run `py_compile`.
2. Send at least one BLE command to the device.
