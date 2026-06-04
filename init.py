#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path


PACKAGE_NAME = "ai-led-hooks"
PACKAGE_VERSION = "1.0.0"
MANAGED_PREFIX = "[ai-led-hooks]"
MIN_PYTHON = (3, 9)
HOOK_EVENTS = (
    "SessionStart",
    "UserPromptSubmit",
    "PreToolUse",
    "PermissionRequest",
    "PostToolUse",
    "Stop",
    "StopFailure",
)


def parse_args():
    parser = argparse.ArgumentParser(description="Install or uninstall AI LED Codex hooks.")
    parser.add_argument("--uninstall", action="store_true", help="Remove installed AI LED hooks.")
    parser.add_argument("--codex-dir", help="Override Codex config directory. Defaults to ~/.codex.")
    return parser.parse_args()


def now_stamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def check_python_version():
    if sys.version_info < MIN_PYTHON:
        raise RuntimeError(
            f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ is required, found "
            f"{sys.version_info.major}.{sys.version_info.minor}."
        )


def repo_root() -> Path:
    return Path(__file__).resolve().parent


def load_manifest(root: Path):
    manifest_path = root / "codex_hooks" / "manifest.json"
    if not manifest_path.exists():
        raise RuntimeError(f"Missing manifest: {manifest_path}")
    return json.loads(manifest_path.read_text())


def install_paths(codex_dir: Path):
    custom_hooks_root = codex_dir / "custom-hooks"
    install_dir = custom_hooks_root / PACKAGE_NAME
    backups_dir = custom_hooks_root / f"{PACKAGE_NAME}-backups"
    hooks_json = codex_dir / "hooks.json"
    meta_path = install_dir / "install-meta.json"
    return install_dir, backups_dir, hooks_json, meta_path


def ensure_sources(root: Path):
    source_dir = root / "codex_hooks" / "src"
    requirements = root / "codex_hooks" / "requirements.txt"
    if not source_dir.exists():
        raise RuntimeError(f"Missing hooks source directory: {source_dir}")
    if not requirements.exists():
        raise RuntimeError(f"Missing hooks requirements file: {requirements}")
    return source_dir, requirements


def backup_file(path: Path, backup_dir: Path):
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / f"{path.name}.{now_stamp()}.bak"
    shutil.copy2(path, backup_path)
    return backup_path


def backup_install_dir(install_dir: Path, backups_dir: Path):
    if not install_dir.exists():
        return None
    backups_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backups_dir / now_stamp()
    shutil.copytree(install_dir, backup_path)
    return backup_path


def ensure_codex_dir(codex_dir: Path):
    codex_dir.mkdir(parents=True, exist_ok=True)


def normalize_hooks_payload(payload):
    if "hooks" in payload:
        hooks = payload["hooks"]
        if not isinstance(hooks, dict):
            raise RuntimeError("~/.codex/hooks.json contains a non-object `hooks` field.")
        return payload, hooks, True
    if not isinstance(payload, dict):
        raise RuntimeError("~/.codex/hooks.json must contain a JSON object.")
    return payload, payload, False


def load_hooks_json(hooks_json: Path):
    if not hooks_json.exists():
        return {"hooks": {}}, {}, True, None
    try:
        payload = json.loads(hooks_json.read_text())
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{hooks_json} is not valid JSON: {exc}") from exc
    root, hooks, wrapped = normalize_hooks_payload(payload)
    return root, hooks, wrapped, backup_file(hooks_json, hooks_json.parent)


def marker(label: str) -> str:
    return f"{MANAGED_PREFIX} {label}"


def hook_command(python_path: Path, router_path: Path, action: str):
    return f"{python_path} {router_path} {action}"


def desired_hooks(install_dir: Path):
    python_path = install_dir / "venv" / "bin" / "python"
    router_path = install_dir / "src" / "codex_hook.py"
    return {
        "SessionStart": [
            {
                "matcher": "startup|resume|clear|compact",
                "hooks": [
                    {
                        "type": "command",
                        "command": hook_command(python_path, router_path, "idle"),
                        "timeout": 15,
                        "statusMessage": marker("idle"),
                    }
                ],
            }
        ],
        "UserPromptSubmit": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": hook_command(python_path, router_path, "working"),
                        "timeout": 15,
                        "statusMessage": marker("working"),
                    }
                ],
            }
        ],
        "PreToolUse": [
            {
                "matcher": "^(Bash|apply_patch|mcp__.*)$",
                "hooks": [
                    {
                        "type": "command",
                        "command": hook_command(python_path, router_path, "working"),
                        "timeout": 15,
                        "statusMessage": marker("working"),
                    }
                ],
            },
            {
                "matcher": "request_user_input",
                "hooks": [
                    {
                        "type": "command",
                        "command": hook_command(python_path, router_path, "permission"),
                        "timeout": 15,
                        "statusMessage": marker("permission"),
                    }
                ],
            },
        ],
        "PermissionRequest": [
            {
                "matcher": ".*",
                "hooks": [
                    {
                        "type": "command",
                        "command": hook_command(python_path, router_path, "permission"),
                        "timeout": 15,
                        "statusMessage": marker("permission"),
                    }
                ],
            }
        ],
        "PostToolUse": [
            {
                "matcher": "^(Bash|apply_patch|mcp__.*)$",
                "hooks": [
                    {
                        "type": "command",
                        "command": hook_command(python_path, router_path, "post-tool-use"),
                        "timeout": 15,
                        "statusMessage": marker("error-check"),
                    }
                ],
            }
        ],
        "Stop": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": hook_command(python_path, router_path, "stop"),
                        "timeout": 20,
                        "statusMessage": marker("stop"),
                    }
                ],
            }
        ],
        "StopFailure": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": hook_command(python_path, router_path, "error"),
                        "timeout": 15,
                        "statusMessage": marker("error"),
                    }
                ],
            }
        ],
    }


def managed_entry(entry):
    if not isinstance(entry, dict):
        return False
    hooks = entry.get("hooks")
    if not isinstance(hooks, list):
        return False
    for hook in hooks:
        if not isinstance(hook, dict):
            continue
        status_message = hook.get("statusMessage", "")
        command = hook.get("command", "")
        if isinstance(status_message, str) and status_message.startswith(MANAGED_PREFIX):
            return True
        if isinstance(command, str) and f"/custom-hooks/{PACKAGE_NAME}/" in command:
            return True
    return False


def entry_signature(entry):
    return json.dumps(entry, sort_keys=True, ensure_ascii=False)


def merge_hooks(hooks_map, install_dir: Path):
    desired = desired_hooks(install_dir)
    managed_ids = []
    for event, entries in desired.items():
        current = hooks_map.get(event, [])
        if not isinstance(current, list):
            raise RuntimeError(f"Hook event `{event}` is not a list in hooks.json.")
        current = [entry for entry in current if not managed_entry(entry)]
        existing = {entry_signature(entry) for entry in current}
        for entry in entries:
            signature = entry_signature(entry)
            if signature not in existing:
                current.append(entry)
                existing.add(signature)
            managed_ids.append(f"{PACKAGE_NAME}:{event}:{entry['hooks'][0]['statusMessage']}")
        hooks_map[event] = current
    return managed_ids


def remove_managed_hooks(hooks_map):
    for event in list(hooks_map.keys()):
        entries = hooks_map.get(event)
        if not isinstance(entries, list):
            continue
        remaining = [entry for entry in entries if not managed_entry(entry)]
        if remaining:
            hooks_map[event] = remaining
        else:
            hooks_map.pop(event, None)


def save_hooks_json(root_payload, wrapped: bool, hooks_json: Path):
    data = root_payload if wrapped else root_payload
    hooks_json.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def install_source_tree(source_dir: Path, install_dir: Path, requirements: Path):
    install_dir.mkdir(parents=True, exist_ok=True)
    target_src = install_dir / "src"
    if target_src.exists():
        shutil.rmtree(target_src)
    shutil.copytree(source_dir, target_src)
    shutil.copy2(requirements, install_dir / "requirements.txt")
    for path in target_src.rglob("*.py"):
        mode = path.stat().st_mode
        path.chmod(mode | stat.S_IXUSR)


def create_or_update_venv(install_dir: Path):
    venv_dir = install_dir / "venv"
    python_path = venv_dir / "bin" / "python"
    if not python_path.exists():
        subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=True)
    subprocess.run(
        [str(python_path), "-m", "pip", "install", "-r", str(install_dir / "requirements.txt")],
        check=True,
    )
    return python_path


def write_meta(meta_path: Path, backup_path, install_backup_path, hooks_backup_path, install_dir: Path):
    files = sorted(
        str(path.relative_to(install_dir))
        for path in install_dir.rglob("*")
        if path.is_file() and path.name != meta_path.name
    )
    payload = {
        "package_name": PACKAGE_NAME,
        "version": PACKAGE_VERSION,
        "installed_at": datetime.now().isoformat(),
        "install_dir": str(install_dir),
        "hooks_backup": str(hooks_backup_path) if hooks_backup_path else None,
        "install_backup": str(install_backup_path) if install_backup_path else None,
        "managed_hook_events": list(HOOK_EVENTS),
        "files": files,
    }
    meta_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def install(args):
    check_python_version()
    root = repo_root()
    manifest = load_manifest(root)
    if manifest.get("package_name") != PACKAGE_NAME:
        raise RuntimeError("Manifest package name does not match installer package name.")

    codex_dir = Path(args.codex_dir).expanduser() if args.codex_dir else Path.home() / ".codex"
    ensure_codex_dir(codex_dir)
    source_dir, requirements = ensure_sources(root)
    install_dir, backups_dir, hooks_json, meta_path = install_paths(codex_dir)
    install_backup = backup_install_dir(install_dir, backups_dir)

    install_source_tree(source_dir, install_dir, requirements)
    create_or_update_venv(install_dir)

    root_payload, hooks_map, wrapped, hooks_backup = load_hooks_json(hooks_json)
    if wrapped:
        root_payload["hooks"] = hooks_map
    merge_hooks(hooks_map, install_dir)
    save_hooks_json(root_payload, wrapped, hooks_json)
    write_meta(meta_path, None, install_backup, hooks_backup, install_dir)

    print("AI LED Codex hooks installed successfully.")
    print(f"Install dir: {install_dir}")
    print(f"Hooks file: {hooks_json}")
    if hooks_backup:
        print(f"Hooks backup: {hooks_backup}")
    if install_backup:
        print(f"Previous install backup: {install_backup}")
    print("Next step: open Codex and run /hooks to review and trust the installed hooks.")


def uninstall(args):
    check_python_version()
    codex_dir = Path(args.codex_dir).expanduser() if args.codex_dir else Path.home() / ".codex"
    install_dir, backups_dir, hooks_json, meta_path = install_paths(codex_dir)
    if not install_dir.exists() and not hooks_json.exists():
        print("Nothing to uninstall.")
        return

    hooks_backup = None
    if hooks_json.exists():
        root_payload, hooks_map, wrapped, hooks_backup = load_hooks_json(hooks_json)
        if wrapped:
            root_payload["hooks"] = hooks_map
        remove_managed_hooks(hooks_map)
        save_hooks_json(root_payload, wrapped, hooks_json)

    if install_dir.exists():
        backup_install_dir(install_dir, backups_dir)
        shutil.rmtree(install_dir)

    print("AI LED Codex hooks uninstalled.")
    if hooks_backup:
        print(f"Hooks backup: {hooks_backup}")
    print("Your other Codex hooks were left untouched.")


def main():
    args = parse_args()
    try:
        if args.uninstall:
            uninstall(args)
        else:
            install(args)
    except subprocess.CalledProcessError as exc:
        print(f"Operation failed while running: {' '.join(map(str, exc.cmd))}", file=sys.stderr)
        return exc.returncode or 1
    except Exception as exc:
        print(f"Operation failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
