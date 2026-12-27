"""方案选项页：按生效配置动态生成当前方案的参数表单。"""

from __future__ import annotations

import re

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402
import yaml  # noqa: E402

from ..catalog import (
    GENERIC_SKIP_SECTIONS, field_label, section_label, switch_name_label,
)
from ..i18n import t
from ..rimeconfig import (
    CustomFile, dig, load_effective_default, load_effective_schema, load_yaml_file,
)
from ..schemas import schema_info_map
from .common import (
    Binder, MultiLineText, Page, add_row, combo_value, make_check, make_combo,
    make_entry, make_section, make_spin, page_vbox, scrolled_page,
)

_INT_RE = re.compile(r"^-?\d+$")


def _normalize_reset(raw, states: list[str]):
    if raw is None:
        return None
    if isinstance(raw, bool):
        return int(raw)
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str):
        if _INT_RE.match(raw.strip()):
            return int(raw.strip())
        if raw in states:
            return states.index(raw)
    return None


def _flatten_section(prefix: str, value, out: list[tuple[str, object]], depth: int = 0) -> None:
    if depth > 3:
        return
    if isinstance(value, dict):
        for key, val in value.items():
            if str(key).startswith("__"):
                continue
            _flatten_section(f"{prefix}/{key}", val, out, depth + 1)
    elif isinstance(value, list):
        if value and all(isinstance(x, (str, int, float, bool)) for x in value):
            out.append((prefix, value))
        elif not value:
            out.append((prefix, value))
    elif isinstance(value, (str, int, float, bool)):
        out.append((prefix, value))


def _parse_lines(text: str) -> list[str]:
    return [ln for ln in text.splitlines() if ln.strip() != ""]


class SchemaOptionsPage(Page):
    title_key = "page.schema_options"

    def __init__(self, window):
        super().__init__(window)
        self.info_map = schema_info_map(self.paths)
        self.schema_ids = self._initial_schema_ids()

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        top.set_border_width(12)
        label = Gtk.Label(label=t("schema_options.editing"))
        top.pack_start(label, False, False, 0)
        self.combo = Gtk.ComboBoxText()
        self._fill_combo()
        top.pack_start(self.combo, False, False, 0)

        self.hint = Gtk.Label()
        self.hint.set_line_wrap(True)
        self.hint.set_xalign(0.0)
        self.hint.set_margin_start(12)
        self.hint.set_margin_end(12)
        self.hint.set_text(t("schema_options.hint"))

        self.body_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.body_box.set_border_width(12)

        self.pack_start(top, False, False, 0)
        self.pack_start(self.hint, False, False, 0)
        self.pack_start(scrolled_page(self.body_box), True, True, 0)

        initial = self._initial_schema()
        self.combo.set_active(self.schema_ids.index(initial))
        self.combo.connect("changed", self._on_combo_changed)
        self._build_for(initial)

    def _initial_schema_ids(self) -> list[str]:
        eff = load_effective_default(self.paths)
        raw = eff.get("schema_list")
        found, patch_list = self.session.model("default").get("schema_list")
        if found and isinstance(patch_list, list):
            raw = patch_list
        ids: list[str] = []
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, dict) and item.get("schema"):
                    sid = str(item["schema"])
                    if sid not in ids:
                        ids.append(sid)
                elif isinstance(item, str) and item not in ids:
                    ids.append(item)
        if not ids:
            ids = [s.schema_id for s in self.info_map.values()]
        return ids

    def _initial_schema(self) -> str:
        try:
            user = load_yaml_file(self.paths.user_yaml_path("user.yaml"))
        except yaml.YAMLError:
            user = {}
        found, prev = dig(user, "var/previously_selected_schema")
        if found and isinstance(prev, str) and prev in self.schema_ids:
            return prev
        return self.schema_ids[0]

    def _fill_combo(self) -> None:
        self.combo.remove_all()
        for sid in self.schema_ids:
            info = self.info_map.get(sid)
            name = info.name if info and info.name else sid
            self.combo.append_text(t("schema_options.combo_label", name=name, id=sid))

    def select_schema(self, schema_id: str) -> None:
        if schema_id not in self.schema_ids:
            self.schema_ids.append(schema_id)
            self._fill_combo()
        idx = self.schema_ids.index(schema_id)
        if self.combo.get_active() == idx:
            self._build_for(schema_id)
        else:
            self.combo.set_active(idx)

    def _on_combo_changed(self, widget) -> None:
        idx = widget.get_active()
        if 0 <= idx < len(self.schema_ids):
            self._build_for(self.schema_ids[idx])

    def _clear_body(self) -> None:
        for child in list(self.body_box.get_children()):
            self.body_box.remove(child)
            child.destroy()

    def _build_for(self, schema_id: str) -> None:
        self._clear_body()
        self.current_schema = schema_id
        eff = load_effective_schema(self.paths, schema_id)
        model = self.session.model(schema_id)
        binder = Binder(self)
        self.field_controls: list[dict] = []

        info = self.info_map.get(schema_id)
        name = info.name if info else schema_id
        header_text = t("schema_options.current", name=name, id=schema_id)
        header = Gtk.Label()
        header.set_markup(f"<b>{GLib.markup_escape_text(header_text)}</b>")
        header.set_xalign(0.0)
        self.body_box.pack_start(header, False, False, 0)

        if not eff:
            msg = Gtk.Label(label=t("schema_options.not_found"))
            msg.set_xalign(0.0)
            self.body_box.pack_start(msg, False, False, 0)
            return

        if info and info.description:
            desc = Gtk.Label(label=info.description)
            desc.set_line_wrap(True)
            desc.set_xalign(0.0)
            desc.set_max_width_chars(80)
            self.body_box.pack_start(desc, False, False, 0)

        switches = eff.get("switches")
        if isinstance(switches, list) and switches:
            section, grid = make_section(t("schema_options.switches_title"))
            row = 0
            for idx, sw in enumerate(switches):
                if not isinstance(sw, dict):
                    continue
                sw_name = str(sw.get("name") or f"switch_{idx}")
                raw_states = sw.get("states")
                states = [str(s) for s in raw_states] if isinstance(raw_states, list) else []
                key = f"switches/@{idx}/reset"
                patch_found, patch_val = model.get(key)
                raw_reset = patch_val if patch_found else sw.get("reset")
                initial = _normalize_reset(raw_reset, states)
                options: list[tuple[object, str]] = [(None, t("schema_options.unset"))]
                for s_idx, state in enumerate(states):
                    options.append((s_idx, t("schema_options.state_format", index=s_idx, state=state)))
                combo, opts = make_combo(options, initial)
                apply = binder.scalar(schema_id, key, initial, null_is_delete=True)
                combo.connect("changed", lambda w, o=opts, f=apply: f(combo_value(w, o)))
                label_text = switch_name_label(sw_name)
                self.field_controls.append({
                    "kind": "reset", "path": key, "widget": combo,
                    "options": opts, "initial": initial, "states": states,
                })
                row = add_row(grid, row, label_text, combo, t("schema_options.switches_tip"))
            self.body_box.pack_start(section, False, False, 0)

        for section_name, section_value in eff.items():
            if section_name in GENERIC_SKIP_SECTIONS:
                continue
            if not isinstance(section_value, dict):
                continue
            leaves: list[tuple[str, object]] = []
            _flatten_section(section_name, section_value, leaves)
            if not leaves:
                continue
            title = section_label(section_name)
            section, grid = make_section(title)
            row = 0
            for path, value in leaves:
                row = self._add_leaf(schema_id, model, binder, grid, row, path, value)
            self.body_box.pack_start(section, False, False, 0)

        self.body_box.show_all()

    def _add_leaf(self, schema_id: str, model: CustomFile, binder: Binder,
                  grid: Gtk.Grid, row: int, path: str, value) -> int:
        label_text, tooltip = field_label(path)
        found, override = model.get(path)
        initial = override if found else value

        if isinstance(value, bool):
            init_bool = bool(initial)
            apply = binder.scalar(schema_id, path, init_bool)
            widget = make_check(init_bool, apply)
            self.field_controls.append({
                "kind": "bool", "path": path, "widget": widget, "initial": init_bool,
            })
            return add_row(grid, row, label_text, widget, tooltip)

        if isinstance(value, int) or (isinstance(value, str) and _INT_RE.match(value.strip())):
            try:
                init_int = int(initial)
            except (TypeError, ValueError):
                init_int = 0
            apply = binder.scalar(schema_id, path, init_int)
            widget = make_spin(init_int, apply)
            self.field_controls.append({
                "kind": "int", "path": path, "widget": widget, "initial": init_int,
            })
            return add_row(grid, row, label_text, widget, tooltip)

        if isinstance(value, list):
            init_items = [str(x) for x in initial] if isinstance(initial, list) else [str(initial)]
            apply = binder.scalar(schema_id, path, init_items)
            height = 90 if len(init_items) <= 6 else 160
            widget = MultiLineText("\n".join(init_items), height=height)
            widget.textview.get_buffer().connect(
                "changed", lambda _buf, w=widget, f=apply: f(_parse_lines(w.get_text())))
            self.field_controls.append({
                "kind": "list", "path": path, "widget": widget, "initial": init_items,
            })
            return add_row(grid, row, label_text, widget, tooltip, expand=True)

        if isinstance(value, (str, float)):
            init_str = "" if initial is None else str(initial)
            apply = binder.scalar(schema_id, path, init_str)
            widget = make_entry(init_str, apply, width=30)
            self.field_controls.append({
                "kind": "str", "path": path, "widget": widget, "initial": init_str,
            })
            return add_row(grid, row, label_text, widget, tooltip, expand=True)

        return row
