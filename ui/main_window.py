"""
主窗口
应用程序的核心 UI，整合工具栏、动作类型面板、脚本编辑表格、
参数编辑面板、日志面板和状态栏。
"""
import os
import copy
from typing import Optional, List

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QToolBar, QListWidget, QListWidgetItem, QTreeWidget, QTreeWidgetItem,
    QTableWidget, QTableWidgetItem, QHeaderView, QPushButton, QLabel,
    QFileDialog, QMessageBox, QStatusBar, QFrame, QAbstractItemView,
    QMenu, QSizePolicy
)
from PySide6.QtCore import Qt, QTimer, Signal, Slot, QSize
from PySide6.QtGui import QIcon, QFont, QColor, QAction, QKeySequence

from core.action_base import (
    Action, ActionType, ACTION_DISPLAY_NAMES, ACTION_GROUPS,
    get_default_params, make_action
)
from core.action_executor import ActionExecutor, ExecutorState
from core.action_recorder import ActionRecorder
from core.hotkey_manager import HotkeyManager
from core.script_manager import ScriptManager, Script
from core.resolution_adapter import ResolutionAdapter

from ui.action_editor import ActionEditor
from ui.log_panel import LogPanel
from ui.record_panel import RecordSettingsDialog, RecordStatusBar
from ui.settings_dialog import SettingsDialog

from utils.logger import get_logger, setup_logger
from utils.file_utils import read_json, write_json, get_writable_path
from utils.helpers import get_screen_resolution, get_mouse_position


# 表格列定义
COL_NUM     = 0
COL_TYPE    = 1
COL_SUMMARY = 2
COL_DELAY   = 3
COL_ENABLED = 4
COL_DESC    = 5


class MainWindow(QMainWindow):
    """
    应用主窗口。
    负责：
    - 整体布局搭建
    - 工具栏动作响应
    - 脚本列表管理（表格）
    - 连接执行器/录制器/热键管理器信号
    - 状态栏实时刷新
    """

    # ------------------------------------------------------------------ #
    # 热键桥接信号（线程安全）
    # keyboard 库的回调运行在后台线程，不能直接操作 Qt UI。
    # 在后台线程中 emit 信号，Qt 会自动将 slot 调用队列到主线程。
    # ------------------------------------------------------------------ #
    _sig_hk_start_exec = Signal()
    _sig_hk_pause_exec = Signal()
    _sig_hk_stop_exec  = Signal()
    _sig_hk_rec_start  = Signal()
    _sig_hk_rec_stop   = Signal()

    def __init__(self, config_path: str):
        super().__init__()
        self._config_path = config_path
        self._config = read_json(config_path, {})
        self._logger = setup_logger(
            self._config.get("log", {}).get("path", "logs")
        )

        # 核心模块
        self._script_manager = ScriptManager(config_path=config_path)
        self._current_script: Script = self._script_manager.new_script()
        self._executor   = ActionExecutor(self)
        self._recorder   = ActionRecorder()
        self._hotkey_mgr = HotkeyManager()
        self._adapter    = ResolutionAdapter()

        # UI 状态
        self._is_modified  = False
        self._recording    = False
        self._current_row  = -1

        self.setWindowTitle("精灵 - 桌面自动化工具")
        self.setMinimumSize(1100, 700)

        # 恢复上次窗口大小
        wc = self._config.get("window", {})
        self.resize(wc.get("width", 1280), wc.get("height", 800))

        self._setup_ui()
        self._setup_toolbar()
        self._setup_statusbar()
        self._connect_signals()
        self._setup_hotkeys()
        self._start_status_timer()

        # 加载上次脚本
        if self._config.get("remember_last"):
            last = self._config.get("last_script", "")
            if last and os.path.exists(last):
                self._open_script(last)

        self._logger.info("精灵 已启动")

    # ================================================================== #
    # UI 搭建
    # ================================================================== #

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(4)

        # 录制状态栏（默认隐藏）
        self._record_bar = RecordStatusBar()
        self._record_bar.stop_requested.connect(self._stop_recording)
        self._record_bar.setVisible(False)
        main_layout.addWidget(self._record_bar)

        # 主体区域（水平三栏）
        main_splitter = QSplitter(Qt.Orientation.Horizontal)

        # 左侧：动作类型面板
        left_panel = self._build_left_panel()
        main_splitter.addWidget(left_panel)

        # 中间 + 右侧（垂直分割：脚本表格 | 参数编辑 + 日志）
        mid_right_splitter = QSplitter(Qt.Orientation.Horizontal)

        # 中间：脚本步骤表格
        center_panel = self._build_center_panel()
        mid_right_splitter.addWidget(center_panel)

        # 右侧：参数编辑
        right_panel = self._build_right_panel()
        mid_right_splitter.addWidget(right_panel)

        mid_right_splitter.setSizes([600, 320])
        main_splitter.addWidget(mid_right_splitter)
        main_splitter.setSizes([180, 920])

        # 上下分割：主体 | 日志
        v_splitter = QSplitter(Qt.Orientation.Vertical)
        v_splitter.addWidget(main_splitter)

        # 底部：日志面板
        self._log_panel = LogPanel(
            max_lines=self._config.get("log", {}).get("max_lines", 2000)
        )
        self._log_panel.setMinimumHeight(120)
        v_splitter.addWidget(self._log_panel)
        v_splitter.setSizes([550, 200])

        main_layout.addWidget(v_splitter)

    def _build_left_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(160)
        panel.setMaximumWidth(220)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(4, 4, 4, 4)

        title = QLabel("动作类型")
        title.setStyleSheet("font-weight:bold; color:#AACCFF; padding:4px;")
        layout.addWidget(title)

        self._action_tree = QTreeWidget()
        self._action_tree.setHeaderHidden(True)
        self._action_tree.setFont(QFont("Microsoft YaHei", 9))
        self._action_tree.setStyleSheet("""
            QTreeWidget { background:#1A1A2E; color:#DDEEFF; border:1px solid #333355; }
            QTreeWidget::item:hover { background:#2A2A4E; }
            QTreeWidget::item:selected { background:#3A3A6E; }
        """)
        self._action_tree.itemDoubleClicked.connect(self._on_action_type_double_click)

        # 填充分组
        for group_name, action_types in ACTION_GROUPS.items():
            parent_item = QTreeWidgetItem([group_name])
            parent_item.setFont(0, QFont("Microsoft YaHei", 9, QFont.Weight.Bold))
            parent_item.setForeground(0, QColor("#88AACC"))
            for at in action_types:
                display = ACTION_DISPLAY_NAMES.get(at, at)
                child = QTreeWidgetItem([display])
                child.setData(0, Qt.ItemDataRole.UserRole, at)
                child.setToolTip(0, f"双击添加: {display}")
                parent_item.addChild(child)
            self._action_tree.addTopLevelItem(parent_item)
            parent_item.setExpanded(True)

        layout.addWidget(self._action_tree)

        add_btn = QPushButton("+ 添加选中动作")
        add_btn.clicked.connect(self._add_selected_action_type)
        add_btn.setStyleSheet("background:#2A4A8A; color:white; padding:6px;")
        layout.addWidget(add_btn)

        return panel

    def _build_center_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # 标题 + 操作按钮
        title_layout = QHBoxLayout()
        title = QLabel("脚本步骤")
        title.setStyleSheet("font-weight:bold; color:#AACCFF; padding:4px;")
        title_layout.addWidget(title)
        title_layout.addStretch()

        btn_specs = [
            ("↑", "上移", self._move_up),
            ("↓", "下移", self._move_down),
            ("复制", "复制选中步骤", self._copy_action),
            ("删除", "删除选中步骤", self._delete_action),
            ("清空", "清空所有步骤", self._clear_all),
        ]
        for text, tip, fn in btn_specs:
            btn = QPushButton(text)
            btn.setToolTip(tip)
            btn.setMaximumWidth(50)
            btn.clicked.connect(fn)
            title_layout.addWidget(btn)

        layout.addLayout(title_layout)

        # 步骤表格
        self._table = QTableWidget()
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels(
            ["#", "动作类型", "参数摘要", "延时(后)", "启用", "备注"]
        )
        self._table.horizontalHeader().setSectionResizeMode(
            COL_SUMMARY, QHeaderView.ResizeMode.Stretch
        )
        self._table.horizontalHeader().setSectionResizeMode(
            COL_DESC, QHeaderView.ResizeMode.Stretch
        )
        self._table.setColumnWidth(COL_NUM,     40)
        self._table.setColumnWidth(COL_TYPE,    110)
        self._table.setColumnWidth(COL_DELAY,   70)
        self._table.setColumnWidth(COL_ENABLED, 45)

        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setDefaultSectionSize(26)
        self._table.setStyleSheet("""
            QTableWidget {
                background:#1A1A2E; color:#DDEEFF;
                gridline-color:#2A2A4E;
                border:1px solid #333355;
            }
            QTableWidget::item:selected { background:#3A3A6E; }
            QHeaderView::section {
                background:#16213E; color:#AACCFF;
                border:1px solid #333355; padding:4px;
            }
        """)

        # 右键菜单
        self._table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._table.customContextMenuRequested.connect(self._show_table_context_menu)
        self._table.currentCellChanged.connect(lambda r, *_: self._on_row_changed(r))
        self._table.doubleClicked.connect(self._on_table_double_click)

        layout.addWidget(self._table)
        return panel

    def _build_right_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(280)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)

        self._action_editor = ActionEditor()
        self._action_editor.action_changed.connect(self._on_action_edited)
        layout.addWidget(self._action_editor)

        return panel

    # ================================================================== #
    # 工具栏
    # ================================================================== #

    def _setup_toolbar(self):
        tb = QToolBar("主工具栏")
        tb.setIconSize(QSize(20, 20))
        tb.setMovable(False)
        tb.setStyleSheet("""
            QToolBar { background:#16213E; border-bottom:1px solid #333355; spacing:4px; padding:2px; }
            QToolButton { color:#DDEEFF; padding:4px 8px; border-radius:4px; }
            QToolButton:hover { background:#2A2A5E; }
            QToolButton:pressed { background:#3A3A7E; }
        """)
        self.addToolBar(tb)

        def add_action(text: str, tip: str, fn, shortcut: str = ""):
            act = QAction(text, self)
            act.setToolTip(tip)
            if shortcut:
                act.setShortcut(QKeySequence(shortcut))
            act.triggered.connect(fn)
            tb.addAction(act)
            return act

        def add_sep():
            tb.addSeparator()

        # 脚本文件操作
        add_action("新建", "新建脚本 (Ctrl+N)", self._new_script, "Ctrl+N")
        add_action("打开", "打开脚本 (Ctrl+O)", self._open_script_dialog, "Ctrl+O")
        add_action("保存", "保存脚本 (Ctrl+S)", self._save_script, "Ctrl+S")
        add_action("另存为", "另存为", self._save_as_dialog)
        add_action("导出", "导出脚本备份", self._export_script)
        add_sep()

        # 执行控制
        self._act_run   = add_action("▶ 执行", f"开始执行 ({self._hk('start')})", self._start_execution)
        self._act_pause = add_action("⏸ 暂停", f"暂停执行 ({self._hk('pause')})", self._pause_execution)
        self._act_stop  = add_action("■ 停止", f"停止执行 ({self._hk('stop')})", self._stop_execution)
        self._act_pause.setEnabled(False)
        self._act_stop.setEnabled(False)
        add_sep()

        # 录制控制
        self._act_rec_start = add_action("⏺ 录制", f"开始录制 ({self._hk('record_start')})",
                                          self._start_recording)
        self._act_rec_stop  = add_action("⏹ 停录", f"停止录制 ({self._hk('record_stop')})",
                                          self._stop_recording)
        self._act_rec_stop.setEnabled(False)
        add_sep()

        # 设置
        add_action("⚙ 设置", "打开设置", self._open_settings)

        # 工具栏标题
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        tb.addWidget(spacer)
        title_label = QLabel("精灵 · 桌面自动化")
        title_label.setStyleSheet("color:#5577AA; font-size:12px; padding-right:10px;")
        tb.addWidget(title_label)

    def _hk(self, name: str) -> str:
        """获取热键显示字符串"""
        return self._config.get("hotkeys", {}).get(name, "")

    # ================================================================== #
    # 状态栏
    # ================================================================== #

    def _setup_statusbar(self):
        sb = self.statusBar()
        sb.setStyleSheet("""
            QStatusBar { background:#0F0F23; color:#AACCFF; border-top:1px solid #333355; }
            QStatusBar::item { border:none; }
        """)

        self._status_state   = QLabel("状态: 空闲")
        self._status_mouse   = QLabel("鼠标: (0, 0)")
        self._status_window  = QLabel("窗口: ")
        self._status_res     = QLabel("分辨率: ")

        for lbl in [self._status_state, self._status_mouse,
                    self._status_window, self._status_res]:
            lbl.setStyleSheet("padding:0 8px;")

        sb.addWidget(self._status_state)
        sb.addWidget(self._make_sep())
        sb.addWidget(self._status_mouse)
        sb.addWidget(self._make_sep())
        sb.addWidget(self._status_window)
        sb.addWidget(self._make_sep())
        sb.addWidget(self._status_res)

        w, h = get_screen_resolution()
        self._status_res.setText(f"分辨率: {w}×{h}")

    def _make_sep(self) -> QFrame:
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet("color:#333355;")
        return sep

    def _start_status_timer(self):
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._update_status)
        self._status_timer.start(500)

    def _update_status(self):
        try:
            x, y = get_mouse_position()
            self._status_mouse.setText(f"鼠标: ({x}, {y})")
        except Exception:
            pass
        try:
            from core.window_manager import WindowManager, WIN32_AVAILABLE
            if WIN32_AVAILABLE:
                wm = WindowManager()
                title = wm.get_active_window_title()
                if title:
                    short = title[:30] + "..." if len(title) > 30 else title
                    self._status_window.setText(f"窗口: {short}")
        except Exception:
            pass

    def _set_state_label(self, state: str):
        state_text = {
            ExecutorState.IDLE:    "空闲",
            ExecutorState.RUNNING: "运行中",
            ExecutorState.PAUSED:  "已暂停",
            ExecutorState.STOPPED: "已停止",
            "recording":           "录制中",
        }.get(state, state)
        self._status_state.setText(f"状态: {state_text}")

    # ================================================================== #
    # 信号连接
    # ================================================================== #

    def _connect_signals(self):
        # 执行器信号
        self._executor.step_started.connect(self._on_step_started)
        self._executor.step_finished.connect(self._on_step_finished)
        self._executor.step_error.connect(self._on_step_error)
        self._executor.state_changed.connect(self._on_executor_state_changed)
        self._executor.finished_all.connect(self._on_execution_finished)

        # 录制器事件回调
        self._recorder.set_event_callback(self._on_record_event)

        # 热键桥接信号 → 主线程 slot
        # Signal.emit() 可以在任意线程安全调用，Qt 自动投递到主线程执行
        self._sig_hk_start_exec.connect(self._start_execution)
        self._sig_hk_pause_exec.connect(self._pause_execution)
        self._sig_hk_stop_exec.connect(self._stop_execution)
        self._sig_hk_rec_start.connect(self._start_recording)
        self._sig_hk_rec_stop.connect(self._stop_recording)

    # ================================================================== #
    # 热键注册
    # ================================================================== #

    def _setup_hotkeys(self):
        hk = self._config.get("hotkeys", {})
        # 使用信号的 emit() 作为热键回调。
        # emit() 可以在任意线程安全调用，Qt 自动将连接的 slot 队列到主线程执行，
        # 彻底避免跨线程操作 UI 的问题。
        hotkey_map = {
            hk.get("start",        "F5"): (self._sig_hk_start_exec.emit, "开始执行"),
            hk.get("pause",        "F6"): (self._sig_hk_pause_exec.emit, "暂停执行"),
            hk.get("stop",         "F7"): (self._sig_hk_stop_exec.emit,  "停止执行"),
            hk.get("record_start", "F8"): (self._sig_hk_rec_start.emit,  "开始录制"),
            hk.get("record_stop",  "F9"): (self._sig_hk_rec_stop.emit,   "停止录制"),
        }
        self._hotkey_mgr.update(hotkey_map)

    # ================================================================== #
    # 脚本文件操作
    # ================================================================== #

    def _new_script(self):
        if not self._confirm_discard():
            return
        self._current_script = self._script_manager.new_script()
        self._is_modified = False
        self._refresh_table()
        self._action_editor.clear_editor()
        self._update_title()
        self._logger.info("已新建脚本")

    def _open_script_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "打开脚本", self._script_manager.scripts_dir,
            "脚本文件 (*.json)"
        )
        if path:
            self._open_script(path)

    def _open_script(self, path: str):
        if not self._confirm_discard():
            return
        script = self._script_manager.open_script(path)
        if script:
            self._current_script = script
            self._is_modified = False
            self._refresh_table()
            self._action_editor.clear_editor()
            self._update_title()
            # 更新适配器的录制分辨率
            res = script.recorded_resolution
            self._adapter.set_recorded_resolution(
                res.get("width", 1920), res.get("height", 1080)
            )

    def _save_script(self):
        if not self._current_script.file_path:
            self._save_as_dialog()
            return
        ok = self._script_manager.save_script(self._current_script)
        if ok:
            self._is_modified = False
            self._update_title()

    def _save_as_dialog(self):
        default = self._script_manager.default_save_path(self._current_script)
        path, _ = QFileDialog.getSaveFileName(
            self, "保存脚本", default, "脚本文件 (*.json)"
        )
        if path:
            ok = self._script_manager.save_as(self._current_script, path)
            if ok:
                self._is_modified = False
                self._update_title()

    def _export_script(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "导出脚本备份", "", "脚本文件 (*.json)"
        )
        if path:
            self._script_manager.export_script(self._current_script, path)

    def _confirm_discard(self) -> bool:
        if not self._is_modified:
            return True
        reply = QMessageBox.question(
            self, "未保存的更改",
            "当前脚本有未保存的更改，是否放弃？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        return reply == QMessageBox.StandardButton.Yes

    def _update_title(self):
        name = self._current_script.name
        mod  = " *" if self._is_modified else ""
        path = self._current_script.file_path or "（未保存）"
        self.setWindowTitle(f"精灵 - {name}{mod}  [{path}]")

    # ================================================================== #
    # 脚本表格管理
    # ================================================================== #

    def _refresh_table(self):
        """重新从当前脚本刷新表格（全量刷新）"""
        actions = self._current_script.actions
        self._table.setRowCount(len(actions))
        self._table.blockSignals(True)
        for i, action in enumerate(actions):
            self._set_row(i, action)
        self._table.blockSignals(False)

    def _set_row(self, row: int, action: Action):
        """设置表格某行的内容"""
        type_name = ACTION_DISPLAY_NAMES.get(action.action_type, action.action_type)
        enabled_text = "✓" if action.enabled else "✗"
        delay_text = f"{action.delay_after:.2f}s" if action.delay_after > 0 else ""

        items = [
            QTableWidgetItem(str(row + 1)),
            QTableWidgetItem(type_name),
            QTableWidgetItem(action.get_summary()),
            QTableWidgetItem(delay_text),
            QTableWidgetItem(enabled_text),
            QTableWidgetItem(action.description),
        ]

        for col, item in enumerate(items):
            item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
            if not action.enabled:
                item.setForeground(QColor("#555577"))
            self._table.setItem(row, col, item)

        # 第1列居中
        items[COL_NUM].setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        items[COL_ENABLED].setTextAlignment(Qt.AlignmentFlag.AlignCenter)

    def _highlight_row(self, row: int, active: bool):
        """高亮当前执行的行"""
        for col in range(self._table.columnCount()):
            item = self._table.item(row, col)
            if item:
                if active:
                    item.setBackground(QColor("#2A5A2A"))
                else:
                    item.setBackground(QColor())  # 恢复默认

    # ================================================================== #
    # 动作编辑操作
    # ================================================================== #

    def _add_selected_action_type(self):
        """从左侧树选中的动作类型添加到脚本"""
        items = self._action_tree.selectedItems()
        if not items:
            return
        at = items[0].data(0, Qt.ItemDataRole.UserRole)
        if not at:  # 是分组标题
            return
        self._add_action(at)

    def _on_action_type_double_click(self, item: QTreeWidgetItem, col: int):
        at = item.data(0, Qt.ItemDataRole.UserRole)
        if at:
            self._add_action(at)

    def _add_action(self, action_type: str):
        """添加一个新动作步骤到当前行后"""
        action = make_action(action_type)
        actions = self._current_script.actions
        insert_pos = self._current_row + 1 if self._current_row >= 0 else len(actions)
        actions.insert(insert_pos, action)
        self._is_modified = True
        self._refresh_table()
        self._table.setCurrentCell(insert_pos, 0)
        self._update_title()

    def _delete_action(self):
        row = self._table.currentRow()
        if row < 0 or row >= len(self._current_script.actions):
            return
        self._current_script.actions.pop(row)
        self._is_modified = True
        self._refresh_table()
        new_row = min(row, len(self._current_script.actions) - 1)
        if new_row >= 0:
            self._table.setCurrentCell(new_row, 0)
        self._update_title()

    def _move_up(self):
        row = self._table.currentRow()
        if row <= 0:
            return
        actions = self._current_script.actions
        actions[row - 1], actions[row] = actions[row], actions[row - 1]
        self._is_modified = True
        self._refresh_table()
        self._table.setCurrentCell(row - 1, 0)
        self._update_title()

    def _move_down(self):
        row = self._table.currentRow()
        actions = self._current_script.actions
        if row < 0 or row >= len(actions) - 1:
            return
        actions[row], actions[row + 1] = actions[row + 1], actions[row]
        self._is_modified = True
        self._refresh_table()
        self._table.setCurrentCell(row + 1, 0)
        self._update_title()

    def _copy_action(self):
        row = self._table.currentRow()
        if row < 0 or row >= len(self._current_script.actions):
            return
        original = self._current_script.actions[row]
        cloned = Action.from_dict(original.to_dict())
        cloned.description = (cloned.description + " (副本)").strip()
        self._current_script.actions.insert(row + 1, cloned)
        self._is_modified = True
        self._refresh_table()
        self._table.setCurrentCell(row + 1, 0)
        self._update_title()

    def _clear_all(self):
        if not self._current_script.actions:
            return
        reply = QMessageBox.question(
            self, "确认清空", "确定要清空所有步骤吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._current_script.actions.clear()
            self._is_modified = True
            self._refresh_table()
            self._action_editor.clear_editor()
            self._update_title()

    def _toggle_enabled(self, row: int):
        if row < 0 or row >= len(self._current_script.actions):
            return
        action = self._current_script.actions[row]
        action.enabled = not action.enabled
        self._is_modified = True
        self._set_row(row, action)
        self._update_title()

    # ------------------------------------------------------------------ #
    # 表格事件
    # ------------------------------------------------------------------ #

    def _on_row_changed(self, row: int):
        self._current_row = row
        if row < 0 or row >= len(self._current_script.actions):
            self._action_editor.clear_editor()
            return
        self._action_editor.load_action(self._current_script.actions[row])

    def _on_table_double_click(self, index):
        row = index.row()
        col = index.column()
        if col == COL_ENABLED:
            self._toggle_enabled(row)

    def _on_action_edited(self, action: Action):
        """参数编辑器修改后，同步到表格显示"""
        row = self._current_row
        if 0 <= row < len(self._current_script.actions):
            self._current_script.actions[row] = action
            self._set_row(row, action)
            self._is_modified = True
            self._update_title()

    def _show_table_context_menu(self, pos):
        row = self._table.rowAt(pos.y())
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background:#1A1A2E; color:#DDEEFF; border:1px solid #333355; }
            QMenu::item:selected { background:#3A3A6E; }
        """)
        if row >= 0:
            menu.addAction("编辑参数", lambda: self._on_row_changed(row))
            menu.addAction("复制步骤", self._copy_action)
            enabled = self._current_script.actions[row].enabled if row < len(self._current_script.actions) else True
            menu.addAction("禁用步骤" if enabled else "启用步骤",
                           lambda: self._toggle_enabled(row))
            menu.addSeparator()
            menu.addAction("上移", self._move_up)
            menu.addAction("下移", self._move_down)
            menu.addSeparator()
            menu.addAction("删除步骤", self._delete_action)
        menu.addSeparator()
        menu.addAction("清空全部", self._clear_all)
        menu.exec(self._table.viewport().mapToGlobal(pos))

    # ================================================================== #
    # 执行控制
    # ================================================================== #

    def _start_execution(self):
        if self._executor.isRunning():
            if self._executor.get_state() == ExecutorState.PAUSED:
                self._executor.resume()
            return

        if not self._current_script.actions:
            QMessageBox.information(self, "提示", "脚本中没有步骤，请先添加动作")
            return

        # 配置执行器
        self._executor.set_actions(self._current_script.actions)
        execution_settings = dict(self._config.get("defaults", {}))
        execution_settings.update(self._current_script.global_settings)
        execution_settings["tesseract_path"] = self._config.get("tesseract", {}).get("path", "")
        self._executor.set_global_settings(execution_settings)
        self._executor.adapter = self._adapter

        self._executor.start()

    def _pause_execution(self):
        if not self._executor.isRunning():
            return
        state = self._executor.get_state()
        if state == ExecutorState.RUNNING:
            self._executor.pause()
        elif state == ExecutorState.PAUSED:
            self._executor.resume()

    def _stop_execution(self):
        if self._executor.isRunning():
            self._executor.stop()

    # ------------------------------------------------------------------ #
    # 执行器信号处理
    # ------------------------------------------------------------------ #

    @Slot(int)
    def _on_step_started(self, index: int):
        if self._current_row >= 0:
            self._highlight_row(self._current_row, False)
        self._highlight_row(index, True)
        self._table.scrollToItem(self._table.item(index, 0))
        self._current_row = index

    @Slot(int, bool)
    def _on_step_finished(self, index: int, success: bool):
        self._highlight_row(index, False)

    @Slot(int, str)
    def _on_step_error(self, index: int, message: str):
        self._highlight_row(index, False)
        # 错误行标红
        for col in range(self._table.columnCount()):
            item = self._table.item(index, col)
            if item:
                item.setBackground(QColor("#5A1A1A"))

    @Slot(str)
    def _on_executor_state_changed(self, state: str):
        self._set_state_label(state)
        running = (state == ExecutorState.RUNNING)
        paused  = (state == ExecutorState.PAUSED)
        self._act_run.setEnabled(not running or paused)
        self._act_pause.setEnabled(running or paused)
        self._act_stop.setEnabled(running or paused)
        self._act_run.setText("▶ 继续" if paused else "▶ 执行")

    @Slot(bool)
    def _on_execution_finished(self, success: bool):
        self._set_state_label(ExecutorState.IDLE)
        self._act_run.setEnabled(True)
        self._act_pause.setEnabled(False)
        self._act_stop.setEnabled(False)
        self._act_run.setText("▶ 执行")

    # ================================================================== #
    # 录制控制
    # ================================================================== #

    def _start_recording(self):
        if self._recording:
            return

        # 弹出录制设置
        dialog = RecordSettingsDialog(self)
        if dialog.exec() != RecordSettingsDialog.DialogCode.Accepted:
            return

        settings = dialog.get_settings()
        self._recorder.record_mouse    = settings["record_mouse"]
        self._recorder.record_move     = settings["record_move"]
        self._recorder.record_keyboard = settings["record_keyboard"]
        self._recorder.include_delays  = settings["include_delays"]

        # 设置忽略的热键（停止录制）
        stop_hk = self._config.get("hotkeys", {}).get("record_stop", "f9")
        self._recorder.set_ignore_keys({stop_hk.lower()})

        ok = self._recorder.start()
        if not ok:
            QMessageBox.warning(self, "录制失败", "pynput 未安装，无法录制。\n请运行: pip install pynput")
            return

        self._recording = True
        self._record_bar.setVisible(True)
        self._record_bar.start()
        self._act_rec_start.setEnabled(False)
        self._act_rec_stop.setEnabled(True)
        self._set_state_label("recording")
        self._logger.info("录制已开始")

    def _stop_recording(self):
        if not self._recording:
            return

        actions = self._recorder.stop()
        self._recording = False
        self._record_bar.stop()
        self._record_bar.setVisible(False)
        self._act_rec_start.setEnabled(True)
        self._act_rec_stop.setEnabled(False)
        self._set_state_label(ExecutorState.IDLE)

        if not actions:
            self._logger.info("录制结束，无有效动作")
            return

        # 将录制的动作追加到当前脚本
        self._current_script.actions.extend(actions)
        self._is_modified = True
        self._refresh_table()
        self._update_title()
        self._logger.info(f"录制结束，追加了 {len(actions)} 个动作")

    def _on_record_event(self, event):
        """录制事件回调（非主线程）"""
        count = self._recorder.get_event_count()
        # 使用 QTimer.singleShot 切换到主线程更新UI
        QTimer.singleShot(0, lambda: self._record_bar.update_event_count(count))

    # ================================================================== #
    # 设置
    # ================================================================== #

    def _open_settings(self):
        dialog = SettingsDialog(self._config_path, self)
        dialog.settings_changed.connect(self._apply_settings)
        dialog.exec()

    def _apply_settings(self, config: dict):
        self._config = config
        # 重新注册热键
        self._hotkey_mgr.unregister_all()
        self._setup_hotkeys()
        # 更新分辨率适配器
        res = config.get("resolution", {})
        self._adapter.set_mode(res.get("mode", "absolute"))
        self._adapter.set_recorded_resolution(
            res.get("base_width", 1920), res.get("base_height", 1080)
        )
        self._logger.info("设置已应用")

    # ================================================================== #
    # 关闭事件
    # ================================================================== #

    def closeEvent(self, event):
        if not self._confirm_discard():
            event.ignore()
            return

        # 停止执行器
        if self._executor.isRunning():
            self._executor.stop()
            self._executor.wait(3000)
            if self._executor.isRunning():
                QMessageBox.warning(
                    self,
                    "正在执行",
                    "脚本仍在后台执行，请先等待任务停止后再关闭窗口。",
                )
                event.ignore()
                return

        # 停止录制
        if self._recording:
            self._recorder.stop()

        # 注销热键
        self._hotkey_mgr.unregister_all()

        # 保存窗口大小和上次脚本
        self._config["window"] = {
            "width":  self.width(),
            "height": self.height(),
        }
        if self._current_script.file_path:
            self._config["last_script"] = self._current_script.file_path
        write_json(self._config_path, self._config)

        self._logger.info("精灵 已退出")
        event.accept()
