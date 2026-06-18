"""
动作执行器
在独立线程中执行动作列表，支持暂停/继续/停止。
通过 Qt 信号向 UI 层汇报进度、日志和状态变化。
"""
import os
import time
import random
import threading
from typing import List, Optional

from PySide6.QtCore import QThread, Signal

from core.action_base import Action, ActionType, OnFailAction
from core.resolution_adapter import ResolutionAdapter
from utils.logger import get_logger
from utils.helpers import random_offset, sleep_interruptible
from utils.file_utils import get_writable_path

# 可选依赖
try:
    import pyautogui
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.0
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False

try:
    import keyboard as kb
    KEYBOARD_AVAILABLE = True
except ImportError:
    KEYBOARD_AVAILABLE = False

try:
    import pyperclip
    PYPERCLIP_AVAILABLE = True
except ImportError:
    PYPERCLIP_AVAILABLE = False


class ExecutorState:
    IDLE    = "idle"
    RUNNING = "running"
    PAUSED  = "paused"
    STOPPED = "stopped"


class ActionExecutor(QThread):
    """
    动作执行线程。
    通过信号与主线程通信，绝不直接操作 UI。
    """

    # 信号定义
    step_started  = Signal(int)          # 开始执行第 n 步（0-based）
    step_finished = Signal(int, bool)    # 第 n 步执行完成，True=成功
    step_error    = Signal(int, str)     # 第 n 步执行出错
    state_changed = Signal(str)          # 状态变化（ExecutorState 值）
    log_message   = Signal(str, str)     # (level, message)
    finished_all  = Signal(bool)         # 全部执行完毕，True=正常结束

    def __init__(self, parent=None):
        super().__init__(parent)
        self._logger = get_logger()
        self._actions: List[Action] = []
        self._state = ExecutorState.IDLE
        self._pause_event = threading.Event()
        self._stop_event  = threading.Event()
        self._pause_event.set()   # 初始不暂停

        # 全局设置
        self.click_interval:  float = 0.1
        self.random_offset_enabled: bool = False
        self.random_offset_range:   int  = 5
        self.retry_count:           int  = 0
        self.on_error:        str   = OnFailAction.STOP
        self.tesseract_path:  str   = ""
        self.ocr_language:    str   = "chi_sim+eng"

        # 分辨率适配器（外部注入）
        self.adapter: Optional[ResolutionAdapter] = None

        # 循环栈：[(loop_id, start_index, count, current_iteration)]
        self._loop_stack = []

        # 延迟导入的模块（减少启动时间）
        self._image_matcher = None
        self._ocr_engine    = None
        self._window_manager = None

    # ------------------------------------------------------------------ #
    # 公共控制接口（主线程调用）
    # ------------------------------------------------------------------ #

    def set_actions(self, actions: List[Action]) -> None:
        self._actions = actions

    def set_global_settings(self, settings: dict) -> None:
        self.click_interval          = settings.get("click_interval", 0.1)
        self.random_offset_enabled   = settings.get("random_offset", False)
        self.random_offset_range     = settings.get(
            "random_offset_range",
            settings.get("offset_range", 5),
        )
        self.retry_count             = settings.get("retry_count", 0)
        self.on_error                = settings.get("on_error", OnFailAction.STOP)
        self.tesseract_path          = settings.get("tesseract_path", "")
        self.ocr_language            = settings.get("ocr_language", "chi_sim+eng")

    def pause(self) -> None:
        self._pause_event.clear()
        self._set_state(ExecutorState.PAUSED)
        self._log("INFO", "执行已暂停")

    def resume(self) -> None:
        self._pause_event.set()
        self._set_state(ExecutorState.RUNNING)
        self._log("INFO", "执行已恢复")

    def stop(self) -> None:
        self._stop_event.set()
        self._pause_event.set()   # 确保从暂停中唤醒
        self._log("INFO", "正在停止执行...")

    def get_state(self) -> str:
        return self._state

    # ------------------------------------------------------------------ #
    # QThread 入口
    # ------------------------------------------------------------------ #

    def run(self) -> None:
        self._stop_event.clear()
        self._pause_event.set()
        self._loop_stack = []
        self._set_state(ExecutorState.RUNNING)
        self._log("INFO", f"开始执行，共 {len(self._actions)} 个步骤")

        if not PYAUTOGUI_AVAILABLE:
            self._log("ERROR", "pyautogui 未安装，鼠标键盘操作不可用。"
                                "请运行: pip install pyautogui")

        index = 0
        success = True

        while index < len(self._actions):
            # 停止检查
            if self._stop_event.is_set():
                success = False
                break

            # 暂停检查（阻塞等待恢复）
            while not self._pause_event.wait(timeout=0.1):
                if self._stop_event.is_set():
                    success = False
                    break
            if self._stop_event.is_set():
                success = False
                break

            action = self._actions[index]

            # 跳过禁用步骤
            if not action.enabled:
                index += 1
                continue

            self.step_started.emit(index)
            self._log("INFO", f"步骤 {index + 1}: {self._format_action(action)}")

            # 执行前延时
            if action.delay_before > 0:
                self._interruptible_sleep(action.delay_before)
                if self._stop_event.is_set():
                    success = False
                    break

            # 执行动作（含重试逻辑）
            ok, jump_to = self._execute_with_retry(action, index)

            if not ok:
                self.step_error.emit(index, f"步骤 {index + 1} 执行失败")
                on_fail = action.on_fail or self.on_error
                if on_fail == OnFailAction.STOP:
                    success = False
                    break
                # IGNORE: 继续下一步

            self.step_finished.emit(index, ok)

            # 执行后延时
            if action.delay_after > 0:
                self._interruptible_sleep(action.delay_after)
                if self._stop_event.is_set():
                    success = False
                    break

            # 流程跳转（loop/if 控制）
            if jump_to is not None:
                index = jump_to
            else:
                index += 1

        self._set_state(ExecutorState.IDLE)
        if success:
            self._log("INFO", "脚本执行完毕")
        else:
            self._log("WARNING", "脚本已停止（手动停止或发生错误）")
        self.finished_all.emit(success)

    # ------------------------------------------------------------------ #
    # 执行单个动作（含重试）
    # ------------------------------------------------------------------ #

    def _execute_with_retry(self, action: Action, index: int
                             ) -> tuple:
        """
        执行单个动作，按 action.retry_count 重试。
        返回 (success: bool, jump_to: Optional[int])。
        """
        retry_count = action.retry_count if action.retry_count > 0 else self.retry_count
        attempts = max(1, retry_count + 1)
        last_err = ""
        for attempt in range(attempts):
            if self._stop_event.is_set():
                return False, None
            if attempt > 0:
                self._log("INFO", f"  第 {attempt + 1} 次重试...")
                time.sleep(0.5)
            try:
                jump_to = self._dispatch(action, index)
                return True, jump_to
            except Exception as e:
                last_err = str(e)
                self._log("WARNING", f"  执行异常: {e}")

        self._log("ERROR", f"步骤 {index + 1} 全部重试失败: {last_err}")
        return False, None

    def _dispatch(self, action: Action, index: int) -> Optional[int]:
        """
        根据 action_type 派发到对应的处理方法。
        返回 jump_to（下一步的索引），None 表示顺序执行。
        """
        t = action.action_type
        p = action.params

        # --- 鼠标动作 ---
        if t == ActionType.MOUSE_MOVE:
            self._mouse_move(p)
        elif t == ActionType.MOUSE_CLICK_LEFT:
            self._mouse_click(p, "left")
        elif t == ActionType.MOUSE_CLICK_RIGHT:
            self._mouse_click(p, "right")
        elif t == ActionType.MOUSE_DOUBLE_CLICK:
            self._mouse_double_click(p)
        elif t == ActionType.MOUSE_PRESS:
            self._mouse_press(p)
        elif t == ActionType.MOUSE_RELEASE:
            self._mouse_release(p)
        elif t == ActionType.MOUSE_DRAG:
            self._mouse_drag(p)
        elif t == ActionType.MOUSE_SCROLL:
            self._mouse_scroll(p)

        # --- 键盘动作 ---
        elif t == ActionType.KEY_PRESS:
            self._key_press(p)
        elif t == ActionType.KEY_COMBO:
            self._key_combo(p)
        elif t == ActionType.TEXT_INPUT:
            self._text_input(p)

        # --- 延时 ---
        elif t == ActionType.DELAY:
            self._delay(p)

        # --- 循环控制 ---
        elif t == ActionType.LOOP_START:
            return self._loop_start(p, index)
        elif t == ActionType.LOOP_END:
            return self._loop_end(p, index)

        # --- 条件判断 ---
        elif t == ActionType.IF_CONDITION:
            return self._if_condition(p, index)

        # --- 图像识别 ---
        elif t == ActionType.IMAGE_CLICK:
            self._image_click(p)
        elif t == ActionType.SCREENSHOT:
            self._screenshot(p)
        elif t == ActionType.COLOR_CHECK:
            self._color_check(p)

        # --- OCR ---
        elif t == ActionType.OCR_ACTION:
            self._ocr_action(p)

        # --- 窗口控制 ---
        elif t == ActionType.WINDOW_ACTIVATE:
            self._window_activate(p)
        elif t == ActionType.WINDOW_SWITCH:
            self._window_activate(p)
        elif t == ActionType.WINDOW_WAIT:
            self._window_wait(p)

        else:
            self._log("WARNING", f"未知动作类型: {t}，跳过")

        return None  # 顺序执行

    # ------------------------------------------------------------------ #
    # 鼠标实现
    # ------------------------------------------------------------------ #

    def _adapt_xy(self, params: dict) -> tuple:
        """适配坐标，应用随机偏移"""
        x = int(params.get("x", 0))
        y = int(params.get("y", 0))
        if self.adapter:
            x, y = self.adapter.adapt(x, y)
        if params.get("random_offset", self.random_offset_enabled):
            r = params.get("offset_range", self.random_offset_range)
            x, y = random_offset(x, y, r)
        return x, y

    def _mouse_move(self, p: dict):
        self._require_pyautogui("鼠标移动")
        x, y = self._adapt_xy(p)
        duration = float(p.get("duration", 0.0))
        pyautogui.moveTo(x, y, duration=duration)

    def _mouse_click(self, p: dict, button: str):
        self._require_pyautogui("鼠标点击")
        x, y = self._adapt_xy(p)
        clicks = int(p.get("clicks", 1))
        pyautogui.click(x, y, clicks=clicks, button=button,
                        interval=self.click_interval)
        self._log("INFO", f"  {button}单击 ({x}, {y})")

    def _mouse_double_click(self, p: dict):
        self._require_pyautogui("鼠标双击")
        x, y = self._adapt_xy(p)
        pyautogui.doubleClick(x, y)
        self._log("INFO", f"  双击 ({x}, {y})")

    def _mouse_press(self, p: dict):
        self._require_pyautogui("鼠标按下")
        x, y = self._adapt_xy(p)
        button = p.get("button", "left")
        pyautogui.mouseDown(x, y, button=button)

    def _mouse_release(self, p: dict):
        self._require_pyautogui("鼠标松开")
        x, y = self._adapt_xy(p)
        button = p.get("button", "left")
        pyautogui.mouseUp(x, y, button=button)

    def _mouse_drag(self, p: dict):
        self._require_pyautogui("鼠标拖拽")
        x, y = self._adapt_xy(p)
        end_x = int(p.get("end_x", 0))
        end_y = int(p.get("end_y", 0))
        if self.adapter:
            end_x, end_y = self.adapter.adapt(end_x, end_y)
        duration = float(p.get("duration", 0.5))
        button   = p.get("button", "left")
        pyautogui.moveTo(x, y)
        pyautogui.dragTo(end_x, end_y, duration=duration, button=button)
        self._log("INFO", f"  拖拽 ({x}, {y}) -> ({end_x}, {end_y})")

    def _mouse_scroll(self, p: dict):
        self._require_pyautogui("鼠标滚轮")
        x, y = self._adapt_xy(p)
        clicks = int(p.get("clicks", 3))
        direction = p.get("direction", "up")
        amount = clicks if direction == "up" else -clicks
        pyautogui.scroll(amount, x=x, y=y)

    # ------------------------------------------------------------------ #
    # 键盘实现
    # ------------------------------------------------------------------ #

    def _key_press(self, p: dict):
        key = p.get("key", "")
        if not key:
            return
        duration = float(p.get("duration", 0.0))
        self._require_pyautogui("键盘按键")
        if duration > 0:
            pyautogui.keyDown(key)
            time.sleep(duration)
            pyautogui.keyUp(key)
        else:
            pyautogui.press(key)
        self._log("INFO", f"  按键: {key}")

    def _key_combo(self, p: dict):
        combo = p.get("combo", "")
        if not combo:
            return
        self._require_pyautogui("组合键")
        keys = [k.strip().lower() for k in combo.split("+")]
        pyautogui.hotkey(*keys)
        self._log("INFO", f"  组合键: {combo}")

    def _text_input(self, p: dict):
        text = p.get("text", "")
        interval = float(p.get("interval", 0.0))
        self._require_pyautogui("文本输入")
        if text.isascii():
            pyautogui.write(text, interval=interval)
        else:
            if not PYPERCLIP_AVAILABLE:
                raise RuntimeError("输入中文或其他非 ASCII 文本需要安装 pyperclip")
            pyperclip.copy(text)
            pyautogui.hotkey("ctrl", "v")
        self._log("INFO", f"  输入文本: {text[:30]}...")

    # ------------------------------------------------------------------ #
    # 延时实现
    # ------------------------------------------------------------------ #

    def _delay(self, p: dict):
        duration = float(p.get("duration", 1.0))
        if p.get("random"):
            max_dur = float(p.get("random_max", duration * 2))
            duration = random.uniform(duration, max_dur)
        self._log("INFO", f"  延时 {duration:.2f}秒")
        self._interruptible_sleep(duration)

    # ------------------------------------------------------------------ #
    # 循环控制
    # ------------------------------------------------------------------ #

    def _loop_start(self, p: dict, index: int) -> Optional[int]:
        count   = int(p.get("count", 1))   # 0 = 无限
        loop_id = p.get("loop_id", f"loop_{index}")

        # 检查栈中是否已有此循环（恢复迭代）
        for i, entry in enumerate(self._loop_stack):
            if entry["loop_id"] == loop_id:
                # 已在循环中，继续
                return None

        # 新循环入栈
        self._loop_stack.append({
            "loop_id":   loop_id,
            "start":     index,
            "count":     count,
            "iteration": 0,
        })
        self._log("INFO", f"  循环开始: {loop_id}，计划{'无限' if count == 0 else count}次")
        return None

    def _loop_end(self, p: dict, index: int) -> Optional[int]:
        loop_id = p.get("loop_id", "")
        if not self._loop_stack:
            self._log("WARNING", "  循环结束标记但没有对应的循环开始，跳过")
            return None

        entry = None
        stack_idx = -1
        for i in range(len(self._loop_stack) - 1, -1, -1):
            if not loop_id or self._loop_stack[i]["loop_id"] == loop_id:
                entry = self._loop_stack[i]
                stack_idx = i
                break

        if entry is None:
            self._log("WARNING", f"  未找到对应的循环: {loop_id}")
            return None

        entry["iteration"] += 1
        count = entry["count"]
        if count == 0 or entry["iteration"] < count:
            self._log("INFO", f"  循环第 {entry['iteration'] + 1} 次"
                               f"{'（无限）' if count == 0 else f'/{count}'}")
            return entry["start"] + 1  # 跳回循环体开始
        else:
            # 循环结束
            self._log("INFO", f"  循环 {loop_id} 完成")
            self._loop_stack.pop(stack_idx)
            return None

    # ------------------------------------------------------------------ #
    # 条件判断
    # ------------------------------------------------------------------ #

    def _if_condition(self, p: dict, index: int) -> Optional[int]:
        condition_type = p.get("condition_type", "image_found")
        met = False

        if condition_type == "image_found":
            matcher = self._get_image_matcher()
            if matcher:
                path = p.get("image_path") or ""
                if not path:
                    raise ValueError("条件判断（image_found）：模板图片路径为空，请填写图片路径")
                threshold = float(p.get("threshold") or 0.8)
                result = matcher.match_template(path, threshold)
                met = result.found

        elif condition_type == "color_match":
            matcher = self._get_image_matcher()
            if matcher:
                cx = int(p.get("color_x", 0))
                cy = int(p.get("color_y", 0))
                color = p.get("color_rgb", "#FFFFFF")
                met = matcher.color_matches(cx, cy, color)

        elif condition_type == "ocr_contains":
            ocr = self._get_ocr_engine()
            if ocr:
                target = p.get("ocr_text", "")
                met = ocr.contains_text(target)

        self._log("INFO", f"  条件判断: {condition_type} = {'满足' if met else '不满足'}")

        if not met:
            skip = int(p.get("skip_steps", 1))
            return index + 1 + skip  # 跳过 skip_steps 步

        return None

    # ------------------------------------------------------------------ #
    # 图像识别
    # ------------------------------------------------------------------ #

    def _image_click(self, p: dict):
        matcher = self._get_image_matcher()
        if not matcher:
            raise RuntimeError("图像识别模块不可用")
        # 用 or 兜底：键不存在 / 值为 None / 值为空字符串 都统一为 ""
        path      = p.get("image_path") or ""
        threshold = float(p.get("threshold") or 0.8)
        region_x  = int(p.get("region_x") or 0)
        region_y  = int(p.get("region_y") or 0)
        region_w  = int(p.get("region_w") or 0)
        region_h  = int(p.get("region_h") or 0)
        region = (region_x, region_y, region_w, region_h) if region_w and region_h else None

        # 在进入 OpenCV 之前给出明确提示，避免底层报 NoneType 错误
        if not path:
            raise ValueError("图片识别点击：模板图片路径为空，请在右侧参数面板中点击「浏览」选择图片文件")

        result = matcher.match_template(path, threshold, region)
        if result.found:
            cx = result.center_x + int(p.get("offset_x") or 0)
            cy = result.center_y + int(p.get("offset_y") or 0)
            self._require_pyautogui("图片识别点击")
            pyautogui.click(cx, cy)
            self._log("INFO", f"  图像识别点击: ({cx},{cy}) 相似度={result.score:.3f}")
        else:
            on_not = p.get("on_not_found") or "stop"
            msg = f"图像未找到: {path}"
            if on_not == "stop":
                raise RuntimeError(msg)
            elif on_not == "skip":
                self._log("WARNING", f"  {msg}，跳过")
            elif on_not == "retry":
                raise RuntimeError(msg)  # 触发重试

    def _screenshot(self, p: dict):
        matcher = self._get_image_matcher()
        if not matcher:
            raise RuntimeError("截图模块不可用")
        save_path = p.get("save_path", "screenshots/")
        if not os.path.isabs(save_path):
            save_path = get_writable_path(save_path)
        filename  = p.get("filename", "")
        region_x  = int(p.get("region_x", 0))
        region_y  = int(p.get("region_y", 0))
        region_w  = int(p.get("region_w", 0))
        region_h  = int(p.get("region_h", 0))
        region = (region_x, region_y, region_w, region_h) if region_w and region_h else None
        matcher.capture_to_file(save_path, filename, region)

    def _color_check(self, p: dict):
        matcher = self._get_image_matcher()
        if not matcher:
            raise RuntimeError("图像模块不可用")
        x = int(p.get("x", 0))
        y = int(p.get("y", 0))
        color = p.get("color_rgb", "#FFFFFF")
        tolerance = int(p.get("tolerance", 10))
        ok = matcher.color_matches(x, y, color, tolerance)
        self._log("INFO", f"  颜色检查 ({x},{y}): {'匹配' if ok else '不匹配'}")
        if not ok:
            on_not = p.get("on_not_match", "stop")
            if on_not == "stop":
                raise RuntimeError(f"颜色不匹配: ({x},{y}) 期望={color}")

    # ------------------------------------------------------------------ #
    # OCR
    # ------------------------------------------------------------------ #

    def _ocr_action(self, p: dict):
        ocr = self._get_ocr_engine()
        if not ocr:
            raise RuntimeError("OCR 模块不可用")
        region_x = int(p.get("region_x", 0))
        region_y = int(p.get("region_y", 0))
        region_w = int(p.get("region_w", 0))
        region_h = int(p.get("region_h", 0))
        region   = (region_x, region_y, region_w, region_h) if region_w and region_h else None
        target   = p.get("target_text", "")
        lang     = p.get("language", "")
        preprocess = p.get("preprocess", True)
        action   = p.get("action", "log")

        found = ocr.contains_text(target, region, lang, preprocess)
        if found and action == "click":
            cx = int(p.get("click_x", 0))
            cy = int(p.get("click_y", 0))
            self._require_pyautogui("OCR 识别点击")
            pyautogui.click(cx, cy)
            self._log("INFO", f"  OCR识别到'{target}'，点击 ({cx},{cy})")
        elif found and action == "stop":
            raise RuntimeError(f"OCR触发停止: 识别到 '{target}'")

    # ------------------------------------------------------------------ #
    # 窗口控制
    # ------------------------------------------------------------------ #

    def _window_activate(self, p: dict):
        wm = self._get_window_manager()
        if not wm:
            raise RuntimeError("窗口管理模块不可用")
        title   = p.get("title", "")
        timeout = float(p.get("timeout", 5.0))
        ok = wm.activate_window(title, timeout)
        if not ok:
            raise RuntimeError(f"激活窗口失败: {title}")

    def _window_wait(self, p: dict):
        wm = self._get_window_manager()
        if not wm:
            raise RuntimeError("窗口管理模块不可用")
        title    = p.get("title", "")
        timeout  = float(p.get("timeout", 10.0))
        interval = float(p.get("interval", 0.5))
        ok = wm.wait_for_window(title, timeout, interval)
        if not ok:
            on_timeout = p.get("on_timeout", "stop")
            if on_timeout == "stop":
                raise RuntimeError(f"等待窗口超时: {title}")

    # ------------------------------------------------------------------ #
    # 辅助方法
    # ------------------------------------------------------------------ #

    def _interruptible_sleep(self, duration: float):
        """可被停止事件打断的睡眠"""
        sleep_interruptible(duration, stop_fn=self._stop_event.is_set)

    def _set_state(self, state: str):
        self._state = state
        self.state_changed.emit(state)

    def _require_pyautogui(self, action_name: str) -> None:
        if not PYAUTOGUI_AVAILABLE:
            raise RuntimeError(f"{action_name} 需要安装 pyautogui")

    def _log(self, level: str, message: str):
        self.log_message.emit(level, message)
        logger_fn = {
            "DEBUG":   self._logger.debug,
            "INFO":    self._logger.info,
            "WARNING": self._logger.warning,
            "ERROR":   self._logger.error,
        }.get(level, self._logger.info)
        logger_fn(message)

    def _format_action(self, action: Action) -> str:
        from core.action_base import ACTION_DISPLAY_NAMES
        name = ACTION_DISPLAY_NAMES.get(action.action_type, action.action_type)
        summary = action.get_summary()
        return f"{name}: {summary}" if summary else name

    def _get_image_matcher(self):
        if self._image_matcher is None:
            from core.image_matcher import ImageMatcher
            self._image_matcher = ImageMatcher()
        return self._image_matcher

    def _get_ocr_engine(self):
        if self._ocr_engine is None:
            from core.ocr_engine import OCREngine
            self._ocr_engine = OCREngine(
                tesseract_path=self.tesseract_path,
                language=self.ocr_language,
            )
        return self._ocr_engine

    def _get_window_manager(self):
        if self._window_manager is None:
            from core.window_manager import WindowManager
            self._window_manager = WindowManager()
        return self._window_manager
