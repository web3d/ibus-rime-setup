"""高级页：直接编辑任意 *.custom.yaml 的 patch 内容（覆盖表单未列出的全部配置项）。"""

from __future__ import annotations

import copy

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402
import yaml  # noqa: E402

from ..i18n import t
from ..rimeconfig import load_effective_default, remove_key
from .common import (
    MultiLineText, Page, combo_value, make_combo, page_vbox, scrolled_page,
    show_error,
)


class AdvancedPage(Page):
    title_key = "page.advanced"

    def __init__(self, window):
        super().__init__(window)
        eff = load_effective_default(self.paths)
        self.file_names: list[tuple[str, str]] = [("default", "default.custom.yaml"),
                                                  ("ibus_rime", "ibus_rime.custom.yaml")]
        raw = eff.get("schema_list")
        if isinstance(raw, list):
            for item in raw:
                sid = None
                if isinstance(item, dict) and item.get("schema"):
                    sid = str(item["schema"])
                elif isinstance(item, str):
                    sid = item
                if sid and (sid, f"{sid}.custom.yaml") not in self.file_names:
                    self.file_names.append((sid, f"{sid}.custom.yaml"))

        self.current_name = self.file_names[0][0]
        self._snapshot = ""
        self._shown_patch: dict = {}
        self._guard = False

        content = page_vbox()
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        label = Gtk.Label(label=t("advanced.file_label"))
        top.pack_start(label, False, False, 0)
        options = [(name, display) for name, display in self.file_names]
        self.combo, self._combo_opts = make_combo(options, self.current_name)
        top.pack_start(self.combo, False, False, 0)
        content.pack_start(top, False, False, 0)

        self.caption = Gtk.Label()
        self.caption.set_line_wrap(True)
        self.caption.set_xalign(0.0)
        content.pack_start(self.caption, False, False, 0)

        self.text = MultiLineText("", height=420, on_change=self._on_text_changed)
        content.pack_start(self.text, True, True, 0)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.btn_reload = Gtk.Button(label=t("advanced.reload"))
        self.btn_reload.connect("clicked", lambda _w: self._load_from_model())
        btn_box.pack_start(self.btn_reload, False, False, 0)
        content.pack_start(btn_box, False, False, 0)

        self.pack_start(scrolled_page(content), True, True, 0)
        self._load_from_model()
        self.combo.connect("changed", self._on_combo_changed)

    def _model(self, name: str):
        return self.session.model(name)

    def _render(self, name: str) -> str:
        model = self._model(name)
        patch = model.patch if isinstance(model.patch, dict) else {}
        header = t("advanced.header_comment", file=f"{name}.custom.yaml")
        if not patch:
            return header + "{}\n"
        return header + yaml.safe_dump(patch, allow_unicode=True, sort_keys=False,
                                       default_flow_style=False, width=4096)

    def _load_from_model(self) -> None:
        model = self._model(self.current_name)
        text = self._render(self.current_name)
        self._snapshot = text
        self._shown_patch = copy.deepcopy(model.patch) if isinstance(model.patch, dict) else {}
        self._guard = True
        self.text.set_text(text)
        self._guard = False
        self.caption.set_text(t("advanced.caption", file=f"{self.current_name}.custom.yaml"))

    def _on_text_changed(self) -> None:
        if self._guard:
            return
        self.window.mark_dirty()

    def has_pending_changes(self) -> bool:
        return self.text.get_text() != self._snapshot

    def apply_pending(self) -> None:
        if not self.has_pending_changes():
            return
        raw = self.text.get_text()
        try:
            data = yaml.safe_load(raw)
        except yaml.YAMLError as exc:
            raise ValueError(t("advanced.error_parse", file=f"{self.current_name}.custom.yaml", error=exc)) from exc
        if data is None:
            data = {}
        if not isinstance(data, dict):
            raise ValueError(t("advanced.error_mapping"))

        model = self._model(self.current_name)
        patch = model.patch
        shown = self._shown_patch

        # 删除：用户文本里删掉、且模型里仍是渲染时的旧值
        for key, old_value in shown.items():
            if key not in data:
                if key in patch and patch[key] == old_value:
                    remove_key(patch, key)

        # 新增/修改：用户明确改过的键直接覆盖
        for key, value in data.items():
            if key not in shown or value != shown[key]:
                remove_key(patch, key)
                patch[key] = copy.deepcopy(value)

        self._shown_patch = copy.deepcopy(data)
        self._snapshot = raw
        self.window.mark_dirty()

    def on_activated(self) -> None:
        if not self.has_pending_changes():
            self._load_from_model()

    def _on_combo_changed(self, combo) -> None:
        if self._guard:
            return
        target = combo_value(combo, self._combo_opts)
        if target == self.current_name:
            return
        if self.has_pending_changes():
            try:
                self.apply_pending()
            except ValueError as exc:
                show_error(self.window, t("advanced.switch_error.title"), str(exc))
                self._guard = True
                idx = next((i for i, (n, _) in enumerate(self.file_names) if n == self.current_name), 0)
                combo.set_active(idx)
                self._guard = False
                return
        self.current_name = target
        self._load_from_model()
