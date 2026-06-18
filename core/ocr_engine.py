"""
OCR 识别模块
使用 pytesseract + Tesseract-OCR 进行屏幕文字识别。
若未安装，降级提示并提供空实现。
"""
import os
from typing import Optional, Tuple
from utils.logger import get_logger

# 尝试导入 pytesseract
try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

# 图像处理（Pillow / OpenCV）
try:
    from PIL import Image, ImageFilter, ImageEnhance
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False


class OCREngine:
    """OCR 识别引擎"""

    def __init__(self, tesseract_path: str = "", language: str = "chi_sim+eng"):
        self._logger = get_logger()
        self.language = language
        self._available = False

        if not TESSERACT_AVAILABLE:
            self._logger.warning(
                "pytesseract 未安装。请运行: pip install pytesseract\n"
                "同时需要安装 Tesseract-OCR: https://github.com/UB-Mannheim/tesseract/wiki"
            )
            return

        # 设置 tesseract 可执行文件路径
        if tesseract_path and os.path.exists(tesseract_path):
            pytesseract.pytesseract.tesseract_cmd = tesseract_path
            self._available = True
        else:
            # 尝试默认路径
            defaults = [
                r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
                "tesseract",  # PATH 中
            ]
            for path in defaults:
                if path == "tesseract" or os.path.exists(path):
                    pytesseract.pytesseract.tesseract_cmd = path
                    self._available = True
                    break

        if not self._available:
            self._logger.warning(
                "未找到 Tesseract-OCR 可执行文件。\n"
                "请在设置中配置 Tesseract 路径，或安装后重启。\n"
                "下载: https://github.com/UB-Mannheim/tesseract/wiki"
            )

    def set_tesseract_path(self, path: str) -> bool:
        """动态设置 tesseract 路径"""
        if not TESSERACT_AVAILABLE:
            return False
        if os.path.exists(path):
            pytesseract.pytesseract.tesseract_cmd = path
            self._available = True
            self._logger.info(f"Tesseract 路径已设置: {path}")
            return True
        self._logger.error(f"Tesseract 路径不存在: {path}")
        return False

    def is_available(self) -> bool:
        """返回 OCR 是否可用"""
        return self._available

    def _preprocess(self, image) -> "Image.Image":
        """
        图像预处理：灰度化 → 二值化，提高 OCR 准确率。
        image: PIL Image 或 numpy array。
        """
        if CV2_AVAILABLE and isinstance(image, np.ndarray):
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            return Image.fromarray(binary)
        if PIL_AVAILABLE:
            if not isinstance(image, Image.Image):
                image = Image.fromarray(image)
            gray = image.convert("L")
            return gray.point(lambda x: 0 if x < 128 else 255, "1")
        return image

    def recognize_region(self,
                          region: Optional[Tuple[int, int, int, int]] = None,
                          language: str = "",
                          preprocess: bool = True) -> str:
        """
        对屏幕区域进行 OCR 识别，返回识别到的文字。
        region: (x, y, w, h)，None 表示全屏。
        language: OCR 语言，为空则使用初始化时设置的语言。
        preprocess: 是否进行图像预处理。
        """
        if not self._available:
            self._logger.error("OCR 不可用，请先配置 Tesseract 路径")
            return ""

        lang = language or self.language
        image = self._capture_region(region)
        if image is None:
            return ""

        try:
            if preprocess:
                image = self._preprocess(image)
            text = pytesseract.image_to_string(image, lang=lang)
            result = text.strip()
            self._logger.info(f"OCR识别结果: {result[:100]}{'...' if len(result) > 100 else ''}")
            return result
        except Exception as e:
            self._logger.error(f"OCR识别失败: {e}")
            return ""

    def contains_text(self,
                      target: str,
                      region: Optional[Tuple[int, int, int, int]] = None,
                      language: str = "",
                      preprocess: bool = True) -> bool:
        """
        检查屏幕区域的 OCR 结果是否包含目标文字。
        """
        if not target:
            self._logger.warning("OCR 目标文字为空，已跳过匹配")
            return False
        text = self.recognize_region(region, language, preprocess)
        found = target in text
        if found:
            self._logger.info(f"OCR找到目标文字: '{target}'")
        else:
            self._logger.info(f"OCR未找到目标文字: '{target}'（识别内容: {text[:50]}）")
        return found

    def _capture_region(self, region=None):
        """截取区域并返回 PIL Image"""
        try:
            import mss
            with mss.mss() as sct:
                if region:
                    x, y, w, h = region
                    monitor = {"left": x, "top": y, "width": w, "height": h}
                else:
                    monitor = sct.monitors[1]
                screenshot = sct.grab(monitor)
                if PIL_AVAILABLE:
                    return Image.frombytes("RGB", screenshot.size, screenshot.rgb)
                if CV2_AVAILABLE:
                    img = np.array(screenshot)
                    return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        except ImportError:
            self._logger.error("mss 未安装，无法截图用于OCR")
        except Exception as e:
            self._logger.error(f"OCR截图失败: {e}")
        return None
