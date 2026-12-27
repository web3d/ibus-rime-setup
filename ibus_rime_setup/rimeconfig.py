"""Rime 配置读写核心。

Rime 的用户配置位于 ~/.config/ibus/rime，通过 *.custom.yaml 中的 patch 叠加到
共享默认配置上，再由 rime_deployer 编译到 build/ 目录。本模块负责：

* 发现用户目录 / 共享数据目录 / build 目录
* 读取生效配置（build/ 下编译产物）
* 读写 *.custom.yaml 的 patch（支持 Rime 的斜杠路径键、嵌套路径与删除还原）
"""

from __future__ import annotations

import copy
import os
import tempfile
from pathlib import Path
from typing import Any

import yaml

DEFAULT_SHARED_DIR = "/usr/share/rime-data"


def _config_home() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg)
    return Path.home() / ".config"


class RimePaths:
    """Rime 相关目录集合。"""

    def __init__(self, user_dir: str | os.PathLike | None = None,
                 shared_dir: str | os.PathLike | None = None):
        if user_dir is not None:
            self.user_dir = Path(user_dir)
        else:
            env_user = os.environ.get("RIME_USER_DATA_DIR")
            self.user_dir = Path(env_user) if env_user else _config_home() / "ibus" / "rime"
        if shared_dir is not None:
            self.shared_dir = Path(shared_dir)
        else:
            env_shared = os.environ.get("RIME_SHARED_DATA_DIR")
            self.shared_dir = Path(env_shared) if env_shared else Path(DEFAULT_SHARED_DIR)
        self.build_dir = self.user_dir / "build"

    def custom_path(self, name: str) -> Path:
        """name 为 'default'、'ibus_rime' 或 schema_id。"""
        return self.user_dir / f"{name}.custom.yaml"

    def build_path(self, filename: str) -> Path:
        return self.build_dir / filename

    def shared_path(self, filename: str) -> Path:
        return self.shared_dir / filename

    def user_yaml_path(self, filename: str) -> Path:
        return self.user_dir / filename


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError:
        return None


def load_yaml_file(path: Path) -> dict:
    """加载 YAML 文件；不存在或为空返回 {}。解析失败抛出 yaml.YAMLError。"""
    text = read_text(path)
    if text is None:
        return {}
    data = yaml.safe_load(text)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise yaml.YAMLError(f"{path}: 顶层不是映射")
    return data


def _leading_comments(text: str) -> str:
    lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped == "" or stripped.startswith("#"):
            lines.append(line)
        else:
            break
    while lines and lines[-1].strip() == "":
        lines.pop()
    return "\n".join(lines)


def _yaml_dump(data: Any) -> str:
    return yaml.safe_dump(
        data,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=4096,
    )


def dig(data: Any, key: str) -> tuple[bool, Any]:
    """按 Rime 逻辑路径（'/' 分隔）查找；兼容平铺键与嵌套结构。"""
    if not isinstance(data, dict):
        return False, None
    if key in data:
        return True, data[key]
    parts = key.split("/")
    cur: Any = data
    for part in parts:
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return False, None
    return True, cur


def _dig_nested(data: dict, key: str) -> tuple[bool, Any]:
    """只在嵌套结构中查找（不含平铺键）。"""
    parts = key.split("/")
    cur: Any = data
    for part in parts:
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return False, None
    return True, cur


def remove_key(patch: dict, key: str) -> bool:
    """删除平铺键与嵌套表示，返回是否删除了任何内容。"""
    removed = False
    if key in patch:
        del patch[key]
        removed = True
    parts = key.split("/")
    if len(parts) > 1:
        stack: list[tuple[dict, str]] = []
        cur: Any = patch
        for part in parts[:-1]:
            if isinstance(cur, dict) and part in cur:
                stack.append((cur, part))
                cur = cur[part]
            else:
                stack = []
                break
        if stack and isinstance(cur, dict) and parts[-1] in cur:
            del cur[parts[-1]]
            removed = True
            while stack:
                parent, part = stack.pop()
                child = parent.get(part)
                if isinstance(child, dict) and not child:
                    del parent[part]
                else:
                    break
    return removed


class CustomFile:
    """单个 *.custom.yaml 文件，以 patch 字典为编辑对象。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.existed = self.path.exists()
        self.text_before = read_text(self.path)
        self.header = ""
        self.data: dict = {}
        parse_ok = True
        if self.text_before is not None:
            self.header = _leading_comments(self.text_before)
            try:
                loaded = yaml.safe_load(self.text_before)
                if isinstance(loaded, dict):
                    self.data = loaded
                elif loaded is not None:
                    parse_ok = False
            except yaml.YAMLError:
                parse_ok = False
        self.parse_ok = parse_ok
        if parse_ok:
            if not isinstance(self.data.get("patch"), dict):
                self.data["patch"] = {}
        self.original_patch = copy.deepcopy(self.data.get("patch", {})) if parse_ok else {}

    @property
    def patch(self) -> dict:
        return self.data["patch"]

    def get(self, key: str) -> tuple[bool, Any]:
        return dig(self.patch, key)

    def _original_get(self, key: str) -> tuple[bool, Any]:
        return dig(self.original_patch, key)

    def set(self, key: str, value: Any) -> None:
        remove_key(self.patch, key)
        self.patch[key] = copy.deepcopy(value)

    def delete(self, key: str) -> None:
        remove_key(self.patch, key)

    def restore_key(self, key: str) -> None:
        """把 key 恢复成文件加载时的原始表示（没有原始覆盖则删除当前覆盖）。"""
        remove_key(self.patch, key)
        if key in self.original_patch:
            self.patch[key] = copy.deepcopy(self.original_patch[key])
            return
        found, value = _dig_nested(self.original_patch, key)
        if not found:
            return
        parts = key.split("/")
        cur = self.patch
        for part in parts[:-1]:
            nxt = cur.get(part)
            if not isinstance(nxt, dict):
                nxt = {}
                cur[part] = nxt
            cur = nxt
        cur[parts[-1]] = copy.deepcopy(value)

    def is_dirty(self) -> bool:
        if not self.parse_ok:
            return True
        return self.patch != self.original_patch

    def mark_applied(self) -> None:
        self.original_patch = copy.deepcopy(self.patch)

    def render(self) -> str:
        body = _yaml_dump(self.data)
        if self.header:
            return f"{self.header}\n\n{body}"
        return body

    def write(self) -> bool:
        """写入文件；无修改且文件已存在时不写。"""
        if not self.is_dirty() and self.existed:
            return False
        text = self.render()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=self.path.name + ".", dir=str(self.path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            if self.path.exists():
                mode = self.path.stat().st_mode & 0o777
            else:
                mode = 0o644
            os.chmod(tmp_name, mode)
            os.replace(tmp_name, self.path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
        self.existed = True
        self.text_before = text
        self.header = _leading_comments(text)
        self.original_patch = copy.deepcopy(self.patch)
        return True


def load_effective_default(paths: RimePaths) -> dict:
    """全局生效配置：优先 build/default.yaml，其次共享 default.yaml。"""
    for candidate in (paths.build_path("default.yaml"), paths.shared_path("default.yaml")):
        if candidate.exists():
            try:
                return load_yaml_file(candidate)
            except yaml.YAMLError:
                continue
    return {}


def load_effective_style(paths: RimePaths) -> dict:
    """ibus-rime 样式生效配置。"""
    for candidate in (paths.build_path("ibus_rime.yaml"), paths.shared_path("ibus_rime.yaml")):
        if candidate.exists():
            try:
                return load_yaml_file(candidate)
            except yaml.YAMLError:
                continue
    return {}


def load_effective_schema(paths: RimePaths, schema_id: str) -> dict:
    """指定方案的生效配置：优先 build/<id>.schema.yaml，其次共享/用户原始 schema 文件。"""
    candidates = [
        paths.build_path(f"{schema_id}.schema.yaml"),
        paths.shared_path(f"{schema_id}.schema.yaml"),
        paths.user_yaml_path(f"{schema_id}.schema.yaml"),
    ]
    for candidate in candidates:
        if candidate.exists():
            try:
                return load_yaml_file(candidate)
            except yaml.YAMLError:
                continue
    return {}


def load_key_bindings_presets(paths: RimePaths) -> dict:
    """key_bindings.yaml 预设表（共享目录内置）。"""
    for candidate in (paths.shared_path("key_bindings.yaml"), Path("/usr/share/rime-data/key_bindings.yaml")):
        if candidate.exists():
            try:
                return load_yaml_file(candidate)
            except yaml.YAMLError:
                continue
    return {}
