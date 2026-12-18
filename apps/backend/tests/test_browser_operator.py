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
    monkeypatch.setattr(browser_operator, "list_windows", lambda: {"windows": []})
    with pytest.raises(ValueError, match="visible browser window"):
        browser_operator.focus_window("7")


@pytest.mark.parametrize("url", [
    "http://example.com", "https://localhost", "https://127.0.0.1",
    "https://192.168.1.10", "https://user:pass@example.com",
    "https://example.com:444", "https://example.com:abc",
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


def test_gemini_vision_accepts_png_and_returns_text(monkeypatch):
    import base64
    from app import providers

    calls = []
    monkeypatch.setattr(providers, "_get_key", lambda provider, slot: "test-key")
    monkeypatch.setattr(providers, "_request", lambda url, headers, body: (
        calls.append((url, body)) or {"candidates": [{"content": {"parts": [{"text": '{"summary":"A page","targets":[{"label":"Sign in","purpose":"Button","x_percent":20,"y_percent":30}]}'}]}}]}
    ))
    image = base64.b64encode(bytes.fromhex("89504e470d0a1a0a") + b"mock-png").decode("ascii")
    result = providers.analyze_image("gemini", 2, "gemini-2.5-flash", "Describe the page", image)
    assert '"summary": "A page"' in result
    assert '"x_percent": 20.0' in result
    assert calls[0][1]["contents"][0]["parts"][1]["inline_data"]["mime_type"] == "image/png"


@pytest.mark.parametrize("provider,image", [
    ("groq", "aGVsbG8="),
    ("gemini", "not-base64"),
    ("gemini", "aGVsbG8="),
])
def test_gemini_vision_rejects_invalid_provider_or_image(monkeypatch, provider, image):
    from app import providers
    monkeypatch.setattr(providers, "_get_key", lambda *_: "test-key")
    with pytest.raises(ValueError):
        providers.analyze_image(provider, 1, "gemini-2.5-flash", "Describe", image)


def test_gemini_vision_rejects_oversized_prompt():
    import base64
    from app import providers
    image = base64.b64encode(bytes.fromhex("89504e470d0a1a0a") + b"mock-png").decode("ascii")
    with pytest.raises(ValueError, match="prompt"):
        providers.analyze_image("gemini", 1, "gemini-2.5-flash", "x" * 2001, image)


def test_gemini_vision_discards_out_of_bounds_targets(monkeypatch):
    import base64
    from app import providers

    monkeypatch.setattr(providers, "_get_key", lambda *_: "test-key")
    monkeypatch.setattr(providers, "_request", lambda *_: {
        "candidates": [{"content": {"parts": [{"text": '{"summary":"Page","targets":[{"label":"Bad","x_percent":120,"y_percent":40},{"label":"Good","x_percent":50,"y_percent":60}]}'}]}}]
    })
    image = base64.b64encode(bytes.fromhex("89504e470d0a1a0a") + b"mock-png").decode("ascii")
    result = providers.analyze_image("gemini", 1, "gemini-2.5-flash", "Describe", image)
    assert '"Good"' in result
    assert '"Bad"' not in result


def test_gemini_vision_rejects_malformed_structured_response(monkeypatch):
    import base64
    from app import providers

    monkeypatch.setattr(providers, "_get_key", lambda *_: "test-key")
    monkeypatch.setattr(providers, "_request", lambda *_: {
        "candidates": [{"content": {"parts": [{"text": "not json"}]}}]
    })
    image = base64.b64encode(bytes.fromhex("89504e470d0a1a0a") + b"mock-png").decode("ascii")
    with pytest.raises(RuntimeError, match="structured visual targets"):
        providers.analyze_image("gemini", 1, "gemini-2.5-flash", "Describe", image)


def test_visual_target_click_requires_exact_unchanged_screenshot(monkeypatch):
    import base64
    import json
    image = base64.b64encode(bytes.fromhex("89504e470d0a1a0a") + b"visual-test").decode("ascii")
    capture = {"image_base64": image, "width": 1000, "height": 800, "browser_title": "Example - Google Chrome", "browser_window_id": "1001"}
    analysis = json.dumps({"targets": [{"label": "Continue", "x_percent": 50, "y_percent": 25}]})
    token = browser_operator.register_vision_targets(capture, analysis)
    monkeypatch.setattr(browser_operator, "screenshot", lambda: dict(capture))
    actions = []
    monkeypatch.setattr(browser_operator, "click", lambda x, y: actions.append((x, y)) or {"ok": True})
    result = browser_operator.click_vision_target(token, 0)
    assert actions == [(500, 200)]
    assert result["target"] == "Continue"


def test_visual_target_click_rejects_changed_screenshot_and_consumes_token(monkeypatch):
    import base64
    import json
    image = base64.b64encode(bytes.fromhex("89504e470d0a1a0a") + b"first").decode("ascii")
    changed = base64.b64encode(bytes.fromhex("89504e470d0a1a0a") + b"changed").decode("ascii")
    capture = {"image_base64": image, "width": 1000, "height": 800, "browser_title": "Chrome", "browser_window_id": "1002"}
    token = browser_operator.register_vision_targets(capture, json.dumps({"targets": [{"label": "Save", "x_percent": 50, "y_percent": 50}]}))
    monkeypatch.setattr(browser_operator, "screenshot", lambda: {**capture, "image_base64": changed})
    actions = []
    monkeypatch.setattr(browser_operator, "click", lambda *args: actions.append(args))
    with pytest.raises(RuntimeError, match="screen changed"):
        browser_operator.click_vision_target(token, 0)
    with pytest.raises(ValueError, match="expired"):
        browser_operator.click_vision_target(token, 0)
    assert actions == []


def test_visual_target_click_rejects_different_browser_window(monkeypatch):
    import base64
    import json
    image = base64.b64encode(bytes.fromhex("89504e470d0a1a0a") + b"same-screen").decode("ascii")
    capture = {"image_base64": image, "width": 100, "height": 100, "browser_title": "Chrome", "browser_window_id": "1001"}
    token = browser_operator.register_vision_targets(capture, json.dumps({"targets": [{"label": "Next", "x_percent": 20, "y_percent": 30}]}))
    monkeypatch.setattr(browser_operator, "screenshot", lambda: {**capture, "browser_window_id": "2002"})
    actions = []
    monkeypatch.setattr(browser_operator, "click", lambda *args: actions.append(args))
    with pytest.raises(RuntimeError, match="screen changed"):
        browser_operator.click_vision_target(token, 0)
    assert actions == []


def test_visual_target_click_rejects_invalid_target_index(monkeypatch):
    import base64
    import json
    image = base64.b64encode(bytes.fromhex("89504e470d0a1a0a") + b"visual-test").decode("ascii")
    capture = {"image_base64": image, "width": 100, "height": 100, "browser_title": "Chrome", "browser_window_id": "1002"}
    token = browser_operator.register_vision_targets(capture, json.dumps({"targets": [{"label": "OK", "x_percent": 10, "y_percent": 10}]}))
    with pytest.raises(ValueError, match="valid target"):
        browser_operator.click_vision_target(token, 3)
