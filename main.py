"""
精灵 - 桌面自动化工具
程序入口。初始化 Qt 应用，设置样式，加载配置，启动主窗口。
"""
import sys
import os

# 确保从项目根目录执行时各模块可以正确导入
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QIcon

from utils.file_utils import get_resource_path, get_writable_path, read_json, write_json, ensure_dir, deep_merge

# 默认配置（用于首次运行时自动生成）
DEFAULT_CONFIG = {
    "version": "1.0.0",
    "hotkeys": {
        "start": "F5",
        "pause": "F6",
        "stop": "F7",
        "record_start": "F8",
        "record_stop": "F9"
    },
    "defaults": {
        "click_interval": 0.1,
        "image_threshold": 0.8,
        "ocr_language": "chi_sim+eng",
        "retry_count": 3,
        "random_offset": False,
        "random_offset_range": 5,
        "on_error": "stop"
    },
    "log": {
        "path": "logs",
        "level": "DEBUG",
        "max_lines": 2000
    },
    "tesseract": {
        "path": r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    },
    "resolution": {
        "mode": "absolute",
        "base_width": 1920,
        "base_height": 1080
    },
    "recent_scripts": [],
    "last_script": "",
    "remember_last": True,
    "window": {
        "width": 1280,
        "height": 800
    }
}

# 深色主题样式表
DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0F0F23;
    color: #DDEEFF;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 10pt;
}
QPushButton {
    background-color: #1E2D50;
    color: #AACCFF;
    border: 1px solid #2A3F6F;
    border-radius: 4px;
    padding: 4px 12px;
    min-height: 22px;
}
QPushButton:hover {
    background-color: #2A3D70;
    border-color: #4466AA;
}
QPushButton:pressed {
    background-color: #1A2D60;
}
QPushButton:disabled {
    background-color: #151525;
    color: #445566;
    border-color: #222233;
}
QLineEdit, QSpinBox, QDoubleSpinBox, QTextEdit, QComboBox {
    background-color: #141428;
    color: #DDEEFF;
    border: 1px solid #2A2A4E;
    border-radius: 4px;
    padding: 3px 6px;
    selection-background-color: #3A3A7E;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border-color: #4466AA;
}
QComboBox::drop-down {
    border: none;
    background: #1A1A3E;
}
QComboBox QAbstractItemView {
    background: #1A1A3E;
    color: #DDEEFF;
    selection-background-color: #3A3A6E;
    border: 1px solid #333355;
}
QGroupBox {
    border: 1px solid #2A2A4E;
    border-radius: 6px;
    margin-top: 8px;
    padding-top: 6px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 8px;
    color: #88AACC;
}
QSplitter::handle {
    background: #1A1A3E;
    width: 4px;
    height: 4px;
}
QSplitter::handle:hover {
    background: #3A3A6E;
}
QScrollBar:vertical {
    background: #0F0F23;
    width: 10px;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #2A2A5E;
    border-radius: 5px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover {
    background: #3A3A7E;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QTabWidget::pane {
    border: 1px solid #2A2A4E;
    border-radius: 4px;
}
QTabBar::tab {
    background: #141428;
    color: #8899BB;
    padding: 6px 14px;
    border: 1px solid #2A2A4E;
    border-bottom: none;
    border-radius: 4px 4px 0 0;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background: #1E2D50;
    color: #DDEEFF;
}
QTabBar::tab:hover {
    background: #1A2040;
    color: #CCDDFF;
}
QCheckBox {
    spacing: 6px;
}
QCheckBox::indicator {
    width: 14px;
    height: 14px;
    border: 1px solid #3A3A5E;
    border-radius: 3px;
    background: #141428;
}
QCheckBox::indicator:checked {
    background: #3A5EA0;
    border-color: #5577CC;
}
QDialog {
    background-color: #0F0F23;
}
QMessageBox {
    background-color: #0F0F23;
}
QLabel {
    color: #DDEEFF;
}
"""


def init_config(config_path: str) -> dict:
    """初始化配置文件，若不存在则写入默认值，否则与默认值合并"""
    existing = read_json(config_path, {})
    merged = deep_merge(DEFAULT_CONFIG, existing)
    write_json(config_path, merged)
    return merged


def main():
    # 高 DPI 支持
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("精灵")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("AutoSprite")
    icon_path = get_resource_path("logo.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    # 设置全局字体
    font = QFont("Microsoft YaHei UI", 10)
    app.setFont(font)

    # 应用深色主题
    app.setStyleSheet(DARK_STYLESHEET)

    # 确保必要目录存在
    for d in ["logs", "scripts", "config", "assets", "screenshots"]:
        ensure_dir(get_writable_path(d))

    # 初始化配置
    config_path = get_writable_path("config/app_config.json")
    init_config(config_path)

    # 创建并显示主窗口
    from ui.main_window import MainWindow
    window = MainWindow(config_path=config_path)
    window.showMaximized()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
