from __future__ import annotations

from urllib.parse import urlsplit
import base64
import hashlib
import json
import threading
import time
from uuid import uuid4

from . import desktop_control

_vision_lock = threading.Lock()
_vision_tokens: dict[str, dict] = {}
_VISION_TOKEN_TTL_SECONDS = 120

BROWSER_HINTS = (
    "google chrome", "microsoft edge", "mozilla firefox", "firefox",
    "brave", "vivaldi", "opera", "arc browser",
)


def _is_browser_title(title: str) -> bool:
    value = title.casefold()
    return bool(value) and any(hint in value for hint in BROWSER_HINTS)


def status() -> dict:
    state = desktop_control.status()
    return {
        "supported": state["supported"],
        "enabled": state["enabled"],
        "last_action": state["last_action"],
        "scope": "Visible browser windows only. No DOM, cookies, passwords, page source or browser profile data are read.",
        "supported_browsers": ["Chrome", "Edge", "Firefox", "Brave", "Vivaldi", "Opera"],
    }


def list_windows() -> dict:
    state = desktop_control.status()
    if not state["enabled"]:
        raise RuntimeError("Enable the local desktop operator before using the browser operator.")
    windows = desktop_control.list_windows()["windows"]
    browsers = [item for item in windows if _is_browser_title(item["title"])]
    return {"windows": browsers, "count": len(browsers)}


def focus_window(window_id: str) -> dict:
    match = next((item for item in list_windows()["windows"] if item["id"] == window_id), None)
    if match is None:
        raise ValueError("Select a visible browser window from the refreshed browser list.")
    return desktop_control.focus_window(window_id)


def _require_browser_foreground() -> dict:
    state = desktop_control.status()
    if not state["enabled"]:
        raise RuntimeError("Enable the local desktop operator before using the browser operator.")
    active = desktop_control.foreground_window()
    if not active.get("available") or not _is_browser_title(active.get("title", "")):
        raise RuntimeError("The active window is not a recognized browser. Switch to a browser window first.")
    return active


def screenshot() -> dict:
    active = _require_browser_foreground()
    image = desktop_control.screenshot()
    return {**image, "browser_title": active["title"], "browser_window_id": active["id"]}


def navigate(url: str) -> dict:
    if not isinstance(url, str) or len(url) > 2048 or any(ch.isspace() for ch in url):
        raise ValueError("Enter a valid public HTTPS URL.")
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").casefold().rstrip(".")
        port = parsed.port
    except ValueError as exc:
        raise ValueError("URL is malformed.") from exc
    if parsed.scheme.casefold() != "https" or not host or parsed.username or parsed.password:
        raise ValueError("Only public HTTPS URLs without embedded credentials are allowed.")
    if port not in (None, 443):
        raise ValueError("Only the standard HTTPS port is allowed.")
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Local and internal network addresses are blocked.")
    from ipaddress import ip_address
    try:
        address = ip_address(host)
    except ValueError:
        address = None
    if address and not address.is_global:
        raise ValueError("Private, local and reserved IP addresses are blocked.")

    active = _require_browser_foreground()
    desktop_control.hotkey(["ctrl", "l"])
    desktop_control.type_text(url)
    desktop_control.press("enter")
    return {"ok": True, "browser_title": active["title"], "host": host,
            "last_action": "Navigated the active browser to " + host + "."}


def click(x: int, y: int, button: str = "left", clicks: int = 1) -> dict:
    _require_browser_foreground()
    return desktop_control.click(x, y, button, clicks)


def type_text(text: str) -> dict:
    _require_browser_foreground()
    return desktop_control.type_text(text)


def press(key: str) -> dict:
    _require_browser_foreground()
    return desktop_control.press(key)


def scroll(amount: int) -> dict:
    _require_browser_foreground()
    return desktop_control.scroll(amount)


def register_vision_targets(capture: dict, analysis: str) -> str:
    """Issue a short-lived, single-use token bound to the exact analyzed screenshot."""
    try:
        parsed = json.loads(analysis)
        targets = parsed.get("targets", [])
        raw = base64.b64decode(capture["image_base64"], validate=True)
        width, height = int(capture["width"]), int(capture["height"])
        title = str(capture["browser_title"])
        window_id = str(capture["browser_window_id"])
    except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        raise ValueError("Cannot issue a target token for invalid screenshot analysis.") from exc
    if not isinstance(targets, list) or not 1 <= width <= 20000 or not 1 <= height <= 20000:
        raise ValueError("Screenshot dimensions or target list are invalid.")
    normalized = []
    for item in targets[:12]:
        if not isinstance(item, dict):
            continue
        try:
            x, y = float(item["x_percent"]), float(item["y_percent"])
            label = str(item["label"])[:80]
        except (KeyError, TypeError, ValueError):
            continue
        if label and 0 <= x <= 100 and 0 <= y <= 100:
            normalized.append({"label": label, "x_percent": x, "y_percent": y})
    token = uuid4().hex
    now = time.monotonic()
    record = {
        "expires": now + _VISION_TOKEN_TTL_SECONDS,
        "digest": hashlib.sha256(raw).hexdigest(),
        "width": width, "height": height, "browser_title": title, "browser_window_id": window_id,
        "targets": normalized,
    }
    with _vision_lock:
        for key in list(_vision_tokens):
            if _vision_tokens[key]["expires"] <= now:
                _vision_tokens.pop(key, None)
        if len(_vision_tokens) >= 64:
            oldest = min(_vision_tokens, key=lambda key: _vision_tokens[key]["expires"])
            _vision_tokens.pop(oldest, None)
        _vision_tokens[token] = record
    return token


def click_vision_target(token: str, target_index: int) -> dict:
    """Consume a target token only if the foreground browser screenshot is unchanged."""
    with _vision_lock:
        record = _vision_tokens.pop(token, None)
    if not record or record["expires"] <= time.monotonic():
        raise ValueError("Visual target approval expired. Capture and analyze the page again.")
    if not isinstance(target_index, int) or isinstance(target_index, bool) or not 0 <= target_index < len(record["targets"]):
        raise ValueError("Select a valid target from the latest visual analysis.")
    current = screenshot()
    try:
        raw = base64.b64decode(current["image_base64"], validate=True)
    except (ValueError, KeyError) as exc:
        raise RuntimeError("Could not verify the current browser screenshot.") from exc
    if (current.get("browser_window_id") != record["browser_window_id"]
            or current.get("browser_title") != record["browser_title"]
            or int(current.get("width", 0)) != record["width"]
            or int(current.get("height", 0)) != record["height"]
            or hashlib.sha256(raw).hexdigest() != record["digest"]):
        raise RuntimeError("Browser screen changed since analysis. No click was performed; analyze again.")
    target = record["targets"][target_index]
    x = max(0, min(record["width"] - 1, round(target["x_percent"] * record["width"] / 100)))
    y = max(0, min(record["height"] - 1, round(target["y_percent"] * record["height"] / 100)))
    result = click(x, y)
    return {**result, "target": target["label"], "x": x, "y": y,
            "note": "One user-approved click was sent after exact screenshot verification."}
