import sys
import unittest

from ibus_rime_setup import __version__ as _version  # noqa: F401
from ibus_rime_setup import bindings, deploy
from ibus_rime_setup.rimeconfig import CustomFile, RimePaths, dig, load_effective_default, load_effective_schema, load_effective_style
from ibus_rime_setup.session import Session

import shutil
import tempfile
from pathlib import Path


class CustomFileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_set_get_restore_and_header(self):
        p = self.dir / "default.custom.yaml"
        p.write_text("# 注释第一行\n# 注释第二行\npatch:\n  schema_list:\n    - schema: luna_pinyin\n  menu/page_size: 7\n", encoding="utf-8")
        cf = CustomFile(p)
        self.assertEqual(cf.get("menu/page_size"), (True, 7))
        self.assertEqual(cf.get("schema_list"), (True, [{"schema": "luna_pinyin"}]))
        self.assertFalse(cf.is_dirty())
        cf.set("menu/page_size", 9)
        self.assertTrue(cf.is_dirty())
        cf.set("switcher/hotkeys", ["Control+grave", "F4"])
        self.assertEqual(cf.get("switcher/hotkeys"), (True, ["Control+grave", "F4"]))
        # 恢复原始覆盖
        cf.restore_key("menu/page_size")
        self.assertEqual(cf.get("menu/page_size"), (True, 7))
        cf.restore_key("switcher/hotkeys")
        self.assertEqual(cf.get("switcher/hotkeys")[0], False)
        self.assertFalse(cf.is_dirty())
        cf.set("ibus_rime/foo", "bar")
        cf.write()
        text = p.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# 注释第一行\n# 注释第二行"))
        self.assertIn("ibus_rime/foo: bar", text)

    def test_nested_original_then_slash_set(self):
        p = self.dir / "luna_pinyin.custom.yaml"
        p.write_text("patch:\n  grammar:\n    language: a\n    retries: 3\n", encoding="utf-8")
        cf = CustomFile(p)
        self.assertEqual(cf.get("grammar/language"), (True, "a"))
        cf.set("grammar/language", "b")
        found, val = cf.get("grammar/language")
        self.assertEqual((found, val), (True, "b"))
        # retries 仍保留
        self.assertEqual(dig(cf.patch, "grammar/retries"), (True, 3))
        cf.restore_key("grammar/language")
        self.assertEqual(cf.get("grammar/language"), (True, "a"))
        self.assertFalse(cf.is_dirty())


class DeployIntegrationTest(unittest.TestCase):
    """用 rime_deployer 在临时目录验证 patch 语义（不触碰真实用户目录）。"""

    @classmethod
    def setUpClass(cls):
        if not deploy.rime_deployer_path():
            raise unittest.SkipTest("rime_deployer 不可用")
        cls.shared = Path("/usr/share/rime-data")
        if not (cls.shared / "default.yaml").exists():
            raise unittest.SkipTest("缺少共享 rime-data")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.paths = RimePaths(user_dir=Path(self.tmp.name), shared_dir=self.shared)
        self.session = Session(self.paths)

    def tearDown(self):
        self.tmp.cleanup()

    def _deploy(self):
        self.session.write_dirty()
        res = deploy.run_deploy(self.paths)
        self.assertTrue(res.ok, res.output)
        return res

    def test_global_and_schema_patches(self):
        m = self.session.model("default")
        m.set("schema_list", [{"schema": "luna_pinyin"}, {"schema": "double_pinyin_mspy"}])
        m.set("menu/page_size", 8)
        m.set("switcher/caption", "〔切换〕")
        m.set("switcher/hotkeys", ["Control+grave", "F4"])
        m.set("switcher/save_options", ["full_shape", "ascii_punct"])
        m.set("switcher/fold_options", False)
        m.set("switcher/abbreviate_options", True)
        m.set("switcher/option_list_separator", "|")
        m.set("ascii_composer/good_old_caps_lock", False)
        for key in ("Shift_L", "Shift_R", "Control_L", "Control_R", "Caps_Lock", "Eisu_toggle"):
            m.set(f"ascii_composer/switch_key/{key}", "noop")
        m.set("selector/bindings", {"Tab": "next_candidate", "ISO_Left_Tab": "previous_candidate"})
        m.set("recognizer/patterns/email", "^[A-Za-z]+@.*$")
        m.set("punctuator/half_shape", {",": {"commit": "，"}, ".": {"commit": "。"}, "!": {"commit": "！"}})

        sm = self.session.model("luna_pinyin")
        sm.set("switches/@2/reset", 1)
        sm.set("translator/enable_user_dict", False)
        sm.set("grammar/language", "wanxiang-lts-zh-hans")
        sm.set("grammar/collocation_penalty", -14)
        sm.set("speller/delimiter", " '")

        pre = self.session.preflight()
        self.assertTrue(pre.ok, pre.output)
        self._deploy()

        built = load_effective_default(self.paths)
        self.assertEqual(built["menu"]["page_size"], 8)
        self.assertEqual(built["schema_list"], [{"schema": "luna_pinyin"}, {"schema": "double_pinyin_mspy"}])
        self.assertEqual(built["switcher"]["caption"], "〔切换〕")
        self.assertEqual(built["switcher"]["hotkeys"], ["Control+grave", "F4"])
        self.assertEqual(built["switcher"]["save_options"], ["full_shape", "ascii_punct"])
        self.assertFalse(built["switcher"]["fold_options"])
        self.assertEqual(built["switcher"]["option_list_separator"], "|")
        self.assertFalse(built["ascii_composer"]["good_old_caps_lock"])
        self.assertEqual(built["ascii_composer"]["switch_key"]["Shift_L"], "noop")
        self.assertEqual(built["selector"]["bindings"], {"Tab": "next_candidate", "ISO_Left_Tab": "previous_candidate"})
        self.assertEqual(built["recognizer"]["patterns"]["email"], "^[A-Za-z]+@.*$")
        self.assertEqual(built["punctuator"]["half_shape"][","], {"commit": "，"})

        sch = load_effective_schema(self.paths, "luna_pinyin")
        self.assertEqual(sch["switches"][2]["reset"], 1)
        self.assertFalse(sch["translator"]["enable_user_dict"])
        self.assertEqual(sch["grammar"]["language"], "wanxiang-lts-zh-hans")
        self.assertEqual(int(sch["grammar"]["collocation_penalty"]), -14)
        self.assertEqual(sch["speller"]["delimiter"], " '")

    def test_style_patch_and_nested_mix(self):
        # ibus_rime 的 build/ibus_rime.yaml 由 ibus-rime 引擎启动时编译（rime_deployer 不负责）；
        # 这里验证我们写入的 custom 文件格式正确、预检通过即可。
        import yaml as _yaml
        style = self.session.model("ibus_rime")
        style.set("style/horizontal", False)
        style.set("style/inline_preedit", False)
        style.set("style/preedit_style", "composition")
        style.set("style/cursor_type", "insert")
        style.set("style/color_scheme", "aqua")
        self.assertTrue(self.session.preflight().ok)
        style.write()
        data = _yaml.safe_load(self.paths.custom_path("ibus_rime").read_text(encoding="utf-8"))
        self.assertEqual(data["patch"]["style/horizontal"], False)
        self.assertEqual(data["patch"]["style/inline_preedit"], False)
        self.assertEqual(data["patch"]["style/preedit_style"], "composition")
        self.assertEqual(data["patch"]["style/cursor_type"], "insert")
        self.assertEqual(data["patch"]["style/color_scheme"], "aqua")

        # 嵌套原始 patch + 斜杠路径更新混合
        p = self.paths.custom_path("luna_pinyin")
        p.write_text("patch:\n  grammar:\n    language: a\n    rear_penalty: -18\n", encoding="utf-8")
        m = CustomFile(p)
        m.set("grammar/language", "b")
        m.write()
        self.assertTrue(self.session.preflight().ok)
        self._deploy()
        sch = load_effective_schema(self.paths, "luna_pinyin")
        self.assertEqual(sch["grammar"]["language"], "b")
        self.assertEqual(int(sch["grammar"]["rear_penalty"]), -18)

    def test_keybindings_roundtrip(self):
        m = self.session.model("default")
        state = bindings.read_keybindings_state(self.paths, m)
        self.assertIn("emacs_editing", state.presets)
        self.assertIn("numbered_mode_switch", state.presets)
        new_presets = ["emacs_editing", "paging_with_minus_equal"]
        custom = [{"accept": "Control+Shift+9", "toggle": "ascii_mode", "when": "always"}]
        bindings.write_keybindings_state(self.paths, m, new_presets, custom, state)
        self.assertTrue(self.session.preflight().ok)
        self._deploy()
        built = load_effective_default(self.paths)
        lst = built["key_binder"]["bindings"]
        expected = bindings.expand_presets(self.paths, new_presets) + custom
        self.assertEqual(lst, expected)
        # 再读回状态一致
        state2 = bindings.read_keybindings_state(self.paths, m)
        self.assertEqual(state2.presets, new_presets)
        self.assertEqual(state2.custom, custom)


class ReloadEngineTest(unittest.TestCase):
    def test_ibus_cli_returns_1_but_engine_respawns(self):
        """ibus engine rime 在引擎已激活时返回 1，但会重新拉起已结束的引擎进程。"""
        from unittest import mock
        pids_state = {"pids": [1111]}
        run_calls = []

        def fake_kill(pid, sig):
            pids_state["pids"] = [p for p in pids_state["pids"] if p != pid]

        def fake_run(cmd, **kwargs):
            run_calls.append(cmd)
            if cmd[-1] == "rime":
                pids_state["pids"] = [2222]
            return deploy.CommandResult(False, "", 1)

        with mock.patch.object(deploy.shutil, "which", return_value="/usr/bin/ibus"), \
             mock.patch.object(deploy, "ibus_current_engine", return_value="rime"), \
             mock.patch.object(deploy, "rime_engine_pids", side_effect=lambda: list(pids_state["pids"])), \
             mock.patch.object(deploy, "_run", side_effect=fake_run), \
             mock.patch.object(deploy.os, "kill", side_effect=fake_kill):
            res = deploy.reload_engine()
        self.assertTrue(res.ok, res.output)
        self.assertIn("重新加载", res.output)
        self.assertEqual(run_calls[-1][-1], "rime")

    def test_no_engine_process_reports_failure(self):
        from unittest import mock
        counter = {"t": 0}

        def fake_time():
            counter["t"] += 1
            return float(counter["t"])

        with mock.patch.object(deploy.shutil, "which", return_value="/usr/bin/ibus"), \
             mock.patch.object(deploy, "ibus_current_engine", return_value="rime"), \
             mock.patch.object(deploy, "rime_engine_pids", return_value=[]), \
             mock.patch.object(deploy, "_run", return_value=deploy.CommandResult(False, "", 1)), \
             mock.patch.object(deploy.time, "time", side_effect=fake_time), \
             mock.patch.object(deploy.time, "sleep"):
            res = deploy.reload_engine()
        self.assertFalse(res.ok)
        self.assertIn("exit=1", res.output)


class I18nTest(unittest.TestCase):
    def test_translation_key_parity(self):
        from ibus_rime_setup import i18n
        self.assertEqual(set(i18n._ZH), set(i18n._EN))
        for key, value in i18n._ZH.items():
            self.assertTrue(value.strip(), f"empty zh translation: {key}")
            self.assertTrue(i18n._EN[key].strip(), f"empty en translation: {key}")

    def test_normalize_and_resolve(self):
        import os
        from unittest import mock
        from ibus_rime_setup import i18n
        self.assertEqual(i18n.normalize_language("zh_CN.UTF-8"), i18n.LANG_ZH)
        self.assertEqual(i18n.normalize_language("en-US"), i18n.LANG_EN)
        self.assertIsNone(i18n.normalize_language("C.UTF-8"))
        with mock.patch.object(i18n, "load_saved_language", return_value=None), \
             mock.patch.dict(os.environ, {"LC_ALL": "", "LC_MESSAGES": "", "LANG": "C.UTF-8"}, clear=False):
            os.environ.pop("IBUS_RIME_SETUP_LANG", None)
            self.assertEqual(i18n.resolve_language(), i18n.LANG_ZH)
        with mock.patch.object(i18n, "load_saved_language", return_value=None), \
             mock.patch.dict(os.environ, {"LANG": "en_US.UTF-8"}, clear=False):
            os.environ.pop("IBUS_RIME_SETUP_LANG", None)
            self.assertEqual(i18n.resolve_language(), i18n.LANG_EN)
        with mock.patch.object(i18n, "load_saved_language", return_value=i18n.LANG_EN), \
             mock.patch.dict(os.environ, {"LANG": "zh_CN.UTF-8"}, clear=False):
            os.environ.pop("IBUS_RIME_SETUP_LANG", None)
            self.assertEqual(i18n.resolve_language(), i18n.LANG_EN)
            self.assertEqual(i18n.resolve_language("zh"), i18n.LANG_ZH)

    def test_zh_labels_have_no_latin_letters(self):
        import re
        from ibus_rime_setup import i18n
        from ibus_rime_setup import catalog
        i18n.set_language(i18n.LANG_ZH)
        try:
            groups = [
                catalog.preedit_styles(), catalog.cursor_types(), catalog.color_schemes(),
                catalog.switch_key_actions(), catalog.ascii_switch_keys(),
                catalog.save_options(), catalog.when_options(), catalog.action_types(),
                catalog.selector_actions(),
            ]
            labels = [label for group in groups for _v, label in group]
            labels.extend(v for v in catalog._SWITCH_NAME_ZH.values())
            labels.extend(v for v in catalog._SECTION_LABELS_ZH.values())
            labels.extend(label for label, _tip in catalog._FIELD_LABELS_ZH.values())
            for label in labels:
                self.assertIsNone(re.search(r"[A-Za-z]", label), f"Chinese label contains Latin letters: {label!r}")
            self.assertEqual(i18n.t("window.status_clean"), "所有更改已应用")
        finally:
            i18n.set_language(i18n.LANG_ZH)


if __name__ == "__main__":
    sys.exit(unittest.main())
