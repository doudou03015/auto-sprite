"""
脚本管理模块
负责脚本的创建、保存、加载、另存为和最近文件管理。
脚本以 JSON 格式保存，包含元数据、全局设置和动作列表。
"""
import os
from datetime import datetime
from typing import List, Optional, Dict, Any

from core.action_base import Action
from utils.file_utils import read_json, write_json, ensure_dir, get_writable_path
from utils.logger import get_logger


# 脚本文件格式版本，升级时用于兼容旧格式
SCRIPT_FORMAT_VERSION = "1.0"
MAX_RECENT = 10  # 最近打开列表最大数量


class Script:
    """脚本数据容器"""

    def __init__(self):
        self.name: str = "未命名脚本"
        self.description: str = ""
        self.created_at: str = datetime.now().isoformat()
        self.modified_at: str = datetime.now().isoformat()
        self.format_version: str = SCRIPT_FORMAT_VERSION
        self.actions: List[Action] = []
        self.global_settings: Dict[str, Any] = {
            "click_interval": 0.1,
            "random_offset": False,
            "random_offset_range": 5,
            "on_error": "stop",
            "retry_count": 3,
        }
        # 录制时的分辨率，用于多分辨率适配
        self.recorded_resolution: Dict[str, int] = {
            "width": 1920,
            "height": 1080,
        }
        self.file_path: Optional[str] = None  # 当前文件路径（None=未保存）

    def is_modified(self) -> bool:
        """判断脚本是否有未保存的修改（简单通过时间戳判断）"""
        return self.file_path is None

    def to_dict(self) -> dict:
        """序列化为字典"""
        return {
            "format_version":       self.format_version,
            "name":                 self.name,
            "description":          self.description,
            "created_at":           self.created_at,
            "modified_at":          datetime.now().isoformat(),
            "global_settings":      self.global_settings,
            "recorded_resolution":  self.recorded_resolution,
            "actions":              [a.to_dict() for a in self.actions],
        }

    @classmethod
    def from_dict(cls, data: dict, file_path: str = None) -> "Script":
        """从字典反序列化"""
        s = cls()
        s.format_version      = data.get("format_version", SCRIPT_FORMAT_VERSION)
        s.name                = data.get("name", "未命名脚本")
        s.description         = data.get("description", "")
        s.created_at          = data.get("created_at", s.created_at)
        s.modified_at         = data.get("modified_at", s.modified_at)
        loaded_settings = data.get("global_settings", {})
        s.global_settings.update(loaded_settings)
        if "random_offset_range" not in loaded_settings and "offset_range" in loaded_settings:
            s.global_settings["random_offset_range"] = loaded_settings["offset_range"]
        s.global_settings.pop("offset_range", None)
        s.recorded_resolution = data.get("recorded_resolution", s.recorded_resolution)
        s.actions             = [Action.from_dict(a) for a in data.get("actions", [])]
        s.file_path           = file_path
        return s


class ScriptManager:
    """脚本管理器：提供脚本的 CRUD 和最近文件管理"""

    def __init__(self, scripts_dir: str = "scripts", config_path: str = None):
        self.scripts_dir = get_writable_path(scripts_dir)
        ensure_dir(self.scripts_dir)
        self._config_path = config_path or get_writable_path("config/app_config.json")
        self._logger = get_logger()
        self._recent: List[str] = []
        self._load_recent()

    # ------------------------------------------------------------------ #
    # 最近文件管理
    # ------------------------------------------------------------------ #

    def _load_recent(self) -> None:
        cfg = read_json(self._config_path, {})
        self._recent = cfg.get("recent_scripts", [])

    def _save_recent(self) -> None:
        cfg = read_json(self._config_path, {})
        cfg["recent_scripts"] = self._recent
        write_json(self._config_path, cfg)

    def _add_to_recent(self, file_path: str) -> None:
        if file_path in self._recent:
            self._recent.remove(file_path)
        self._recent.insert(0, file_path)
        self._recent = self._recent[:MAX_RECENT]
        self._save_recent()

    def get_recent_scripts(self) -> List[str]:
        """返回最近打开的脚本路径列表（过滤不存在的）"""
        self._recent = [p for p in self._recent if os.path.exists(p)]
        return list(self._recent)

    # ------------------------------------------------------------------ #
    # 脚本 CRUD
    # ------------------------------------------------------------------ #

    def new_script(self) -> Script:
        """创建新的空脚本"""
        script = Script()
        config = read_json(self._config_path, {})
        defaults = config.get("defaults", {})
        if defaults:
            script.global_settings.update({
                "click_interval": defaults.get("click_interval", script.global_settings["click_interval"]),
                "random_offset": defaults.get("random_offset", script.global_settings["random_offset"]),
                "random_offset_range": defaults.get(
                    "random_offset_range",
                    script.global_settings["random_offset_range"],
                ),
                "on_error": defaults.get("on_error", script.global_settings["on_error"]),
                "retry_count": defaults.get("retry_count", script.global_settings["retry_count"]),
            })
        self._logger.info("已创建新脚本")
        return script

    def open_script(self, file_path: str) -> Optional[Script]:
        """从文件加载脚本，失败返回 None"""
        try:
            data = read_json(file_path)
            if data is None:
                self._logger.error(f"无法读取脚本文件: {file_path}")
                return None
            script = Script.from_dict(data, file_path=file_path)
            self._add_to_recent(file_path)
            self._logger.info(f"已打开脚本: {script.name} ({file_path})")
            return script
        except Exception as e:
            self._logger.error(f"打开脚本失败: {e}")
            return None

    def save_script(self, script: Script, file_path: str = None) -> bool:
        """
        保存脚本到文件。
        若 file_path 为 None 则使用 script.file_path；
        若两者都为 None 则返回 False（需要用另存为）。
        """
        target = file_path or script.file_path
        if not target:
            self._logger.warning("脚本未指定保存路径，请使用另存为")
            return False

        # 确保后缀正确
        if not target.endswith(".json"):
            target += ".json"

        try:
            os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
            ok = write_json(target, script.to_dict())
            if ok:
                script.file_path = target
                self._add_to_recent(target)
                self._logger.info(f"脚本已保存: {target}")
            return ok
        except Exception as e:
            self._logger.error(f"保存脚本失败: {e}")
            return False

    def save_as(self, script: Script, file_path: str) -> bool:
        """另存为指定路径"""
        return self.save_script(script, file_path)

    def export_script(self, script: Script, export_path: str) -> bool:
        """导出脚本备份（与 save_as 相同，语义区分）"""
        ok = write_json(export_path, script.to_dict())
        if ok:
            self._logger.info(f"脚本已导出: {export_path}")
        return ok

    def list_scripts(self) -> List[str]:
        """列出脚本目录中所有脚本文件"""
        files = []
        for f in os.listdir(self.scripts_dir):
            if f.endswith(".json"):
                files.append(os.path.join(self.scripts_dir, f))
        return sorted(files)

    def default_save_path(self, script: Script) -> str:
        """生成默认保存路径"""
        safe_name = "".join(
            c for c in script.name if c.isalnum() or c in (' ', '_', '-')
        ).strip() or "script"
        filename = f"{safe_name}.json"
        return os.path.join(self.scripts_dir, filename)
