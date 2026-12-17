"""Fail-closed argument and payload limits for registered local tools."""
from __future__ import annotations

import json
import re
from ipaddress import ip_address
from urllib.parse import urlsplit
from typing import Any

MAX_ARGUMENT_BYTES = 512_000
MAX_RESULT_BYTES = 16_000_000
MAX_JSON_DEPTH = 16

_EMPTY = {
    ("system", "emergency_stop"),
    ("desktop", "capture_screen"), ("desktop", "inspect_visible_window"),
    ("desktop", "list_windows"),
    ("browser", "list_browser_windows"), ("browser", "capture_browser"),
    ("applications", "discover_installed_editors"),
    ("filesystem", "list_workspace"),
    ("terminal", "cancel_command"),
    ("system", "read_hardware_inventory"),
    ("processes", "list_ai_army_processes"),
}

_SCHEMA_ACTIONS = {
    ("desktop", "focus_window"), ("desktop", "switch_application"),
    ("desktop", "move_mouse"), ("desktop", "click"), ("desktop", "type_text"),
    ("desktop", "press_key"), ("desktop", "hotkey"), ("desktop", "scroll"),
    ("desktop", "navigate_public_https"),
    ("browser", "focus_browser"), ("browser", "navigate_public_https"),
    ("browser", "click"), ("browser", "click_visual_target"),
    ("browser", "type_text"), ("browser", "press_key"), ("browser", "scroll"),
    ("applications", "launch_editor"),
    ("filesystem", "read_workspace_file"), ("filesystem", "propose_file_edit"),
    ("filesystem", "apply_approved_edit"), ("filesystem", "propose_restore"),
    ("terminal", "propose_command"), ("terminal", "run_approved_command"),
    ("system", "read_resource_usage"), ("processes", "inspect_process"),
}


def has_tool_schema(tool: str, action: str) -> bool:
    return (tool, action) in _EMPTY or (tool, action) in _SCHEMA_ACTIONS


_ALLOWED_KEYS = {
    "enter", "tab", "esc", "escape", "backspace", "delete", "space",
    "up", "down", "left", "right", "home", "end", "pageup", "pagedown",
    *(f"f{i}" for i in range(1, 13)),
}
_ALLOWED_HOTKEYS = {
    "ctrl", "alt", "shift", "win", "tab", "enter", "esc",
    "s", "c", "v", "x", "z", "a", "f", "w", "t", "n",
    "p", "r", "d", "l", "o", "b",
}


def _json_size(value: Any, *, limit: int, label: str) -> int:
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must contain only finite JSON-compatible values.") from exc
    if len(encoded) > limit:
        raise ValueError(f"{label} exceeds the {limit}-byte safety limit.")
    return len(encoded)


def _depth(value: Any, level: int = 0) -> None:
    if level > MAX_JSON_DEPTH:
        raise ValueError("Payload nesting exceeds the safety limit.")
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError("Payload object keys must be strings.")
            _depth(item, level + 1)
    elif isinstance(value, list):
        for item in value:
            _depth(item, level + 1)


def _shape(arguments: Any, required: set[str], optional: set[str] = set()) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    keys = set(arguments)
    missing = required - keys
    extra = keys - required - optional
    if missing:
        raise ValueError("Missing required argument(s): " + ", ".join(sorted(missing)) + ".")
    if extra:
        raise ValueError("Unexpected argument(s): " + ", ".join(sorted(extra)) + ".")
    _depth(arguments)
    _json_size(arguments, limit=MAX_ARGUMENT_BYTES, label="Tool arguments")
    return arguments


def _string(value: Any, name: str, *, minimum: int = 1, maximum: int = 2048,
            pattern: str | None = None, ascii_only: bool = False) -> str:
    if not isinstance(value, str) or not minimum <= len(value) <= maximum:
        raise ValueError(f"{name} must be a string of {minimum}-{maximum} characters.")
    if ascii_only and not value.isascii():
        raise ValueError(f"{name} must contain ASCII characters only.")
    if pattern and re.fullmatch(pattern, value) is None:
        raise ValueError(f"{name} has an invalid format.")
    return value


def _integer(value: Any, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer between {minimum} and {maximum}.")
    return value


def _https_url(value: Any) -> str:
    url = _string(value, "url", maximum=2048)
    if any(ch.isspace() for ch in url):
        raise ValueError("URL must not contain whitespace.")
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").casefold().rstrip(".")
        port = parsed.port
    except ValueError as exc:
        raise ValueError("URL is malformed.") from exc
    if parsed.scheme.casefold() != "https" or not host or parsed.username or parsed.password:
        raise ValueError("Only public HTTPS URLs without embedded credentials are allowed.")
    if port not in (None, 443) or host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Local, internal and non-standard-port URLs are blocked.")
    try:
        address = ip_address(host)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise ValueError("Private, local and reserved IP addresses are blocked.")
    return url


def validate_tool_arguments(tool: str, action: str, arguments: Any) -> dict[str, Any]:
    """Validate exact per-action argument shapes before approvals or handlers run."""
    key = (tool, action)
    if key in _EMPTY:
        return _shape(arguments, set())

    if key in {("desktop", "focus_window"), ("desktop", "switch_application"),
               ("browser", "focus_browser")}:
        args = _shape(arguments, {"window_id"})
        _string(args["window_id"], "window_id", maximum=20, pattern=r"[0-9]+")
        return args

    if key in {("desktop", "move_mouse")}:
        args = _shape(arguments, {"x", "y"})
        _integer(args["x"], "x", 0, 20000)
        _integer(args["y"], "y", 0, 20000)
        return args

    if key in {("desktop", "click"), ("browser", "click")}:
        args = _shape(arguments, {"x", "y"}, {"button", "clicks"})
        _integer(args["x"], "x", 0, 20000)
        _integer(args["y"], "y", 0, 20000)
        if "button" in args and args["button"] not in {"left", "right"}:
            raise ValueError("button must be left or right.")
        if "clicks" in args:
            _integer(args["clicks"], "clicks", 1, 2)
        return args

    if key in {("desktop", "type_text"), ("browser", "type_text")}:
        args = _shape(arguments, {"text"})
        _string(args["text"], "text", maximum=4000, ascii_only=True)
        return args

    if key in {("desktop", "press_key"), ("browser", "press_key")}:
        args = _shape(arguments, {"key"})
        key_value = _string(args["key"], "key", maximum=20).casefold().strip()
        if key_value not in _ALLOWED_KEYS:
            raise ValueError("key is not in the supported single-key allowlist.")
        return args

    if key == ("desktop", "hotkey"):
        args = _shape(arguments, {"keys"})
        keys = args["keys"]
        if not isinstance(keys, list) or not 2 <= len(keys) <= 3:
            raise ValueError("keys must contain two or three supported hotkey values.")
        if any(not isinstance(item, str) or item.casefold().strip() not in _ALLOWED_HOTKEYS for item in keys):
            raise ValueError("keys contains an unsupported hotkey value.")
        return args

    if key in {("desktop", "scroll"), ("browser", "scroll")}:
        args = _shape(arguments, {"amount"})
        amount = _integer(args["amount"], "amount", -10, 10)
        if amount == 0:
            raise ValueError("amount must not be zero.")
        return args

    if key in {("desktop", "navigate_public_https"), ("browser", "navigate_public_https")}:
        args = _shape(arguments, {"url"})
        _https_url(args["url"])
        return args

    if key == ("browser", "click_visual_target"):
        args = _shape(arguments, {"vision_token", "target_index"})
        _string(args["vision_token"], "vision_token", minimum=32, maximum=32, pattern=r"[a-f0-9]{32}")
        _integer(args["target_index"], "target_index", 0, 11)
        return args

    if key == ("applications", "launch_editor"):
        args = _shape(arguments, {"tool_id"})
        _string(args["tool_id"], "tool_id", minimum=16, maximum=16, pattern=r"[a-f0-9]{16}")
        return args

    if key == ("filesystem", "read_workspace_file"):
        args = _shape(arguments, {"relative_path"})
        _string(args["relative_path"], "relative_path", maximum=500)
        return args

    if key == ("filesystem", "propose_file_edit"):
        args = _shape(arguments, {"relative_path", "new_content"})
        _string(args["relative_path"], "relative_path", maximum=500)
        _string(args["new_content"], "new_content", maximum=200000)
        return args

    if key in {("filesystem", "apply_approved_edit"), ("filesystem", "propose_restore"),
               ("terminal", "propose_command"), ("terminal", "run_approved_command")}:
        args = _shape(arguments, {"change_id"} if tool == "filesystem" else {"command_id"})
        field = "change_id" if tool == "filesystem" else "command_id"
        _string(args[field], field, maximum=64, pattern=r"[A-Za-z0-9_-]{1,64}")
        return args

    if key == ("system", "read_resource_usage"):
        args = _shape(arguments, set(), {"saved_scan"})
        if "saved_scan" in args and args["saved_scan"] is not None and not isinstance(args["saved_scan"], dict):
            raise ValueError("saved_scan must be an object or null.")
        return args

    if key == ("processes", "inspect_process"):
        args = _shape(arguments, {"pid"})
        _integer(args["pid"], "pid", 1, 2147483647)
        return args

    raise ValueError(f"No argument schema is registered for {tool}.{action}.")
