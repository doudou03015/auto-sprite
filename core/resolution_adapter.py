"""
多分辨率适配模块
在不同分辨率之间自动缩放坐标，支持：
- 绝对坐标模式（不缩放）
- 比例坐标模式（基于录制分辨率按比例换算）
- 窗口内相对坐标模式（相对于目标窗口位置）
"""
from typing import Tuple, Optional
from utils.helpers import get_screen_resolution
from utils.logger import get_logger


class ResolutionAdapter:
    """坐标适配器"""

    MODE_ABSOLUTE = "absolute"    # 直接使用绝对坐标
    MODE_RATIO    = "ratio"       # 按比例缩放
    MODE_WINDOW   = "window"      # 相对于窗口坐标

    def __init__(self,
                 recorded_width: int = 1920,
                 recorded_height: int = 1080,
                 mode: str = "absolute"):
        self._logger = get_logger()
        self.recorded_width  = recorded_width
        self.recorded_height = recorded_height
        self.mode = mode
        # 窗口模式下的窗口左上角坐标
        self._window_origin: Tuple[int, int] = (0, 0)

    def set_mode(self, mode: str) -> None:
        """设置适配模式"""
        valid = {self.MODE_ABSOLUTE, self.MODE_RATIO, self.MODE_WINDOW}
        if mode not in valid:
            self._logger.warning(f"未知适配模式: {mode}，使用 absolute")
            mode = self.MODE_ABSOLUTE
        self.mode = mode

    def set_recorded_resolution(self, width: int, height: int) -> None:
        """设置录制时的分辨率"""
        self.recorded_width  = width
        self.recorded_height = height

    def set_window_origin(self, x: int, y: int) -> None:
        """设置窗口左上角坐标（窗口模式使用）"""
        self._window_origin = (x, y)

    def adapt(self, x: int, y: int) -> Tuple[int, int]:
        """
        将录制时的坐标转换为当前环境的坐标。
        返回适配后的 (x, y)。
        """
        if self.mode == self.MODE_ABSOLUTE:
            return x, y

        current_w, current_h = get_screen_resolution()

        if self.mode == self.MODE_RATIO:
            if self.recorded_width <= 0 or self.recorded_height <= 0:
                return x, y
            new_x = int(x * current_w / self.recorded_width)
            new_y = int(y * current_h / self.recorded_height)
            return new_x, new_y

        if self.mode == self.MODE_WINDOW:
            ox, oy = self._window_origin
            return x + ox, y + oy

        return x, y

    def adapt_region(self, rx: int, ry: int, rw: int, rh: int
                     ) -> Tuple[int, int, int, int]:
        """适配矩形区域坐标"""
        x1, y1 = self.adapt(rx, ry)
        x2, y2 = self.adapt(rx + rw, ry + rh)
        return x1, y1, x2 - x1, y2 - y1

    def to_ratio(self, x: int, y: int) -> Tuple[float, float]:
        """将绝对坐标转换为相对于录制分辨率的比例"""
        if self.recorded_width <= 0 or self.recorded_height <= 0:
            return 0.0, 0.0
        return x / self.recorded_width, y / self.recorded_height

    def from_ratio(self, rx: float, ry: float) -> Tuple[int, int]:
        """将比例坐标转换为当前分辨率下的绝对坐标"""
        current_w, current_h = get_screen_resolution()
        return int(rx * current_w), int(ry * current_h)

    def get_scale_factor(self) -> Tuple[float, float]:
        """获取当前分辨率相对于录制分辨率的缩放比例"""
        current_w, current_h = get_screen_resolution()
        if self.recorded_width <= 0 or self.recorded_height <= 0:
            return 1.0, 1.0
        return current_w / self.recorded_width, current_h / self.recorded_height
