"""维护页：目录信息、界面语言、部署/同步/重启操作与日志。"""

from __future__ import annotations

import shutil
import subprocess
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk  # noqa: E402

from .. import __version__, deploy, i18n
from ..i18n import LANG_EN, LANG_ZH, current_language, t
from .common import (
    MultiLineText, Page, add_row, make_section, page_vbox, scrolled_page,
    show_error,
)


class MaintenancePage(Page):
    title_key = "page.maintenance"

    def __init__(self, window):
        super().__init__(window)
        self._lang_guard = False
        content = page_vbox()

        # ---- 界面语言 ----
        section, grid = make_section(t("maint.sec_language"))
        self.lang_combo = Gtk.ComboBoxText()
        self.lang_combo.append_text("中文")
        self.lang_combo.append_text("English")
        self.lang_combo.set_active(0 if current_language() == LANG_ZH else 1)
        self.lang_combo.connect("changed", self._on_language_changed)
        add_row(grid, 0, t("maint.language_label"), self.lang_combo)
        content.pack_start(section, False, False, 0)

        # ---- 路径与组件信息 ----
        section, grid = make_section(t("maint.sec_paths"))
        row = 0
        row = add_row(grid, row, t("maint.user_dir"), self._path_label(str(self.paths.user_dir)))
        row = add_row(grid, row, t("maint.shared_dir"), self._path_label(str(self.paths.shared_dir)))
        row = add_row(grid, row, t("maint.build_dir"), self._path_label(str(self.paths.build_dir)))
        versions = deploy.tool_versions()
        row = add_row(grid, row, t("maint.engine_version"),
                      self._path_label(versions.get("ibus-rime") or t("maint.unknown")))
        row = add_row(grid, row, t("maint.librime_version"),
                      self._path_label(versions.get("librime") or t("maint.unknown")))
        row = add_row(grid, row, t("maint.deployer"),
                      self._path_label(versions.get("rime_deployer") or t("maint.not_found")))
        row = add_row(grid, row, t("maint.dict_manager"),
                      self._path_label(versions.get("rime_dict_manager") or t("maint.not_found")))
        content.pack_start(section, False, False, 0)

        # ---- 操作 ----
        section, grid = make_section(t("maint.sec_actions"))
        btn_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        buttons = [
            ("apply", t("maint.btn_apply"), self._on_apply),
            ("deploy", t("maint.btn_deploy"), self._on_deploy_only),
            ("sync", t("maint.btn_sync"), self._on_sync),
            ("reload", t("maint.btn_reload"), self._on_reload),
            ("restart_ibus", t("maint.btn_restart_ibus"), self._on_restart_ibus),
            ("open_dir", t("maint.btn_open_dir"), self._on_open_dir),
        ]
        self.action_buttons: dict[str, Gtk.Button] = {}
        for key, label, cb in buttons:
            btn = Gtk.Button(label=label)
            btn.set_halign(Gtk.Align.START)
            btn.connect("clicked", lambda _w, f=cb: f())
            self.action_buttons[key] = btn
            btn_box.pack_start(btn, False, False, 0)
        add_row(grid, 0, t("maint.operations"), btn_box, expand=True)
        content.pack_start(section, False, False, 0)

        # ---- 日志 ----
        section, grid = make_section(t("maint.sec_log"))
        self.log_view = MultiLineText("", height=180)
        self.log_view.set_editable(False)
        grid.attach(self.log_view, 0, 0, 2, 1)
        content.pack_start(section, False, False, 0)

        about = Gtk.Label()
        about.set_line_wrap(True)
        about.set_xalign(0.0)
        about.set_text(t("maint.about", version=__version__))
        content.pack_start(about, False, False, 0)

        self.pack_start(scrolled_page(content), True, True, 0)

    def _on_language_changed(self, combo) -> None:
        if self._lang_guard:
            return
        idx = combo.get_active()
        target = LANG_ZH if idx == 0 else LANG_EN
        if target == current_language():
            return
        if self.window._pending_count() > 0:
            show_error(self.window, t("maint.sec_language"), t("maint.language_pending"))
            self._lang_guard = True
            combo.set_active(0 if current_language() == LANG_ZH else 1)
            self._lang_guard = False
            return
        i18n.set_language(target)
        i18n.save_language(target)
        self.window.refresh_language()

    def _path_label(self, text: str) -> Gtk.Label:
        label = Gtk.Label(label=text)
        label.set_xalign(0.0)
        label.set_halign(Gtk.Align.START)
        label.set_selectable(True)
        return label

    def append_log(self, text: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        lines = text.splitlines() or [""]
        buf = self.log_view.textview.get_buffer()
        buf.insert(buf.get_end_iter(), f"[{stamp}] {lines[0]}\n")
        for line in lines[1:]:
            buf.insert(buf.get_end_iter(), f"    {line}\n")
        mark = buf.create_mark(None, buf.get_end_iter(), False)
        self.log_view.textview.scroll_mark_onscreen(mark)
        buf.delete_mark(mark)

    def _log_operation(self, result, ok_key: str, fail_key: str) -> None:
        key = ok_key if result.ok else fail_key
        self.append_log(t(key, output=result.output))
        self.window.notify(result.output, error=not result.ok)

    def _on_apply(self) -> None:
        self.window.apply_and_deploy(log=self.append_log)

    def _on_deploy_only(self) -> None:
        self._log_operation(deploy.run_deploy(self.paths),
                            "maint.log_deploy_ok", "maint.log_deploy_fail")

    def _on_sync(self) -> None:
        self._log_operation(deploy.run_sync(self.paths),
                            "maint.log_sync_ok", "maint.log_sync_fail")

    def _on_reload(self) -> None:
        self._log_operation(deploy.reload_engine(),
                            "maint.log_reload_ok", "maint.log_reload_fail")

    def _on_restart_ibus(self) -> None:
        self._log_operation(deploy.restart_ibus(),
                            "maint.log_ibus_ok", "maint.log_ibus_fail")

    def _on_open_dir(self) -> None:
        uri = self.paths.user_dir.as_uri()
        try:
            ok = Gtk.show_uri_on_window(self.window, uri, Gdk.CURRENT_TIME)
            if ok is False:
                raise RuntimeError("show_uri_on_window returned False")
        except Exception:
            xdg = shutil.which("xdg-open")
            if xdg:
                subprocess.Popen([xdg, str(self.paths.user_dir)])
            else:
                self.append_log(t("maint.log_open_failed"))
