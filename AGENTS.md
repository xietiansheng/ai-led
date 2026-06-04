# AGENTS.md

## Project Summary

This is a PlatformIO Arduino project for an ESP32 AI status light. The firmware
controls an RGY LED module and accepts status commands over both USB serial and
BLE. Local Python scripts provide a Codex-friendly CLI, send BLE commands, and
optionally adapt Claude Code hook events to LED states.

## Task Complexity Rules

Before acting, classify the task:

- L1 simple: clear, local, no design decision. Execute directly.
- L2 medium: output TODO, wait for confirmation, then execute.
- L3 complex: ask key questions once, output TODO, wait for confirmation.

Any uncertainty upgrades the task to L3.

## Important Files

- `src/main.cpp`: ESP32 firmware, LED state machine, serial command parser, BLE
  GATT service.
- `scripts/ai_led.py`: primary Codex-friendly CLI for BLE commands and BLE tests.
- `scripts/ai_led_ble.py`: macOS/Linux BLE command sender using `bleak`.
- `scripts/claude_ai_led_hook.py`: Claude Code compatibility adapter.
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
.venv/bin/python scripts/ai_led.py done
```

Compile Python scripts:

```bash
.venv/bin/python -m py_compile scripts/ai_led.py scripts/ai_led_ble.py scripts/claude_ai_led_hook.py
```

Codex workflow LED shortcuts:

```bash
.venv/bin/python scripts/ai_led.py codex working
.venv/bin/python scripts/ai_led.py codex permission
.venv/bin/python scripts/ai_led.py codex done
.venv/bin/python scripts/ai_led.py codex idle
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

## Codex LED Convention

When Codex is actively working in this repository, this LED convention is mandatory:

- Task execution in progress: `codex working` -> green breath
- Waiting for user approval or attention: `codex permission` -> yellow blink
- Task completed successfully: `codex done` -> success chase
- Idle or wrapped up: `codex idle` -> off
- Task failed unexpectedly: `codex error` -> red blink

Codex must execute the LED command, not just describe the intended state. Use:

```bash
.venv/bin/python scripts/ai_led.py codex <working|permission|done|idle|error>
```

Execution order rules:

1. Before any substantial tool use or implementation work, run `codex working`.
2. Before asking the user to confirm, choose, approve, or unblock something, run `codex permission`.
3. After successfully completing the requested work, run `codex done`.
4. After the completion signal finishes, run `codex idle`.
5. If work fails unexpectedly or must stop due to an error, run `codex error`.

Do not treat these as documentation-only conventions. They are operational steps for every Codex work cycle in this repository.

## Verification Checklist

After firmware changes:

1. Run `pio run`.
2. Upload to the ESP32 if hardware behavior changed.
3. Test at least `running`, `done`, `permission`, and `off` over serial or BLE.

After Python script changes:

1. Run `py_compile`.
2. Send at least one BLE command to the device.
