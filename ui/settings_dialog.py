"""
设置对话框
提供全局应用设置的 GUI，修改后保存到 app_config.json。
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
    QFormLayout, QLabel, QLineEdit, QSpinBox, QDoubleSpinBox,
    QCheckBox, QComboBox, QPushButton, QFileDialog, QGroupBox,
    QMessageBox, QSizePolicy
)
from PySide6.QtCore import Qt, Signal

from utils.file_utils import read_json, write_json, get_writable_path
from utils.logger import get_logger


class SettingsDialog(QDialog):
    """
    全局设置对话框，Tab 分页展示。
    修改后点击"保存"写入配置文件。
    """

    settings_changed = Signal(dict)   # 设置保存后发出

    def __init__(self, config_path: str, parent=None):
        super().__init__(parent)
        self._config_path = config_path
        self._logger = get_logger()
        self._config = read_json(config_path, {})

        self.setWindowTitle("设置")
        self.setMinimumSize(480, 500)
        self.setModal(True)
        self._setup_ui()
        self._load_values()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        self._tabs = QTabWidget()

        # Tab 1: 热键设置
        self._tabs.addTab(self._build_hotkeys_tab(), "全局热键")
        # Tab 2: 执行默认值
        self._tabs.addTab(self._build_execution_tab(), "执行设置")
        # Tab 3: OCR / 图像
        self._tabs.addTab(self._build_ocr_tab(), "OCR / 图像")
        # Tab 4: 日志
        self._tabs.addTab(self._build_log_tab(), "日志")
        # Tab 5: 分辨率
        self._tabs.addTab(self._build_resolution_tab(), "分辨率")

        layout.addWidget(self._tabs)

        # 底部按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        save_btn = QPushButton("保存")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._save)
        btn_layout.addWidget(save_btn)

        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        layout.addLayout(btn_layout)

    # ------------------------------------------------------------------ #
    # Tab 构建
    # ------------------------------------------------------------------ #

    def _build_hotkeys_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(10)

        self._hk_start  = QLineEdit()
        self._hk_pause  = QLineEdit()
        self._hk_stop   = QLineEdit()
        self._hk_rec_start = QLineEdit()
        self._hk_rec_stop  = QLineEdit()

        form.addRow("开始执行:", self._hk_start)
        form.addRow("暂停执行:", self._hk_pause)
        form.addRow("停止执行:", self._hk_stop)
        form.addRow("开始录制:", self._hk_rec_start)
        form.addRow("停止录制:", self._hk_rec_stop)

        note = QLabel("注意：热键格式如 F5、ctrl+alt+r。修改后重启生效。")
        note.setStyleSheet("color:#888888; font-size:10px;")
        note.setWordWrap(True)
        form.addRow(note)

        return w

    def _build_execution_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(10)

        self._click_interval_spin = QDoubleSpinBox()
        self._click_interval_spin.setRange(0.0, 5.0)
        self._click_interval_spin.setSingleStep(0.05)
        self._click_interval_spin.setDecimals(2)
        self._click_interval_spin.setSuffix(" 秒")
        form.addRow("默认点击间隔:", self._click_interval_spin)

        self._retry_spin = QSpinBox()
        self._retry_spin.setRange(0, 100)
        form.addRow("默认重试次数:", self._retry_spin)

        self._on_error_combo = QComboBox()
        self._on_error_combo.addItems(["stop（停止）", "ignore（忽略）", "retry（重试）"])
        form.addRow("默认失败策略:", self._on_error_combo)

        self._random_offset_check = QCheckBox("启用随机点击偏移")
        form.addRow("", self._random_offset_check)

        self._offset_range_spin = QSpinBox()
        self._offset_range_spin.setRange(0, 100)
        self._offset_range_spin.setSuffix(" px")
        form.addRow("随机偏移范围:", self._offset_range_spin)

        self._remember_last_check = QCheckBox("启动时自动加载上次脚本")
        form.addRow("", self._remember_last_check)

        return w

    def _build_ocr_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(10)

        # Tesseract 路径
        tess_layout = QHBoxLayout()
        self._tesseract_path_edit = QLineEdit()
        self._tesseract_path_edit.setPlaceholderText(
            r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        )
        browse_btn = QPushButton("浏览")
        browse_btn.setMaximumWidth(60)
        browse_btn.clicked.connect(self._browse_tesseract)
        tess_layout.addWidget(self._tesseract_path_edit)
        tess_layout.addWidget(browse_btn)
        form.addRow("Tesseract路径:", tess_layout)

        self._ocr_lang_edit = QLineEdit()
        self._ocr_lang_edit.setPlaceholderText("chi_sim+eng")
        form.addRow("默认OCR语言:", self._ocr_lang_edit)

        self._image_threshold_spin = QDoubleSpinBox()
        self._image_threshold_spin.setRange(0.0, 1.0)
        self._image_threshold_spin.setSingleStep(0.05)
        self._image_threshold_spin.setDecimals(2)
        form.addRow("默认图像识别阈值:", self._image_threshold_spin)

        note = QLabel(
            "OCR语言包需要在安装Tesseract时选择。\n"
            "下载地址: https://github.com/UB-Mannheim/tesseract/wiki"
        )
        note.setStyleSheet("color:#888888; font-size:10px;")
        note.setWordWrap(True)
        form.addRow(note)

        return w

    def _build_log_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(10)

        log_path_layout = QHBoxLayout()
        self._log_path_edit = QLineEdit()
        browse_btn = QPushButton("浏览")
        browse_btn.setMaximumWidth(60)
        browse_btn.clicked.connect(self._browse_log_dir)
        log_path_layout.addWidget(self._log_path_edit)
        log_path_layout.addWidget(browse_btn)
        form.addRow("日志保存目录:", log_path_layout)

        self._log_level_combo = QComboBox()
        self._log_level_combo.addItems(["DEBUG", "INFO", "WARNING", "ERROR"])
        form.addRow("日志级别:", self._log_level_combo)

        self._max_lines_spin = QSpinBox()
        self._max_lines_spin.setRange(100, 100000)
        self._max_lines_spin.setSingleStep(100)
        form.addRow("最大显示行数:", self._max_lines_spin)

        return w

    def _build_resolution_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(10)

        self._res_mode_combo = QComboBox()
        self._res_mode_combo.addItems([
            "absolute（绝对坐标）",
            "ratio（比例坐标）",
            "window（窗口相对）",
        ])
        form.addRow("坐标模式:", self._res_mode_combo)

        self._base_width_spin = QSpinBox()
        self._base_width_spin.setRange(640, 7680)
        self._base_width_spin.setSuffix(" px")
        form.addRow("录制基准宽度:", self._base_width_spin)

        self._base_height_spin = QSpinBox()
        self._base_height_spin.setRange(480, 4320)
        self._base_height_spin.setSuffix(" px")
        form.addRow("录制基准高度:", self._base_height_spin)

        note = QLabel(
            "比例模式下，坐标将按当前分辨率与基准分辨率的比例自动缩放。\n"
            "绝对模式下，坐标原样使用。"
        )
        note.setStyleSheet("color:#888888; font-size:10px;")
        note.setWordWrap(True)
        form.addRow(note)

        return w

    # ------------------------------------------------------------------ #
    # 加载与保存
    # ------------------------------------------------------------------ #

    def _load_values(self):
        c = self._config
        hk = c.get("hotkeys", {})
        self._hk_start.setText(hk.get("start", "F5"))
        self._hk_pause.setText(hk.get("pause", "F6"))
        self._hk_stop.setText(hk.get("stop", "F7"))
        self._hk_rec_start.setText(hk.get("record_start", "F8"))
        self._hk_rec_stop.setText(hk.get("record_stop", "F9"))

        d = c.get("defaults", {})
        self._click_interval_spin.setValue(d.get("click_interval", 0.1))
        self._retry_spin.setValue(d.get("retry_count", 3))
        on_error_map = {"stop": 0, "ignore": 1, "retry": 2}
        self._on_error_combo.setCurrentIndex(on_error_map.get(d.get("on_error", "stop"), 0))
        self._random_offset_check.setChecked(d.get("random_offset", False))
        self._offset_range_spin.setValue(d.get("random_offset_range", 5))
        self._remember_last_check.setChecked(c.get("remember_last", True))

        tess = c.get("tesseract", {})
        self._tesseract_path_edit.setText(tess.get("path", ""))
        self._ocr_lang_edit.setText(d.get("ocr_language", "chi_sim+eng"))
        self._image_threshold_spin.setValue(d.get("image_threshold", 0.8))

        log = c.get("log", {})
        self._log_path_edit.setText(log.get("path", "logs"))
        level_map = {"DEBUG": 0, "INFO": 1, "WARNING": 2, "ERROR": 3}
        self._log_level_combo.setCurrentIndex(level_map.get(log.get("level", "DEBUG"), 0))
        self._max_lines_spin.setValue(log.get("max_lines", 2000))

        res = c.get("resolution", {})
        res_mode_map = {"absolute": 0, "ratio": 1, "window": 2}
        self._res_mode_combo.setCurrentIndex(res_mode_map.get(res.get("mode", "absolute"), 0))
        self._base_width_spin.setValue(res.get("base_width", 1920))
        self._base_height_spin.setValue(res.get("base_height", 1080))

    def _save(self):
        on_error_values = ["stop", "ignore", "retry"]
        res_modes = ["absolute", "ratio", "window"]

        self._config["hotkeys"] = {
            "start":        self._hk_start.text(),
            "pause":        self._hk_pause.text(),
            "stop":         self._hk_stop.text(),
            "record_start": self._hk_rec_start.text(),
            "record_stop":  self._hk_rec_stop.text(),
        }
        self._config.setdefault("defaults", {}).update({
            "click_interval":    self._click_interval_spin.value(),
            "retry_count":       self._retry_spin.value(),
            "on_error":          on_error_values[self._on_error_combo.currentIndex()],
            "random_offset":     self._random_offset_check.isChecked(),
            "random_offset_range": self._offset_range_spin.value(),
            "ocr_language":      self._ocr_lang_edit.text(),
            "image_threshold":   self._image_threshold_spin.value(),
        })
        self._config["remember_last"] = self._remember_last_check.isChecked()
        self._config["tesseract"] = {
            "path": self._tesseract_path_edit.text()
        }
        self._config["log"] = {
            "path":      self._log_path_edit.text(),
            "level":     self._log_level_combo.currentText(),
            "max_lines": self._max_lines_spin.value(),
        }
        self._config["resolution"] = {
            "mode":        res_modes[self._res_mode_combo.currentIndex()],
            "base_width":  self._base_width_spin.value(),
            "base_height": self._base_height_spin.value(),
        }

        if write_json(self._config_path, self._config):
            self._logger.info("设置已保存")
            self.settings_changed.emit(self._config)
            self.accept()
        else:
            QMessageBox.critical(self, "错误", "设置保存失败，请检查文件权限")

    def _browse_tesseract(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择 Tesseract 可执行文件", "",
            "可执行文件 (*.exe)"
        )
        if path:
            self._tesseract_path_edit.setText(path)

    def _browse_log_dir(self):
        path = QFileDialog.getExistingDirectory(self, "选择日志目录")
        if path:
            self._log_path_edit.setText(path)
