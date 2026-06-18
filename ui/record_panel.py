"""
录制控制面板
提供录制开始/停止控制，显示录制状态和事件计数。
"""
from PySide6.QtWidgets import (
    QWidget, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QCheckBox, QGroupBox, QFormLayout, QSpinBox
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QFont


class RecordSettingsDialog(QDialog):
    """录制设置对话框"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("录制设置")
        self.setModal(True)
        self.setMinimumWidth(320)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        group = QGroupBox("录制选项")
        form = QFormLayout(group)

        self._record_mouse_check = QCheckBox("录制鼠标动作")
        self._record_mouse_check.setChecked(True)
        form.addRow("", self._record_mouse_check)

        self._record_move_check = QCheckBox("录制鼠标移动（事件较多）")
        self._record_move_check.setChecked(False)
        form.addRow("", self._record_move_check)

        self._record_keyboard_check = QCheckBox("录制键盘动作")
        self._record_keyboard_check.setChecked(True)
        form.addRow("", self._record_keyboard_check)

        self._include_delays_check = QCheckBox("保留动作间延时")
        self._include_delays_check.setChecked(True)
        form.addRow("", self._include_delays_check)

        layout.addWidget(group)

        btns = QHBoxLayout()
        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(ok_btn)
        btns.addWidget(cancel_btn)
        layout.addLayout(btns)

    def get_settings(self) -> dict:
        return {
            "record_mouse":    self._record_mouse_check.isChecked(),
            "record_move":     self._record_move_check.isChecked(),
            "record_keyboard": self._record_keyboard_check.isChecked(),
            "include_delays":  self._include_delays_check.isChecked(),
        }


class RecordStatusBar(QWidget):
    """录制状态栏（嵌入主界面使用）"""

    stop_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_time)
        self._elapsed = 0
        self._event_count = 0

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)

        # 录制指示灯
        self._indicator = QLabel("● 录制中")
        self._indicator.setStyleSheet("color:#FF4444; font-weight:bold; font-size:13px;")
        layout.addWidget(self._indicator)

        # 计时
        self._time_label = QLabel("00:00")
        self._time_label.setFont(QFont("Consolas", 11))
        layout.addWidget(self._time_label)

        # 事件计数
        self._count_label = QLabel("0 个事件")
        layout.addWidget(self._count_label)

        layout.addStretch()

        # 停止按钮
        stop_btn = QPushButton("■ 停止录制 (F9)")
        stop_btn.setStyleSheet(
            "background:#CC3333; color:white; font-weight:bold; padding:4px 12px;"
        )
        stop_btn.clicked.connect(self.stop_requested.emit)
        layout.addWidget(stop_btn)

    def start(self):
        self._elapsed = 0
        self._event_count = 0
        self._timer.start(1000)
        self._update_display()

    def stop(self):
        self._timer.stop()

    def update_event_count(self, count: int):
        self._event_count = count
        self._update_display()

    def _update_time(self):
        self._elapsed += 1
        self._update_display()

    def _update_display(self):
        m = self._elapsed // 60
        s = self._elapsed % 60
        self._time_label.setText(f"{m:02d}:{s:02d}")
        self._count_label.setText(f"{self._event_count} 个事件")
