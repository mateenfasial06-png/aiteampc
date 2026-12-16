from __future__ import annotations

import base64
import io
import os
import threading
from typing import Literal

_lock = threading.RLock()
_stop_event = threading.Event()
_stop_event.set()
_enabled = False
_last_action = "No desktop action has been run."


def _pyautogui():
    if os.name != "nt":
        raise RuntimeError("Desktop control is currently supported on Windows only.")
    try:
        import pyautogui
    except Exception as exc:
        raise RuntimeError("Desktop-control package is not installed. Restart AI Army and allow dependency installation.") from exc
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.15
    return pyautogui


def _set_last_action(message: str) -> None:
    global _last_action
    with _lock:
        _last_action = message


def status() -> dict:
    with _lock:
        return {
            "supported": os.name == "nt",
            "enabled": _enabled and not _stop_event.is_set(),
            "last_action": _last_action,
            "failsafe": "Move mouse to the top-left screen corner to abort a running PyAutoGUI action.",
        }


def enable() -> dict:
    global _enabled
    gui = _pyautogui()
    del gui
    with _lock:
        _stop_event.clear()
        _enabled = True
    _set_last_action("Desktop operator enabled by local user.")
    return status()


def disable() -> dict:
    global _enabled
    # Set this before taking the state lock so an active typing loop sees it promptly.
    _stop_event.set()
    with _lock:
        _enabled = False
    _set_last_action("Desktop operator disabled; active typing cancelled at the next safe checkpoint.")
    return status()


def _require_enabled():
    with _lock:
        enabled = _enabled and not _stop_event.is_set()
    if not enabled:
        raise RuntimeError("Desktop operator is disabled or its current action was cancelled.")
    return _pyautogui()


def _ensure_active() -> None:
    with _lock:
        if not _enabled or _stop_event.is_set():
            raise RuntimeError("Desktop action cancelled by Emergency Stop or operator disable.")


def screenshot() -> dict:
    gui = _require_enabled()
    _ensure_active()
    image = gui.screenshot()
    _ensure_active()
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return {
        "image_base64": base64.b64encode(buffer.getvalue()).decode("ascii"),
        "width": image.width,
        "height": image.height,
    }


def move(x: int, y: int) -> dict:
    gui = _require_enabled()
    width, height = gui.size()
    if not (0 <= x < width and 0 <= y < height):
        raise ValueError("Mouse coordinates are outside the screen.")
    _ensure_active()
    gui.moveTo(x, y, duration=0.2)
    _ensure_active()
    message = f"Moved mouse to ({x}, {y})."
    _set_last_action(message)
    return {"ok": True, "last_action": message}


def click(x: int, y: int, button: Literal["left", "right"] = "left", clicks: int = 1) -> dict:
    gui = _require_enabled()
    width, height = gui.size()
    if not (0 <= x < width and 0 <= y < height):
        raise ValueError("Mouse coordinates are outside the screen.")
    if clicks not in (1, 2):
        raise ValueError("Only single and double clicks are supported.")
    _ensure_active()
    gui.click(x=x, y=y, button=button, clicks=clicks, interval=0.12)
    _ensure_active()
    message = f"{button.title()} click at ({x}, {y})."
    _set_last_action(message)
    return {"ok": True, "last_action": message}


def type_text(text: str) -> dict:
    if not text or len(text) > 4000:
        raise ValueError("Text must contain 1-4000 characters.")
    if not text.isascii():
        raise ValueError("This first keyboard-control milestone supports English/ASCII typing only.")
    gui = _require_enabled()
    # Short chunks create frequent cancellation checkpoints; Emergency Stop no longer
    # waits for an entire 4000-character typing request to finish.
    for offset in range(0, len(text), 16):
        _ensure_active()
        gui.write(text[offset:offset + 16], interval=0.01)
    _ensure_active()
    message = f"Typed {len(text)} characters into the focused application."
    _set_last_action(message)
    return {"ok": True, "characters": len(text), "last_action": message}


def press(key: str) -> dict:
    allowed = {"enter", "tab", "esc", "escape", "backspace", "delete", "space",
               "up", "down", "left", "right", "home", "end", "pageup", "pagedown",
               "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12"}
    normalized = key.lower().strip()
    if normalized not in allowed:
        raise ValueError("This key is not in the supported single-key allowlist.")
    gui = _require_enabled()
    _ensure_active()
    gui.press(normalized)
    _ensure_active()
    message = f"Pressed {normalized}."
    _set_last_action(message)
    return {"ok": True, "last_action": message}


def hotkey(keys: list[str]) -> dict:
    allowed = {"ctrl", "alt", "shift", "win", "tab", "enter", "esc", "s", "c", "v",
               "x", "z", "a", "f", "w", "t", "n", "p", "r", "d", "l", "o", "b"}
    normalized = [key.lower().strip() for key in keys]
    if len(normalized) < 2 or len(normalized) > 3 or any(key not in allowed for key in normalized):
        raise ValueError("Hotkey must contain 2-3 keys from the supported allowlist.")
    gui = _require_enabled()
    _ensure_active()
    gui.hotkey(*normalized)
    _ensure_active()
    message = "Pressed hotkey: " + "+".join(normalized) + "."
    _set_last_action(message)
    return {"ok": True, "last_action": message}


def scroll(amount: int) -> dict:
    if amount == 0 or abs(amount) > 10:
        raise ValueError("Scroll amount must be between -10 and 10, excluding zero.")
    gui = _require_enabled()
    _ensure_active()
    gui.scroll(amount)
    _ensure_active()
    message = f"Scrolled {amount} wheel units."
    _set_last_action(message)
    return {"ok": True, "last_action": message}


def foreground_window() -> dict:
    """Return the foreground window title on explicit local request; never captures window contents."""
    if os.name != "nt":
        raise RuntimeError("Foreground-window information is currently supported on Windows only.")
    _require_enabled()
    _ensure_active()
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        user32.GetWindowTextLengthW.restype = ctypes.c_int
        user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetWindowTextW.restype = ctypes.c_int
        handle = user32.GetForegroundWindow()
        if not handle:
            return {"title": "", "available": False}
        length = min(user32.GetWindowTextLengthW(handle), 512)
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(handle, buffer, length + 1)
        _ensure_active()
        return {"title": buffer.value[:512], "available": True}
    except Exception as exc:
        if isinstance(exc, RuntimeError):
            raise
        raise RuntimeError("Could not read the foreground window title.") from exc
