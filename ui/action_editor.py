"""
动作参数编辑面板
根据选中的动作类型，动态渲染对应的参数表单。
支持所有在 action_base.py 中定义的参数类型。
"""
import os
from typing import Optional, Dict, Any, Callable

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
    QLineEdit, QSpinBox, QDoubleSpinBox, QCheckBox, QComboBox,
    QTextEdit, QPushButton, QFileDialog, QScrollArea, QFrame,
    QGroupBox, QSizePolicy
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from core.action_base import (
    Action, ActionType, ACTION_PARAM_SCHEMA, ACTION_DISPLAY_NAMES,
    OnFailAction, get_default_params
)


class ActionEditor(QWidget):
    """
    动作参数编辑面板。
    当用户在脚本列表中选中某个步骤时，
    此面板动态渲染该步骤的参数表单。
    用户修改后，通过 action_changed 信号通知外部更新。
    """

    action_changed = Signal(Action)   # 参数发生变化时发出

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_action: Optional[Action] = None
        self._widgets: Dict[str, QWidget] = {}  # param_name -> widget
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        # 标题
        self._title_label = QLabel("参数编辑")
        self._title_label.setStyleSheet(
            "font-size:13px; font-weight:bold; color:#AACCFF; padding:4px;"
        )
        layout.addWidget(self._title_label)

        # 公共属性区（描述、启用、延时、重试）
        common_group = QGroupBox("公共属性")
        common_group.setStyleSheet("QGroupBox { color:#AAAACC; }")
        common_layout = QFormLayout(common_group)
        common_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self._desc_edit = QLineEdit()
        self._desc_edit.setPlaceholderText("步骤备注（可选）")
        self._desc_edit.textChanged.connect(self._emit_change)
        common_layout.addRow("备注:", self._desc_edit)

        self._enabled_check = QCheckBox("启用此步骤")
        self._enabled_check.setChecked(True)
        self._enabled_check.toggled.connect(self._emit_change)
        common_layout.addRow("", self._enabled_check)

        delay_before_layout = QHBoxLayout()
        self._delay_before_spin = QDoubleSpinBox()
        self._delay_before_spin.setRange(0, 3600)
        self._delay_before_spin.setSingleStep(0.1)
        self._delay_before_spin.setSuffix(" 秒")
        self._delay_before_spin.setDecimals(2)
        self._delay_before_spin.valueChanged.connect(self._emit_change)
        delay_before_layout.addWidget(self._delay_before_spin)
        common_layout.addRow("执行前延时:", delay_before_layout)

        self._delay_after_spin = QDoubleSpinBox()
        self._delay_after_spin.setRange(0, 3600)
        self._delay_after_spin.setSingleStep(0.1)
        self._delay_after_spin.setSuffix(" 秒")
        self._delay_after_spin.setDecimals(2)
        self._delay_after_spin.valueChanged.connect(self._emit_change)
        common_layout.addRow("执行后延时:", self._delay_after_spin)

        self._retry_spin = QSpinBox()
        self._retry_spin.setRange(0, 100)
        self._retry_spin.setSuffix(" 次")
        self._retry_spin.valueChanged.connect(self._emit_change)
        common_layout.addRow("失败重试:", self._retry_spin)

        self._on_fail_combo = QComboBox()
        self._on_fail_combo.addItems(["停止(stop)", "忽略(ignore)", "重试(retry)"])
        self._on_fail_combo.currentIndexChanged.connect(self._emit_change)
        common_layout.addRow("失败策略:", self._on_fail_combo)

        layout.addWidget(common_group)

        # 动态参数区（滚动）
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._params_widget = QWidget()
        self._params_layout = QFormLayout(self._params_widget)
        self._params_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self._params_layout.setSpacing(8)
        scroll_area.setWidget(self._params_widget)
        layout.addWidget(scroll_area, 1)

        # 空状态提示
        self._empty_label = QLabel("← 请在左侧选中一个步骤以编辑参数")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setStyleSheet("color:#555577; font-size:12px;")
        layout.addWidget(self._empty_label)

        self._show_empty(True)

    def _show_empty(self, empty: bool):
        self._empty_label.setVisible(empty)
        self._title_label.setVisible(not empty)

    # ------------------------------------------------------------------ #
    # 公共接口
    # ------------------------------------------------------------------ #

    def load_action(self, action: Action) -> None:
        """加载一个动作到编辑面板"""
        self._current_action = action
        self._loading = True  # 防止加载时触发 emit

        type_name = ACTION_DISPLAY_NAMES.get(action.action_type, action.action_type)
        self._title_label.setText(f"编辑: {type_name}")
        self._show_empty(False)

        # 填充公共属性
        self._desc_edit.setText(action.description)
        self._enabled_check.setChecked(action.enabled)
        self._delay_before_spin.setValue(action.delay_before)
        self._delay_after_spin.setValue(action.delay_after)
        self._retry_spin.setValue(action.retry_count)

        fail_map = {"stop": 0, "ignore": 1, "retry": 2}
        self._on_fail_combo.setCurrentIndex(fail_map.get(action.on_fail, 0))

        # 重建动态参数表单
        self._rebuild_params(action.action_type, action.params)

        self._loading = False

    def clear_editor(self) -> None:
        """清空编辑区，显示空状态"""
        self._current_action = None
        self._clear_params()
        self._show_empty(True)

    def get_current_action(self) -> Optional[Action]:
        """返回当前编辑的 Action 对象（已同步最新参数）"""
        return self._current_action

    # ------------------------------------------------------------------ #
    # 动态表单构建
    # ------------------------------------------------------------------ #

    def _rebuild_params(self, action_type: str, current_params: dict) -> None:
        """根据动作类型重建参数表单"""
        self._clear_params()
        schema = ACTION_PARAM_SCHEMA.get(action_type, {})

        for param_name, spec in schema.items():
            label = spec.get("label", param_name)
            ptype = spec.get("type", "str")
            default = spec.get("default")
            value = current_params.get(param_name, default)

            widget = self._create_widget(param_name, ptype, spec, value)
            if widget:
                self._params_layout.addRow(f"{label}:", widget)
                # filepath 类型在 _create_widget 内部已将 QLineEdit 存入
                # self._widgets，此处不能覆盖，否则会丢失对真实输入控件的引用。
                # 其余类型 _create_widget 不设置 _widgets，统一在此存入。
                if param_name not in self._widgets:
                    self._widgets[param_name] = widget

    def _clear_params(self) -> None:
        """清空动态参数表单"""
        self._widgets.clear()
        while self._params_layout.count():
            item = self._params_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _create_widget(self, param_name: str, ptype: str,
                        spec: dict, value) -> Optional[QWidget]:
        """根据参数类型创建对应的控件"""
        widget = None

        if ptype == "int":
            w = QSpinBox()
            w.setRange(spec.get("min", -99999), spec.get("max", 99999))
            w.setValue(int(value) if value is not None else 0)
            w.valueChanged.connect(self._emit_change)
            widget = w

        elif ptype == "float":
            w = QDoubleSpinBox()
            w.setRange(float(spec.get("min", -9999)), float(spec.get("max", 9999)))
            w.setSingleStep(0.1)
            w.setDecimals(3)
            w.setValue(float(value) if value is not None else 0.0)
            w.valueChanged.connect(self._emit_change)
            widget = w

        elif ptype == "bool":
            w = QCheckBox()
            w.setChecked(bool(value))
            w.toggled.connect(self._emit_change)
            widget = w

        elif ptype == "str":
            w = QLineEdit()
            w.setText(str(value) if value is not None else "")
            w.textChanged.connect(self._emit_change)
            widget = w

        elif ptype == "text":
            w = QTextEdit()
            w.setMaximumHeight(80)
            w.setPlainText(str(value) if value is not None else "")
            w.textChanged.connect(self._emit_change)
            widget = w

        elif ptype == "choice":
            options = spec.get("options", [])
            w = QComboBox()
            w.addItems([str(o) for o in options])
            current_str = str(value) if value is not None else ""
            idx = w.findText(current_str)
            if idx >= 0:
                w.setCurrentIndex(idx)
            w.currentIndexChanged.connect(self._emit_change)
            widget = w

        elif ptype == "filepath":
            container = QWidget()
            h_layout = QHBoxLayout(container)
            h_layout.setContentsMargins(0, 0, 0, 0)
            w = QLineEdit()
            w.setText(str(value) if value is not None else "")
            w.textChanged.connect(self._emit_change)
            w.setObjectName(f"filepath_{param_name}")
            browse_btn = QPushButton("浏览")
            browse_btn.setMaximumWidth(50)
            browse_btn.clicked.connect(lambda _, lw=w: self._browse_file(lw))
            h_layout.addWidget(w)
            h_layout.addWidget(browse_btn)
            self._widgets[param_name] = w  # 存 QLineEdit，方便读值
            return container

        return widget

    def _browse_file(self, line_edit: QLineEdit) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "选择图片文件", "",
            "图片文件 (*.png *.jpg *.jpeg *.bmp *.tiff)"
        )
        if path:
            line_edit.setText(path)

    # ------------------------------------------------------------------ #
    # 读取参数 & 发出信号
    # ------------------------------------------------------------------ #

    def _emit_change(self, *_):
        """任何参数变化时调用，同步到 Action 并发出信号"""
        if not hasattr(self, "_loading") or self._loading:
            return
        if not self._current_action:
            return
        self._sync_to_action()
        self.action_changed.emit(self._current_action)

    def _sync_to_action(self) -> None:
        """将表单数据写回 _current_action"""
        a = self._current_action

        # 公共属性
        a.description = self._desc_edit.text()
        a.enabled     = self._enabled_check.isChecked()
        a.delay_before = self._delay_before_spin.value()
        a.delay_after  = self._delay_after_spin.value()
        a.retry_count  = self._retry_spin.value()

        fail_values = ["stop", "ignore", "retry"]
        a.on_fail = fail_values[self._on_fail_combo.currentIndex()]

        # 动态参数
        schema = ACTION_PARAM_SCHEMA.get(a.action_type, {})
        for param_name, spec in schema.items():
            widget = self._widgets.get(param_name)
            if widget is None:
                continue
            a.params[param_name] = self._read_widget_value(widget, spec)

    def _read_widget_value(self, widget: QWidget, spec: dict) -> Any:
        """从控件读取当前值"""
        ptype = spec.get("type", "str")
        if isinstance(widget, QSpinBox):
            return widget.value()
        elif isinstance(widget, QDoubleSpinBox):
            return widget.value()
        elif isinstance(widget, QCheckBox):
            return widget.isChecked()
        elif isinstance(widget, QLineEdit):
            raw = widget.text()
            if ptype == "int":
                try:
                    return int(raw)
                except ValueError:
                    return spec.get("default", 0)
            elif ptype == "float":
                try:
                    return float(raw)
                except ValueError:
                    return spec.get("default", 0.0)
            return raw
        elif isinstance(widget, QTextEdit):
            return widget.toPlainText()
        elif isinstance(widget, QComboBox):
            return widget.currentText()
        return None
