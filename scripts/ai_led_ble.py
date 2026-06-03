#!/usr/bin/env python3
import argparse
import asyncio
import sys
from pathlib import Path

from bleak import BleakClient, BleakScanner


DEFAULT_DEVICE_ID = "desk2"
SERVICE_UUID = "7d2f2a10-6c43-4a8f-9c71-4a47b0f3a001"
COMMAND_UUID = "7d2f2a11-6c43-4a8f-9c71-4a47b0f3a001"


def device_name(device_id: str) -> str:
    return f"AI-LED-{device_id}"


def cache_file(device_id: str) -> Path:
    return Path.home() / f".ai-led-ble-address-{device_id}"


async def find_device(name: str, timeout: float):
    devices = await BleakScanner.discover(timeout=timeout)
    for device in devices:
        if device.name == name:
            return device

    return None


async def send_command(
    command: str,
    *,
    device_id: str,
    name: str | None,
    address: str | None,
    timeout: float,
):
    ble_name = name or device_name(device_id)
    target = address or cached_address(device_id)
    if target is None or address is None and not await can_connect(target, timeout):
        device = await find_device(ble_name, timeout)
        if device is None:
            raise RuntimeError(f"{ble_name} BLE device was not found")
        target = device.address
        cache_file(device_id).write_text(target)

    async with BleakClient(target, timeout=timeout) as client:
        await client.write_gatt_char(COMMAND_UUID, command.encode("utf-8"), response=True)


def cached_address(device_id: str):
    path = cache_file(device_id)
    if not path.exists():
        return None

    address = path.read_text().strip()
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
            "working_breathe",
            "green_breath",
            "done",
            "success_chase",
            "input",
            "need_input",
            "attention",
            "permission",
            "error",
            "stop_failure",
            "blink_red",
            "blink_yellow",
        ],
    )
    parser.add_argument("--device-id", default=DEFAULT_DEVICE_ID)
    parser.add_argument("--name", help="BLE device name override.")
    parser.add_argument("--address", help="BLE address/UUID override.")
    parser.add_argument("--timeout", type=float, default=8.0)
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        asyncio.run(
            send_command(
                args.command,
                device_id=args.device_id,
                name=args.name,
                address=args.address,
                timeout=args.timeout,
            )
        )
    except Exception as exc:
        print(f"ai-led BLE send failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
