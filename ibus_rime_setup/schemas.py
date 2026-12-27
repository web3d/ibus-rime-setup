"""发现可用的 Rime 输入方案（共享目录 + 用户目录的 *.schema.yaml）。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .rimeconfig import RimePaths, load_yaml_file


@dataclass
class SchemaInfo:
    schema_id: str
    name: str
    version: str = ""
    description: str = ""
    path: Path | None = None

    @property
    def label(self) -> str:
        return self.name or self.schema_id


def _parse_schema_file(path: Path) -> SchemaInfo | None:
    try:
        data = load_yaml_file(path)
    except yaml.YAMLError:
        return None
    meta = data.get("schema")
    if not isinstance(meta, dict):
        return None
    schema_id = str(meta.get("schema_id") or path.name.removesuffix(".schema.yaml"))
    name = str(meta.get("name") or schema_id)
    version = str(meta.get("version") or "")
    desc = meta.get("description") or ""
    if not isinstance(desc, str):
        desc = ""
    return SchemaInfo(
        schema_id=schema_id,
        name=name,
        version=version,
        description=desc.strip(),
        path=path,
    )


def discover_schemas(paths: RimePaths) -> list[SchemaInfo]:
    """扫描共享与用户目录顶层 *.schema.yaml；用户目录同名方案覆盖共享。"""
    found: dict[str, SchemaInfo] = {}
    for directory in (paths.shared_dir, paths.user_dir):
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.schema.yaml")):
            if not path.is_file():
                continue
            info = _parse_schema_file(path)
            if info is None:
                continue
            found[info.schema_id] = info
    return sorted(found.values(), key=lambda s: (s.name.lower(), s.schema_id))


def schema_info_map(paths: RimePaths) -> dict[str, SchemaInfo]:
    return {info.schema_id: info for info in discover_schemas(paths)}
