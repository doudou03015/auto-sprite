"""
图像识别模块
使用 OpenCV 模板匹配在屏幕或指定区域内查找模板图片。
依赖：opencv-python、mss、Pillow（均可选降级）。
"""
import os
import time
from datetime import datetime
from typing import Optional, Tuple
from utils.logger import get_logger
from utils.file_utils import get_writable_path

# 按需导入，缺失时降级
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

try:
    import mss
    MSS_AVAILABLE = True
except ImportError:
    MSS_AVAILABLE = False

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


class MatchResult:
    """模板匹配结果"""
    def __init__(self, found: bool, x: int = 0, y: int = 0,
                 score: float = 0.0, center_x: int = 0, center_y: int = 0):
        self.found    = found
        self.x        = x         # 匹配区域左上角 x
        self.y        = y         # 匹配区域左上角 y
        self.score    = score     # 相似度 (0.0~1.0)
        self.center_x = center_x  # 匹配中心 x
        self.center_y = center_y  # 匹配中心 y

    def __str__(self):
        if self.found:
            return (f"匹配成功: ({self.center_x},{self.center_y}) "
                    f"相似度={self.score:.3f}")
        return "未匹配"


class ImageMatcher:
    """屏幕图像匹配器"""

    def __init__(self):
        self._logger = get_logger()
        if not CV2_AVAILABLE:
            self._logger.warning(
                "opencv-python 未安装，图像识别功能不可用。"
                "请运行: pip install opencv-python"
            )
        if not CV2_AVAILABLE:
            self._logger.error("opencv-python 未安装，无法处理截图图像")
            return None
        if not MSS_AVAILABLE:
            self._logger.warning(
                "mss 未安装，截图功能不可用。"
                "请运行: pip install mss"
            )

    def capture_screen(self,
                       region: Optional[Tuple[int, int, int, int]] = None
                       ) -> Optional["np.ndarray"]:
        """
        截取屏幕（或指定区域）并返回 BGR numpy 数组。
        region: (x, y, width, height)，None 表示全屏。
        """
        if not MSS_AVAILABLE:
            self._logger.error("mss 未安装，无法截图")
            return None
        try:
            with mss.mss() as sct:
                if region:
                    x, y, w, h = region
                    monitor = {"left": x, "top": y, "width": w, "height": h}
                else:
                    monitor = sct.monitors[1]  # 主显示器
                screenshot = sct.grab(monitor)
                # mss 返回 BGRA，转为 BGR
                img = np.array(screenshot)
                return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        except Exception as e:
            self._logger.error(f"截图失败: {e}")
            return None

    def capture_to_file(self, save_path: str,
                        filename: str = "",
                        region: Optional[Tuple[int, int, int, int]] = None
                        ) -> Optional[str]:
        """截图并保存到文件，返回文件路径"""
        if not filename:
            filename = datetime.now().strftime("screenshot_%Y%m%d_%H%M%S.png")
        if not os.path.isabs(save_path):
            save_path = get_writable_path(save_path)
        os.makedirs(save_path, exist_ok=True)
        full_path = os.path.join(save_path, filename)
        img = self.capture_screen(region)
        if img is None:
            return None
        try:
            ext = os.path.splitext(full_path)[1] or ".png"
            ok, encoded = cv2.imencode(ext, img)
            if not ok:
                raise RuntimeError(f"无法编码截图格式: {ext}")
            encoded.tofile(full_path)
            self._logger.info(f"截图已保存: {full_path}")
            return full_path
        except Exception as e:
            self._logger.error(f"保存截图失败: {e}")
            return None

    def match_template(self,
                       template_path: str,
                       threshold: float = 0.8,
                       region: Optional[Tuple[int, int, int, int]] = None
                       ) -> MatchResult:
        """
        在屏幕（或 region）中搜索模板图片。
        threshold: 最低相似度 (0.0~1.0)。
        返回 MatchResult 实例。
        """
        if not CV2_AVAILABLE:
            self._logger.error("opencv-python 未安装，无法进行图像识别")
            return MatchResult(False)

        # 防御性检查：提前处理 None / 空路径，给出明确提示
        if not template_path:
            self._logger.error("模板图片路径为空，请在参数面板中选择图片文件")
            return MatchResult(False)

        if not os.path.exists(template_path):
            self._logger.error(f"模板图片不存在: {template_path}")
            return MatchResult(False)

        # 加载模板
        template = cv2.imread(template_path)
        if template is None:
            self._logger.error(f"无法读取模板图片: {template_path}")
            return MatchResult(False)

        # 截图
        screen = self.capture_screen(region)
        if screen is None:
            return MatchResult(False)

        # 模板匹配
        try:
            result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)

            th, tw = template.shape[:2]
            cx = max_loc[0] + tw // 2
            cy = max_loc[1] + th // 2

            # 若有区域偏移，转为全屏坐标
            offset_x = region[0] if region else 0
            offset_y = region[1] if region else 0

            if max_val >= threshold:
                r = MatchResult(
                    found=True,
                    x=max_loc[0] + offset_x,
                    y=max_loc[1] + offset_y,
                    score=float(max_val),
                    center_x=cx + offset_x,
                    center_y=cy + offset_y,
                )
                self._logger.info(f"图像匹配成功: {r}")
                return r
            else:
                self._logger.info(
                    f"图像匹配失败: 最高相似度={max_val:.3f} < 阈值={threshold}"
                )
                return MatchResult(False, score=float(max_val))
        except Exception as e:
            self._logger.error(f"模板匹配异常: {e}")
            return MatchResult(False)

    def get_pixel_color(self, x: int, y: int) -> Optional[Tuple[int, int, int]]:
        """
        获取屏幕上指定像素的 RGB 颜色。
        返回 (R, G, B) 或 None。
        """
        screen = self.capture_screen(region=(x, y, 1, 1))
        if screen is None:
            return None
        try:
            b, g, r = screen[0, 0]
            return int(r), int(g), int(b)
        except Exception:
            return None

    def color_matches(self,
                      x: int, y: int,
                      target_hex: str,
                      tolerance: int = 10) -> bool:
        """
        检查屏幕上 (x,y) 处的颜色是否与目标颜色匹配。
        target_hex: '#RRGGBB' 格式。
        tolerance: 每个通道的允许误差。
        """
        color = self.get_pixel_color(x, y)
        if color is None:
            return False
        try:
            th = target_hex.lstrip("#")
            tr, tg, tb = int(th[0:2], 16), int(th[2:4], 16), int(th[4:6], 16)
            r, g, b = color
            return (abs(r - tr) <= tolerance and
                    abs(g - tg) <= tolerance and
                    abs(b - tb) <= tolerance)
        except Exception as e:
            self._logger.error(f"颜色比对异常: {e}")
            return False
