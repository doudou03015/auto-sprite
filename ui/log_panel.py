"""
日志面板组件
实时展示运行日志，支持颜色分级、自动滚动、清空、最大行数限制。
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton, QLabel, QComboBox
)
from PySide6.QtCore import Qt, QMetaObject, Q_ARG, Slot
from PySide6.QtGui import QTextCursor, QColor, QFont

from utils.logger import add_log_callback, remove_log_callback

# 各日志级别对应的颜色
LEVEL_COLORS = {
    "DEBUG":   "#888888",
    "INFO":    "#DDEEFF",
    "WARNING": "#FFD700",
    "ERROR":   "#FF6B6B",
}


class LogPanel(QWidget):
    """底部日志显示区域"""

    def __init__(self, max_lines: int = 2000, parent=None):
        super().__init__(parent)
        self._max_lines = max_lines
        self._paused    = False
        self._setup_ui()
        # 注册日志回调（可在非主线程被调用）
        add_log_callback(self._on_log_message)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # 顶部控制栏
        ctrl_layout = QHBoxLayout()
        lbl = QLabel("运行日志")
        lbl.setStyleSheet("font-weight:bold; color:#AACCFF;")
        ctrl_layout.addWidget(lbl)
        ctrl_layout.addStretch()

        # 日志级别过滤
        self._level_filter = QComboBox()
        self._level_filter.addItems(["全部", "INFO", "WARNING", "ERROR"])
        self._level_filter.setMaximumWidth(100)
        ctrl_layout.addWidget(QLabel("级别:"))
        ctrl_layout.addWidget(self._level_filter)

        # 暂停/继续按钮
        self._pause_btn = QPushButton("暂停")
        self._pause_btn.setMaximumWidth(60)
        self._pause_btn.clicked.connect(self._toggle_pause)
        ctrl_layout.addWidget(self._pause_btn)

        # 清空按钮
        clear_btn = QPushButton("清空")
        clear_btn.setMaximumWidth(60)
        clear_btn.clicked.connect(self.clear)
        ctrl_layout.addWidget(clear_btn)

        layout.addLayout(ctrl_layout)

        # 日志文本区域
        self._text_edit = QTextEdit()
        self._text_edit.setReadOnly(True)
        self._text_edit.setFont(QFont("Consolas", 9))
        self._text_edit.setStyleSheet("""
            QTextEdit {
                background-color: #1A1A2E;
                color: #DDEEFF;
                border: 1px solid #333355;
                border-radius: 4px;
            }
        """)
        self._text_edit.document().setMaximumBlockCount(self._max_lines)
        layout.addWidget(self._text_edit)

    def _on_log_message(self, level: str, message: str):
        """日志回调（可能在非主线程调用），通过 invokeMethod 切换到主线程"""
        if self._paused:
            return

        # 过滤级别
        filter_level = self._level_filter.currentText()
        if filter_level != "全部":
            level_rank = {"DEBUG": 0, "INFO": 1, "WARNING": 2, "ERROR": 3}
            if level_rank.get(level, 0) < level_rank.get(filter_level, 0):
                return

        # 线程安全地转发到主线程
        QMetaObject.invokeMethod(
            self, "_append_log",
            Qt.ConnectionType.QueuedConnection,
            Q_ARG(str, level),
            Q_ARG(str, message)
        )

    @Slot(str, str)
    def _append_log(self, level: str, message: str):
        """在主线程中追加一行日志（带 HTML 颜色）"""
        color = LEVEL_COLORS.get(level, "#DDEEFF")
        escaped = (message
                   .replace("&", "&amp;")
                   .replace("<", "&lt;")
                   .replace(">", "&gt;"))
        html = f'<span style="color:{color};">{escaped}</span>'
        self._text_edit.append(html)

        # 自动滚动到底部
        cursor = self._text_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self._text_edit.setTextCursor(cursor)

    def _toggle_pause(self):
        self._paused = not self._paused
        self._pause_btn.setText("继续" if self._paused else "暂停")

    def clear(self):
        self._text_edit.clear()

    def append(self, level: str, message: str):
        """手动追加日志条目（供外部直接调用）"""
        self._on_log_message(level, message)

    def closeEvent(self, event):
        remove_log_callback(self._on_log_message)
        super().closeEvent(event)
