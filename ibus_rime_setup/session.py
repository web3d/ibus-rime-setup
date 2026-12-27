"""编辑会话：管理各 *.custom.yaml 模型、预检与提交部署。"""

from __future__ import annotations

from . import deploy
from .i18n import t
from .rimeconfig import CustomFile, RimePaths


class Session:
    def __init__(self, paths: RimePaths | None = None):
        self.paths = paths or RimePaths()
        self._models: dict[str, CustomFile] = {}

    def model(self, name: str) -> CustomFile:
        if name not in self._models:
            self._models[name] = CustomFile(self.paths.custom_path(name))
        return self._models[name]

    def dirty_models(self) -> dict[str, CustomFile]:
        return {name: m for name, m in self._models.items() if m.is_dirty()}

    def dirty_count(self) -> int:
        return len(self.dirty_models())

    def reload(self) -> None:
        self._models.clear()

    def preflight(self):
        dirty = self.dirty_models()
        pending = {m.path: m.render() for m in dirty.values()}
        return deploy.preflight_deploy(self.paths, pending)

    def write_dirty(self) -> list[str]:
        written: list[str] = []
        for name, model in self.dirty_models().items():
            if model.write():
                written.append(name)
        return written

    def apply(self) -> tuple[bool, bool, str]:
        """预检 -> 写文件 -> 部署 -> 重载引擎。

        返回 (deploy_ok, reload_ok, 日志文本)。deploy_ok 为 True 表示配置已落盘并部署成功。
        """
        logs: list[str] = []
        pre = self.preflight()
        if not pre.ok:
            return False, False, t("session.preflight_failed", output=pre.output)
        logs.append(t("session.preflight", output=pre.output))
        written = self.write_dirty()
        logs.append(t("session.written", files=", ".join(written) if written else t("session.no_changes")))
        dep = deploy.run_deploy(self.paths)
        if not dep.ok:
            return False, False, "\n".join(logs + [t("session.deploy_failed", output=dep.output)])
        logs.append(t("session.deploy", output=dep.output))
        rel = deploy.reload_engine()
        logs.append(t("session.reload", output=rel.output))
        return True, rel.ok, "\n".join(logs)
