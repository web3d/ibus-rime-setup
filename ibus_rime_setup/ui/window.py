"""主窗口：Notebook 设置页 + 底部应用栏。"""

from __future__ import annotations

from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

from .. import __version__, deploy
from ..i18n import t
from ..rimeconfig import RimePaths
from ..session import Session
from .common import show_confirm, show_error
from .page_advanced import AdvancedPage
from .page_appearance import AppearancePage
from .page_general import GeneralPage
from .page_keys import KeysPage
from .page_maintenance import MaintenancePage
from .page_punctuation import PunctuationPage
from .page_schema_options import SchemaOptionsPage
from .page_schemas import SchemasPage

PAGE_CLASSES = [
    GeneralPage,
    AppearancePage,
    SchemasPage,
    SchemaOptionsPage,
    KeysPage,
    PunctuationPage,
    AdvancedPage,
    MaintenancePage,
]


class RimeSetupWindow(Gtk.Window):
    def __init__(self, session: Session):
        super().__init__(title=f"{t('app.title')} {__version__}")
        self.session = session
        self.paths: RimePaths = session.paths
        self.pages: list = []
        self._applying = False

        self.set_default_size(940, 740)
        icon = Path("/usr/share/ibus-rime/icons/rime.png")
        if icon.exists():
            try:
                self.set_icon_from_file(str(icon))
            except Exception:
                pass

        self.notebook = Gtk.Notebook()
        self.notebook.set_scrollable(True)
        self.notebook.connect("switch-page", self._on_switch_page)

        bottom = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bottom.set_border_width(8)
        self.status_label = Gtk.Label(label="")
        self.status_label.set_xalign(0.0)
        self.status_label.set_halign(Gtk.Align.START)
        self.status_label.set_ellipsize(Pango.EllipsizeMode.END)
        self.status_label.set_hexpand(True)
        bottom.pack_start(self.status_label, True, True, 0)
        self.btn_discard = Gtk.Button(label=t("btn.discard"))
        self.btn_discard.connect("clicked", lambda _w: self.discard_changes())
        self.btn_apply = Gtk.Button(label=t("btn.apply"))
        self.btn_apply.connect("clicked", lambda _w: self.apply_and_deploy())
        self.btn_close = Gtk.Button(label=t("btn.close"))
        self.btn_close.connect("clicked", lambda _w: self._on_close_requested())
        bottom.pack_start(self.btn_discard, False, False, 0)
        bottom.pack_start(self.btn_apply, False, False, 0)
        bottom.pack_start(self.btn_close, False, False, 0)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        vbox.pack_start(self.notebook, True, True, 0)
        vbox.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 0)
        vbox.pack_start(bottom, False, False, 0)
        self.add(vbox)

        self._build_pages(preserve_tab=False)
        self.update_status()
        self.connect("delete-event", self._on_delete_event)

    # ---------- 页面管理 ----------

    def _build_pages(self, preserve_tab: bool = True) -> None:
        prev_tab = self.notebook.get_current_page() if preserve_tab else 0
        old_pages = list(self.pages)
        self.pages = [cls(self) for cls in PAGE_CLASSES]
        for page in old_pages:
            try:
                self.notebook.remove(page)
            except Exception:
                pass
            page.destroy()
        for page in self.pages:
            self.notebook.append_page(page, Gtk.Label(label=page.title))
        self.notebook.show_all()
        if self.pages:
            self.notebook.set_current_page(max(0, min(prev_tab, len(self.pages) - 1)))
        self.update_status()

    def _on_switch_page(self, _notebook, page, page_num: int) -> None:
        if 0 <= page_num < len(self.pages) and self.pages[page_num] is page:
            try:
                page.on_activated()
            except Exception:
                pass

    def refresh_language(self) -> None:
        """当前界面语言切换后刷新静态文案并重建页面。"""
        self.set_title(f"{t('app.title')} {__version__}")
        self.btn_discard.set_label(t("btn.discard"))
        self.btn_apply.set_label(t("btn.apply"))
        self.btn_close.set_label(t("btn.close"))
        self._build_pages(preserve_tab=True)

    # ---------- 状态 ----------

    def _pending_count(self) -> int:
        count = self.session.dirty_count()
        for page in self.pages:
            try:
                if page.has_pending_changes():
                    count += 1
            except Exception:
                pass
        return count

    def update_status(self) -> None:
        count = self._pending_count()
        if count:
            self.status_label.set_text(t("window.status_dirty", count=count))
        else:
            self.status_label.set_text(t("window.status_clean"))
        self.status_label.set_tooltip_text("")
        self.btn_apply.set_sensitive(count > 0)
        self.btn_discard.set_sensitive(count > 0)

    def mark_dirty(self) -> None:
        self.update_status()

    def notify(self, text: str, error: bool = False) -> None:
        if not text:
            text = t("notify.applied")
        first_line = text.splitlines()[0]
        if error:
            self.status_label.set_markup(
                f"<span foreground='#c01c28'>{GLib.markup_escape_text(first_line)}</span>")
        else:
            self.status_label.set_text(first_line)
        self.status_label.set_tooltip_text(text)

    def reload_all(self) -> None:
        self.session.reload()
        self._build_pages(preserve_tab=True)

    # ---------- 操作 ----------

    def discard_changes(self) -> None:
        if self._pending_count() and not show_confirm(
                self, t("dialog.discard.title"), t("dialog.discard.text")):
            return
        self.reload_all()
        self.notify(t("notify.discarded"))

    def apply_and_deploy(self, log=None) -> bool:
        if self._applying:
            return False
        self._applying = True
        try:
            def emit(text: str) -> None:
                if log:
                    log(text)

            for page in self.pages:
                try:
                    page.apply_pending()
                except ValueError as exc:
                    show_error(self, t("dialog.apply_error.title"), str(exc))
                    emit(str(exc))
                    self.notify(t("notify.validation_failed"), error=True)
                    return False
            self.update_status()

            if self.session.dirty_count() > 0:
                deploy_ok, reload_ok, output = self.session.apply()
            else:
                dep = deploy.run_deploy(self.paths)
                deploy_ok = dep.ok
                if dep.ok:
                    rel = deploy.reload_engine()
                    reload_ok = rel.ok
                    output = f"{dep.output}\n{rel.output}"
                else:
                    reload_ok = False
                    output = dep.output
            for line in output.splitlines():
                emit(line)
            if deploy_ok:
                self.session.reload()
                self._build_pages(preserve_tab=True)
                self.notify(t("notify.applied"))
                emit(t("notify.applied"))
                if not reload_ok:
                    show_error(self, t("dialog.reload_warning.title"),
                               t("dialog.reload_warning.text") + "\n\n" + output)
                return True
            show_error(self, t("dialog.apply_failed.title"), output)
            self.notify(t("notify.apply_failed"), error=True)
            return False
        finally:
            self._applying = False

    def switch_active_schema(self, schema_id: str) -> None:
        if self._pending_count() and not self.apply_and_deploy():
            return
        res = deploy.set_active_schema(self.paths, schema_id)
        if not res.ok:
            show_error(self, t("dialog.switch_failed.title"), res.output)
            self.notify(t("notify.switch_failed"), error=True)
            return
        rel = deploy.reload_engine()
        if not rel.ok:
            show_error(self, t("dialog.reload_failed.title"), rel.output)
            self.notify(t("notify.switch_failed"), error=True)
            return
        self.notify(t("notify.switched", schema=schema_id))

    def open_schema_options(self, schema_id: str) -> None:
        for idx, page in enumerate(self.pages):
            if isinstance(page, SchemaOptionsPage):
                self.notebook.set_current_page(idx)
                page.select_schema(schema_id)
                return

    # ---------- 关闭 ----------

    def _on_close_requested(self) -> None:
        if self._pending_count() == 0:
            self.destroy()
            return
        dlg = Gtk.Dialog(title=t("dialog.unsaved.title"), transient_for=self, modal=True)
        dlg.add_button(t("common.cancel"), Gtk.ResponseType.CANCEL)
        dlg.add_button(t("dialog.unsaved.discard"), Gtk.ResponseType.NO)
        dlg.add_button(t("dialog.unsaved.apply"), Gtk.ResponseType.YES)
        dlg.set_default_size(360, 100)
        area = dlg.get_content_area()
        area.set_border_width(12)
        label = Gtk.Label(label=t("dialog.unsaved.label"))
        label.set_line_wrap(True)
        area.pack_start(label, False, False, 0)
        dlg.show_all()
        response = dlg.run()
        dlg.destroy()
        if response == Gtk.ResponseType.YES:
            if self.apply_and_deploy():
                self.destroy()
        elif response == Gtk.ResponseType.NO:
            self.destroy()

    def _on_delete_event(self, _widget, _event) -> bool:
        self._on_close_requested()
        return True
