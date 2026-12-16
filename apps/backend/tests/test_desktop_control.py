from app import desktop_control
import app.main as main_module
from fastapi.testclient import TestClient
from app.main import app


class FakeGui:
    FAILSAFE = True
    PAUSE = 0
    def size(self):
        return (1280, 720)
    def moveTo(self, *args, **kwargs):
        self.moved = args
    def click(self, **kwargs):
        self.clicked = kwargs
    def write(self, *args, **kwargs):
        self.typed = args[0]
    def press(self, *args):
        self.pressed = args
    def hotkey(self, *args):
        self.hotkeyed = args
    def scroll(self, *args):
        self.scrolled = args


def setup_fake(monkeypatch):
    fake = FakeGui()
    monkeypatch.setattr(desktop_control, "_pyautogui", lambda: fake)
    return fake


def test_desktop_operator_is_disabled_until_explicit_enable(monkeypatch):
    setup_fake(monkeypatch)
    desktop_control.disable()
    with TestClient(app) as client:
        blocked = client.post("/api/v1/desktop/type", json={"text": "hello"})
        enabled = client.post("/api/v1/desktop/enable")
        typed = client.post("/api/v1/desktop/type", json={"text": "hello"})
        stopped = client.post("/api/v1/system/emergency-stop")
        after_stop = client.post("/api/v1/desktop/type", json={"text": "again"})
    assert blocked.status_code == 409
    assert enabled.status_code == 200 and enabled.json()["enabled"] is True
    assert typed.status_code == 200
    assert stopped.status_code == 200
    assert after_stop.status_code == 409


def test_desktop_mouse_coordinates_and_keyboard_allowlist(monkeypatch):
    fake = setup_fake(monkeypatch)
    desktop_control.enable()
    moved = desktop_control.move(200, 300)
    clicked = desktop_control.click(200, 300)
    typed = desktop_control.type_text("hello VS Code")
    hotkey = desktop_control.hotkey(["ctrl", "s"])
    assert moved["ok"] and clicked["ok"] and typed["characters"] == 13
    assert hotkey["ok"] and fake.hotkeyed == ("ctrl", "s")
    try:
        desktop_control.press("win")
    except ValueError:
        pass
    else:
        raise AssertionError("Unsupported single keys must be rejected")
    try:
        desktop_control.move(5000, 5000)
    except ValueError:
        pass
    else:
        raise AssertionError("Out-of-screen coordinates must be rejected")
    desktop_control.disable()


def test_desktop_type_rejects_non_ascii_for_first_milestone(monkeypatch):
    setup_fake(monkeypatch)
    desktop_control.enable()
    try:
        desktop_control.type_text("اردو")
    except ValueError as exc:
        assert "ASCII" in str(exc)
    else:
        raise AssertionError("Non-ASCII typing is not supported in this milestone")
    desktop_control.disable()



def test_foreground_window_requires_windows(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(desktop_control, "os", SimpleNamespace(name="posix"))
    try:
        desktop_control.foreground_window()
    except RuntimeError as exc:
        assert "Windows" in str(exc)
    else:
        raise AssertionError("Foreground window lookup must be Windows-only")


def test_foreground_window_route_is_local_operator_gated(monkeypatch):
    monkeypatch.setattr(desktop_control, "foreground_window",
                        lambda: (_ for _ in ()).throw(RuntimeError("Operator disabled")))
    with TestClient(app) as client:
        response = client.get("/api/v1/desktop/foreground-window")
    assert response.status_code == 409


def test_emergency_stop_cancels_long_typing_at_next_chunk(monkeypatch):
    fake = setup_fake(monkeypatch)
    desktop_control.enable()
    original_write = fake.write
    writes = []

    def write_then_stop(chunk, **kwargs):
        writes.append(chunk)
        original_write(chunk, **kwargs)
        if len(writes) == 1:
            desktop_control.disable()

    fake.write = write_then_stop
    try:
        desktop_control.type_text("abcdefghijklmnopqrstuvwxyz0123456789")
    except RuntimeError as exc:
        assert "cancelled" in str(exc).lower()
    else:
        raise AssertionError("Emergency Stop should cancel typing before the next chunk")

    assert len(writes) == 1
    assert desktop_control.status()["enabled"] is False


def test_window_list_requires_enabled_operator(monkeypatch):
    monkeypatch.setattr(desktop_control, "_require_enabled",
                        lambda: (_ for _ in ()).throw(RuntimeError("Operator disabled")))
    try:
        desktop_control.list_windows()
    except RuntimeError as exc:
        assert "disabled" in str(exc)
    else:
        raise AssertionError("Window listing must require the enabled operator")


def test_focus_window_accepts_only_a_currently_listed_window(monkeypatch):
    monkeypatch.setattr(desktop_control, "_require_enabled", lambda: None)
    monkeypatch.setattr(desktop_control, "_visible_windows",
                        lambda: [{"id": "1234", "title": "Project Editor"}])
    try:
        desktop_control.focus_window("9999")
    except ValueError as exc:
        assert "no longer visible" in str(exc)
    else:
        raise AssertionError("A stale or unlisted window handle must not be focused")
    try:
        desktop_control.focus_window("not-a-window")
    except ValueError as exc:
        assert "valid visible-window ID" in str(exc)
    else:
        raise AssertionError("Window handles must be numeric")


def test_secure_website_opens_public_https_in_default_browser(monkeypatch):
    import webbrowser
    opened = []
    monkeypatch.setattr(desktop_control, "_require_enabled", lambda: None)
    monkeypatch.setattr(desktop_control, "_ensure_active", lambda: None)
    monkeypatch.setattr(webbrowser, "open_new_tab", lambda url: opened.append(url) or True)
    result = desktop_control.open_secure_website("https://example.com/projects")
    assert result["ok"] is True
    assert result["host"] == "example.com"
    assert opened == ["https://example.com/projects"]


def test_secure_website_blocks_insecure_private_and_credential_urls(monkeypatch):
    monkeypatch.setattr(desktop_control, "_require_enabled", lambda: None)
    blocked = [
        "http://example.com",
        "https://user:pass@example.com",
        "https://localhost",
        "https://127.0.0.1",
        "https://192.168.1.10",
        "https://100.64.0.1",
        "javascript:alert(1)",
    ]
    for url in blocked:
        try:
            desktop_control.open_secure_website(url)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Unsafe URL was accepted: {url}")
