from __future__ import annotations

import pytest

from app import browser_operator


def test_browser_list_filters_non_browser_windows(monkeypatch):
    monkeypatch.setattr(browser_operator.desktop_control, "status", lambda: {"enabled": True, "supported": True, "last_action": "ok"})
    monkeypatch.setattr(browser_operator.desktop_control, "list_windows", lambda: {"windows": [
        {"id": "1", "title": "Visual Studio Code"},
        {"id": "2", "title": "GitHub - Google Chrome"},
        {"id": "3", "title": "Settings"},
        {"id": "4", "title": "Inbox - Mozilla Firefox"},
    ]})
    result = browser_operator.list_windows()
    assert [item["id"] for item in result["windows"]] == ["2", "4"]


def test_browser_operator_requires_desktop_operator(monkeypatch):
    monkeypatch.setattr(browser_operator.desktop_control, "status", lambda: {"enabled": False, "supported": True, "last_action": "disabled"})
    with pytest.raises(RuntimeError, match="Enable the local desktop operator"):
        browser_operator.list_windows()


def test_focus_rejects_non_browser_window(monkeypatch):
    monkeypatch.setattr(browser_operator, "list_windows", lambda: {"windows": [{"id": "7", "title": "Notepad"}]})
    with pytest.raises(ValueError, match="visible browser window"):
        browser_operator.focus_window("7")


@pytest.mark.parametrize("url", [
    "http://example.com", "https://localhost", "https://127.0.0.1",
    "https://192.168.1.10", "https://user:pass@example.com",
])
def test_navigation_blocks_non_public_or_non_https_urls(monkeypatch, url):
    monkeypatch.setattr(browser_operator, "_require_browser_foreground", lambda: {"title": "Chrome"})
    with pytest.raises(ValueError):
        browser_operator.navigate(url)


def test_navigation_requires_browser_foreground(monkeypatch):
    monkeypatch.setattr(browser_operator, "_require_browser_foreground", lambda: (_ for _ in ()).throw(RuntimeError("not browser")))
    with pytest.raises(RuntimeError, match="not browser"):
        browser_operator.navigate("https://example.com")


def test_navigation_uses_browser_address_bar_and_not_external_api(monkeypatch):
    actions = []
    monkeypatch.setattr(browser_operator, "_require_browser_foreground", lambda: {"title": "Example - Google Chrome"})
    monkeypatch.setattr(browser_operator.desktop_control, "hotkey", lambda keys: actions.append(("hotkey", keys)))
    monkeypatch.setattr(browser_operator.desktop_control, "type_text", lambda text: actions.append(("type", text)))
    monkeypatch.setattr(browser_operator.desktop_control, "press", lambda key: actions.append(("press", key)))
    result = browser_operator.navigate("https://example.com/path")
    assert actions == [("hotkey", ["ctrl", "l"]), ("type", "https://example.com/path"), ("press", "enter")]
    assert result["host"] == "example.com"


def test_click_requires_browser_foreground(monkeypatch):
    actions = []
    monkeypatch.setattr(browser_operator, "_require_browser_foreground", lambda: {"title": "Chrome"})
    monkeypatch.setattr(browser_operator.desktop_control, "click", lambda *args: actions.append(args) or {"ok": True})
    assert browser_operator.click(100, 200) == {"ok": True}
    assert actions == [(100, 200, "left", 1)]
