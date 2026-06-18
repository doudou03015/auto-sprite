"""
窗口控制模块（仅 Windows）
依赖 pywin32，若未安装则降级提示。
提供窗口查找、激活、切换、等待等功能。
"""
import time
from typing import Optional, Tuple, List
from utils.logger import get_logger

# 尝试导入 pywin32
try:
    import win32gui
    import win32con
    import win32process
    WIN32_AVAILABLE = True
except ImportError:
    WIN32_AVAILABLE = False


class WindowManager:
    """Windows 窗口控制器"""

    def __init__(self):
        self._logger = get_logger()
        if not WIN32_AVAILABLE:
            self._logger.warning(
                "pywin32 未安装，窗口控制功能不可用。"
                "请运行: pip install pywin32"
            )

    def _check_available(self) -> bool:
        if not WIN32_AVAILABLE:
            self._logger.error("pywin32 未安装，无法执行窗口操作")
            return False
        return True

    # ------------------------------------------------------------------ #
    # 查找窗口
    # ------------------------------------------------------------------ #

    def find_window(self, title: str, exact: bool = False) -> Optional[int]:
        """
        根据标题查找窗口句柄。
        exact=False 时使用模糊匹配（包含匹配）。
        返回窗口句柄 hwnd，未找到返回 None。
        """
        if not self._check_available():
            return None
        try:
            if exact:
                hwnd = win32gui.FindWindow(None, title)
                return hwnd if hwnd else None
            else:
                found = []

                def enum_callback(hwnd, _):
                    if win32gui.IsWindowVisible(hwnd):
                        wt = win32gui.GetWindowText(hwnd)
                        if title.lower() in wt.lower():
                            found.append(hwnd)

                win32gui.EnumWindows(enum_callback, None)
                return found[0] if found else None
        except Exception as e:
            self._logger.error(f"查找窗口失败: {e}")
            return None

    def find_all_windows(self, title: str = "") -> List[Tuple[int, str]]:
        """
        列出所有可见窗口（或按标题过滤）。
        返回 [(hwnd, title), ...]。
        """
        if not self._check_available():
            return []
        results = []
        try:
            def enum_callback(hwnd, _):
                if win32gui.IsWindowVisible(hwnd):
                    wt = win32gui.GetWindowText(hwnd)
                    if wt and (not title or title.lower() in wt.lower()):
                        results.append((hwnd, wt))

            win32gui.EnumWindows(enum_callback, None)
        except Exception as e:
            self._logger.error(f"枚举窗口失败: {e}")
        return results

    # ------------------------------------------------------------------ #
    # 激活与切换
    # ------------------------------------------------------------------ #

    def activate_window(self, title: str, timeout: float = 5.0) -> bool:
        """
        激活指定标题的窗口（模糊匹配）。
        timeout: 等待出现的最大时间（秒）。
        返回是否成功激活。
        """
        if not self._check_available():
            return False
        deadline = time.time() + timeout
        while time.time() < deadline:
            hwnd = self.find_window(title)
            if hwnd:
                try:
                    # 若窗口最小化，先还原
                    if win32gui.IsIconic(hwnd):
                        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                    win32gui.SetForegroundWindow(hwnd)
                    self._logger.info(f"已激活窗口: {win32gui.GetWindowText(hwnd)}")
                    return True
                except Exception as e:
                    self._logger.warning(f"激活窗口失败: {e}")
                    return False
            time.sleep(0.2)
        self._logger.warning(f"超时未找到窗口: {title}")
        return False

    def switch_to_window(self, title: str, timeout: float = 5.0) -> bool:
        """切换到指定窗口（与 activate_window 相同，提供语义区分）"""
        return self.activate_window(title, timeout)

    def wait_for_window(self, title: str,
                        timeout: float = 10.0,
                        interval: float = 0.5) -> bool:
        """
        等待指定窗口出现。
        timeout: 最大等待时间（秒）。
        interval: 检查间隔（秒）。
        返回是否在超时前出现。
        """
        if not self._check_available():
            return False
        deadline = time.time() + timeout
        self._logger.info(f"等待窗口出现: {title}（超时{timeout}秒）")
        while time.time() < deadline:
            hwnd = self.find_window(title)
            if hwnd:
                self._logger.info(f"窗口已出现: {title}")
                return True
            time.sleep(interval)
        self._logger.warning(f"等待窗口超时: {title}")
        return False

    # ------------------------------------------------------------------ #
    # 窗口信息
    # ------------------------------------------------------------------ #

    def get_active_window_title(self) -> str:
        """获取当前激活窗口的标题"""
        if not WIN32_AVAILABLE:
            return ""
        try:
            hwnd = win32gui.GetForegroundWindow()
            return win32gui.GetWindowText(hwnd)
        except Exception:
            return ""

    def get_window_rect(self, title: str) -> Optional[Tuple[int, int, int, int]]:
        """
        获取窗口位置和大小。
        返回 (left, top, width, height)，未找到返回 None。
        """
        if not self._check_available():
            return None
        hwnd = self.find_window(title)
        if not hwnd:
            return None
        try:
            left, top, right, bottom = win32gui.GetWindowRect(hwnd)
            return left, top, right - left, bottom - top
        except Exception as e:
            self._logger.error(f"获取窗口位置失败: {e}")
            return None

    def get_window_client_origin(self, title: str) -> Tuple[int, int]:
        """
        获取窗口客户区左上角的屏幕坐标（用于窗口相对坐标模式）。
        """
        if not self._check_available():
            return (0, 0)
        hwnd = self.find_window(title)
        if not hwnd:
            return (0, 0)
        try:
            import ctypes
            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
            pt = POINT(0, 0)
            ctypes.windll.user32.ClientToScreen(hwnd, ctypes.byref(pt))
            return pt.x, pt.y
        except Exception:
            rect = self.get_window_rect(title)
            if rect:
                return rect[0], rect[1]
            return (0, 0)
