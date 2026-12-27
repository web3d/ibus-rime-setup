"""常规页：default.custom.yaml 中的全局设置。"""

from __future__ import annotations

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from ..catalog import ascii_switch_keys, save_options, switch_key_actions
from ..i18n import t
from ..rimeconfig import load_effective_default
from .common import (
    Binder, EditableList, KeyComboButton, Page, add_row, combo_value,
    effective_value, make_check, make_combo, make_entry, make_section,
    make_spin, page_vbox, scrolled_page,
)

_DEFAULT_SWITCH_ACTIONS = {
    "Shift_L": "inline_ascii",
    "Shift_R": "commit_text",
    "Control_L": "noop",
    "Control_R": "noop",
    "Caps_Lock": "clear",
    "Eisu_toggle": "clear",
}

_DEFAULT_SAVE_OPTIONS = [
    "full_shape", "ascii_punct", "simplification",
    "extended_charset", "zh_hant", "zh_hans", "zh_hant_tw",
]


class GeneralPage(Page):
    title_key = "page.general"

    def __init__(self, window):
        super().__init__(window)
        self.eff = load_effective_default(self.paths)
        model = self.session.model("default")
        binder = Binder(self)

        content = page_vbox()

        # ---- 候选与方案选单 ----
        section, grid = make_section(t("general.sec_basic"))
        row = 0

        initial = int(effective_value(self.eff, model, "menu/page_size", 5))
        apply = binder.scalar("default", "menu/page_size", initial)
        self.page_size_spin = make_spin(initial, apply, lower=1, upper=20)
        row = add_row(grid, row, t("general.page_size"), self.page_size_spin,
                      t("general.page_size_tip"))

        initial = str(effective_value(self.eff, model, "switcher/caption", "〔方案選單〕"))
        apply = binder.scalar("default", "switcher/caption", initial)
        self.caption_entry = make_entry(initial, apply, width=24)
        row = add_row(grid, row, t("general.caption"), self.caption_entry,
                      t("general.caption_tip"))

        initial = effective_value(self.eff, model, "switcher/hotkeys",
                                  ["Control+grave", "Control+Shift+grave", "F4"])
        if not isinstance(initial, list):
            initial = []
        initial = [str(x) for x in initial]
        apply = binder.scalar("default", "switcher/hotkeys", initial)
        self.hotkeys_edit = EditableList(
            initial, apply, add_label=t("general.add_hotkey"),
            item_factory=lambda v, cb: KeyComboButton(v, cb, width=18),
        )
        row = add_row(grid, row, t("general.hotkeys"), self.hotkeys_edit, expand=True,
                      tooltip=t("general.hotkeys_tip"))

        initial = effective_value(self.eff, model, "switcher/save_options", list(_DEFAULT_SAVE_OPTIONS))
        if not isinstance(initial, list):
            initial = list(_DEFAULT_SAVE_OPTIONS)
        initial = [str(x) for x in initial]
        save_opts = save_options()
        known_keys = [v for v, _ in save_opts]
        extras = [x for x in initial if x not in known_keys]
        apply = binder.scalar("default", "switcher/save_options", initial)
        opts_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.save_option_checks: dict[str, Gtk.CheckButton] = {}

        def gather_save_options() -> list[str]:
            result = [k for k in known_keys if self.save_option_checks[k].get_active()]
            result.extend(extras)
            return result

        for key, label in save_opts:
            cb = make_check(key in initial, lambda _v, f=apply: f(gather_save_options()))
            self.save_option_checks[key] = cb
            opts_box.pack_start(cb, False, False, 0)
            cb.set_label(label)
        row = add_row(grid, row, t("general.save_options"), opts_box,
                      t("general.save_options_tip"))

        initial = bool(effective_value(self.eff, model, "switcher/fold_options", True))
        apply = binder.scalar("default", "switcher/fold_options", initial)
        self.fold_check = make_check(initial, apply)
        row = add_row(grid, row, t("general.fold_options"), self.fold_check)

        initial = bool(effective_value(self.eff, model, "switcher/abbreviate_options", True))
        apply = binder.scalar("default", "switcher/abbreviate_options", initial)
        self.abbrev_check = make_check(initial, apply)
        row = add_row(grid, row, t("general.abbreviate_options"), self.abbrev_check)

        initial = str(effective_value(self.eff, model, "switcher/option_list_separator", "／"))
        apply = binder.scalar("default", "switcher/option_list_separator", initial)
        self.separator_entry = make_entry(initial, apply, width=8)
        row = add_row(grid, row, t("general.separator"), self.separator_entry)

        content.pack_start(section, False, False, 0)

        # ---- 中英文切换键 ----
        section, grid = make_section(t("general.sec_ascii"))
        row = 0

        initial = bool(effective_value(self.eff, model, "ascii_composer/good_old_caps_lock", True))
        apply = binder.scalar("default", "ascii_composer/good_old_caps_lock", initial)
        self.caps_check = make_check(initial, apply)
        row = add_row(grid, row, t("general.caps_lock"), self.caps_check)

        action_opts = switch_key_actions()
        self.switch_key_combos: dict[str, tuple[Gtk.ComboBoxText, list]] = {}
        for key, label in ascii_switch_keys():
            path = f"ascii_composer/switch_key/{key}"
            initial = str(effective_value(self.eff, model, path, _DEFAULT_SWITCH_ACTIONS.get(key, "noop")))
            combo, opts = make_combo(action_opts, initial)
            apply = binder.scalar("default", path, initial)
            combo.connect("changed", lambda w, o=opts, f=apply: f(combo_value(w, o)))
            self.switch_key_combos[key] = (combo, opts)
            row = add_row(grid, row, label, combo)

        content.pack_start(section, False, False, 0)

        hint = Gtk.Label(label=t("general.hint"))
        hint.set_line_wrap(True)
        hint.set_xalign(0.0)
        content.pack_start(hint, False, False, 0)
        self.pack_start(scrolled_page(content), True, True, 0)
