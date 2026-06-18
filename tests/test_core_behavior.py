import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.action_base import ActionType
from core.action_executor import ActionExecutor
from core.script_manager import Script


class FakePyAutoGUI:
    def __init__(self):
        self.calls = []

    def moveTo(self, *args, **kwargs):
        self.calls.append(("moveTo", args, kwargs))

    def dragTo(self, *args, **kwargs):
        self.calls.append(("dragTo", args, kwargs))

    def click(self, *args, **kwargs):
        self.calls.append(("click", args, kwargs))

    def hotkey(self, *args, **kwargs):
        self.calls.append(("hotkey", args, kwargs))

    def write(self, *args, **kwargs):
        self.calls.append(("write", args, kwargs))


class FakeClipboard:
    def __init__(self):
        self.value = None

    def copy(self, value):
        self.value = value


def test_mouse_drag_uses_absolute_target(monkeypatch):
    import core.action_executor as action_executor

    fake = FakePyAutoGUI()
    monkeypatch.setattr(action_executor, "PYAUTOGUI_AVAILABLE", True)
    monkeypatch.setattr(action_executor, "pyautogui", fake, raising=False)

    executor = ActionExecutor()
    executor._mouse_drag({
        "x": 10,
        "y": 20,
        "end_x": 200,
        "end_y": 300,
        "duration": 0.25,
        "button": "left",
    })

    assert fake.calls[0] == ("moveTo", (10, 20), {})
    assert fake.calls[1] == (
        "dragTo",
        (200, 300),
        {"duration": 0.25, "button": "left"},
    )


def test_missing_pyautogui_fails(monkeypatch):
    import core.action_executor as action_executor

    monkeypatch.setattr(action_executor, "PYAUTOGUI_AVAILABLE", False)
    executor = ActionExecutor()

    with pytest.raises(RuntimeError, match="pyautogui"):
        executor._mouse_click({"x": 1, "y": 2}, "left")


def test_non_ascii_text_input_uses_clipboard(monkeypatch):
    import core.action_executor as action_executor

    fake_gui = FakePyAutoGUI()
    fake_clipboard = FakeClipboard()
    monkeypatch.setattr(action_executor, "PYAUTOGUI_AVAILABLE", True)
    monkeypatch.setattr(action_executor, "PYPERCLIP_AVAILABLE", True)
    monkeypatch.setattr(action_executor, "pyautogui", fake_gui, raising=False)
    monkeypatch.setattr(action_executor, "pyperclip", fake_clipboard, raising=False)

    executor = ActionExecutor()
    executor._text_input({"text": "你好", "interval": 0})

    assert fake_clipboard.value == "你好"
    assert fake_gui.calls == [("hotkey", ("ctrl", "v"), {})]


def test_global_settings_support_random_offset_range():
    executor = ActionExecutor()
    executor.set_global_settings({
        "random_offset": True,
        "random_offset_range": 11,
        "retry_count": 4,
        "ocr_language": "chi_sim+eng",
        "tesseract_path": "C:/Tesseract/tesseract.exe",
    })

    assert executor.random_offset_enabled is True
    assert executor.random_offset_range == 11
    assert executor.retry_count == 4
    assert executor.ocr_language == "chi_sim+eng"
    assert executor.tesseract_path == "C:/Tesseract/tesseract.exe"


def test_script_settings_migrate_old_offset_range():
    script = Script.from_dict({
        "global_settings": {
            "click_interval": 0.2,
            "random_offset": True,
            "offset_range": 9,
            "on_error": "ignore",
            "retry_count": 2,
        },
        "actions": [
            {
                "action_type": ActionType.DELAY,
                "params": {"duration": 1.0},
            }
        ],
    })

    assert script.global_settings["random_offset_range"] == 9
    assert "offset_range" not in script.global_settings
    assert script.actions[0].action_type == ActionType.DELAY
