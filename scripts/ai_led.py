#!/usr/bin/env python3
import argparse
import asyncio
import sys

from ai_led_ble import COMMAND_CHOICES, DEFAULT_DEVICE_ID, send_command

CODEX_STATE_TO_COMMAND = {
    "working": "running",
    "permission": "permission",
    "done": "done",
    "idle": "off",
    "error": "error",
}


def build_parser():
    parser = argparse.ArgumentParser(
        description="Primary Codex-friendly CLI for the AI LED device."
    )
    subparsers = parser.add_subparsers(dest="subcommand")

    send_parser = subparsers.add_parser(
        "send", help="Send one LED command over BLE."
    )
    add_target_args(send_parser)
    send_parser.add_argument("command", choices=COMMAND_CHOICES)

    test_ble_parser = subparsers.add_parser(
        "test-ble", help="Send the standard BLE verification sequence."
    )
    add_target_args(test_ble_parser)
    test_ble_parser.add_argument(
        "--delay", type=float, default=1.0, help="Seconds to wait between commands."
    )

    codex_parser = subparsers.add_parser(
        "codex", help="Send one Codex workflow state to the LED."
    )
    add_target_args(codex_parser)
    codex_parser.add_argument("state", choices=CODEX_STATE_TO_COMMAND)

    return parser


def add_target_args(parser):
    parser.add_argument("--device-id", default=DEFAULT_DEVICE_ID)
    parser.add_argument("--name", help="BLE device name override.")
    parser.add_argument("--address", help="BLE address/UUID override.")
    parser.add_argument("--timeout", type=float, default=8.0)


async def run_send(args):
    await send_command(
        args.command,
        device_id=args.device_id,
        name=args.name,
        address=args.address,
        timeout=args.timeout,
    )


async def run_test_ble(args):
    for command in ("running", "done", "permission", "off"):
        await send_command(
            command,
            device_id=args.device_id,
            name=args.name,
            address=args.address,
            timeout=args.timeout,
        )
        print(f"sent {command}")
        await asyncio.sleep(args.delay)


async def run_codex(args):
    await send_command(
        CODEX_STATE_TO_COMMAND[args.state],
        device_id=args.device_id,
        name=args.name,
        address=args.address,
        timeout=args.timeout,
    )


def parse_args():
    argv = sys.argv[1:]
    if argv and argv[0] not in {"send", "test-ble", "codex", "-h", "--help"}:
        argv = ["send", *argv]
    return build_parser().parse_args(argv)


def main():
    args = parse_args()
    try:
        if args.subcommand == "test-ble":
            asyncio.run(run_test_ble(args))
        elif args.subcommand == "codex":
            asyncio.run(run_codex(args))
        else:
            asyncio.run(run_send(args))
    except Exception as exc:
        print(f"ai-led command failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
