"""UI 端到端流程测试（需要可用的显示器；在临时用户目录里操作，不触碰真实配置）。"""

import os
import shutil
import tempfile
import unittest
from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from ibus_rime_setup import deploy
from ibus_rime_setup import i18n
from ibus_rime_setup.rimeconfig import RimePaths, load_effective_default
from ibus_rime_setup.session import Session
from ibus_rime_setup.ui import window as window_mod
from ibus_rime_setup.ui.page_advanced import AdvancedPage
from ibus_rime_setup.ui.page_appearance import AppearancePage
from ibus_rime_setup.ui.page_keys import KeysPage
from ibus_rime_setup.ui.page_maintenance import MaintenancePage
from ibus_rime_setup.ui.page_punctuation import PunctuationPage
from ibus_rime_setup.ui.page_schema_options import SchemaOptionsPage
from ibus_rime_setup.ui.page_schemas import SchemasPage
from ibus_rime_setup.ui.window import RimeSetupWindow

REAL_USER_DIR = Path.home() / ".config" / "ibus" / "rime"
SHARED_DIR = Path("/usr/share/rime-data")


def _pump() -> None:
    while Gtk.events_pending():
        Gtk.main_iteration_do(False)


class UiFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            raise unittest.SkipTest("无图形显示环境")
        Gtk.init([])
        i18n.set_language(i18n.LANG_ZH)

    def setUp(self):
        i18n.set_language(i18n.LANG_ZH)
        self.tmp = tempfile.TemporaryDirectory(prefix="rime-ui-test-")
        self.user_dir = Path(self.tmp.name) / "rime"
        self.user_dir.mkdir(parents=True)
        if REAL_USER_DIR.is_dir():
            for entry in REAL_USER_DIR.iterdir():
                if entry.is_file() and entry.suffix in (".yaml", ".txt"):
                    shutil.copy2(entry, self.user_dir / entry.name)
            if (REAL_USER_DIR / "build").is_dir():
                shutil.copytree(REAL_USER_DIR / "build", self.user_dir / "build")
        self.paths = RimePaths(user_dir=self.user_dir, shared_dir=SHARED_DIR)
        self.session = Session(self.paths)
        self._orig_reload = deploy.reload_engine
        deploy.reload_engine = lambda: deploy.CommandResult(True, "mock reload")
        self.errors = []
        self._orig_show_error = window_mod.show_error
        window_mod.show_error = lambda parent, title, text: self.errors.append((title, text))
        self.window = RimeSetupWindow(self.session)
        self.window.show_all()
        _pump()

    def tearDown(self):
        try:
            self.window.destroy()
            _pump()
        except Exception:
            pass
        deploy.reload_engine = self._orig_reload
        window_mod.show_error = self._orig_show_error
        self.tmp.cleanup()

    def _page(self, cls):
        for page in self.window.pages:
            if isinstance(page, cls):
                return page
        raise AssertionError(f"page {cls} not found")

    def test_construct_and_noop_apply(self):
        self.assertEqual(self.window.notebook.get_n_pages(), 8)
        for i in range(self.window.notebook.get_n_pages()):
            self.window.notebook.set_current_page(i)
            _pump()
        self.assertTrue(self.window.apply_and_deploy())
        self.assertEqual(self.errors, [])
        self.assertIn("已应用并部署", self.window.status_label.get_text())

    def test_punctuation_edit_and_apply(self):
        page = self._page(PunctuationPage)
        text = page.half_widget.get_text()
        page.half_widget.set_text(text + "\n§: \"§测试\"")
        _pump()
        self.assertTrue(page.has_pending_changes())
        self.assertTrue(self.window.apply_and_deploy())
        self.assertEqual(self.errors, [])
        built = load_effective_default(self.paths)
        self.assertEqual(built["punctuator"]["half_shape"].get("§"), "§测试")
        custom = self.paths.custom_path("default").read_text(encoding="utf-8")
        self.assertIn("§", custom)

    def test_invalid_punctuation_aborts(self):
        page = self._page(PunctuationPage)
        before = self.paths.custom_path("default").read_text(encoding="utf-8")
        page.full_widget.set_text("- 1\n- 2\n")
        _pump()
        self.assertFalse(self.window.apply_and_deploy())
        self.assertEqual(len(self.errors), 1)
        # 未写入文件
        self.assertEqual(self.paths.custom_path("default").read_text(encoding="utf-8"), before)

    def test_keybinding_preset_toggle(self):
        page = self._page(KeysPage)
        self.assertIn("paging_with_minus_equal", page.preset_checks)
        cb = page.preset_checks["paging_with_minus_equal"]
        cb.set_active(False)
        _pump()
        model = self.session.model("default")
        found, value = model.get("key_binder/bindings")
        self.assertTrue(found)
        self.assertNotIn("minus", [b.get("accept") for b in value])
        self.assertTrue(self.window.apply_and_deploy())
        self.assertEqual(self.errors, [])
        built = load_effective_default(self.paths)
        accepts = [b.get("accept") for b in built["key_binder"]["bindings"]]
        self.assertNotIn("minus", accepts)
        self.assertIn("Control+p", accepts)

    def test_schema_reorder_and_apply(self):
        page = self._page(SchemasPage)
        self.assertGreaterEqual(len(page.ids), 2)
        original_first = page.ids[0]
        tree = page.treeview
        tree.get_selection().select_path(Gtk.TreePath.new_first())
        _pump()
        page._on_down()
        _pump()
        self.assertNotEqual(page.ids[0], original_first)
        self.assertTrue(self.window.apply_and_deploy())
        self.assertEqual(self.errors, [])
        built = load_effective_default(self.paths)
        self.assertEqual([x["schema"] for x in built["schema_list"]], page.ids)

    def test_schema_options_switch(self):
        page = self._page(SchemaOptionsPage)
        self.assertGreaterEqual(len(page.schema_ids), 1)
        self.assertGreater(len(page.body_box.get_children()), 0)
        if len(page.schema_ids) >= 2:
            page.combo.set_active(1)
            _pump()
            self.assertEqual(page.current_schema, page.schema_ids[1])
            self.assertGreater(len(page.body_box.get_children()), 0)

    def test_discard_changes(self):
        page = self._page(PunctuationPage)
        page.half_widget.set_text(page.half_widget.get_text() + "\n§: \"x\"")
        _pump()
        self.assertTrue(self.window.btn_apply.get_sensitive())
        orig_confirm = window_mod.show_confirm
        window_mod.show_confirm = lambda *a, **k: True
        try:
            self.window.discard_changes()
            _pump()
        finally:
            window_mod.show_confirm = orig_confirm
        self.assertEqual(self.session.dirty_count(), 0)
        self.assertFalse(self.window.btn_apply.get_sensitive())

    def test_appearance_toggle_writes_style_custom(self):
        import yaml as _yaml
        page = self._page(AppearancePage)
        horizontal = page.horizontal_check
        self.assertTrue(horizontal.get_active())
        horizontal.set_active(False)
        _pump()
        self.assertTrue(self.window.apply_and_deploy())
        data = _yaml.safe_load(self.paths.custom_path("ibus_rime").read_text(encoding="utf-8"))
        self.assertIs(data["patch"]["style/horizontal"], False)

    def test_advanced_page_edit_and_apply(self):
        page = self._page(AdvancedPage)
        text = page.text.get_text()
        page.text.set_text(text + '\nswitcher/option_list_separator: "|"\n')
        _pump()
        self.assertTrue(page.has_pending_changes())
        self.assertTrue(self.window.apply_and_deploy())
        self.assertEqual(self.errors, [])
        built = load_effective_default(self.paths)
        self.assertEqual(built["switcher"]["option_list_separator"], "|")

    def test_advanced_page_invalid_yaml_aborts(self):
        page = self._page(AdvancedPage)
        before = self.paths.custom_path("default").read_text(encoding="utf-8")
        page.text.set_text("- 1\n- 2\n")
        _pump()
        self.assertFalse(self.window.apply_and_deploy())
        self.assertEqual(len(self.errors), 1)
        self.assertEqual(self.paths.custom_path("default").read_text(encoding="utf-8"), before)

    def test_punctuation_and_advanced_combined_apply(self):
        punct = self._page(PunctuationPage)
        punct.half_widget.set_text(punct.half_widget.get_text() + "\n§: \"§合并\"")
        adv = self._page(AdvancedPage)
        adv.text.set_text(adv.text.get_text() + '\nswitcher/option_list_separator: "|"\n')
        _pump()
        self.assertTrue(self.window.apply_and_deploy())
        self.assertEqual(self.errors, [])
        built = load_effective_default(self.paths)
        self.assertEqual(built["punctuator"]["half_shape"].get("§"), "§合并")
        self.assertEqual(built["switcher"]["option_list_separator"], "|")

    def test_language_switch_from_maintenance(self):
        pref = Path(self.tmp.name) / "language"
        orig_pref = i18n.preference_path
        i18n.preference_path = lambda: pref
        try:
            page = self._page(MaintenancePage)
            page.lang_combo.set_active(1)  # English
            _pump()
            self.assertEqual(i18n.current_language(), i18n.LANG_EN)
            self.assertEqual(self.window.pages[0].title, "General")
            self.assertEqual(self.window.btn_apply.get_label(), "Apply & Deploy")
            self.assertIn("All changes applied", self.window.status_label.get_text())
            self.assertEqual(pref.read_text(encoding="utf-8").strip(), "en_US")
        finally:
            i18n.preference_path = orig_pref
            i18n.set_language(i18n.LANG_ZH)


if __name__ == "__main__":
    unittest.main()
