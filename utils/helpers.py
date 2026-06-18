"""
通用辅助工具
提供坐标处理、时间格式化、随机偏移等常用函数。
"""
import random
import time
from typing import Tuple


def get_screen_resolution() -> Tuple[int, int]:
    """获取当前屏幕分辨率，返回 (width, height)"""
    try:
        import ctypes
        user32 = ctypes.windll.user32
        user32.SetProcessDPIAware()
        width = user32.GetSystemMetrics(0)
        height = user32.GetSystemMetrics(1)
        return width, height
    except Exception:
        # 降级：使用 pyautogui
        try:
            import pyautogui
            return pyautogui.size()
        except Exception:
            return 1920, 1080


def random_offset(x: int, y: int, offset_range: int = 5) -> Tuple[int, int]:
    """在坐标周围添加随机偏移，模拟真人操作"""
    if offset_range <= 0:
        return x, y
    dx = random.randint(-offset_range, offset_range)
    dy = random.randint(-offset_range, offset_range)
    return x + dx, y + dy


def clamp(value: float, min_val: float, max_val: float) -> float:
    """将值限制在 [min_val, max_val] 范围内"""
    return max(min_val, min(max_val, value))


def format_duration(seconds: float) -> str:
    """将秒数格式化为可读字符串"""
    if seconds < 1:
        return f"{seconds * 1000:.0f}ms"
    elif seconds < 60:
        return f"{seconds:.1f}s"
    else:
        m = int(seconds // 60)
        s = seconds % 60
        return f"{m}m{s:.0f}s"


def format_timestamp() -> str:
    """获取当前时间戳字符串，用于日志和文件名"""
    return time.strftime("%Y-%m-%d %H:%M:%S")


def sleep_interruptible(duration: float, check_interval: float = 0.05,
                        stop_fn=None) -> bool:
    """
    可中断的睡眠。
    每隔 check_interval 秒检查 stop_fn()，若返回 True 则提前退出。
    返回 True 表示正常完成，False 表示被中断。
    """
    end_time = time.time() + duration
    while time.time() < end_time:
        if stop_fn and stop_fn():
            return False
        remaining = end_time - time.time()
        time.sleep(min(check_interval, remaining))
    return True


def parse_key_combo(combo_str: str) -> Tuple[list, str]:
    """
    解析组合键字符串，如 'Ctrl+C'。
    返回 (modifiers_list, main_key)。
    """
    parts = [p.strip() for p in combo_str.split("+")]
    if len(parts) == 1:
        return [], parts[0]
    return parts[:-1], parts[-1]


def px_to_ratio(x: int, y: int, screen_w: int, screen_h: int) -> Tuple[float, float]:
    """将绝对像素坐标转换为比例坐标"""
    return x / screen_w, y / screen_h


def ratio_to_px(rx: float, ry: float, screen_w: int, screen_h: int) -> Tuple[int, int]:
    """将比例坐标转换为绝对像素坐标"""
    return int(rx * screen_w), int(ry * screen_h)


def get_mouse_position() -> Tuple[int, int]:
    """获取当前鼠标坐标"""
    try:
        import pyautogui
        return pyautogui.position()
    except Exception:
        try:
            import ctypes
            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
            pt = POINT()
            ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
            return pt.x, pt.y
        except Exception:
            return 0, 0
