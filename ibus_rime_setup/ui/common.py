"""GTK3 界面公共组件与绑定辅助。"""

from __future__ import annotations

from typing import Any, Callable

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from ..i18n import t
from ..rimeconfig import dig  # noqa: E402


class Page(Gtk.Box):
    """设置页基类。"""

    title_key = ""

    @property
    def title(self) -> str:
        return t(self.title_key) if self.title_key else ""

    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.window = window
        self.session = window.session
        self.paths = window.session.paths

    def apply_pending(self) -> None:
        """在真正写入文件前提交页面里尚未落入模型的编辑；失败时抛 ValueError。"""

    def has_pending_changes(self) -> bool:
        return False

    def on_activated(self) -> None:
        """切换到本页时调用。"""


class Binder:
    """把控件变更写进对应 *.custom.yaml 的 patch 模型。"""

    def __init__(self, page: Page):
        self.page = page
        self.session = page.session

    def scalar(self, model_name: str, key: str, initial: Any, *,
               null_is_delete: bool = False) -> Callable[[Any], None]:
        def apply(new_value: Any) -> None:
            model = self.session.model(model_name)
            try:
                same = new_value == initial
            except Exception:
                same = False
            if null_is_delete and new_value is None:
                if initial is None or same:
                    model.restore_key(key)
                else:
                    model.delete(key)
            elif same:
                model.restore_key(key)
            else:
                model.set(key, new_value)
            self.page.window.mark_dirty()
        return apply


def effective_value(effective: dict, model, key: str, default: Any = None) -> Any:
    """优先取内存 patch 覆盖值（未部署的修改），其次生效配置，最后默认值。"""
    found, value = model.get(key)
    if found:
        return value
    found, value = dig(effective, key)
    if found and value is not None:
        return value
    return default


def make_section(title: str) -> tuple[Gtk.Frame, Gtk.Grid]:
    frame = Gtk.Frame()
    label = Gtk.Label()
    label.set_markup(f"<b>{GLib.markup_escape_text(title)}</b>")
    frame.set_label_widget(label)
    grid = Gtk.Grid(column_spacing=12, row_spacing=6)
    grid.set_border_width(12)
    frame.add(grid)
    return frame, grid


def add_row(grid: Gtk.Grid, row: int, label_text: str, widget: Gtk.Widget,
            tooltip: str | None = None, expand: bool = False) -> int:
    label = Gtk.Label(label=label_text)
    label.set_xalign(0.0)
    label.set_halign(Gtk.Align.START)
    label.set_valign(Gtk.Align.CENTER)
    if tooltip:
        label.set_tooltip_text(tooltip)
        widget.set_tooltip_text(tooltip)
    grid.attach(label, 0, row, 1, 1)
    widget.set_halign(Gtk.Align.FILL if expand else Gtk.Align.START)
    if expand:
        widget.set_hexpand(True)
    grid.attach(widget, 1, row, 1, 1)
    return row + 1


def make_check(initial: bool, on_toggle: Callable[[bool], None]) -> Gtk.CheckButton:
    cb = Gtk.CheckButton()
    cb.set_active(bool(initial))
    cb.connect("toggled", lambda w: on_toggle(bool(w.get_active())))
    return cb


def make_entry(initial: str, on_change: Callable[[str], None], *,
               placeholder: str = "", width: int = 28) -> Gtk.Entry:
    entry = Gtk.Entry()
    entry.set_text("" if initial is None else str(initial))
    entry.set_width_chars(width)
    entry.set_hexpand(True)
    if placeholder:
        entry.set_placeholder_text(placeholder)
    entry.connect("changed", lambda w: on_change(w.get_text()))
    return entry


def make_spin(initial: int, on_change: Callable[[int], None], *,
              lower: int = -100000, upper: int = 100000, step: int = 1) -> Gtk.SpinButton:
    spin = Gtk.SpinButton.new_with_range(lower, upper, step)
    spin.set_digits(0)
    spin.set_value(int(initial))
    spin.connect("value-changed", lambda w: on_change(int(w.get_value())))
    return spin


def make_combo(options: list[tuple[Any, str]], current: Any) -> tuple[Gtk.ComboBoxText, list[tuple[Any, str]]]:
    """创建下拉框；若 current 不在选项中则追加一项，避免丢失未知取值。"""
    opts = list(options)
    if not any(v == current for v, _ in opts):
        opts.append((current, f"{current}（当前值）"))
    combo = Gtk.ComboBoxText()
    for _, label in opts:
        combo.append_text(label)
    idx = next((i for i, (v, _) in enumerate(opts) if v == current), 0)
    combo.set_active(idx)
    return combo, opts


def combo_value(combo: Gtk.ComboBoxText, opts: list[tuple[Any, str]]) -> Any:
    active = combo.get_active()
    if active < 0 or active >= len(opts):
        return None
    return opts[active][0]


class MultiLineText(Gtk.ScrolledWindow):
    def __init__(self, text: str = "", *, height: int = 120, on_change: Callable[[], None] | None = None):
        super().__init__()
        self.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.set_min_content_height(height)
        self.set_hexpand(True)
        self.textview = Gtk.TextView()
        self.textview.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.textview.set_monospace(True)
        self.textview.get_buffer().set_text(text)
        self._on_change = on_change
        if on_change:
            self.textview.get_buffer().connect("changed", lambda *_: on_change())
        self.add(self.textview)

    def get_text(self) -> str:
        buf = self.textview.get_buffer()
        return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)

    def set_text(self, text: str) -> None:
        self.textview.get_buffer().set_text(text)

    def set_editable(self, editable: bool) -> None:
        self.textview.set_editable(editable)


_MODIFIER_KEYS = {
    "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
    "Super_L", "Super_R", "Meta_L", "Meta_R", "Caps_Lock", "ISO_Level3_Shift",
    "ISO_Level5_Shift", "Hyper_L", "Hyper_R", "Mode_switch",
}


class KeyCaptureDialog(Gtk.Dialog):
    def __init__(self, parent: Gtk.Window | None):
        super().__init__(title=t("common.capture_key_title"), transient_for=parent, modal=True)
        self.add_button(t("common.cancel"), Gtk.ResponseType.CANCEL)
        self.set_default_size(360, 100)
        area = self.get_content_area()
        area.set_spacing(8)
        area.set_border_width(12)
        label = Gtk.Label(label=t("common.capture_key_label"))
        area.pack_start(label, False, False, 0)
        self.result: str | None = None
        self.connect("key-press-event", self._on_key)
        self.show_all()

    def _on_key(self, _widget, event):
        keyval = event.keyval
        name = Gdk.keyval_name(keyval) or Gdk.keyval_to_name(keyval)
        if not name:
            return True
        if name in _MODIFIER_KEYS:
            return True
        if name in ("Escape",):
            self.response(Gtk.ResponseType.CANCEL)
            return True
        mods: list[str] = []
        state = event.state
        if state & Gdk.ModifierType.CONTROL_MASK:
            mods.append("Control")
        if state & Gdk.ModifierType.SHIFT_MASK:
            mods.append("Shift")
        if state & Gdk.ModifierType.MOD1_MASK:
            mods.append("Alt")
        if state & (Gdk.ModifierType.SUPER_MASK | Gdk.ModifierType.MOD4_MASK):
            mods.append("Super")
        if len(name) == 1 and name.isalpha():
            name = name.lower()
        self.result = "+".join(mods + [name])
        self.response(Gtk.ResponseType.OK)
        return True


class KeyComboButton(Gtk.Box):
    """可手输也可点按钮捕获的按键组合输入框。"""

    def __init__(self, value: str, on_change: Callable[[str], None], width: int = 18):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self._on_change = on_change
        self._silent = False
        self.entry = Gtk.Entry()
        self.entry.set_width_chars(width)
        self.entry.set_text(value or "")
        self.button = Gtk.Button(label="…")
        self.button.set_tooltip_text(t("common.capture_key_tooltip"))
        self.pack_start(self.entry, True, True, 0)
        self.pack_start(self.button, False, False, 0)
        self.entry.connect("changed", self._entry_changed)
        self.button.connect("clicked", self._capture)

    def get_value(self) -> str:
        return self.entry.get_text().strip()

    def set_value(self, value: str) -> None:
        self._silent = True
        self.entry.set_text(value)
        self._silent = False

    def _entry_changed(self, _w):
        if self._silent:
            return
        self._on_change(self.get_value())

    def _capture(self, _w):
        parent = self.get_toplevel()
        dlg = KeyCaptureDialog(parent if isinstance(parent, Gtk.Window) else None)
        response = dlg.run()
        result = dlg.result
        dlg.destroy()
        if response == Gtk.ResponseType.OK and result:
            self.set_value(result)
            self._on_change(result)


class EditableList(Gtk.Box):
    """带「添加 / 移除」的行列表，用于快捷键等字符串列表。"""

    def __init__(self, items: list[str], on_change: Callable[[list[str]], None],
                 *, item_factory: Callable[[str, Callable[[str], None]], Gtk.Widget] | None = None,
                 add_label: str | None = None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._on_change = on_change
        self._rows: list[tuple[Gtk.Box, Gtk.Widget]] = []
        self._factory = item_factory or (lambda v, cb: make_entry(v, cb, width=20))
        self._list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.pack_start(self._list_box, False, False, 0)
        self._add_button = Gtk.Button(label=add_label or t("common.add"))
        self._add_button.connect("clicked", lambda _w: self.add_item(""))
        self.pack_start(self._add_button, False, False, 0)
        for item in items:
            self._append_row(item)

    def _append_row(self, value: str) -> None:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        widget = self._factory(value, lambda _v: self._changed())
        remove = Gtk.Button(label=t("common.remove"))
        remove.connect("clicked", lambda _w, r=row: self._remove_row(r))
        row.pack_start(widget, True, True, 0)
        row.pack_start(remove, False, False, 0)
        self._list_box.pack_start(row, False, False, 0)
        row.show_all()
        self._rows.append((row, widget))

    def _remove_row(self, row: Gtk.Box) -> None:
        self._rows = [(r, w) for (r, w) in self._rows if r is not row]
        self._list_box.remove(row)
        row.destroy()
        self._changed()

    def add_item(self, value: str = "") -> None:
        self._append_row(value)
        self._changed()

    def _changed(self) -> None:
        self._on_change(self.get_values())

    def get_values(self) -> list[str]:
        values: list[str] = []
        for _row, widget in self._rows:
            if isinstance(widget, KeyComboButton):
                val = widget.get_value()
            elif isinstance(widget, Gtk.Entry):
                val = widget.get_text().strip()
            else:
                val = ""
            if val:
                values.append(val)
        return values


def show_error(parent: Gtk.Window | None, title: str, text: str) -> None:
    dlg = Gtk.MessageDialog(
        transient_for=parent,
        modal=True,
        message_type=Gtk.MessageType.ERROR,
        buttons=Gtk.ButtonsType.NONE,
        text=title,
    )
    dlg.add_button(t("common.ok"), Gtk.ResponseType.OK)
    dlg.format_secondary_text(text)
    dlg.show_all()
    dlg.run()
    dlg.destroy()


def show_confirm(parent: Gtk.Window | None, title: str, text: str) -> bool:
    dlg = Gtk.MessageDialog(
        transient_for=parent,
        modal=True,
        message_type=Gtk.MessageType.QUESTION,
        buttons=Gtk.ButtonsType.NONE,
        text=title,
    )
    dlg.add_button(t("common.cancel"), Gtk.ResponseType.CANCEL)
    dlg.add_button(t("common.ok"), Gtk.ResponseType.OK)
    dlg.format_secondary_text(text)
    dlg.show_all()
    response = dlg.run()
    dlg.destroy()
    return response == Gtk.ResponseType.OK


def scrolled_page(content: Gtk.Widget) -> Gtk.ScrolledWindow:
    sw = Gtk.ScrolledWindow()
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sw.add(content)
    sw.set_vexpand(True)
    sw.set_hexpand(True)
    return sw


def page_vbox() -> Gtk.Box:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    box.set_border_width(12)
    return box
