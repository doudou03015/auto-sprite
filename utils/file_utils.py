"""
文件工具模块
提供文件读写、路径处理、资源定位等工具函数。
支持 PyInstaller 打包后的资源路径处理。
"""
import json
import os
import sys
import shutil
from datetime import datetime
from typing import Any, Dict, List, Optional


def get_resource_path(relative_path: str) -> str:
    """
    获取资源文件的绝对路径。
    兼容直接运行和 PyInstaller 打包后的两种场景。
    """
    if hasattr(sys, "_MEIPASS"):
        # PyInstaller 打包后，资源在临时目录中
        base_path = sys._MEIPASS
    else:
        # 直接运行时，以 main.py 所在目录为根
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def get_writable_path(relative_path: str) -> str:
    """
    获取可写文件的绝对路径。
    打包后可写路径位于 exe 同目录，而非临时目录。
    """
    if hasattr(sys, "_MEIPASS"):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    full_path = os.path.join(base_path, relative_path)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    return full_path


def ensure_dir(path: str) -> str:
    """确保目录存在，不存在则创建，返回路径"""
    os.makedirs(path, exist_ok=True)
    return path


def read_json(file_path: str, default: Any = None) -> Any:
    """读取 JSON 文件，若不存在或解析失败则返回 default"""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as e:
        from utils.logger import get_logger
        get_logger().warning(f"JSON解析失败 [{file_path}]: {e}")
        return default


def write_json(file_path: str, data: Any, indent: int = 2) -> bool:
    """写入 JSON 文件，返回是否成功"""
    try:
        os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
        return True
    except Exception as e:
        from utils.logger import get_logger
        get_logger().error(f"写入JSON失败 [{file_path}]: {e}")
        return False


def list_scripts(scripts_dir: str) -> List[str]:
    """列出脚本目录中所有 .json 文件"""
    ensure_dir(scripts_dir)
    files = []
    for f in os.listdir(scripts_dir):
        if f.endswith(".json"):
            files.append(os.path.join(scripts_dir, f))
    return sorted(files)


def backup_file(file_path: str) -> Optional[str]:
    """备份文件，返回备份文件路径"""
    if not os.path.exists(file_path):
        return None
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f"{file_path}.{timestamp}.bak"
    shutil.copy2(file_path, backup_path)
    return backup_path


def deep_merge(base: Dict, override: Dict) -> Dict:
    """深度合并两个字典，override 覆盖 base"""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result
