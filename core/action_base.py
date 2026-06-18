"""
动作基础模型
定义所有动作的数据结构、类型枚举和参数模式。
所有动作都基于 Action 数据类，通过 action_type 字段区分。
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List
from enum import Enum


class ActionType(str, Enum):
    """支持的动作类型枚举"""
    # 鼠标动作
    MOUSE_MOVE = "mouse_move"
    MOUSE_CLICK_LEFT = "mouse_click_left"
    MOUSE_CLICK_RIGHT = "mouse_click_right"
    MOUSE_DOUBLE_CLICK = "mouse_double_click"
    MOUSE_PRESS = "mouse_press"
    MOUSE_RELEASE = "mouse_release"
    MOUSE_DRAG = "mouse_drag"
    MOUSE_SCROLL = "mouse_scroll"
    # 键盘动作
    KEY_PRESS = "key_press"
    KEY_COMBO = "key_combo"
    TEXT_INPUT = "text_input"
    # 流程控制
    DELAY = "delay"
    LOOP_START = "loop_start"
    LOOP_END = "loop_end"
    IF_CONDITION = "if_condition"
    # 图像与OCR
    IMAGE_CLICK = "image_click"
    OCR_ACTION = "ocr_action"
    SCREENSHOT = "screenshot"
    COLOR_CHECK = "color_check"
    # 窗口控制
    WINDOW_ACTIVATE = "window_activate"
    WINDOW_SWITCH = "window_switch"
    WINDOW_WAIT = "window_wait"


class OnFailAction(str, Enum):
    """动作失败时的处理策略"""
    IGNORE = "ignore"   # 忽略错误，继续执行
    RETRY = "retry"     # 重试 retry_count 次
    STOP = "stop"       # 停止整个脚本


# 各动作类型的参数模式定义
# 格式: { param_name: { type, label, default, min, max, options } }
ACTION_PARAM_SCHEMA: Dict[str, Dict[str, Dict]] = {
    ActionType.MOUSE_MOVE: {
        "x":        {"type": "int",   "label": "X坐标",       "default": 0,   "min": 0},
        "y":        {"type": "int",   "label": "Y坐标",       "default": 0,   "min": 0},
        "duration": {"type": "float", "label": "移动时长(秒)", "default": 0.0, "min": 0.0},
        "relative": {"type": "bool",  "label": "相对坐标",    "default": False},
    },
    ActionType.MOUSE_CLICK_LEFT: {
        "x":            {"type": "int",  "label": "X坐标",     "default": 0, "min": 0},
        "y":            {"type": "int",  "label": "Y坐标",     "default": 0, "min": 0},
        "clicks":       {"type": "int",  "label": "点击次数",  "default": 1, "min": 1, "max": 10},
        "random_offset":{"type": "bool", "label": "随机偏移",  "default": False},
        "offset_range": {"type": "int",  "label": "偏移范围(px)","default": 5, "min": 0, "max": 50},
    },
    ActionType.MOUSE_CLICK_RIGHT: {
        "x":            {"type": "int",  "label": "X坐标",    "default": 0, "min": 0},
        "y":            {"type": "int",  "label": "Y坐标",    "default": 0, "min": 0},
        "random_offset":{"type": "bool", "label": "随机偏移", "default": False},
        "offset_range": {"type": "int",  "label": "偏移范围", "default": 5, "min": 0},
    },
    ActionType.MOUSE_DOUBLE_CLICK: {
        "x":            {"type": "int",  "label": "X坐标",    "default": 0, "min": 0},
        "y":            {"type": "int",  "label": "Y坐标",    "default": 0, "min": 0},
        "random_offset":{"type": "bool", "label": "随机偏移", "default": False},
        "offset_range": {"type": "int",  "label": "偏移范围", "default": 5, "min": 0},
    },
    ActionType.MOUSE_PRESS: {
        "x":     {"type": "int",    "label": "X坐标", "default": 0, "min": 0},
        "y":     {"type": "int",    "label": "Y坐标", "default": 0, "min": 0},
        "button":{"type": "choice", "label": "按键",  "default": "left",
                  "options": ["left", "right", "middle"]},
    },
    ActionType.MOUSE_RELEASE: {
        "x":     {"type": "int",    "label": "X坐标", "default": 0, "min": 0},
        "y":     {"type": "int",    "label": "Y坐标", "default": 0, "min": 0},
        "button":{"type": "choice", "label": "按键",  "default": "left",
                  "options": ["left", "right", "middle"]},
    },
    ActionType.MOUSE_DRAG: {
        "x":       {"type": "int",   "label": "起始X",      "default": 0, "min": 0},
        "y":       {"type": "int",   "label": "起始Y",      "default": 0, "min": 0},
        "end_x":   {"type": "int",   "label": "目标X",      "default": 100, "min": 0},
        "end_y":   {"type": "int",   "label": "目标Y",      "default": 100, "min": 0},
        "duration":{"type": "float", "label": "拖拽时长(秒)","default": 0.5, "min": 0.0},
        "button":  {"type": "choice","label": "按键",       "default": "left",
                    "options": ["left", "right", "middle"]},
    },
    ActionType.MOUSE_SCROLL: {
        "x":      {"type": "int", "label": "X坐标",  "default": 0,  "min": 0},
        "y":      {"type": "int", "label": "Y坐标",  "default": 0,  "min": 0},
        "clicks": {"type": "int", "label": "滚动格数","default": 3},
        "direction":{"type": "choice","label": "方向","default": "up",
                     "options": ["up", "down"]},
    },
    ActionType.KEY_PRESS: {
        "key":         {"type": "str",   "label": "按键",          "default": "enter"},
        "duration":    {"type": "float", "label": "按住时长(秒)",   "default": 0.0, "min": 0.0},
        "delay_before":{"type": "float", "label": "按前延时(秒)",   "default": 0.0, "min": 0.0},
        "delay_after": {"type": "float", "label": "按后延时(秒)",   "default": 0.0, "min": 0.0},
    },
    ActionType.KEY_COMBO: {
        "combo":   {"type": "str",   "label": "组合键(如Ctrl+C)", "default": "ctrl+c"},
        "duration":{"type": "float", "label": "按住时长(秒)",     "default": 0.0, "min": 0.0},
    },
    ActionType.TEXT_INPUT: {
        "text":    {"type": "text",  "label": "输入文本",   "default": ""},
        "interval":{"type": "float", "label": "字符间隔(秒)","default": 0.0, "min": 0.0},
    },
    ActionType.DELAY: {
        "duration": {"type": "float", "label": "延时时长(秒)", "default": 1.0, "min": 0.0},
        "random":   {"type": "bool",  "label": "随机延时",     "default": False},
        "random_max":{"type": "float","label": "随机最大值(秒)","default": 2.0, "min": 0.0},
    },
    ActionType.LOOP_START: {
        "count":    {"type": "int",  "label": "循环次数(0=无限)", "default": 1, "min": 0},
        "loop_id":  {"type": "str",  "label": "循环ID",          "default": "loop1"},
    },
    ActionType.LOOP_END: {
        "loop_id":  {"type": "str",  "label": "对应循环ID",      "default": "loop1"},
    },
    ActionType.IF_CONDITION: {
        "condition_type":{"type": "choice", "label": "条件类型", "default": "image_found",
                          "options": ["image_found", "color_match", "ocr_contains"]},
        "image_path": {"type": "filepath", "label": "图片路径", "default": ""},
        "threshold":  {"type": "float",    "label": "匹配阈值", "default": 0.8, "min": 0.0, "max": 1.0},
        "color_x":    {"type": "int",      "label": "取色X",    "default": 0, "min": 0},
        "color_y":    {"type": "int",      "label": "取色Y",    "default": 0, "min": 0},
        "color_rgb":  {"type": "str",      "label": "目标颜色(#RRGGBB)", "default": "#FFFFFF"},
        "ocr_text":   {"type": "str",      "label": "OCR目标文字", "default": ""},
        "skip_steps": {"type": "int",      "label": "条件不满足跳过步数", "default": 1, "min": 0},
    },
    ActionType.IMAGE_CLICK: {
        "image_path": {"type": "filepath", "label": "模板图片路径", "default": ""},
        "threshold":  {"type": "float",    "label": "匹配阈值",    "default": 0.8, "min": 0.0, "max": 1.0},
        "region_x":   {"type": "int",      "label": "搜索区域X",   "default": 0, "min": 0},
        "region_y":   {"type": "int",      "label": "搜索区域Y",   "default": 0, "min": 0},
        "region_w":   {"type": "int",      "label": "搜索区域宽",  "default": 0, "min": 0},
        "region_h":   {"type": "int",      "label": "搜索区域高",  "default": 0, "min": 0},
        "on_not_found":{"type": "choice",  "label": "未找到时",    "default": "stop",
                        "options": ["stop", "skip", "retry"]},
        "offset_x":   {"type": "int",      "label": "点击偏移X",   "default": 0},
        "offset_y":   {"type": "int",      "label": "点击偏移Y",   "default": 0},
    },
    ActionType.OCR_ACTION: {
        "region_x":   {"type": "int",    "label": "识别区域X",    "default": 0, "min": 0},
        "region_y":   {"type": "int",    "label": "识别区域Y",    "default": 0, "min": 0},
        "region_w":   {"type": "int",    "label": "识别区域宽",   "default": 0, "min": 0},
        "region_h":   {"type": "int",    "label": "识别区域高",   "default": 0, "min": 0},
        "target_text":{"type": "str",    "label": "目标文字",     "default": ""},
        "language":   {"type": "str",    "label": "OCR语言",      "default": "chi_sim+eng"},
        "action":     {"type": "choice", "label": "识别成功后",   "default": "click",
                       "options": ["click", "log", "stop"]},
        "click_x":    {"type": "int",    "label": "点击X",        "default": 0, "min": 0},
        "click_y":    {"type": "int",    "label": "点击Y",        "default": 0, "min": 0},
        "preprocess": {"type": "bool",   "label": "图像预处理",   "default": True},
    },
    ActionType.SCREENSHOT: {
        "save_path":  {"type": "str",  "label": "保存路径",        "default": "screenshots/"},
        "filename":   {"type": "str",  "label": "文件名(空=自动)", "default": ""},
        "region_x":   {"type": "int",  "label": "区域X(0=全屏)",  "default": 0, "min": 0},
        "region_y":   {"type": "int",  "label": "区域Y",          "default": 0, "min": 0},
        "region_w":   {"type": "int",  "label": "区域宽",         "default": 0, "min": 0},
        "region_h":   {"type": "int",  "label": "区域高",         "default": 0, "min": 0},
    },
    ActionType.COLOR_CHECK: {
        "x":          {"type": "int", "label": "取色X",           "default": 0, "min": 0},
        "y":          {"type": "int", "label": "取色Y",           "default": 0, "min": 0},
        "color_rgb":  {"type": "str", "label": "目标颜色(#RRGGBB)","default": "#FFFFFF"},
        "tolerance":  {"type": "int", "label": "容差(0-255)",     "default": 10, "min": 0, "max": 255},
        "on_not_match":{"type": "choice","label": "不匹配时",     "default": "stop",
                        "options": ["stop", "skip", "retry"]},
    },
    ActionType.WINDOW_ACTIVATE: {
        "title":      {"type": "str",  "label": "窗口标题(支持模糊)", "default": ""},
        "timeout":    {"type": "float","label": "超时时间(秒)",       "default": 5.0, "min": 0.0},
    },
    ActionType.WINDOW_SWITCH: {
        "title":      {"type": "str",  "label": "窗口标题",   "default": ""},
        "timeout":    {"type": "float","label": "超时时间(秒)","default": 5.0, "min": 0.0},
    },
    ActionType.WINDOW_WAIT: {
        "title":      {"type": "str",  "label": "等待窗口标题",  "default": ""},
        "timeout":    {"type": "float","label": "超时时间(秒)",   "default": 10.0, "min": 0.0},
        "interval":   {"type": "float","label": "检查间隔(秒)",   "default": 0.5, "min": 0.1},
        "on_timeout": {"type": "choice","label": "超时后",        "default": "stop",
                       "options": ["stop", "skip"]},
    },
}

# 动作类型的中文显示名称
ACTION_DISPLAY_NAMES: Dict[str, str] = {
    ActionType.MOUSE_MOVE:        "鼠标移动",
    ActionType.MOUSE_CLICK_LEFT:  "左键单击",
    ActionType.MOUSE_CLICK_RIGHT: "右键单击",
    ActionType.MOUSE_DOUBLE_CLICK:"鼠标双击",
    ActionType.MOUSE_PRESS:       "鼠标按下",
    ActionType.MOUSE_RELEASE:     "鼠标松开",
    ActionType.MOUSE_DRAG:        "鼠标拖拽",
    ActionType.MOUSE_SCROLL:      "鼠标滚轮",
    ActionType.KEY_PRESS:         "键盘按键",
    ActionType.KEY_COMBO:         "组合键",
    ActionType.TEXT_INPUT:        "文本输入",
    ActionType.DELAY:             "延时等待",
    ActionType.LOOP_START:        "循环开始",
    ActionType.LOOP_END:          "循环结束",
    ActionType.IF_CONDITION:      "条件判断",
    ActionType.IMAGE_CLICK:       "图片识别点击",
    ActionType.OCR_ACTION:        "OCR识别动作",
    ActionType.SCREENSHOT:        "截图保存",
    ActionType.COLOR_CHECK:       "颜色判断",
    ActionType.WINDOW_ACTIVATE:   "激活窗口",
    ActionType.WINDOW_SWITCH:     "切换窗口",
    ActionType.WINDOW_WAIT:       "等待窗口",
}

# 动作分组（用于左侧面板分组展示）
ACTION_GROUPS: Dict[str, List[str]] = {
    "鼠标操作": [
        ActionType.MOUSE_MOVE, ActionType.MOUSE_CLICK_LEFT,
        ActionType.MOUSE_CLICK_RIGHT, ActionType.MOUSE_DOUBLE_CLICK,
        ActionType.MOUSE_PRESS, ActionType.MOUSE_RELEASE,
        ActionType.MOUSE_DRAG, ActionType.MOUSE_SCROLL,
    ],
    "键盘操作": [
        ActionType.KEY_PRESS, ActionType.KEY_COMBO, ActionType.TEXT_INPUT,
    ],
    "流程控制": [
        ActionType.DELAY, ActionType.LOOP_START, ActionType.LOOP_END,
        ActionType.IF_CONDITION,
    ],
    "图像识别": [
        ActionType.IMAGE_CLICK, ActionType.SCREENSHOT,
        ActionType.COLOR_CHECK,
    ],
    "OCR识别": [
        ActionType.OCR_ACTION,
    ],
    "窗口控制": [
        ActionType.WINDOW_ACTIVATE, ActionType.WINDOW_SWITCH,
        ActionType.WINDOW_WAIT,
    ],
}


@dataclass
class Action:
    """
    统一动作数据模型。
    所有脚本步骤都由 Action 实例表示。
    """
    action_type: str                          # ActionType 枚举值
    enabled: bool = True                      # 是否启用
    params: Dict[str, Any] = field(default_factory=dict)  # 动作参数
    delay_before: float = 0.0                 # 执行前延时（秒）
    delay_after: float = 0.0                  # 执行后延时（秒）
    retry_count: int = 0                      # 失败重试次数
    on_fail: str = OnFailAction.STOP          # 失败处理策略
    description: str = ""                     # 步骤备注

    def to_dict(self) -> dict:
        """序列化为字典（用于JSON保存）"""
        return {
            "action_type":  self.action_type,
            "enabled":      self.enabled,
            "params":       self.params,
            "delay_before": self.delay_before,
            "delay_after":  self.delay_after,
            "retry_count":  self.retry_count,
            "on_fail":      self.on_fail,
            "description":  self.description,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Action":
        """从字典反序列化（用于JSON加载）"""
        return cls(
            action_type=  data.get("action_type", ActionType.DELAY),
            enabled=      data.get("enabled", True),
            params=       data.get("params", {}),
            delay_before= data.get("delay_before", 0.0),
            delay_after=  data.get("delay_after", 0.0),
            retry_count=  data.get("retry_count", 0),
            on_fail=      data.get("on_fail", OnFailAction.STOP),
            description=  data.get("description", ""),
        )

    def get_summary(self) -> str:
        """生成参数摘要字符串，用于表格显示"""
        p = self.params
        t = self.action_type
        try:
            if t in (ActionType.MOUSE_MOVE, ActionType.MOUSE_CLICK_LEFT,
                     ActionType.MOUSE_CLICK_RIGHT, ActionType.MOUSE_DOUBLE_CLICK,
                     ActionType.MOUSE_PRESS, ActionType.MOUSE_RELEASE):
                return f"({p.get('x', 0)}, {p.get('y', 0)})"
            elif t == ActionType.MOUSE_DRAG:
                return f"({p.get('x',0)},{p.get('y',0)}) → ({p.get('end_x',0)},{p.get('end_y',0)})"
            elif t == ActionType.MOUSE_SCROLL:
                return f"{p.get('direction','up')} {p.get('clicks',3)}格"
            elif t == ActionType.KEY_PRESS:
                return p.get("key", "")
            elif t == ActionType.KEY_COMBO:
                return p.get("combo", "")
            elif t == ActionType.TEXT_INPUT:
                text = p.get("text", "")
                return text[:20] + "..." if len(text) > 20 else text
            elif t == ActionType.DELAY:
                dur = p.get("duration", 1.0)
                if p.get("random"):
                    return f"随机 {dur}~{p.get('random_max', dur*2)}秒"
                return f"{dur}秒"
            elif t == ActionType.LOOP_START:
                count = p.get("count", 1)
                return f"{'无限' if count == 0 else count}次 [{p.get('loop_id','')}]"
            elif t == ActionType.LOOP_END:
                return f"[{p.get('loop_id','')}]"
            elif t == ActionType.IMAGE_CLICK:
                path = p.get("image_path", "")
                return f"{os.path.basename(path)} 阈值={p.get('threshold', 0.8)}"
            elif t == ActionType.OCR_ACTION:
                return f'识别"{p.get("target_text","")}"'
            elif t in (ActionType.WINDOW_ACTIVATE, ActionType.WINDOW_SWITCH, ActionType.WINDOW_WAIT):
                return p.get("title", "")
            elif t == ActionType.SCREENSHOT:
                return p.get("save_path", "")
            elif t == ActionType.COLOR_CHECK:
                return f"({p.get('x',0)},{p.get('y',0)}) {p.get('color_rgb','#FFF')}"
        except Exception:
            pass
        return str(p)


def get_default_params(action_type: str) -> Dict[str, Any]:
    """获取指定动作类型的默认参数字典"""
    schema = ACTION_PARAM_SCHEMA.get(action_type, {})
    return {key: spec.get("default") for key, spec in schema.items()}


def make_action(action_type: str, **kwargs) -> Action:
    """便捷工厂函数：创建带默认参数的动作"""
    params = get_default_params(action_type)
    params.update(kwargs)
    return Action(action_type=action_type, params=params)
