"""外观页：ibus_rime.custom.yaml 中的 style/* 设置。"""

from __future__ import annotations

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from ..catalog import color_schemes, cursor_types, preedit_styles
from ..i18n import t
from ..rimeconfig import load_effective_style
from .common import (
    Binder, Page, add_row, combo_value, effective_value, make_check,
    make_combo, make_section, page_vbox, scrolled_page,
)


class AppearancePage(Page):
    title_key = "page.appearance"

    def __init__(self, window):
        super().__init__(window)
        eff = load_effective_style(self.paths)
        model = self.session.model("ibus_rime")
        binder = Binder(self)

        content = page_vbox()
        section, grid = make_section(t("appearance.sec"))
        row = 0

        initial = bool(effective_value(eff, model, "style/horizontal", True))
        apply = binder.scalar("ibus_rime", "style/horizontal", initial)
        self.horizontal_check = make_check(initial, apply)
        row = add_row(grid, row, t("appearance.horizontal"), self.horizontal_check,
                      t("appearance.horizontal_tip"))

        initial = bool(effective_value(eff, model, "style/inline_preedit", True))
        apply = binder.scalar("ibus_rime", "style/inline_preedit", initial)
        self.inline_preedit_check = make_check(initial, apply)
        row = add_row(grid, row, t("appearance.inline_preedit"), self.inline_preedit_check,
                      t("appearance.inline_preedit_tip"))

        initial = str(effective_value(eff, model, "style/preedit_style", "preview"))
        combo, opts = make_combo(preedit_styles(), initial)
        apply = binder.scalar("ibus_rime", "style/preedit_style", initial)
        combo.connect("changed", lambda w, o=opts, f=apply: f(combo_value(w, o)))
        self.preedit_combo, self.preedit_opts = combo, opts
        row = add_row(grid, row, t("appearance.preedit_style"), combo,
                      t("appearance.preedit_style_tip"))

        initial = str(effective_value(eff, model, "style/cursor_type", "select"))
        combo, opts = make_combo(cursor_types(), initial)
        apply = binder.scalar("ibus_rime", "style/cursor_type", initial)
        combo.connect("changed", lambda w, o=opts, f=apply: f(combo_value(w, o)))
        self.cursor_combo, self.cursor_opts = combo, opts
        row = add_row(grid, row, t("appearance.cursor_type"), combo,
                      t("appearance.cursor_type_tip"))

        initial = effective_value(eff, model, "style/color_scheme", None)
        if initial == "":
            initial = None
        combo, opts = make_combo(color_schemes(), initial)
        apply = binder.scalar("ibus_rime", "style/color_scheme", initial, null_is_delete=True)
        combo.connect("changed", lambda w, o=opts, f=apply: f(combo_value(w, o)))
        self.color_combo, self.color_opts = combo, opts
        row = add_row(grid, row, t("appearance.color_scheme"), combo,
                      t("appearance.color_scheme_tip"))

        content.pack_start(section, False, False, 0)
        hint = Gtk.Label(label=t("appearance.hint"))
        hint.set_line_wrap(True)
        hint.set_xalign(0.0)
        content.pack_start(hint, False, False, 0)
        self.pack_start(scrolled_page(content), True, True, 0)
