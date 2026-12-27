"""轻量界面翻译：支持中文（zh_CN）与英文（en_US）。

语言选择优先级：显式 set_language / --lang > 环境变量 IBUS_RIME_SETUP_LANG
> 保存的偏好 ~/.config/ibus-rime-setup/language > 系统 locale（zh*→中文，en*→英文，
无法判断时默认中文）。
"""

from __future__ import annotations

import os
from pathlib import Path

LANG_ZH = "zh_CN"
LANG_EN = "en_US"
SUPPORTED = (LANG_ZH, LANG_EN)
DEFAULT_LANG = LANG_ZH

_current = DEFAULT_LANG

_ZH: dict[str, str] = {
    # common
    "common.ok": "确定",
    "common.cancel": "取消",
    "common.add": "添加",
    "common.remove": "移除",
    "common.close": "关闭",
    "common.capture_key_title": "捕获按键",
    "common.capture_key_label": "请按下要设置的按键组合…（Esc 取消）",
    "common.capture_key_tooltip": "捕获按键组合",
    # window
    "app.title": "Rime 输入法设置",
    "window.status_dirty": "有 {count} 处修改尚未应用",
    "window.status_clean": "所有更改已应用",
    "btn.discard": "放弃更改",
    "btn.apply": "应用并部署",
    "btn.close": "关闭",
    "dialog.discard.title": "放弃修改",
    "dialog.discard.text": "确定放弃所有尚未应用的修改吗？",
    "notify.discarded": "已放弃未应用的修改",
    "notify.applied": "已应用并部署",
    "notify.validation_failed": "校验失败，请检查输入",
    "notify.apply_failed": "应用失败，详情见提示",
    "notify.switched": "已切换到方案 {schema}",
    "notify.switch_failed": "切换方案失败",
    "dialog.apply_error.title": "无法应用配置",
    "dialog.apply_failed.title": "应用失败",
    "dialog.reload_warning.title": "已部署，但重载引擎失败",
    "dialog.reload_warning.text": "配置已写入并部署成功；Rime 引擎未能自动重载，可在“维护”页重试“重新启动 Rime 引擎”或“重启 IBus”。",
    "dialog.unsaved.title": "未应用的修改",
    "dialog.unsaved.label": "有尚未应用的修改，是否在关闭前应用并部署？",
    "dialog.unsaved.discard": "放弃并关闭",
    "dialog.unsaved.apply": "应用并关闭",
    "dialog.switch_failed.title": "切换方案失败",
    "dialog.reload_failed.title": "重载 Rime 引擎失败",
    "msg.no_changes": "没有需要应用的修改",
    # pages
    "page.general": "常规",
    "page.appearance": "外观",
    "page.schemas": "输入方案",
    "page.schema_options": "方案选项",
    "page.keys": "按键",
    "page.punctuation": "标点",
    "page.advanced": "高级",
    "page.maintenance": "维护",
    # general
    "general.sec_basic": "候选与方案选单",
    "general.page_size": "每页候选词数",
    "general.page_size_tip": "每页显示的候选词数量，一般 5~10",
    "general.caption": "方案选单标题",
    "general.caption_tip": "呼出方案选单时显示的标题",
    "general.hotkeys": "方案选单快捷键",
    "general.hotkeys_tip": "可添加多个快捷键；点击“…”捕获按键",
    "general.add_hotkey": "添加快捷键",
    "general.save_options": "方案选单记忆的选项",
    "general.save_options_tip": "在方案选单中为哪些开关保存当前状态",
    "general.fold_options": "折叠显示相同选项",
    "general.abbreviate_options": "方案选单中简写选项名",
    "general.separator": "选项分隔符",
    "general.sec_ascii": "中英文切换与大小写",
    "general.caps_lock": "大写锁定键作为切换键（旧式行为）",
    "general.hint": "这些设置保存到全局自定义配置，点击下方“应用并部署”后生效。",
    # appearance
    "appearance.sec": "候选框与预编辑",
    "appearance.horizontal": "候选词横排显示",
    "appearance.horizontal_tip": "开启后候选词横向排列，关闭则纵向排列",
    "appearance.inline_preedit": "在输入框中内嵌预编辑",
    "appearance.inline_preedit_tip": "预编辑文本显示在应用程序输入框内",
    "appearance.preedit_style": "内嵌预编辑显示内容",
    "appearance.preedit_style_tip": "显示输入编码，或显示转换后的结果预览",
    "appearance.cursor_type": "内嵌光标位置",
    "appearance.cursor_type_tip": "选中待转换文字，或把光标放在插入点",
    "appearance.color_scheme": "内嵌文字高亮配色",
    "appearance.color_scheme_tip": "为需要关注的预编辑文字使用内置配色",
    "appearance.hint": "外观设置由 Rime 引擎在启动时读取，保存并部署后会自动重启引擎使其生效。",
    # schemas
    "schemas.col_name": "方案名称",
    "schemas.col_id": "方案标识",
    "schemas.add": "添加…",
    "schemas.remove": "移除",
    "schemas.up": "上移",
    "schemas.down": "下移",
    "schemas.set_active": "设为当前方案（立即切换）",
    "schemas.edit_options": "编辑此方案选项…",
    "schemas.hint": "列表第一项即部署后的默认方案；切换方案时可使用方案选单快捷键（如 F4）。",
    "schemas.desc_format": "{desc}",
    "schemas.add_dialog.title": "添加输入方案",
    "schemas.no_available.title": "没有可添加的方案",
    "schemas.no_available.text": "所有已发现的方案都已在列表中。",
    "schemas.remove_last.title": "无法移除",
    "schemas.remove_last.text": "至少需要保留一个输入方案。",
    # schema options
    "schema_options.editing": "编辑方案：",
    "schema_options.hint": "方案级选项保存到当前方案的自定义配置；此处列出可表单化的字段（开关默认值、翻译器、语法模型、拼写器、反查等），其余高级项可在“高级”页编辑。",
    "schema_options.current": "当前编辑：{name}",
    "schema_options.switches_title": "方案开关默认状态",
    "schema_options.switches_tip": "方案开关的初始状态（例如通过候选按键切换中英文）",
    "schema_options.unset": "未指定（沿用方案默认）",
    "schema_options.state_format": "{index}：{state}",
    "schema_options.not_found": "未找到该方案的生效配置；请先完成一次部署。",
    "schema_options.combo_label": "{name}",
    # keys
    "keys.presets_title": "按键绑定预设",
    "keys.presets_label": "启用的预设",
    "keys.presets_tip": "修改按键设置后，保存时会把当前启用的预设展开为完整绑定列表写入全局配置",
    "keys.custom_title": "自定义按键绑定（追加在预设之后）",
    "keys.col_accept": "接受键",
    "keys.col_action": "动作",
    "keys.col_when": "生效条件",
    "keys.col_key": "按键",
    "keys.col_pattern_name": "名称",
    "keys.col_pattern": "正则表达式",
    "keys.add": "添加…",
    "keys.edit": "编辑…",
    "keys.remove": "移除",
    "keys.selector_title": "候选选择器按键",
    "keys.recognizer_title": "识别器规则",
    "keys.recognizer_hint": "输入匹配这些规则的内容时不会被当作编码（如邮箱、网址、大写串）。",
    "keys.custom_dialog.title": "自定义按键绑定",
    "keys.accept_label": "接受键",
    "keys.action_type": "动作类型",
    "keys.action_value": "动作值",
    "keys.value_placeholder": "如 Up、Page_Down、.next、ascii_mode",
    "keys.when_label": "生效条件",
    "keys.error_incomplete.title": "输入不完整",
    "keys.error_incomplete.text": "接受键和动作值都不能为空。",
    "keys.selector_dialog.title": "选择器按键",
    "keys.selector_key": "按键",
    "keys.selector_action": "动作",
    "keys.selector_error.text": "按键不能为空。",
    "keys.pattern_dialog.title": "识别器规则",
    "keys.pattern_name": "规则名称",
    "keys.pattern_regex": "正则表达式",
    "keys.pattern_name_placeholder": "如 email、uppercase、url",
    "keys.pattern_error.text": "规则名称和正则表达式都不能为空。",
    "keys.action.send": "发送 {value}",
    "keys.action.select": "选择 {value}",
    "keys.action.toggle": "切换 {value}",
    "keys.select.next": "下一项",
    "keys.select.prior": "上一项",
    "keys.select.previous": "上一项",
    # punctuation
    "punct.note": "每行一条「按键: 输出」，输出写法示例：\n  ,: {commit: \"，\"}        直接上屏\n  ?: [\"？\", \"?\"]          多个候选循环\n  '\"': {pair: [\"“\", \"”\"]}   成对符号\n修改后保存为全角与半角标点映射的完整替换。",
    "punct.full_title": "全角模式标点",
    "punct.half_title": "半角模式标点",
    # advanced
    "advanced.file_label": "编辑文件：",
    "advanced.caption": "正在编辑 {file} 的自定义配置内容（YAML 映射）。可直接编辑任意配置键；键名支持斜杠路径（如 menu/page_size）。应用时按差异合并，只影响你在此改动或删除的键，不会覆盖其他页面对同一文件的修改。",
    "advanced.reload": "从当前配置重新载入文本",
    "advanced.error_parse": "{file} 的 YAML 解析失败：{error}",
    "advanced.error_mapping": "配置内容必须是 YAML 映射（键: 值）",
    "advanced.switch_error.title": "无法切换文件",
    "advanced.header_comment": "# {file} 的自定义配置内容（YAML 映射）。\n# 可直接编辑任意配置键；键名支持斜杠路径，如 menu/page_size。\n",
    # maintenance
    "maint.sec_paths": "目录与组件",
    "maint.sec_language": "界面语言",
    "maint.language_label": "语言",
    "maint.language_pending": "请先应用或放弃未保存的修改，再切换界面语言。",
    "maint.user_dir": "用户配置目录",
    "maint.shared_dir": "共享数据目录",
    "maint.build_dir": "构建输出目录",
    "maint.engine_version": "Rime 引擎版本",
    "maint.librime_version": "Rime 核心库版本",
    "maint.deployer": "部署工具",
    "maint.dict_manager": "词库管理工具",
    "maint.unknown": "未知",
    "maint.not_found": "未找到",
    "maint.sec_actions": "维护操作",
    "maint.operations": "操作",
    "maint.btn_apply": "应用并部署（保存上方修改）",
    "maint.btn_deploy": "重新部署当前磁盘配置",
    "maint.btn_sync": "同步用户词库",
    "maint.btn_reload": "重新启动 Rime 引擎",
    "maint.btn_restart_ibus": "重启 IBus",
    "maint.btn_open_dir": "打开用户配置目录",
    "maint.sec_log": "输出日志",
    "maint.about": "ibus-rime-setup {version} —— 参照 IBus 设置面板为 ibus-rime 提供的图形化配置面板。\n配置写入 ~/.config/ibus/rime/*.custom.yaml，经部署工具编译后由 Rime 引擎加载。",
    "maint.log_deploy_ok": "部署成功：{output}",
    "maint.log_deploy_fail": "部署失败：{output}",
    "maint.log_sync_ok": "同步成功：{output}",
    "maint.log_sync_fail": "同步失败：{output}",
    "maint.log_reload_ok": "重载引擎成功：{output}",
    "maint.log_reload_fail": "重载引擎失败：{output}",
    "maint.log_ibus_ok": "重启 IBus 成功：{output}",
    "maint.log_ibus_fail": "重启 IBus 失败：{output}",
    "maint.log_open_failed": "无法打开目录：未找到 xdg-open",
    # core operations
    "deploy.missing_exe": "找不到可执行文件：{filename}",
    "deploy.timeout": "命令超时：{cmd}",
    "deploy.exec_failed": "执行失败：{error}",
    "deploy.not_found_deployer": "未找到 rime_deployer，请安装 librime-bin",
    "deploy.not_found_dict_manager": "未找到 rime_dict_manager，请安装 librime-bin",
    "deploy.shared_missing": "共享数据目录不存在：{path}",
    "deploy.user_missing": "用户配置目录不存在：{path}",
    "deploy.pending_outside": "待写入文件不在用户目录内：{path}",
    "deploy.deploy_done": "部署完成",
    "deploy.sync_done": "同步完成",
    "deploy.active_set": "已切换到方案 {schema}",
    "deploy.preflight_done": "预检通过",
    "deploy.no_ibus": "未找到 ibus 命令，无法重新激活 Rime 引擎",
    "deploy.no_ibus_plain": "未找到 ibus 命令",
    "deploy.kill_failed": "无法结束引擎进程 {pid}",
    "deploy.reactivate_failed": "重新激活 Rime 引擎失败：{output}",
    "deploy.no_engine_pid": "重新激活 Rime 引擎后未检测到引擎进程",
    "deploy.engine_reloaded": "Rime 引擎已重新加载",
    "deploy.engine_cleaned": "已清理旧的 Rime 引擎进程，下次切换到 Rime 时生效",
    "deploy.ibus_restarted": "IBus 已重启",
    "session.preflight_failed": "配置预检失败，未写入任何文件。{output}",
    "session.preflight": "预检：{output}",
    "session.written": "已写入：{files}",
    "session.no_changes": "无变更",
    "session.deploy_failed": "部署失败：{output}",
    "session.deploy": "部署：{output}",
    "session.reload": "重载引擎：{output}",
}

_EN: dict[str, str] = {
    # common
    "common.ok": "OK",
    "common.cancel": "Cancel",
    "common.add": "Add",
    "common.remove": "Remove",
    "common.close": "Close",
    "common.capture_key_title": "Capture Key",
    "common.capture_key_label": "Press the key combination to assign… (Esc to cancel)",
    "common.capture_key_tooltip": "Capture key combination",
    # window
    "app.title": "Rime Preferences",
    "window.status_dirty": "{count} change(s) not applied yet",
    "window.status_clean": "All changes applied",
    "btn.discard": "Discard Changes",
    "btn.apply": "Apply & Deploy",
    "btn.close": "Close",
    "dialog.discard.title": "Discard Changes",
    "dialog.discard.text": "Discard all unapplied changes?",
    "notify.discarded": "Unapplied changes discarded",
    "notify.applied": "Applied and deployed",
    "notify.validation_failed": "Validation failed; please check your input",
    "notify.apply_failed": "Apply failed; see details",
    "notify.switched": "Switched to schema {schema}",
    "notify.switch_failed": "Failed to switch schema",
    "dialog.apply_error.title": "Cannot Apply Configuration",
    "dialog.apply_failed.title": "Apply Failed",
    "dialog.reload_warning.title": "Deployed, but Engine Reload Failed",
    "dialog.reload_warning.text": "The config was written and deployed successfully, but the Rime engine could not reload automatically. Retry “Restart Rime Engine” or “Restart IBus” on the Maintenance page.",
    "dialog.unsaved.title": "Unapplied Changes",
    "dialog.unsaved.label": "There are unapplied changes. Apply and deploy before closing?",
    "dialog.unsaved.discard": "Discard and Close",
    "dialog.unsaved.apply": "Apply and Close",
    "dialog.switch_failed.title": "Switch Schema Failed",
    "dialog.reload_failed.title": "Failed to Reload Rime Engine",
    "msg.no_changes": "No changes to apply",
    # pages
    "page.general": "General",
    "page.appearance": "Appearance",
    "page.schemas": "Input Schemas",
    "page.schema_options": "Schema Options",
    "page.keys": "Keys",
    "page.punctuation": "Punctuation",
    "page.advanced": "Advanced",
    "page.maintenance": "Maintenance",
    # general
    "general.sec_basic": "Candidates & Schema Menu",
    "general.page_size": "Candidates per page",
    "general.page_size_tip": "Number of candidates per page, typically 5–10",
    "general.caption": "Schema menu caption",
    "general.caption_tip": "Caption shown when opening the schema menu",
    "general.hotkeys": "Schema menu hotkeys",
    "general.hotkeys_tip": "Multiple hotkeys allowed; click “…” to capture a key",
    "general.add_hotkey": "Add hotkey",
    "general.save_options": "Options remembered by the menu",
    "general.save_options_tip": "Switches whose state is saved in the schema menu",
    "general.fold_options": "Fold identical options",
    "general.abbreviate_options": "Abbreviate option names",
    "general.separator": "Option separator",
    "general.sec_ascii": "ASCII Switching & Caps Lock",
    "general.caps_lock": "Use Caps Lock as switch key (legacy)",
    "general.hint": "These settings are saved to the global custom config and take effect after clicking “Apply & Deploy”.",
    # appearance
    "appearance.sec": "Candidate Window & Preedit",
    "appearance.horizontal": "Horizontal candidate list",
    "appearance.horizontal_tip": "Show candidates horizontally; disable for vertical list",
    "appearance.inline_preedit": "Embed preedit in application window",
    "appearance.inline_preedit_tip": "Show preedit text inside the application's input field",
    "appearance.preedit_style": "Inline preedit content",
    "appearance.preedit_style_tip": "Show the input code, or a preview of converted text",
    "appearance.cursor_type": "Inline cursor position",
    "appearance.cursor_type_tip": "Select the text being converted, or place the cursor at the insertion point",
    "appearance.color_scheme": "Inline text highlight color",
    "appearance.color_scheme_tip": "Built-in color scheme for highlighting preedit text",
    "appearance.hint": "Appearance settings are read when the Rime engine starts; applying and deploying restarts the engine automatically.",
    # schemas
    "schemas.col_name": "Schema Name",
    "schemas.col_id": "Schema ID",
    "schemas.add": "Add…",
    "schemas.remove": "Remove",
    "schemas.up": "Move Up",
    "schemas.down": "Move Down",
    "schemas.set_active": "Set as Current (Switch Now)",
    "schemas.edit_options": "Edit Schema Options…",
    "schemas.hint": "The first item is the default schema after deployment; use the schema menu hotkey (e.g. F4) to switch schemas.",
    "schemas.desc_format": "{id}: {desc}",
    "schemas.add_dialog.title": "Add Input Schema",
    "schemas.no_available.title": "No Schemas Available",
    "schemas.no_available.text": "All discovered schemas are already in the list.",
    "schemas.remove_last.title": "Cannot Remove",
    "schemas.remove_last.text": "At least one input schema must remain.",
    # schema options
    "schema_options.editing": "Schema:",
    "schema_options.hint": "Schema-level options are saved to the schema's custom config. Form-editable fields are listed here (switch defaults, translator, grammar, speller, reverse lookup, etc.); other advanced items can be edited on the Advanced page.",
    "schema_options.current": "Editing: {name} ({id})",
    "schema_options.switches_title": "Default Switch States",
    "schema_options.switches_tip": "Initial state of schema switches (e.g. toggling ASCII mode with a key)",
    "schema_options.unset": "Unset (use schema default)",
    "schema_options.state_format": "{index}: {state}",
    "schema_options.not_found": "No effective config found for this schema; deploy once first.",
    "schema_options.combo_label": "{name} ({id})",
    # keys
    "keys.presets_title": "Key Binding Presets",
    "keys.presets_label": "Enabled presets",
    "keys.presets_tip": "When key bindings change, enabled presets are expanded into a full binding list saved to the global config",
    "keys.custom_title": "Custom Key Bindings (appended after presets)",
    "keys.col_accept": "Accept Key",
    "keys.col_action": "Action",
    "keys.col_when": "When",
    "keys.col_key": "Key",
    "keys.col_pattern_name": "Name",
    "keys.col_pattern": "Regular Expression",
    "keys.add": "Add…",
    "keys.edit": "Edit…",
    "keys.remove": "Remove",
    "keys.selector_title": "Candidate Selector Keys",
    "keys.recognizer_title": "Recognizer Patterns",
    "keys.recognizer_hint": "Text matching these patterns is not treated as input code (e.g. emails, URLs, uppercase strings).",
    "keys.custom_dialog.title": "Custom Key Binding",
    "keys.accept_label": "Accept key",
    "keys.action_type": "Action type",
    "keys.action_value": "Action value",
    "keys.value_placeholder": "e.g. Up, Page_Down, .next, ascii_mode",
    "keys.when_label": "When",
    "keys.error_incomplete.title": "Incomplete Input",
    "keys.error_incomplete.text": "Accept key and action value cannot be empty.",
    "keys.selector_dialog.title": "Selector Key",
    "keys.selector_key": "Key",
    "keys.selector_action": "Action",
    "keys.selector_error.text": "Key cannot be empty.",
    "keys.pattern_dialog.title": "Recognizer Pattern",
    "keys.pattern_name": "Rule name",
    "keys.pattern_regex": "Regular expression",
    "keys.pattern_name_placeholder": "e.g. email, uppercase, url",
    "keys.pattern_error.text": "Rule name and regular expression cannot be empty.",
    "keys.action.send": "Send {value}",
    "keys.action.select": "Select {value}",
    "keys.action.toggle": "Toggle {value}",
    "keys.select.next": "Next item",
    "keys.select.prior": "Previous item",
    "keys.select.previous": "Previous item",
    # punctuation
    "punct.note": "One entry per line as “key: output”. Output examples:\n  ,: {commit: \"，\"}        commit directly\n  ?: [\"？\", \"?\"]          cycle through candidates\n  '\"': {pair: [\"“\", \"”\"]}   paired symbols\nSaving replaces the full-width and half-width punctuation maps.",
    "punct.full_title": "Full-width Punctuation",
    "punct.half_title": "Half-width Punctuation",
    # advanced
    "advanced.file_label": "File:",
    "advanced.caption": "Editing the custom patch content (YAML mapping) of {file}. You can edit any configuration key; slash paths are supported (e.g. menu/page_size). Changes are merged by diff on apply and only affect keys changed or removed here, without overwriting edits to the same file from other pages.",
    "advanced.reload": "Reload from Current Config",
    "advanced.error_parse": "Failed to parse YAML in {file}: {error}",
    "advanced.error_mapping": "Content must be a YAML mapping (key: value)",
    "advanced.switch_error.title": "Cannot Switch File",
    "advanced.header_comment": "# Custom patch content (YAML mapping) of {file}.\n# Any configuration key can be edited; slash paths are supported, e.g. menu/page_size.\n",
    # maintenance
    "maint.sec_paths": "Directories & Components",
    "maint.sec_language": "Interface Language",
    "maint.language_label": "Language",
    "maint.language_pending": "Apply or discard unsaved changes before switching interface language.",
    "maint.user_dir": "User config directory",
    "maint.shared_dir": "Shared data directory",
    "maint.build_dir": "Build output directory",
    "maint.engine_version": "Rime engine version",
    "maint.librime_version": "Rime core library version",
    "maint.deployer": "Deploy tool",
    "maint.dict_manager": "Dictionary manager",
    "maint.unknown": "Unknown",
    "maint.not_found": "Not found",
    "maint.sec_actions": "Maintenance Actions",
    "maint.operations": "Actions",
    "maint.btn_apply": "Apply & Deploy (save changes above)",
    "maint.btn_deploy": "Redeploy Current Config on Disk",
    "maint.btn_sync": "Sync User Dictionary",
    "maint.btn_reload": "Restart Rime Engine",
    "maint.btn_restart_ibus": "Restart IBus",
    "maint.btn_open_dir": "Open User Config Directory",
    "maint.sec_log": "Log",
    "maint.about": "ibus-rime-setup {version} — a graphical configuration panel for ibus-rime modeled after the IBus preferences.\nSettings are written to ~/.config/ibus/rime/*.custom.yaml, compiled by the deploy tool and loaded by the Rime engine.",
    "maint.log_deploy_ok": "Deploy succeeded: {output}",
    "maint.log_deploy_fail": "Deploy failed: {output}",
    "maint.log_sync_ok": "Sync succeeded: {output}",
    "maint.log_sync_fail": "Sync failed: {output}",
    "maint.log_reload_ok": "Engine reload succeeded: {output}",
    "maint.log_reload_fail": "Engine reload failed: {output}",
    "maint.log_ibus_ok": "IBus restarted: {output}",
    "maint.log_ibus_fail": "Failed to restart IBus: {output}",
    "maint.log_open_failed": "Cannot open directory: xdg-open not found",
    # core operations
    "deploy.missing_exe": "Executable not found: {filename}",
    "deploy.timeout": "Command timed out: {cmd}",
    "deploy.exec_failed": "Execution failed: {error}",
    "deploy.not_found_deployer": "rime_deployer not found; please install librime-bin",
    "deploy.not_found_dict_manager": "rime_dict_manager not found; please install librime-bin",
    "deploy.shared_missing": "Shared data directory does not exist: {path}",
    "deploy.user_missing": "User config directory does not exist: {path}",
    "deploy.pending_outside": "Pending file is outside the user directory: {path}",
    "deploy.deploy_done": "Deployment complete",
    "deploy.sync_done": "Sync complete",
    "deploy.active_set": "Switched to schema {schema}",
    "deploy.preflight_done": "Preflight passed",
    "deploy.no_ibus": "ibus command not found; cannot reactivate the Rime engine",
    "deploy.no_ibus_plain": "ibus command not found",
    "deploy.kill_failed": "Cannot terminate engine process {pid}",
    "deploy.reactivate_failed": "Failed to reactivate the Rime engine: {output}",
    "deploy.no_engine_pid": "No engine process detected after reactivating the Rime engine",
    "deploy.engine_reloaded": "Rime engine reloaded",
    "deploy.engine_cleaned": "Old Rime engine process cleared; changes take effect next time Rime is activated",
    "deploy.ibus_restarted": "IBus restarted",
    "session.preflight_failed": "Config preflight failed; no files written. {output}",
    "session.preflight": "Preflight: {output}",
    "session.written": "Written: {files}",
    "session.no_changes": "no changes",
    "session.deploy_failed": "Deployment failed: {output}",
    "session.deploy": "Deploy: {output}",
    "session.reload": "Reload engine: {output}",
}

TRANSLATIONS: dict[str, dict[str, str]] = {LANG_ZH: _ZH, LANG_EN: _EN}


def normalize_language(value: str | None) -> str | None:
    if not value:
        return None
    low = value.lower().replace("-", "_")
    if low.startswith("zh"):
        return LANG_ZH
    if low.startswith("en"):
        return LANG_EN
    return None


def preference_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "ibus-rime-setup" / "language"


def load_saved_language() -> str | None:
    try:
        text = preference_path().read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return normalize_language(text)


def save_language(lang: str) -> None:
    path = preference_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(lang + "\n", encoding="utf-8")
    except OSError:
        pass


def resolve_language(explicit: str | None = None) -> str:
    lang = normalize_language(explicit)
    if lang:
        return lang
    lang = normalize_language(os.environ.get("IBUS_RIME_SETUP_LANG"))
    if lang:
        return lang
    lang = load_saved_language()
    if lang:
        return lang
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        lang = normalize_language(os.environ.get(var))
        if lang:
            return lang
    return DEFAULT_LANG


def set_language(lang: str) -> None:
    global _current
    norm = normalize_language(lang)
    _current = norm or DEFAULT_LANG


def current_language() -> str:
    return _current


def t(key: str, **kwargs) -> str:
    table = TRANSLATIONS.get(_current) or TRANSLATIONS[LANG_ZH]
    text = table.get(key)
    if text is None:
        text = TRANSLATIONS[LANG_ZH].get(key, key)
    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            pass
    return text
