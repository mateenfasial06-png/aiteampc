from __future__ import annotations

import base64
import io
import os
import threading
from typing import Literal

_lock = threading.RLock()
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


def status() -> dict:
    with _lock:
        return {"supported": os.name == "nt", "enabled": _enabled, "last_action": _last_action,
                "failsafe": "Move mouse to the top-left screen corner to abort a running PyAutoGUI action."}


def enable() -> dict:
    global _enabled, _last_action
    _pyautogui()
    with _lock:
        _enabled = True
        _last_action = "Desktop operator enabled by local user."
    return status()


def disable() -> dict:
    global _enabled, _last_action
    with _lock:
        _enabled = False
        _last_action = "Desktop operator disabled."
    return status()


def _require_enabled():
    if not _enabled:
        raise RuntimeError("Desktop operator is disabled. Enable it from the local dashboard first.")
    return _pyautogui()


def screenshot() -> dict:
    with _lock:
        gui = _require_enabled()
        image = gui.screenshot()
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return {"image_base64": base64.b64encode(buffer.getvalue()).decode("ascii"),
                "width": image.width, "height": image.height}


def move(x: int, y: int) -> dict:
    global _last_action
    with _lock:
        gui = _require_enabled()
        width, height = gui.size()
        if not (0 <= x < width and 0 <= y < height):
            raise ValueError("Mouse coordinates are outside the screen.")
        gui.moveTo(x, y, duration=0.2)
        _last_action = f"Moved mouse to ({x}, {y})."
        return {"ok": True, "last_action": _last_action}


def click(x: int, y: int, button: Literal["left", "right"] = "left", clicks: int = 1) -> dict:
    global _last_action
    with _lock:
        gui = _require_enabled()
        width, height = gui.size()
        if not (0 <= x < width and 0 <= y < height):
            raise ValueError("Mouse coordinates are outside the screen.")
        if clicks not in (1, 2):
            raise ValueError("Only single and double clicks are supported.")
        gui.click(x=x, y=y, button=button, clicks=clicks, interval=0.12)
        _last_action = f"{button.title()} click at ({x}, {y})."
        return {"ok": True, "last_action": _last_action}


def type_text(text: str) -> dict:
    global _last_action
    if not text or len(text) > 4000:
        raise ValueError("Text must contain 1-4000 characters.")
    if not text.isascii():
        raise ValueError("This first keyboard-control milestone supports English/ASCII typing only.")
    with _lock:
        gui = _require_enabled()
        gui.write(text, interval=0.01)
        _last_action = f"Typed {len(text)} characters into the focused application."
        return {"ok": True, "characters": len(text), "last_action": _last_action}


def press(key: str) -> dict:
    global _last_action
    allowed = {"enter", "tab", "esc", "escape", "backspace", "delete", "space",
               "up", "down", "left", "right", "home", "end", "pageup", "pagedown",
               "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12"}
    normalized = key.lower().strip()
    if normalized not in allowed:
        raise ValueError("This key is not in the supported single-key allowlist.")
    with _lock:
        gui = _require_enabled()
        gui.press(normalized)
        _last_action = f"Pressed {normalized}."
        return {"ok": True, "last_action": _last_action}


def hotkey(keys: list[str]) -> dict:
    global _last_action
    allowed = {"ctrl", "alt", "shift", "win", "tab", "enter", "esc", "s", "c", "v",
               "x", "z", "a", "f", "w", "t", "n", "p", "r", "d", "l", "o", "b"}
    normalized = [key.lower().strip() for key in keys]
    if len(normalized) < 2 or len(normalized) > 3 or any(key not in allowed for key in normalized):
        raise ValueError("Hotkey must contain 2-3 keys from the supported allowlist.")
    with _lock:
        gui = _require_enabled()
        gui.hotkey(*normalized)
        _last_action = "Pressed hotkey: " + "+".join(normalized) + "."
        return {"ok": True, "last_action": _last_action}


def scroll(amount: int) -> dict:
    global _last_action
    if amount == 0 or abs(amount) > 10:
        raise ValueError("Scroll amount must be between -10 and 10, excluding zero.")
    with _lock:
        gui = _require_enabled()
        gui.scroll(amount)
        _last_action = f"Scrolled {amount} wheel units."
        return {"ok": True, "last_action": _last_action}


def foreground_window() -> dict:
    """Return the foreground window title on explicit local request; never captures window contents."""
    if os.name != "nt":
        raise RuntimeError("Foreground-window information is currently supported on Windows only.")
    with _lock:
        _require_enabled()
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
            return {"title": buffer.value[:512], "available": True}
        except Exception as exc:
            raise RuntimeError("Could not read the foreground window title.") from exc
