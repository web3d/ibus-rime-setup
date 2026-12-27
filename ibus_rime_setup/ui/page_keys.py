"""按键页：key_binder 预设/自定义绑定、选择器按键与识别器规则。"""

from __future__ import annotations

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GObject, Gtk  # noqa: E402

from .. import bindings
from ..bindings import KeyBindingsState
from ..catalog import action_types, selector_actions, switch_name_label, when_options
from ..i18n import LANG_EN, current_language, t
from ..rimeconfig import dig, load_effective_default, load_key_bindings_presets
from .common import (
    KeyComboButton, Page, add_row, combo_value, make_combo, make_entry,
    make_section, page_vbox, scrolled_page, show_error,
)

_KEY_NAMES_ZH = {
    "Up": "上",
    "Down": "下",
    "Left": "左",
    "Right": "右",
    "Page_Up": "上一页",
    "Page_Down": "下一页",
    "Home": "行首",
    "End": "行尾",
    "BackSpace": "退格",
    "Delete": "删除",
    "Escape": "取消",
    "Return": "回车",
    "Tab": "制表",
    "space": "空格",
    "Shift+Delete": "上档加删除",
}


def _binding_action_text(binding: dict) -> tuple[str, str]:
    for kind in ("send", "select", "toggle"):
        if kind in binding:
            return kind, str(binding.get(kind, ""))
    return "", ""


def _display_action(binding: dict) -> str:
    kind, value = _binding_action_text(binding)
    if kind == "send":
        display_value = value
        if current_language() != LANG_EN:
            display_value = _KEY_NAMES_ZH.get(value, value)
        return t("keys.action.send", value=display_value)
    if kind == "select":
        select_map = {
            ".next": t("keys.select.next"),
            ".prior": t("keys.select.prior"),
            ".previous": t("keys.select.previous"),
        }
        return t("keys.action.select", value=select_map.get(value, value))
    if kind == "toggle":
        return t("keys.action.toggle", value=switch_name_label(value))
    return f"{kind} {value}".strip()


class KeysPage(Page):
    title_key = "page.keys"

    def __init__(self, window):
        super().__init__(window)
        self.eff = load_effective_default(self.paths)
        self.model = self.session.model("default")

        self.kb_initial = bindings.read_keybindings_state(self.paths, self.model)
        self.kb_state = KeyBindingsState(
            presets=list(self.kb_initial.presets),
            custom=[dict(b) for b in self.kb_initial.custom],
        )
        self.preset_table = load_key_bindings_presets(self.paths)

        found, sel = dig(self.eff, "selector/bindings")
        self.initial_selector: dict = dict(sel) if found and isinstance(sel, dict) else {}
        patch_found, patch_sel = self.model.get("selector/bindings")
        if patch_found and isinstance(patch_sel, dict):
            self.initial_selector = dict(patch_sel)
        self.selector_rows: list[list[str]] = [[str(k), str(v)] for k, v in self.initial_selector.items()]

        found, pats = dig(self.eff, "recognizer/patterns")
        self.initial_patterns: dict = dict(pats) if found and isinstance(pats, dict) else {}
        patch_found, patch_pats = self.model.get("recognizer/patterns")
        if patch_found and isinstance(patch_pats, dict):
            self.initial_patterns = dict(patch_pats)
        self.pattern_rows: list[list[str]] = [[str(k), str(v)] for k, v in self.initial_patterns.items()]

        content = page_vbox()
        self.preset_checks: dict[str, Gtk.CheckButton] = {}

        # ---- key_binder 预设 ----
        section, grid = make_section(t("keys.presets_title"))
        presets_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        preset_names = list(self.preset_table.keys())
        for name in self.kb_state.presets:
            if name not in preset_names:
                preset_names.append(name)
        for name in preset_names:
            cb = Gtk.CheckButton(label=bindings.preset_label(name))
            cb.set_active(name in self.kb_state.presets)
            cb.connect("toggled", self._on_preset_toggled, name)
            self.preset_checks[name] = cb
            presets_box.pack_start(cb, False, False, 0)
        add_row(grid, 0, t("keys.presets_label"), presets_box,
                t("keys.presets_tip"), expand=True)
        content.pack_start(section, False, False, 0)

        # ---- 自定义绑定 ----
        section, grid = make_section(t("keys.custom_title"))
        self.custom_store = Gtk.ListStore(GObject.TYPE_STRING, GObject.TYPE_STRING, GObject.TYPE_STRING)
        self.custom_tree = self._make_tree(self.custom_store, [
            (t("keys.col_accept"), 0), (t("keys.col_action"), 1), (t("keys.col_when"), 2),
        ])
        self.custom_tree.get_selection().connect("changed", lambda _s: self._update_buttons())
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.set_min_content_height(110)
        sw.add(self.custom_tree)
        grid.attach(sw, 0, 0, 2, 1)
        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.btn_custom_add = Gtk.Button(label=t("keys.add"))
        self.btn_custom_edit = Gtk.Button(label=t("keys.edit"))
        self.btn_custom_remove = Gtk.Button(label=t("keys.remove"))
        self.btn_custom_add.connect("clicked", lambda _w: self._edit_custom_binding(None))
        self.btn_custom_edit.connect("clicked", lambda _w: self._edit_selected_custom())
        self.btn_custom_remove.connect("clicked", lambda _w: self._remove_selected_custom())
        for b in (self.btn_custom_add, self.btn_custom_edit, self.btn_custom_remove):
            btn_box.pack_start(b, False, False, 0)
        grid.attach(btn_box, 0, 1, 2, 1)
        content.pack_start(section, False, False, 0)

        # ---- selector ----
        section, grid = make_section(t("keys.selector_title"))
        self.selector_store = Gtk.ListStore(GObject.TYPE_STRING, GObject.TYPE_STRING)
        self.selector_tree = self._make_tree(self.selector_store, [
            (t("keys.col_key"), 0), (t("keys.col_action"), 1),
        ])
        self.selector_tree.get_selection().connect("changed", lambda _s: self._update_buttons())
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.set_min_content_height(90)
        sw.add(self.selector_tree)
        grid.attach(sw, 0, 0, 2, 1)
        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.btn_sel_add = Gtk.Button(label=t("keys.add"))
        self.btn_sel_edit = Gtk.Button(label=t("keys.edit"))
        self.btn_sel_remove = Gtk.Button(label=t("keys.remove"))
        self.btn_sel_add.connect("clicked", lambda _w: self._edit_selector(None))
        self.btn_sel_edit.connect("clicked", lambda _w: self._edit_selected_selector())
        self.btn_sel_remove.connect("clicked", lambda _w: self._remove_selected_selector())
        for b in (self.btn_sel_add, self.btn_sel_edit, self.btn_sel_remove):
            btn_box.pack_start(b, False, False, 0)
        grid.attach(btn_box, 0, 1, 2, 1)
        content.pack_start(section, False, False, 0)

        # ---- recognizer ----
        section, grid = make_section(t("keys.recognizer_title"))
        self.pattern_store = Gtk.ListStore(GObject.TYPE_STRING, GObject.TYPE_STRING)
        self.pattern_tree = self._make_tree(self.pattern_store, [
            (t("keys.col_pattern_name"), 0), (t("keys.col_pattern"), 1),
        ])
        self.pattern_tree.get_selection().connect("changed", lambda _s: self._update_buttons())
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.set_min_content_height(90)
        sw.add(self.pattern_tree)
        grid.attach(sw, 0, 0, 2, 1)
        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.btn_pat_add = Gtk.Button(label=t("keys.add"))
        self.btn_pat_edit = Gtk.Button(label=t("keys.edit"))
        self.btn_pat_remove = Gtk.Button(label=t("keys.remove"))
        self.btn_pat_add.connect("clicked", lambda _w: self._edit_pattern(None))
        self.btn_pat_edit.connect("clicked", lambda _w: self._edit_selected_pattern())
        self.btn_pat_remove.connect("clicked", lambda _w: self._remove_selected_pattern())
        for b in (self.btn_pat_add, self.btn_pat_edit, self.btn_pat_remove):
            btn_box.pack_start(b, False, False, 0)
        grid.attach(btn_box, 0, 1, 2, 1)
        content.pack_start(section, False, False, 0)

        hint = Gtk.Label(label=t("keys.recognizer_hint"))
        hint.set_line_wrap(True)
        hint.set_xalign(0.0)
        content.pack_start(hint, False, False, 0)

        self.pack_start(scrolled_page(content), True, True, 0)
        self._refresh_custom()
        self._refresh_selector()
        self._refresh_patterns()

    def _make_tree(self, store: Gtk.ListStore, columns: list[tuple[str, int]]) -> Gtk.TreeView:
        tree = Gtk.TreeView(model=store)
        for title, idx in columns:
            renderer = Gtk.CellRendererText()
            renderer.set_property("ellipsize", 3)  # Pango.EllipsizeMode.END
            col = Gtk.TreeViewColumn(title, renderer, text=idx)
            col.set_resizable(True)
            col.set_expand(True)
            tree.append_column(col)
        tree.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
        return tree

    # ---------- key_binder ----------

    def _commit_keybindings(self) -> None:
        bindings.write_keybindings_state(
            self.paths, self.model,
            self.kb_state.presets, self.kb_state.custom, self.kb_initial,
        )
        self.window.mark_dirty()

    def _on_preset_toggled(self, widget, name: str) -> None:
        active = widget.get_active()
        if active:
            if name not in self.kb_state.presets:
                self.kb_state.presets.append(name)
        else:
            if name in self.kb_state.presets:
                self.kb_state.presets.remove(name)
        self._commit_keybindings()

    def _refresh_custom(self) -> None:
        when_labels = {v: label for v, label in when_options()}
        self.custom_store.clear()
        for b in self.kb_state.custom:
            when_raw = str(b.get("when", ""))
            self.custom_store.append([
                str(b.get("accept", "")), _display_action(b), when_labels.get(when_raw, when_raw)
            ])
        self._update_buttons()

    def _selected_row(self, tree: Gtk.TreeView) -> int | None:
        model, treeiter = tree.get_selection().get_selected()
        if treeiter is None or model is None:
            return None
        return model.get_path(treeiter).get_indices()[0]

    def _update_buttons(self) -> None:
        has_custom = self._selected_row(self.custom_tree) is not None
        self.btn_custom_edit.set_sensitive(has_custom)
        self.btn_custom_remove.set_sensitive(has_custom)
        has_sel = self._selected_row(self.selector_tree) is not None
        self.btn_sel_edit.set_sensitive(has_sel)
        self.btn_sel_remove.set_sensitive(has_sel)
        has_pat = self._selected_row(self.pattern_tree) is not None
        self.btn_pat_edit.set_sensitive(has_pat)
        self.btn_pat_remove.set_sensitive(has_pat)

    def _edit_selected_custom(self) -> None:
        idx = self._selected_row(self.custom_tree)
        if idx is not None:
            self._edit_custom_binding(idx)

    def _edit_custom_binding(self, index: int | None) -> None:
        if index is not None and 0 <= index < len(self.kb_state.custom):
            existing = dict(self.kb_state.custom[index])
        else:
            existing = {"accept": "", "send": "", "when": "always"}
        kind, value = _binding_action_text(existing)
        if not kind:
            kind = "send"
        while True:
            dlg = Gtk.Dialog(title=t("keys.custom_dialog.title"), transient_for=self.window, modal=True)
            dlg.add_button(t("common.cancel"), Gtk.ResponseType.CANCEL)
            dlg.add_button(t("common.ok"), Gtk.ResponseType.OK)
            area = dlg.get_content_area()
            area.set_border_width(12)
            area.set_spacing(8)
            grid = Gtk.Grid(column_spacing=8, row_spacing=8)
            area.pack_start(grid, True, True, 0)

            accept = KeyComboButton(str(existing.get("accept", "")), lambda _v: None, width=20)
            kind_combo, kind_opts = make_combo(action_types(), kind)
            value_entry = make_entry(str(value), lambda _v: None, width=24,
                                     placeholder=t("keys.value_placeholder"))
            when_combo, when_opts = make_combo(when_options(), str(existing.get("when", "always")))
            row = 0
            row = add_row(grid, row, t("keys.accept_label"), accept)
            row = add_row(grid, row, t("keys.action_type"), kind_combo)
            row = add_row(grid, row, t("keys.action_value"), value_entry, expand=True)
            add_row(grid, row, t("keys.when_label"), when_combo)
            dlg.show_all()
            response = dlg.run()
            new_accept = accept.get_value()
            new_kind = combo_value(kind_combo, kind_opts)
            new_value = value_entry.get_text().strip()
            new_when = combo_value(when_combo, when_opts)
            dlg.destroy()
            if response != Gtk.ResponseType.OK:
                return
            if not new_accept or not new_value:
                show_error(self.window, t("keys.error_incomplete.title"), t("keys.error_incomplete.text"))
                continue
            new_binding = {"accept": new_accept, new_kind: new_value, "when": new_when}
            if index is None:
                self.kb_state.custom.append(new_binding)
            else:
                self.kb_state.custom[index] = new_binding
            self._commit_keybindings()
            self._refresh_custom()
            return

    def _remove_selected_custom(self) -> None:
        idx = self._selected_row(self.custom_tree)
        if idx is None:
            return
        del self.kb_state.custom[idx]
        self._commit_keybindings()
        self._refresh_custom()

    # ---------- selector ----------

    def _commit_selector(self) -> None:
        new_dict = {k: v for k, v in self.selector_rows}
        if new_dict == self.initial_selector:
            self.model.restore_key("selector/bindings")
        else:
            self.model.set("selector/bindings", new_dict)
        self.window.mark_dirty()

    def _refresh_selector(self) -> None:
        label_map = {v: label for v, label in selector_actions()}
        self.selector_store.clear()
        for key, action in self.selector_rows:
            self.selector_store.append([key, label_map.get(action, action)])
        self._update_buttons()

    def _edit_selected_selector(self) -> None:
        idx = self._selected_row(self.selector_tree)
        if idx is not None:
            self._edit_selector(idx)

    def _edit_selector(self, index: int | None) -> None:
        existing_key = self.selector_rows[index][0] if index is not None else ""
        existing_action = self.selector_rows[index][1] if index is not None else "next_candidate"
        while True:
            dlg = Gtk.Dialog(title=t("keys.selector_dialog.title"), transient_for=self.window, modal=True)
            dlg.add_button(t("common.cancel"), Gtk.ResponseType.CANCEL)
            dlg.add_button(t("common.ok"), Gtk.ResponseType.OK)
            area = dlg.get_content_area()
            area.set_border_width(12)
            area.set_spacing(8)
            grid = Gtk.Grid(column_spacing=8, row_spacing=8)
            area.pack_start(grid, True, True, 0)
            key_widget = KeyComboButton(existing_key, lambda _v: None, width=20)
            action_combo, action_opts = make_combo(selector_actions(), existing_action)
            add_row(grid, 0, t("keys.selector_key"), key_widget)
            add_row(grid, 1, t("keys.selector_action"), action_combo)
            dlg.show_all()
            response = dlg.run()
            new_key = key_widget.get_value()
            new_action = combo_value(action_combo, action_opts)
            dlg.destroy()
            if response != Gtk.ResponseType.OK:
                return
            if not new_key:
                show_error(self.window, t("keys.error_incomplete.title"), t("keys.selector_error.text"))
                continue
            # 去重：同键只保留一项
            self.selector_rows = [[k, v] for k, v in self.selector_rows if k != new_key]
            if index is None:
                self.selector_rows.append([new_key, new_action])
            else:
                insert_at = min(index, len(self.selector_rows))
                self.selector_rows.insert(insert_at, [new_key, new_action])
            self._commit_selector()
            self._refresh_selector()
            return

    def _remove_selected_selector(self) -> None:
        idx = self._selected_row(self.selector_tree)
        if idx is None:
            return
        del self.selector_rows[idx]
        self._commit_selector()
        self._refresh_selector()

    # ---------- recognizer patterns ----------

    def _commit_patterns(self) -> None:
        new_dict = {k: v for k, v in self.pattern_rows}
        if new_dict == self.initial_patterns:
            self.model.restore_key("recognizer/patterns")
        else:
            self.model.set("recognizer/patterns", new_dict)
        self.window.mark_dirty()

    def _refresh_patterns(self) -> None:
        self.pattern_store.clear()
        for name, pattern in self.pattern_rows:
            self.pattern_store.append([name, pattern])
        self._update_buttons()

    def _edit_selected_pattern(self) -> None:
        idx = self._selected_row(self.pattern_tree)
        if idx is not None:
            self._edit_pattern(idx)

    def _edit_pattern(self, index: int | None) -> None:
        name_val = self.pattern_rows[index][0] if index is not None else ""
        pat_val = self.pattern_rows[index][1] if index is not None else ""
        while True:
            dlg = Gtk.Dialog(title=t("keys.pattern_dialog.title"), transient_for=self.window, modal=True)
            dlg.add_button(t("common.cancel"), Gtk.ResponseType.CANCEL)
            dlg.add_button(t("common.ok"), Gtk.ResponseType.OK)
            area = dlg.get_content_area()
            area.set_border_width(12)
            area.set_spacing(8)
            grid = Gtk.Grid(column_spacing=8, row_spacing=8)
            area.pack_start(grid, True, True, 0)
            name_entry = make_entry(name_val, lambda _v: None, width=20,
                                    placeholder=t("keys.pattern_name_placeholder"))
            pat_entry = make_entry(pat_val, lambda _v: None, width=48,
                                   placeholder="^[A-Za-z]+@.*$")
            add_row(grid, 0, t("keys.pattern_name"), name_entry)
            add_row(grid, 1, t("keys.pattern_regex"), pat_entry, expand=True)
            dlg.show_all()
            response = dlg.run()
            new_name = name_entry.get_text().strip()
            new_pat = pat_entry.get_text().strip()
            dlg.destroy()
            if response != Gtk.ResponseType.OK:
                return
            if not new_name or not new_pat:
                show_error(self.window, t("keys.error_incomplete.title"), t("keys.pattern_error.text"))
                continue
            if index is None:
                for i, (n, _p) in enumerate(self.pattern_rows):
                    if n == new_name:
                        self.pattern_rows[i][1] = new_pat
                        break
                else:
                    self.pattern_rows.append([new_name, new_pat])
            else:
                self.pattern_rows[index] = [new_name, new_pat]
            self._commit_patterns()
            self._refresh_patterns()
            return

    def _remove_selected_pattern(self) -> None:
        idx = self._selected_row(self.pattern_tree)
        if idx is None:
            return
        del self.pattern_rows[idx]
        self._commit_patterns()
        self._refresh_patterns()
