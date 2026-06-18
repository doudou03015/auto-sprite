"""
动作录制模块
使用 pynput 监听鼠标和键盘事件，将录制结果转为 Action 列表。
"""
import time
import threading
from typing import List, Callable, Optional
from utils.logger import get_logger
from core.action_base import Action, ActionType, make_action

# 尝试导入 pynput
try:
    from pynput import mouse as pynput_mouse
    from pynput import keyboard as pynput_keyboard
    PYNPUT_AVAILABLE = True
except ImportError:
    PYNPUT_AVAILABLE = False


class RecordedEvent:
    """单个录制事件的原始数据"""
    def __init__(self, event_type: str, data: dict, timestamp: float):
        self.event_type = event_type
        self.data       = data
        self.timestamp  = timestamp


class ActionRecorder:
    """
    动作录制器。
    录制完成后调用 to_actions() 转换为可执行的 Action 列表。
    """

    def __init__(self):
        self._logger          = get_logger()
        self._events: List[RecordedEvent] = []
        self._is_recording    = False
        self._start_time      = 0.0
        self._mouse_listener  = None
        self._keyboard_listener = None

        # 录制选项
        self.record_mouse    = True
        self.record_keyboard = True
        self.record_move     = False   # 是否录制鼠标移动（会产生大量事件）
        self.min_move_interval = 0.05  # 移动事件最小间隔（秒）
        self.include_delays  = True    # 是否将事件间隔转为 Delay 动作

        # 回调（UI 更新用）
        self._on_event: Optional[Callable] = None

        # 用于过滤快速移动事件
        self._last_move_time  = 0.0

        # 热键相关（避免录制停止热键本身）
        self._ignore_keys = set()

        if not PYNPUT_AVAILABLE:
            self._logger.warning(
                "pynput 未安装，录制功能不可用。"
                "请运行: pip install pynput"
            )

    def set_event_callback(self, callback: Callable) -> None:
        """设置事件录制回调（每录制一个事件时触发）"""
        self._on_event = callback

    def set_ignore_keys(self, keys: set) -> None:
        """设置要忽略的按键（如停止录制的热键）"""
        self._ignore_keys = keys

    def start(self) -> bool:
        """开始录制，返回是否成功启动"""
        if not PYNPUT_AVAILABLE:
            self._logger.error("pynput 未安装，无法录制")
            return False
        if self._is_recording:
            self._logger.warning("录制已在进行中")
            return False

        self._events.clear()
        self._is_recording = True
        self._start_time   = time.time()
        self._last_move_time = 0.0

        # 启动鼠标监听
        if self.record_mouse:
            self._mouse_listener = pynput_mouse.Listener(
                on_move=self._on_mouse_move,
                on_click=self._on_mouse_click,
                on_scroll=self._on_mouse_scroll,
            )
            self._mouse_listener.start()

        # 启动键盘监听
        if self.record_keyboard:
            self._keyboard_listener = pynput_keyboard.Listener(
                on_press=self._on_key_press,
                on_release=self._on_key_release,
            )
            self._keyboard_listener.start()

        self._logger.info("录制已开始")
        return True

    def stop(self) -> List[Action]:
        """停止录制，返回转换后的 Action 列表"""
        if not self._is_recording:
            return []

        self._is_recording = False

        if self._mouse_listener:
            self._mouse_listener.stop()
            self._mouse_listener = None
        if self._keyboard_listener:
            self._keyboard_listener.stop()
            self._keyboard_listener = None

        self._logger.info(f"录制已停止，共录制 {len(self._events)} 个事件")
        actions = self.to_actions()
        self._logger.info(f"转换为 {len(actions)} 个动作步骤")
        return actions

    def is_recording(self) -> bool:
        return self._is_recording

    def get_event_count(self) -> int:
        return len(self._events)

    # ------------------------------------------------------------------ #
    # pynput 事件处理
    # ------------------------------------------------------------------ #

    def _record(self, event_type: str, data: dict):
        ts = time.time() - self._start_time
        event = RecordedEvent(event_type, data, ts)
        self._events.append(event)
        if self._on_event:
            try:
                self._on_event(event)
            except Exception:
                pass

    def _on_mouse_move(self, x: int, y: int):
        if not self.record_move:
            return
        now = time.time()
        if now - self._last_move_time < self.min_move_interval:
            return
        self._last_move_time = now
        self._record("mouse_move", {"x": x, "y": y})

    def _on_mouse_click(self, x: int, y: int, button, pressed: bool):
        btn_name = button.name if hasattr(button, "name") else str(button)
        event_type = "mouse_press" if pressed else "mouse_release"
        # 简化：将按下+松开合并为点击（需后处理）
        self._record(event_type, {
            "x": x, "y": y, "button": btn_name
        })

    def _on_mouse_scroll(self, x: int, y: int, dx: int, dy: int):
        self._record("mouse_scroll", {
            "x": x, "y": y,
            "direction": "up" if dy > 0 else "down",
            "clicks": abs(dy),
        })

    def _on_key_press(self, key):
        key_str = self._key_to_str(key)
        if key_str in self._ignore_keys:
            return
        self._record("key_press", {"key": key_str})

    def _on_key_release(self, key):
        # 暂不录制按键释放（避免产生冗余步骤）
        pass

    @staticmethod
    def _key_to_str(key) -> str:
        """将 pynput key 对象转换为字符串"""
        try:
            from pynput.keyboard import Key
            if hasattr(key, "char") and key.char:
                return key.char
            if hasattr(key, "name"):
                return key.name
            return str(key).replace("Key.", "")
        except Exception:
            return str(key)

    # ------------------------------------------------------------------ #
    # 事件转 Action
    # ------------------------------------------------------------------ #

    def to_actions(self) -> List[Action]:
        """将录制的原始事件转换为 Action 列表"""
        actions: List[Action] = []
        prev_ts = 0.0

        # 合并鼠标按下/松开为点击事件
        events = self._merge_clicks(self._events)

        for event in events:
            # 添加延时步骤
            if self.include_delays and event.timestamp > 0:
                gap = event.timestamp - prev_ts
                if gap >= 0.05:  # 忽略 50ms 以下的微小间隔
                    delay_action = make_action(ActionType.DELAY, duration=round(gap, 3))
                    actions.append(delay_action)

            prev_ts = event.timestamp

            # 转换事件为动作
            action = self._event_to_action(event)
            if action:
                actions.append(action)

        return actions

    def _merge_clicks(self, events: List[RecordedEvent]) -> List[RecordedEvent]:
        """将 mouse_press + mouse_release 合并为单次点击"""
        merged = []
        i = 0
        while i < len(events):
            e = events[i]
            if e.event_type == "mouse_press":
                # 尝试找对应的 mouse_release
                if (i + 1 < len(events) and
                        events[i + 1].event_type == "mouse_release" and
                        events[i + 1].data.get("button") == e.data.get("button") and
                        events[i + 1].timestamp - e.timestamp < 0.5):
                    # 合并为点击
                    button = e.data.get("button", "left")
                    if button == "left":
                        merged.append(RecordedEvent(
                            "mouse_click_left",
                            {"x": e.data["x"], "y": e.data["y"], "clicks": 1},
                            e.timestamp
                        ))
                    elif button == "right":
                        merged.append(RecordedEvent(
                            "mouse_click_right",
                            {"x": e.data["x"], "y": e.data["y"]},
                            e.timestamp
                        ))
                    i += 2
                    continue
            merged.append(e)
            i += 1
        return merged

    def _event_to_action(self, event: RecordedEvent) -> Optional[Action]:
        """将单个事件转换为 Action"""
        t = event.event_type
        d = event.data

        if t == "mouse_move":
            return make_action(ActionType.MOUSE_MOVE, x=d["x"], y=d["y"])
        elif t == "mouse_click_left":
            return make_action(ActionType.MOUSE_CLICK_LEFT,
                               x=d["x"], y=d["y"], clicks=d.get("clicks", 1))
        elif t == "mouse_click_right":
            return make_action(ActionType.MOUSE_CLICK_RIGHT, x=d["x"], y=d["y"])
        elif t == "mouse_scroll":
            return make_action(ActionType.MOUSE_SCROLL,
                               x=d["x"], y=d["y"],
                               direction=d.get("direction", "up"),
                               clicks=d.get("clicks", 1))
        elif t == "key_press":
            key = d.get("key", "")
            if not key:
                return None
            return make_action(ActionType.KEY_PRESS, key=key)

        return None
