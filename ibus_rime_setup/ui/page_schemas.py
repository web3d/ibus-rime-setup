"""输入方案页：管理 default.custom.yaml 的 schema_list。"""

from __future__ import annotations

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GObject, Gtk  # noqa: E402

from ..i18n import t
from ..rimeconfig import load_effective_default
from ..schemas import discover_schemas, schema_info_map
from .common import Page, page_vbox, scrolled_page, show_error


class SchemasPage(Page):
    title_key = "page.schemas"

    def __init__(self, window):
        super().__init__(window)
        self.model = self.session.model("default")
        self.info_map = schema_info_map(self.paths)
        self.all_schemas = discover_schemas(self.paths)

        eff = load_effective_default(self.paths)
        raw_list = eff.get("schema_list")
        found, patch_list = self.model.get("schema_list")
        if found and isinstance(patch_list, list):
            raw_list = patch_list
        initial: list[str] = []
        if isinstance(raw_list, list):
            for item in raw_list:
                if isinstance(item, dict) and item.get("schema"):
                    initial.append(str(item["schema"]))
                elif isinstance(item, str):
                    initial.append(item)
        self.initial_ids = initial
        self.ids = list(initial)

        content = page_vbox()
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        top.set_vexpand(True)

        self.store = Gtk.ListStore(GObject.TYPE_STRING, GObject.TYPE_STRING)
        self.treeview = Gtk.TreeView(model=self.store)
        self.treeview.set_headers_visible(True)
        for idx, title in ((0, t("schemas.col_name")), (1, t("schemas.col_id"))):
            renderer = Gtk.CellRendererText()
            column = Gtk.TreeViewColumn(title, renderer, text=idx)
            column.set_resizable(True)
            column.set_expand(idx == 0)
            self.treeview.append_column(column)
        self.treeview.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
        self.treeview.get_selection().connect("changed", self._on_selection_changed)

        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.set_vexpand(True)
        sw.set_hexpand(True)
        sw.set_min_content_height(200)
        sw.add(self.treeview)
        top.pack_start(sw, True, True, 0)

        button_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._btn_add = self._make_button(t("schemas.add"), self._on_add)
        self._btn_remove = self._make_button(t("schemas.remove"), self._on_remove)
        self._btn_up = self._make_button(t("schemas.up"), self._on_up)
        self._btn_down = self._make_button(t("schemas.down"), self._on_down)
        button_box.pack_start(self._btn_add, False, False, 0)
        button_box.pack_start(self._btn_remove, False, False, 0)
        button_box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 0)
        button_box.pack_start(self._btn_up, False, False, 0)
        button_box.pack_start(self._btn_down, False, False, 0)
        button_box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 0)
        self._btn_switch = self._make_button(t("schemas.set_active"), self._on_switch)
        self._btn_options = self._make_button(t("schemas.edit_options"), self._on_options)
        button_box.pack_start(self._btn_switch, False, False, 0)
        button_box.pack_start(self._btn_options, False, False, 0)
        top.pack_start(button_box, False, False, 0)

        content.pack_start(top, True, True, 0)

        self.desc_label = Gtk.Label()
        self.desc_label.set_line_wrap(True)
        self.desc_label.set_xalign(0.0)
        self.desc_label.set_halign(Gtk.Align.START)
        self.desc_label.set_max_width_chars(80)
        content.pack_start(self.desc_label, False, False, 0)

        hint = Gtk.Label(label=t("schemas.hint"))
        hint.set_line_wrap(True)
        hint.set_xalign(0.0)
        content.pack_start(hint, False, False, 0)

        self.pack_start(scrolled_page(content), True, True, 0)
        self._refresh_store()

    def _make_button(self, label: str, callback) -> Gtk.Button:
        btn = Gtk.Button(label=label)
        btn.connect("clicked", lambda _w: callback())
        return btn

    def _name_of(self, schema_id: str) -> str:
        info = self.info_map.get(schema_id)
        return info.name if info else schema_id

    def _refresh_store(self, select_id: str | None = None) -> None:
        if select_id is None:
            select_id = self.selected_id()
        self.store.clear()
        for schema_id in self.ids:
            self.store.append([self._name_of(schema_id), schema_id])
        if select_id and select_id in self.ids:
            idx = self.ids.index(select_id)
            self.treeview.get_selection().select_path(Gtk.TreePath.new_from_indices([idx]))
            self.treeview.scroll_to_cell(Gtk.TreePath.new_from_indices([idx]), None, False, 0, 0)
        self._update_buttons()

    def selected_id(self) -> str | None:
        model, treeiter = self.treeview.get_selection().get_selected()
        if treeiter is not None and model is not None:
            return model[treeiter][1]
        return None

    def _on_selection_changed(self, _selection) -> None:
        schema_id = self.selected_id()
        if schema_id:
            info = self.info_map.get(schema_id)
            desc = info.description if info and info.description else ""
            self.desc_label.set_text(
                t("schemas.desc_format", id=schema_id, desc=desc) if desc else schema_id
            )
        else:
            self.desc_label.set_text("")
        self._update_buttons()

    def _update_buttons(self) -> None:
        schema_id = self.selected_id()
        has = schema_id is not None
        idx = self.ids.index(schema_id) if has else -1
        self._btn_remove.set_sensitive(has and len(self.ids) > 1)
        self._btn_up.set_sensitive(has and idx > 0)
        self._btn_down.set_sensitive(has and 0 <= idx < len(self.ids) - 1)
        self._btn_switch.set_sensitive(has)
        self._btn_options.set_sensitive(has)

    def _commit(self) -> None:
        if self.ids == self.initial_ids:
            self.model.restore_key("schema_list")
        else:
            self.model.set("schema_list", [{"schema": s} for s in self.ids])
        self.window.mark_dirty()

    def _on_add(self) -> None:
        available = [info for info in self.all_schemas if info.schema_id not in self.ids]
        if not available:
            show_error(self.window, t("schemas.no_available.title"), t("schemas.no_available.text"))
            return
        dlg = Gtk.Dialog(title=t("schemas.add_dialog.title"), transient_for=self.window, modal=True)
        dlg.add_button(t("common.cancel"), Gtk.ResponseType.CANCEL)
        dlg.add_button(t("common.ok"), Gtk.ResponseType.OK)
        dlg.set_default_size(620, 440)
        area = dlg.get_content_area()
        area.set_spacing(6)
        area.set_border_width(12)

        store = Gtk.ListStore(GObject.TYPE_STRING, GObject.TYPE_STRING, GObject.TYPE_STRING)
        for info in available:
            store.append([info.name, info.schema_id, info.description])
        tree = Gtk.TreeView(model=store)
        for idx, title in ((0, t("schemas.col_name")), (1, t("schemas.col_id"))):
            col = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=idx)
            col.set_resizable(True)
            col.set_expand(idx == 0)
            tree.append_column(col)
        tree.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.set_min_content_height(220)
        sw.set_vexpand(True)
        sw.add(tree)
        area.pack_start(sw, True, True, 0)

        desc_label = Gtk.Label()
        desc_label.set_line_wrap(True)
        desc_label.set_xalign(0.0)
        desc_label.set_halign(Gtk.Align.START)
        desc_label.set_max_width_chars(70)
        area.pack_start(desc_label, False, False, 0)

        def on_sel(selection):
            model, treeiter = selection.get_selected()
            if treeiter is not None:
                desc_label.set_text(model[treeiter][2] or "")
            else:
                desc_label.set_text("")

        tree.get_selection().connect("changed", on_sel)

        def on_activate(treeview, path, _column):
            dlg.response(Gtk.ResponseType.OK)

        tree.connect("row-activated", on_activate)
        if available:
            tree.get_selection().select_path(Gtk.TreePath.new_first())
        dlg.show_all()
        response = dlg.run()
        chosen = None
        model, treeiter = tree.get_selection().get_selected()
        if treeiter is not None and model is not None:
            chosen = model[treeiter][1]
        dlg.destroy()
        if response == Gtk.ResponseType.OK and chosen:
            self.ids.append(chosen)
            self._refresh_store(select_id=chosen)
            self._commit()

    def _on_remove(self) -> None:
        schema_id = self.selected_id()
        if not schema_id:
            return
        if len(self.ids) <= 1:
            show_error(self.window, t("schemas.remove_last.title"), t("schemas.remove_last.text"))
            return
        idx = self.ids.index(schema_id)
        del self.ids[idx]
        new_sel = self.ids[min(idx, len(self.ids) - 1)]
        self._refresh_store(select_id=new_sel)
        self._commit()

    def _move(self, delta: int) -> None:
        schema_id = self.selected_id()
        if not schema_id:
            return
        idx = self.ids.index(schema_id)
        new_idx = idx + delta
        if 0 <= new_idx < len(self.ids):
            self.ids[idx], self.ids[new_idx] = self.ids[new_idx], self.ids[idx]
            self._refresh_store(select_id=schema_id)
            self._commit()

    def _on_up(self) -> None:
        self._move(-1)

    def _on_down(self) -> None:
        self._move(1)

    def _on_switch(self) -> None:
        schema_id = self.selected_id()
        if schema_id:
            self.window.switch_active_schema(schema_id)

    def _on_options(self) -> None:
        schema_id = self.selected_id()
        if schema_id:
            self.window.open_schema_options(schema_id)
