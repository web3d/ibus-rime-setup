"""标点页：编辑 default.custom.yaml 的 punctuator/full_shape 与 half_shape。"""

from __future__ import annotations

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402
import yaml  # noqa: E402

from ..i18n import t
from ..rimeconfig import dig, load_effective_default
from .common import MultiLineText, Page, page_vbox, scrolled_page


def _flow(value) -> str:
    text = yaml.safe_dump(value, allow_unicode=True, default_flow_style=True, width=10 ** 9).strip()
    if text.endswith("\n..."):
        text = text[:-4].rstrip()
    return text


def dump_map(data: dict) -> str:
    return "\n".join(f"{_flow(k)}: {_flow(v)}" for k, v in data.items())


def parse_map(text: str, name: str) -> dict:
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ValueError(f"{name} 的 YAML 解析失败：{exc}") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"{name} 必须是「按键: 输出」形式的映射")
    result = {}
    for key, value in data.items():
        if not isinstance(key, str):
            if isinstance(key, bool):
                key = "true" if key else "false"
            else:
                key = str(key)
        result[key] = value
    return result


class PunctuationPage(Page):
    title_key = "page.punctuation"

    def __init__(self, window):
        super().__init__(window)
        self.model = self.session.model("default")
        eff = load_effective_default(self.paths)
        found, full = dig(eff, "punctuator/full_shape")
        self.initial_full: dict = dict(full) if found and isinstance(full, dict) else {}
        found, half = dig(eff, "punctuator/half_shape")
        self.initial_half: dict = dict(half) if found and isinstance(half, dict) else {}
        patch_found, override = self.model.get("punctuator/full_shape")
        if patch_found and isinstance(override, dict):
            self.initial_full = dict(override)
        patch_found, override = self.model.get("punctuator/half_shape")
        if patch_found and isinstance(override, dict):
            self.initial_half = dict(override)

        content = page_vbox()

        note = Gtk.Label()
        note.set_line_wrap(True)
        note.set_xalign(0.0)
        note.set_text(t("punct.note"))
        content.pack_start(note, False, False, 0)

        full_title = Gtk.Label()
        full_title.set_markup(f"<b>{GLib.markup_escape_text(t('punct.full_title'))}</b>")
        full_title.set_xalign(0.0)
        content.pack_start(full_title, False, False, 0)
        self.full_widget = MultiLineText(self._full_text, height=240, on_change=self._on_text_changed)
        content.pack_start(self.full_widget, True, True, 0)

        half_title = Gtk.Label()
        half_title.set_markup(f"<b>{GLib.markup_escape_text(t('punct.half_title'))}</b>")
        half_title.set_xalign(0.0)
        content.pack_start(half_title, False, False, 0)
        self.half_widget = MultiLineText(self._half_text, height=240, on_change=self._on_text_changed)
        content.pack_start(self.half_widget, True, True, 0)

        self._initial_texts = (self._full_text, self._half_text)
        self.pack_start(scrolled_page(content), True, True, 0)

    @property
    def _full_text(self) -> str:
        return dump_map(self.initial_full)

    @property
    def _half_text(self) -> str:
        return dump_map(self.initial_half)

    def _on_text_changed(self) -> None:
        self.window.mark_dirty()

    def has_pending_changes(self) -> bool:
        return (self.full_widget.get_text() != self._initial_texts[0]
                or self.half_widget.get_text() != self._initial_texts[1])

    def apply_pending(self) -> None:
        if not self.has_pending_changes():
            return
        full = parse_map(self.full_widget.get_text(), "punctuator/full_shape")
        half = parse_map(self.half_widget.get_text(), "punctuator/half_shape")
        if full == self.initial_full:
            self.model.restore_key("punctuator/full_shape")
        else:
            self.model.set("punctuator/full_shape", full)
        if half == self.initial_half:
            self.model.restore_key("punctuator/half_shape")
        else:
            self.model.set("punctuator/half_shape", half)
        self.initial_full = full
        self.initial_half = half
        self._initial_texts = (self.full_widget.get_text(), self.half_widget.get_text())
