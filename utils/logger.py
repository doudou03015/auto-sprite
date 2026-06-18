"""
日志模块
提供统一的日志记录功能，支持文件输出和UI回调。
"""
import logging
import os
from datetime import datetime
from typing import Optional, Callable, List


class UILogHandler(logging.Handler):
    """自定义日志处理器，将日志消息传递到UI回调函数"""

    def __init__(self):
        super().__init__()
        self._callbacks: List[Callable[[str, str], None]] = []

    def emit(self, record: logging.LogRecord) -> None:
        msg = self.format(record)
        for callback in list(self._callbacks):
            try:
                callback(record.levelname, msg)
            except Exception:
                pass

    def add_callback(self, callback: Callable[[str, str], None]) -> None:
        if callback not in self._callbacks:
            self._callbacks.append(callback)

    def remove_callback(self, callback: Callable[[str, str], None]) -> None:
        if callback in self._callbacks:
            self._callbacks.remove(callback)


# 模块级单例
_logger_instance: Optional[logging.Logger] = None
_ui_handler: Optional[UILogHandler] = None


def setup_logger(log_dir: str = "logs") -> logging.Logger:
    """初始化应用日志器"""
    global _logger_instance, _ui_handler

    logger = logging.getLogger("精灵")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    # 避免重复添加处理器
    if logger.handlers:
        _logger_instance = logger
        return logger

    # 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)

    # UI处理器（回调模式）
    _ui_handler = UILogHandler()
    _ui_handler.setLevel(logging.DEBUG)

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S"
    )
    console_handler.setFormatter(formatter)
    _ui_handler.setFormatter(formatter)

    logger.addHandler(console_handler)
    logger.addHandler(_ui_handler)

    try:
        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, f"{datetime.now().strftime('%Y%m%d')}.log")
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError as e:
        logger.warning(f"日志文件不可写，已切换为控制台/UI日志: {e}")

    _logger_instance = logger
    return logger


def get_logger() -> logging.Logger:
    """获取应用日志器，若未初始化则自动初始化"""
    global _logger_instance
    if _logger_instance is None:
        _logger_instance = setup_logger()
    return _logger_instance


def get_ui_handler() -> Optional[UILogHandler]:
    """获取UI日志处理器"""
    return _ui_handler


def add_log_callback(callback: Callable[[str, str], None]) -> None:
    """注册日志回调（用于UI实时显示）"""
    # 确保logger已初始化
    get_logger()
    if _ui_handler:
        _ui_handler.add_callback(callback)


def remove_log_callback(callback: Callable[[str, str], None]) -> None:
    """注销日志回调"""
    if _ui_handler:
        _ui_handler.remove_callback(callback)
