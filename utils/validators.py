"""
输入验证模块
在执行动作前对参数进行合法性检查。
"""
import os
from typing import Tuple, Optional


def validate_coords(x: any, y: any) -> Tuple[bool, str]:
    """验证坐标值合法性"""
    try:
        ix, iy = int(x), int(y)
        if ix < 0 or iy < 0:
            return False, f"坐标不能为负数: ({ix}, {iy})"
        return True, ""
    except (TypeError, ValueError):
        return False, f"坐标必须是整数: x={x}, y={y}"


def validate_duration(value: any) -> Tuple[bool, str]:
    """验证时长/延时合法性"""
    try:
        f = float(value)
        if f < 0:
            return False, f"时长不能为负数: {f}"
        if f > 3600:
            return False, f"时长不能超过3600秒: {f}"
        return True, ""
    except (TypeError, ValueError):
        return False, f"时长必须是数字: {value}"


def validate_image_path(path: str) -> Tuple[bool, str]:
    """验证图片路径合法性"""
    if not path:
        return False, "图片路径不能为空"
    if not os.path.exists(path):
        return False, f"图片文件不存在: {path}"
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"):
        return False, f"不支持的图片格式: {ext}"
    return True, ""


def validate_threshold(value: any) -> Tuple[bool, str]:
    """验证图像识别阈值合法性（0.0~1.0）"""
    try:
        f = float(value)
        if not 0.0 <= f <= 1.0:
            return False, f"阈值必须在0.0~1.0之间: {f}"
        return True, ""
    except (TypeError, ValueError):
        return False, f"阈值必须是数字: {value}"


def validate_retry_count(value: any) -> Tuple[bool, str]:
    """验证重试次数合法性"""
    try:
        i = int(value)
        if i < 0:
            return False, f"重试次数不能为负数: {i}"
        if i > 100:
            return False, f"重试次数不能超过100: {i}"
        return True, ""
    except (TypeError, ValueError):
        return False, f"重试次数必须是整数: {value}"


def validate_loop_count(value: any) -> Tuple[bool, str]:
    """验证循环次数合法性"""
    try:
        i = int(value)
        if i < 0:
            return False, f"循环次数不能为负数: {i}"
        return True, ""  # 0 表示无限循环
    except (TypeError, ValueError):
        return False, f"循环次数必须是整数: {value}"


def validate_action_params(action_type: str, params: dict) -> Tuple[bool, str]:
    """
    根据动作类型验证参数合法性。
    返回 (is_valid, error_message)。
    """
    mouse_actions = {
        "mouse_move", "mouse_click_left", "mouse_click_right",
        "mouse_double_click", "mouse_press", "mouse_release",
        "mouse_drag", "image_click"
    }

    if action_type in mouse_actions and action_type != "image_click":
        ok, msg = validate_coords(params.get("x", 0), params.get("y", 0))
        if not ok:
            return False, msg

    if action_type == "mouse_drag":
        ok, msg = validate_coords(params.get("end_x", 0), params.get("end_y", 0))
        if not ok:
            return False, f"目标坐标: {msg}"

    if action_type in ("delay",):
        ok, msg = validate_duration(params.get("duration", 1.0))
        if not ok:
            return False, msg

    if action_type == "image_click":
        ok, msg = validate_image_path(params.get("image_path", ""))
        if not ok:
            return False, msg
        ok, msg = validate_threshold(params.get("threshold", 0.8))
        if not ok:
            return False, msg

    if action_type == "loop_start":
        ok, msg = validate_loop_count(params.get("count", 1))
        if not ok:
            return False, msg

    return True, ""
