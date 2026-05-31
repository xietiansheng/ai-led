#!/usr/bin/env python3
import argparse
import asyncio
import sys
from pathlib import Path

from bleak import BleakClient, BleakScanner


DEVICE_NAME = "AI-LED"
SERVICE_UUID = "7d2f2a10-6c43-4a8f-9c71-4a47b0f3a001"
COMMAND_UUID = "7d2f2a11-6c43-4a8f-9c71-4a47b0f3a001"
CACHE_FILE = Path.home() / ".ai-led-ble-address"


async def find_device(timeout: float):
    devices = await BleakScanner.discover(timeout=timeout)
    for device in devices:
        if device.name == DEVICE_NAME:
            return device

    return None


async def send_command(command: str, address: str | None, timeout: float):
    target = address or cached_address()
    if target is None or address is None and not await can_connect(target, timeout):
        device = await find_device(timeout)
        if device is None:
            raise RuntimeError("AI-LED BLE device was not found")
        target = device.address
        CACHE_FILE.write_text(target)

    async with BleakClient(target, timeout=timeout) as client:
        await client.write_gatt_char(COMMAND_UUID, command.encode("utf-8"), response=True)


def cached_address():
    if not CACHE_FILE.exists():
        return None

    address = CACHE_FILE.read_text().strip()
    return address or None


async def can_connect(address: str | None, timeout: float):
    if address is None:
        return False

    try:
        async with BleakClient(address, timeout=min(timeout, 4.0)) as client:
            return client.is_connected
    except Exception:
        return False


def parse_args():
    parser = argparse.ArgumentParser(description="Send an AI-LED status command over BLE.")
    parser.add_argument(
        "command",
        choices=[
            "off",
            "red",
            "green",
            "yellow",
            "running",
            "done",
            "input",
            "need_input",
            "notification",
            "permission",
            "error",
            "blink_red",
            "blink_yellow",
        ],
    )
    parser.add_argument("--address", help="BLE address/UUID. Omit to scan for AI-LED.")
    parser.add_argument("--timeout", type=float, default=8.0)
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        asyncio.run(send_command(args.command, args.address, args.timeout))
    except Exception as exc:
        print(f"ai-led BLE send failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
