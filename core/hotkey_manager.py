"""
全局热键管理模块
使用 keyboard 库注册全局热键（即使应用不在前台也可触发）。
若 keyboard 未安装，降级提示。
"""
import threading
from typing import Dict, Callable, Optional
from utils.logger import get_logger

try:
    import keyboard
    KEYBOARD_AVAILABLE = True
except ImportError:
    KEYBOARD_AVAILABLE = False


class HotkeyManager:
    """
    全局热键管理器。
    支持注册、注销、动态修改热键。
    """

    def __init__(self):
        self._logger = get_logger()
        self._hotkeys: Dict[str, dict] = {}   # {hotkey_str: {name, callback, hook_id}}
        self._lock = threading.Lock()

        if not KEYBOARD_AVAILABLE:
            self._logger.warning(
                "keyboard 库未安装，全局热键功能不可用。"
                "请运行: pip install keyboard"
            )

    def register(self, hotkey: str, callback: Callable, name: str = "") -> bool:
        """
        注册全局热键。
        hotkey: 热键字符串，如 'F5', 'ctrl+alt+s'。
        callback: 触发时的回调（在后台线程调用）。
        name: 热键名称（用于日志和管理）。
        返回是否注册成功。
        """
        if not KEYBOARD_AVAILABLE:
            return False

        hotkey = hotkey.lower().strip()
        if not hotkey:
            return False

        with self._lock:
            # 先注销旧的
            self._unregister_internal(hotkey)
            try:
                hook_id = keyboard.add_hotkey(hotkey, callback, suppress=False)
                self._hotkeys[hotkey] = {
                    "name":     name or hotkey,
                    "callback": callback,
                    "hook_id":  hook_id,
                }
                self._logger.info(f"热键已注册: {hotkey} [{name}]")
                return True
            except Exception as e:
                self._logger.error(f"注册热键失败 [{hotkey}]: {e}")
                return False

    def unregister(self, hotkey: str) -> bool:
        """注销指定热键"""
        if not KEYBOARD_AVAILABLE:
            return False
        hotkey = hotkey.lower().strip()
        with self._lock:
            return self._unregister_internal(hotkey)

    def _unregister_internal(self, hotkey: str) -> bool:
        if hotkey not in self._hotkeys:
            return False
        try:
            keyboard.remove_hotkey(self._hotkeys[hotkey]["hook_id"])
            del self._hotkeys[hotkey]
            return True
        except Exception as e:
            self._logger.warning(f"注销热键失败 [{hotkey}]: {e}")
            if hotkey in self._hotkeys:
                del self._hotkeys[hotkey]
            return False

    def unregister_all(self) -> None:
        """注销所有热键"""
        if not KEYBOARD_AVAILABLE:
            return
        with self._lock:
            for hotkey in list(self._hotkeys.keys()):
                self._unregister_internal(hotkey)
        self._logger.info("所有热键已注销")

    def update(self, hotkey_map: Dict[str, tuple]) -> None:
        """
        批量更新热键。
        hotkey_map: {hotkey_str: (callback, name)}
        """
        self.unregister_all()
        for hotkey, (callback, name) in hotkey_map.items():
            if hotkey and callback:
                self.register(hotkey, callback, name)

    def list_hotkeys(self) -> Dict[str, str]:
        """返回当前所有热键的 {hotkey: name} 映射"""
        with self._lock:
            return {k: v["name"] for k, v in self._hotkeys.items()}

    def is_available(self) -> bool:
        return KEYBOARD_AVAILABLE
