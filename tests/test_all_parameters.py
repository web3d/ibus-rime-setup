"""全量参数点击/应用回归测试。

在临时用户目录里复制当前配置，通过真实控件交互（点击复选框、改输入框、
切换下拉框、操作对话框按钮等）修改每一个可视化参数，逐页执行「应用并部署」
（真实调用 rime_deployer --build，仅把引擎重载替换为替身），并核对编译产物。

运行：python3 -m unittest -v tests.test_all_parameters
"""

from __future__ import annotations

import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402
import yaml  # noqa: E402

from ibus_rime_setup import bindings, deploy, i18n  # noqa: E402
from ibus_rime_setup.catalog import (  # noqa: E402
    GENERIC_SKIP_SECTIONS, action_types, ascii_switch_keys, save_options, selector_actions,
    switch_key_actions, when_options,
)
from ibus_rime_setup.rimeconfig import (  # noqa: E402
    RimePaths, dig, load_effective_default, load_effective_schema,
)
from ibus_rime_setup.session import Session  # noqa: E402
from ibus_rime_setup.ui import window as window_mod  # noqa: E402
from ibus_rime_setup.ui.common import KeyCaptureDialog, KeyComboButton  # noqa: E402
from ibus_rime_setup.ui.page_advanced import AdvancedPage  # noqa: E402
from ibus_rime_setup.ui.page_appearance import AppearancePage  # noqa: E402
from ibus_rime_setup.ui.page_general import GeneralPage  # noqa: E402
from ibus_rime_setup.ui.page_keys import KeysPage  # noqa: E402
from ibus_rime_setup.ui.page_maintenance import MaintenancePage  # noqa: E402
from ibus_rime_setup.ui.page_punctuation import PunctuationPage  # noqa: E402
from ibus_rime_setup.ui.page_schema_options import SchemaOptionsPage, _flatten_section  # noqa: E402
from ibus_rime_setup.ui.page_schemas import SchemasPage  # noqa: E402
from ibus_rime_setup.ui.window import RimeSetupWindow  # noqa: E402

REAL_USER_DIR = Path.home() / ".config" / "ibus" / "rime"
SHARED_DIR = Path("/usr/share/rime-data")


def _pump() -> None:
    while Gtk.events_pending():
        Gtk.main_iteration_do(False)


def _collect(widget, cls, out=None):
    if out is None:
        out = []
    if isinstance(widget, cls):
        out.append(widget)
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            _collect(child, cls, out)
    return out


def _combo_texts(combo: Gtk.ComboBoxText) -> list[str]:
    model = combo.get_model()
    if model is None:
        return []
    return [row[0] for row in model]


def _append_yaml_line(text: str, line: str) -> str:
    """向高级页的 patch 文本追加一行；正确处理空映射 `{}` 占位。"""
    body = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    if body == ["{}"]:
        header = [ln for ln in text.splitlines() if ln.lstrip().startswith("#") or not ln.strip()]
        while header and not header[-1].strip():
            header.pop()
        return "\n".join(header + [line]) + "\n"
    if not text.endswith("\n"):
        text += "\n"
    return text + line + "\n"


def _safe_str_value(path: str, old: str) -> str:
    """为字符串类型参数挑选安全的新值，避免词典/棱镜引用不存在而让预检失败。"""
    if path.endswith("/dictionary"):
        if path == "custom_phrase/dictionary":
            return "luna_pinyin" if old != "luna_pinyin" else "stroke"
        if old == "luna_pinyin":
            return "terra_pinyin"
        return "luna_pinyin"
    if path == "translator/prism":
        return "luna_pinyin" if old != "luna_pinyin" else "double_pinyin_mspy"
    return old + "x"


def _schedule_dialog(action, delay_ms: int = 100):
    """在模态对话框 dlg.run() 的嵌套主循环里自动操作并确认对话框。"""
    state: dict = {"done": False, "error": None}

    def tick():
        for w in Gtk.Window.list_toplevels():
            if isinstance(w, Gtk.Dialog) and w.get_visible():
                try:
                    action(w)
                except Exception as exc:  # pragma: no cover - surfaced by assertion
                    state["error"] = exc
                    try:
                        w.response(Gtk.ResponseType.CANCEL)
                    except Exception:
                        pass
                state["done"] = True
                return False
        return True

    GLib.timeout_add(delay_ms, tick)
    return state


class FullParametersRegressionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            raise unittest.SkipTest("无图形显示环境")
        if not deploy.rime_deployer_path():
            raise unittest.SkipTest("rime_deployer 不可用")
        Gtk.init([])
        i18n.set_language(i18n.LANG_ZH)

    def setUp(self):
        i18n.set_language(i18n.LANG_ZH)
        self.tmp = tempfile.TemporaryDirectory(prefix="rime-all-params-")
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
        self.reload_calls = 0

        def mock_reload():
            self.reload_calls += 1
            return deploy.CommandResult(True, "mock reload")

        self._orig_reload = deploy.reload_engine
        deploy.reload_engine = mock_reload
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

    def _apply_ok(self):
        ok = self.window.apply_and_deploy()
        self.assertEqual(self.errors, [], f"apply produced errors: {self.errors}")
        self.assertTrue(ok, "apply_and_deploy returned False without dialog error")
        _pump()

    # ------------------------------------------------------------------ 常规

    def test_general_all_controls(self):
        page = self._page(GeneralPage)
        model = self.session.model("default")

        cur_size = int(page.page_size_spin.get_value())
        new_size = cur_size + 1 if cur_size < 20 else cur_size - 1
        page.page_size_spin.set_value(new_size)

        expected_caption = page.caption_entry.get_text() + "X"
        page.caption_entry.set_text(expected_caption)

        # 修改第一条快捷键、添加一条、删除第二条
        rows = page.hotkeys_edit._rows
        first_key = rows[0][1]
        self.assertIsInstance(first_key, KeyComboButton)
        first_key.entry.set_text("Control+F9")
        page.hotkeys_edit._add_button.emit("clicked")
        last_row, last_key = page.hotkeys_edit._rows[-1]
        last_key.entry.set_text("F12")
        # 删除中间一条（原第二条）
        second_row = page.hotkeys_edit._rows[1][0]
        remove_btn = second_row.get_children()[1]
        remove_btn.emit("clicked")
        expected_hotkeys = page.hotkeys_edit.get_values()
        self.assertIn("Control+F9", expected_hotkeys)
        self.assertIn("F12", expected_hotkeys)

        # 记忆选项：切换第一个选项
        known_save_keys = [k for k, _ in save_options()]
        first_save_key = known_save_keys[0]
        cb = page.save_option_checks[first_save_key]
        cb.set_active(not cb.get_active())
        expected_save_options = [k for k in known_save_keys if page.save_option_checks[k].get_active()]

        expected_fold = not page.fold_check.get_active()
        page.fold_check.set_active(expected_fold)
        expected_abbrev = not page.abbrev_check.get_active()
        page.abbrev_check.set_active(expected_abbrev)
        page.separator_entry.set_text("|")

        expected_caps = not page.caps_check.get_active()
        page.caps_check.set_active(expected_caps)

        expected_switch = {}
        for key, (combo, opts) in page.switch_key_combos.items():
            nxt = (combo.get_active() + 1) % len(opts)
            combo.set_active(nxt)
            expected_switch[key] = opts[nxt][0]

        _pump()
        self.assertTrue(model.is_dirty())
        expected_keys = {
            "menu/page_size", "switcher/caption", "switcher/hotkeys",
            "switcher/save_options", "switcher/fold_options",
            "switcher/abbreviate_options", "switcher/option_list_separator",
            "ascii_composer/good_old_caps_lock",
        } | {f"ascii_composer/switch_key/{k}" for k, _ in ascii_switch_keys()}
        self.assertTrue(expected_keys.issubset(set(model.patch.keys())),
                        expected_keys - set(model.patch.keys()))
        self._apply_ok()

        built = load_effective_default(self.paths)
        self.assertEqual(built["menu"]["page_size"], new_size)
        self.assertEqual(built["switcher"]["caption"], expected_caption)
        self.assertEqual(built["switcher"]["hotkeys"], expected_hotkeys)
        self.assertEqual(built["switcher"]["save_options"], expected_save_options)
        self.assertEqual(built["switcher"]["fold_options"], expected_fold)
        self.assertEqual(built["switcher"]["abbreviate_options"], expected_abbrev)
        self.assertEqual(built["switcher"]["option_list_separator"], "|")
        self.assertEqual(built["ascii_composer"]["good_old_caps_lock"], expected_caps)
        for key, value in expected_switch.items():
            self.assertEqual(built["ascii_composer"]["switch_key"][key], value, key)

    # ------------------------------------------------------------------ 外观

    def test_appearance_all_controls(self):
        page = self._page(AppearancePage)
        expected_horizontal = not page.horizontal_check.get_active()
        page.horizontal_check.set_active(expected_horizontal)
        expected_inline = not page.inline_preedit_check.get_active()
        page.inline_preedit_check.set_active(expected_inline)

        preedit_idx = (page.preedit_combo.get_active() + 1) % len(page.preedit_opts)
        page.preedit_combo.set_active(preedit_idx)
        expected_preedit = page.preedit_opts[preedit_idx][0]

        cursor_idx = (page.cursor_combo.get_active() + 1) % len(page.cursor_opts)
        page.cursor_combo.set_active(cursor_idx)
        expected_cursor = page.cursor_opts[cursor_idx][0]

        color_idx = (page.color_combo.get_active() + 1) % len(page.color_opts)
        page.color_combo.set_active(color_idx)
        expected_color = page.color_opts[color_idx][0]

        _pump()
        self._apply_ok()

        data = yaml.safe_load(self.paths.custom_path("ibus_rime").read_text(encoding="utf-8"))
        patch = data["patch"]
        self.assertTrue({
            "style/horizontal", "style/inline_preedit", "style/preedit_style",
            "style/cursor_type", "style/color_scheme",
        }.issubset(set(patch.keys())))
        self.assertEqual(patch["style/horizontal"], expected_horizontal)
        self.assertEqual(patch["style/inline_preedit"], expected_inline)
        self.assertEqual(patch["style/preedit_style"], expected_preedit)
        self.assertEqual(patch["style/cursor_type"], expected_cursor)
        self.assertEqual(patch["style/color_scheme"], expected_color)

        # 重建后的页面应反映刚写入的覆盖值
        page2 = self._page(AppearancePage)
        self.assertEqual(page2.horizontal_check.get_active(), expected_horizontal)
        self.assertEqual(page2.inline_preedit_check.get_active(), expected_inline)
        self.assertEqual(page2.preedit_combo.get_active(), preedit_idx)

    # ------------------------------------------------------------------ 输入方案

    def test_schemas_reorder_buttons(self):
        page = self._page(SchemasPage)
        self.assertGreaterEqual(len(page.ids), 2)
        original = list(page.ids)
        page.treeview.get_selection().select_path(Gtk.TreePath.new_first())
        _pump()
        page._btn_down.emit("clicked")
        _pump()
        self.assertEqual(page.ids[0], original[1])
        self.assertEqual(page.ids[1], original[0])
        # 选中被下移的方案，再上移回去
        idx = page.ids.index(original[0])
        page.treeview.get_selection().select_path(Gtk.TreePath.new_from_indices([idx]))
        _pump()
        page._btn_up.emit("clicked")
        _pump()
        self.assertEqual(page.ids, original)
        self.assertFalse(self.session.model("default").is_dirty())

    def test_schemas_add_remove_and_switch(self):
        page = self._page(SchemasPage)
        initial_ids = list(page.ids)
        added_holder = {}

        def fill_add(dlg):
            trees = _collect(dlg, Gtk.TreeView)
            self.assertEqual(len(trees), 1)
            tree = trees[0]
            tree.get_selection().select_path(Gtk.TreePath.new_first())
            model, treeiter = tree.get_selection().get_selected()
            added_holder["id"] = model[treeiter][1]
            dlg.response(Gtk.ResponseType.OK)

        state = _schedule_dialog(fill_add)
        page._btn_add.emit("clicked")
        _pump()
        self.assertTrue(state["done"])
        self.assertIsNone(state["error"])
        added_id = added_holder["id"]
        self.assertIn(added_id, page.ids)
        self.assertEqual(len(page.ids), len(initial_ids) + 1)

        self._apply_ok()
        built = load_effective_default(self.paths)
        self.assertIn(added_id, [x["schema"] for x in built["schema_list"]])

        page = self._page(SchemasPage)
        idx = page.ids.index(added_id)
        page.treeview.get_selection().select_path(Gtk.TreePath.new_from_indices([idx]))
        _pump()
        page._btn_remove.emit("clicked")
        _pump()
        self.assertNotIn(added_id, page.ids)
        self._apply_ok()
        built = load_effective_default(self.paths)
        self.assertEqual([x["schema"] for x in built["schema_list"]], initial_ids)

        # 设为当前方案（立即切换）：仅模拟 set_active_schema + reload
        page = self._page(SchemasPage)
        page.treeview.get_selection().select_path(Gtk.TreePath.new_first())
        _pump()
        selected = page.selected_id()
        calls = []
        orig_set_active = deploy.set_active_schema
        deploy.set_active_schema = lambda paths, schema_id: (calls.append(schema_id) or
                                                              deploy.CommandResult(True, "mock active"))
        try:
            page._btn_switch.emit("clicked")
            _pump()
        finally:
            deploy.set_active_schema = orig_set_active
        self.assertEqual(calls, [selected])

        # 编辑此方案选项 → 跳到方案选项页并选中该方案
        idx = page.ids.index(initial_ids[-1])
        page.treeview.get_selection().select_path(Gtk.TreePath.new_from_indices([idx]))
        _pump()
        page._btn_options.emit("clicked")
        _pump()
        opts_page = self._page(SchemaOptionsPage)
        self.assertIs(self.window.pages[self.window.notebook.get_current_page()], opts_page)
        self.assertEqual(opts_page.current_schema, initial_ids[-1])

    # ------------------------------------------------------------------ 方案选项

    def test_schema_options_every_schema_every_control(self):
        ids = list(self._page(SchemaOptionsPage).schema_ids)
        self.assertTrue(ids)
        for schema_id in ids:
            page = self._page(SchemaOptionsPage)
            page.select_schema(schema_id)
            _pump()
            self.assertEqual(page.current_schema, schema_id)
            controls = list(page.field_controls)
            self.assertTrue(controls, f"no controls for {schema_id}")
            # 覆盖检查：该方案所有可表单化的叶子字段与开关都应有对应控件
            eff_before = load_effective_schema(self.paths, schema_id)
            expected_paths: set[str] = set()
            for sec_name, sec_val in eff_before.items():
                if sec_name in GENERIC_SKIP_SECTIONS or not isinstance(sec_val, dict):
                    continue
                leaves: list[tuple[str, object]] = []
                _flatten_section(sec_name, sec_val, leaves)
                expected_paths.update(p for p, _v in leaves)
            for i, _sw in enumerate(eff_before.get("switches", []) or []):
                expected_paths.add(f"switches/@{i}/reset")
            actual_paths = {c["path"] for c in controls}
            self.assertEqual(expected_paths - actual_paths, set(),
                             f"{schema_id}: form fields missing controls")
            expected: list[tuple[str, str, object]] = []
            reset_expectations: dict[int, object] = {}

            for ctrl in controls:
                kind = ctrl["kind"]
                path = ctrl["path"]
                widget = ctrl["widget"]
                if kind == "reset":
                    compo, opts = widget, ctrl["options"]
                    cur = compo.get_active()
                    nxt = (cur + 1) % len(opts)
                    if opts[nxt][0] is None and len(opts) > 2:
                        nxt = (nxt + 1) % len(opts)
                    compo.set_active(nxt)
                    idx = int(path.split("/")[1].lstrip("@"))
                    reset_expectations[idx] = opts[nxt][0]
                elif kind == "bool":
                    widget.set_active(not widget.get_active())
                    expected.append((path, "plain", bool(widget.get_active())))
                elif kind == "int":
                    new_val = int(widget.get_value()) + 1
                    widget.set_value(new_val)
                    expected.append((path, "plain", new_val))
                elif kind == "str":
                    new_val = _safe_str_value(path, widget.get_text())
                    widget.set_text(new_val)
                    expected.append((path, "plain", new_val))
                elif kind == "list":
                    text = widget.get_text().rstrip("\n")
                    new_text = (text + "\n" if text else "") + "xform/zz/Z/\n"
                    widget.set_text(new_text)
                    expected.append((path, "plain", [ln for ln in new_text.splitlines() if ln.strip()]))
            _pump()
            self.assertTrue(self.session.model(schema_id).is_dirty(), schema_id)
            self._apply_ok()

            eff = load_effective_schema(self.paths, schema_id)
            for path, _kind, value in expected:
                found, actual = dig(eff, path)
                self.assertTrue(found, f"{schema_id}: missing {path}")
                if isinstance(value, int) and isinstance(actual, str) and actual.lstrip("-").isdigit():
                    actual = int(actual)
                self.assertEqual(actual, value, f"{schema_id}: {path}")
            for idx, value in reset_expectations.items():
                sw = eff["switches"][idx]
                self.assertEqual(sw.get("reset"), value, f"{schema_id}: switches[{idx}].reset ({sw.get('name')})")

    # ------------------------------------------------------------------ 按键

    def test_keys_presets_and_tables(self):
        page = self._page(KeysPage)
        # 切换全部预设
        for name, cb in page.preset_checks.items():
            cb.set_active(not cb.get_active())
        _pump()
        expected_presets = list(page.kb_state.presets)

        # 添加自定义绑定（对话框）
        def fill_custom(dlg):
            key_buttons = _collect(dlg, KeyComboButton)
            self.assertEqual(len(key_buttons), 1)
            key_buttons[0].entry.set_text("Control+Shift+9")
            entries = _collect(dlg, Gtk.Entry)
            value_entries = [e for e in entries if e is not key_buttons[0].entry]
            self.assertEqual(len(value_entries), 1)
            value_entries[0].set_text("Up")
            combos = _collect(dlg, Gtk.ComboBoxText)
            when_texts = [x for _, x in when_options()]
            kind_combo = when_combo = None
            for combo in combos:
                texts = _combo_texts(combo)
                if any(x in texts for x in when_texts):
                    when_combo = combo
                else:
                    kind_combo = combo
            self.assertIsNotNone(kind_combo)
            self.assertIsNotNone(when_combo)
            kind_combo.set_active(0)   # send
            when_combo.set_active(0)   # always
            dlg.response(Gtk.ResponseType.OK)

        state = _schedule_dialog(fill_custom)
        page.btn_custom_add.emit("clicked")
        _pump()
        self.assertTrue(state["done"])
        self.assertIsNone(state["error"])
        self.assertEqual(len(page.kb_state.custom), 1)
        self.assertEqual(page.kb_state.custom[0],
                         {"accept": "Control+Shift+9", "send": "Up", "when": "always"})

        # 编辑自定义绑定：改动作值为 Page_Down
        page.custom_tree.get_selection().select_path(Gtk.TreePath.new_first())
        _pump()

        def edit_custom(dlg):
            key_buttons = _collect(dlg, KeyComboButton)
            entries = _collect(dlg, Gtk.Entry)
            value_entries = [e for e in entries if e is not key_buttons[0].entry]
            value_entries[0].set_text("Page_Down")
            dlg.response(Gtk.ResponseType.OK)

        state = _schedule_dialog(edit_custom)
        page.btn_custom_edit.emit("clicked")
        _pump()
        self.assertTrue(state["done"])
        self.assertIsNone(state["error"])
        self.assertEqual(page.kb_state.custom[0].get("send"), "Page_Down")

        # 添加选择器按键
        def fill_selector(dlg):
            key_buttons = _collect(dlg, KeyComboButton)
            key_buttons[0].entry.set_text("F10")
            dlg.response(Gtk.ResponseType.OK)

        state = _schedule_dialog(fill_selector)
        page.btn_sel_add.emit("clicked")
        _pump()
        self.assertTrue(state["done"])
        self.assertIsNone(state["error"])
        self.assertIn(["F10", "next_candidate"], page.selector_rows)

        # 添加识别器规则
        def fill_pattern(dlg):
            entries = _collect(dlg, Gtk.Entry)
            name_entry = next(e for e in entries if e.get_placeholder_text() and "email" in e.get_placeholder_text())
            pat_entry = next(e for e in entries if e.get_placeholder_text() == "^[A-Za-z]+@.*$")
            name_entry.set_text("testpat")
            pat_entry.set_text("^test$")
            dlg.response(Gtk.ResponseType.OK)

        state = _schedule_dialog(fill_pattern)
        page.btn_pat_add.emit("clicked")
        _pump()
        self.assertTrue(state["done"])
        self.assertIsNone(state["error"])
        self.assertIn(["testpat", "^test$"], page.pattern_rows)

        expected_custom = [dict(b) for b in page.kb_state.custom]
        expected_selector = dict(page.selector_rows)
        expected_patterns = dict(page.pattern_rows)
        _pump()
        self._apply_ok()

        built = load_effective_default(self.paths)
        self.assertEqual(built["key_binder"]["bindings"],
                         bindings.expand_presets(self.paths, expected_presets) + expected_custom)
        self.assertEqual(built["selector"]["bindings"], expected_selector)
        self.assertEqual(built["recognizer"]["patterns"], expected_patterns)

        # 再删除新增的项并应用
        page = self._page(KeysPage)
        # 自定义绑定只有一条，选中后删除
        page.custom_tree.get_selection().select_path(Gtk.TreePath.new_first())
        _pump()
        page.btn_custom_remove.emit("clicked")
        _pump()
        self.assertEqual(page.kb_state.custom, [])

        sel_index = [k for k, _v in page.selector_rows].index("F10")
        page.selector_tree.get_selection().select_path(Gtk.TreePath.new_from_indices([sel_index]))
        _pump()
        page.btn_sel_remove.emit("clicked")
        _pump()
        self.assertNotIn("F10", dict(page.selector_rows))

        pat_names = [n for n, _p in page.pattern_rows]
        pat_index = pat_names.index("testpat")
        page.pattern_tree.get_selection().select_path(Gtk.TreePath.new_from_indices([pat_index]))
        _pump()
        page.btn_pat_remove.emit("clicked")
        _pump()
        self.assertNotIn("testpat", dict(page.pattern_rows))

        self._apply_ok()
        built = load_effective_default(self.paths)
        self.assertNotIn("F10", built["selector"]["bindings"])
        self.assertNotIn("testpat", built["recognizer"]["patterns"])

    # ------------------------------------------------------------------ 标点

    def test_punctuation_both_maps(self):
        page = self._page(PunctuationPage)
        page.full_widget.set_text(page.full_widget.get_text() + '\n§: "§全角"')
        page.half_widget.set_text(page.half_widget.get_text() + '\n±: ["±一", "±二"]')
        _pump()
        self._apply_ok()
        built = load_effective_default(self.paths)
        self.assertEqual(built["punctuator"]["full_shape"].get("§"), "§全角")
        self.assertEqual(built["punctuator"]["half_shape"].get("±"), ["±一", "±二"])

    # ------------------------------------------------------------------ 高级

    def test_advanced_each_file(self):
        page = self._page(AdvancedPage)
        names = [n for n, _disp in page.file_names]
        self.assertIn("default", names)
        self.assertIn("ibus_rime", names)

        # 编辑 default
        page.text.set_text(_append_yaml_line(page.text.get_text(), 'switcher/option_list_separator: "|"'))
        _pump()
        self._apply_ok()
        built = load_effective_default(self.paths)
        self.assertEqual(built["switcher"]["option_list_separator"], "|")

        # 切换到 ibus_rime 编辑外观
        page = self._page(AdvancedPage)
        idx = [n for n, _d in page.file_names].index("ibus_rime")
        page.combo.set_active(idx)
        _pump()
        self.assertEqual(page.current_name, "ibus_rime")
        page.text.set_text(_append_yaml_line(page.text.get_text(), "style/horizontal: false"))
        _pump()
        self._apply_ok()
        data = yaml.safe_load(self.paths.custom_path("ibus_rime").read_text(encoding="utf-8"))
        self.assertIs(data["patch"]["style/horizontal"], False)

        # schema 文件
        page = self._page(AdvancedPage)
        names = [n for n, _d in page.file_names]
        schema_names = [n for n in names if n not in ("default", "ibus_rime")]
        if schema_names:
            target = schema_names[0]
            page.combo.set_active(names.index(target))
            _pump()
            self.assertEqual(page.current_name, target)
            page.text.set_text(_append_yaml_line(page.text.get_text(), "menu/page_size: 8"))
            _pump()
            self._apply_ok()
            eff = load_effective_schema(self.paths, target)
            self.assertEqual(eff["menu"]["page_size"], 8)

    # ------------------------------------------------------------------ 维护

    def test_maintenance_buttons(self):
        page = self._page(MaintenancePage)
        calls = {"sync": 0, "reload": 0, "ibus": 0, "uri": []}
        orig_sync = deploy.run_sync
        orig_restart = deploy.restart_ibus
        orig_show_uri = Gtk.show_uri_on_window
        deploy.run_sync = lambda paths: (calls.__setitem__("sync", calls["sync"] + 1) or
                                         deploy.CommandResult(True, "mock sync"))
        deploy.restart_ibus = lambda: (calls.__setitem__("ibus", calls["ibus"] + 1) or
                                       deploy.CommandResult(True, "mock ibus"))
        deploy.reload_engine = lambda: (calls.__setitem__("reload", calls["reload"] + 1) or
                                        deploy.CommandResult(True, "mock reload"))
        try:
            page.action_buttons["deploy"].emit("clicked")
            _pump()
            page.action_buttons["sync"].emit("clicked")
            _pump()
            page.action_buttons["reload"].emit("clicked")
            _pump()
            page.action_buttons["restart_ibus"].emit("clicked")
            _pump()
            Gtk.show_uri_on_window = lambda window, uri, t: (calls["uri"].append(uri) or True)
            try:
                page.action_buttons["open_dir"].emit("clicked")
            finally:
                Gtk.show_uri_on_window = orig_show_uri
        finally:
            deploy.run_sync = orig_sync
            deploy.restart_ibus = orig_restart
            deploy.reload_engine = self._orig_reload
        self.assertEqual(self.errors, [])
        self.assertEqual(calls["sync"], 1)
        self.assertEqual(calls["reload"], 1)
        self.assertEqual(calls["ibus"], 1)
        self.assertEqual(calls["uri"], [self.paths.user_dir.as_uri()])
        self.assertGreater(len(page.log_view.get_text()), 0)

    # ------------------------------------------------------------------ 按键捕获辅助

    def test_key_capture_mapping(self):
        dlg = KeyCaptureDialog(None)
        try:
            class Ev:
                def __init__(self, keyval, state):
                    self.keyval = keyval
                    self.state = state

            dlg._on_key(None, Ev(Gdk.KEY_grave, Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK))
            self.assertEqual(dlg.result, "Control+Shift+grave")
            dlg._on_key(None, Ev(Gdk.KEY_a, Gdk.ModifierType.CONTROL_MASK))
            self.assertEqual(dlg.result, "Control+a")
            dlg._on_key(None, Ev(Gdk.KEY_F4, 0))
            self.assertEqual(dlg.result, "F4")
        finally:
            dlg.destroy()


if __name__ == "__main__":
    unittest.main()
