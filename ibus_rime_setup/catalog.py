"""界面用的枚举与本地化标签。

所有选项都以「配置值 → 当前语言标签」的形式在调用时生成，切换语言后重建界面即可生效。
"""

from __future__ import annotations

from .i18n import LANG_EN, current_language


def _pick(zh: str, en: str) -> str:
    return en if current_language() == LANG_EN else zh


def preedit_styles() -> list[tuple[str, str]]:
    return [
        ("composition", _pick("输入编码", "Input code")),
        ("preview", _pick("转换结果预览", "Converted text preview")),
    ]


def cursor_types() -> list[tuple[str, str]]:
    return [
        ("select", _pick("选中待转换文字", "Select text being converted")),
        ("insert", _pick("光标位于插入点", "Cursor at insertion point")),
    ]


def color_schemes() -> list[tuple[str | None, str]]:
    return [
        (None, _pick("默认（无高亮）", "Default (no highlight)")),
        ("aqua", _pick("水色", "Aqua")),
        ("azure", _pick("天青", "Azure")),
        ("ink", _pick("墨色", "Ink")),
        ("luna", _pick("月白", "Luna")),
    ]


def switch_key_actions() -> list[tuple[str, str]]:
    return [
        ("noop", _pick("无操作", "No-op")),
        ("commit_code", _pick("上屏编码并切换", "Commit code and switch")),
        ("commit_text", _pick("上屏文本并切换", "Commit text and switch")),
        ("inline_ascii", _pick("直接输入西文", "Inline ASCII")),
        ("clear", _pick("清除编码或取消", "Clear composition or cancel")),
    ]


def ascii_switch_keys() -> list[tuple[str, str]]:
    return [
        ("Shift_L", _pick("左侧上档键", "Left Shift")),
        ("Shift_R", _pick("右侧上档键", "Right Shift")),
        ("Control_L", _pick("左侧控制键", "Left Ctrl")),
        ("Control_R", _pick("右侧控制键", "Right Ctrl")),
        ("Caps_Lock", _pick("大写锁定键", "Caps Lock")),
        ("Eisu_toggle", _pick("英数切换键", "Eisu toggle")),
    ]


def save_options() -> list[tuple[str, str]]:
    return [
        ("full_shape", _pick("全角/半角", "Half/Full shape")),
        ("ascii_punct", _pick("中文/英文标点", "Chinese/ASCII punctuation")),
        ("simplification", _pick("简繁转换", "Traditional/Simplified")),
        ("extended_charset", _pick("扩展字符集", "Extended charset")),
        ("zh_hant", _pick("繁体", "Traditional Chinese")),
        ("zh_hans", _pick("简体", "Simplified Chinese")),
        ("zh_hant_tw", _pick("台湾正体", "Taiwan Traditional")),
    ]


def when_options() -> list[tuple[str, str]]:
    return [
        ("always", _pick("总是", "Always")),
        ("composing", _pick("输入中", "While composing")),
        ("has_menu", _pick("有候选时", "When candidates shown")),
        ("paging", _pick("翻页时", "While paging")),
    ]


def action_types() -> list[tuple[str, str]]:
    return [
        ("send", _pick("发送按键", "Send key")),
        ("select", _pick("选择候选或方案", "Select candidate/schema")),
        ("toggle", _pick("切换开关", "Toggle switch")),
    ]


def selector_actions() -> list[tuple[str, str]]:
    return [
        ("previous_candidate", _pick("上一候选", "Previous candidate")),
        ("next_candidate", _pick("下一候选", "Next candidate")),
    ]


_SWITCH_NAME_ZH = {
    "ascii_mode": "中/西文",
    "full_shape": "半角/全角",
    "simplification": "繁/简",
    "zh_simp": "繁/简",
    "ascii_punct": "中文/英文标点",
    "extended_charset": "扩展字符集",
    "zh_hant": "繁体",
    "zh_hans": "简体",
    "zh_hant_tw": "台湾正体",
}

_SWITCH_NAME_EN = {
    "ascii_mode": "ASCII mode",
    "full_shape": "Half/Full shape",
    "simplification": "Traditional/Simplified",
    "zh_simp": "Traditional/Simplified",
    "ascii_punct": "Chinese/ASCII punctuation",
    "extended_charset": "Extended charset",
    "zh_hant": "Traditional Chinese",
    "zh_hans": "Simplified Chinese",
    "zh_hant_tw": "Taiwan Traditional",
}


def switch_name_label(name: str) -> str:
    table = _SWITCH_NAME_EN if current_language() == LANG_EN else _SWITCH_NAME_ZH
    return table.get(name, name)


_SECTION_LABELS_ZH = {
    "translator": "翻译器",
    "grammar": "语法模型",
    "speller": "拼写器",
    "reverse_lookup": "反查",
    "custom_phrase": "自定义短语",
    "simplifier": "繁简转换",
    "matcher": "匹配器",
    "express_editor": "编辑器",
    "fluency_editor": "流畅编辑器",
}

_SECTION_LABELS_EN = {
    "translator": "Translator",
    "grammar": "Grammar Model",
    "speller": "Speller",
    "reverse_lookup": "Reverse Lookup",
    "custom_phrase": "Custom Phrase",
    "simplifier": "Simplifier",
    "matcher": "Matcher",
    "express_editor": "Express Editor",
    "fluency_editor": "Fluency Editor",
}

GENERIC_SKIP_SECTIONS = {
    "schema", "engine", "key_binder", "menu", "punctuator", "recognizer",
    "selector", "switches", "__build_info", "config_version", "abc_segmentor",
}


def section_label(name: str) -> str:
    table = _SECTION_LABELS_EN if current_language() == LANG_EN else _SECTION_LABELS_ZH
    return table.get(name, name)


_FIELD_LABELS_ZH: dict[str, tuple[str, str]] = {
    "translator/enable_user_dict": ("使用用户词库", "记录并优先使用用户造词与词频"),
    "translator/enable_sentence": ("整句输入", "允许整句连打"),
    "translator/enable_completion": ("启用补全", "编码未输完时猜测候选"),
    "translator/contextual_suggestions": ("上下文联想", "根据前文调整候选排序"),
    "translator/max_homophones": ("最大同音词数", "同一读音最多保留的同音候选数"),
    "translator/dictionary": ("主词库", "方案使用的词典名称"),
    "translator/prism": ("拼写棱镜", "双拼等方案编译出的拼写映射名称"),
    "translator/preedit_format": ("预编辑格式", "每行一条格式化规则"),
    "translator/comment_format": ("注释格式", "每行一条格式化规则"),
    "translator/initial_quality": ("初始权重", "自定义短语的基础权重"),
    "translator/user_dict": ("用户词库名", "用户词库名称"),
    "grammar/language": ("语言模型", "语言模型名称"),
    "grammar/collocation_max_length": ("搭配最大长度", "词语搭配的最大长度"),
    "grammar/collocation_min_length": ("搭配最小长度", "词语搭配的最小长度"),
    "grammar/collocation_penalty": ("搭配惩罚", "负值，越小越不易组合"),
    "grammar/non_collocation_penalty": ("非搭配惩罚", "非搭配组合的惩罚分"),
    "grammar/weak_collocation_penalty": ("弱搭配惩罚", "弱搭配组合的惩罚分"),
    "grammar/rear_penalty": ("句尾惩罚", "句尾词语的惩罚分"),
    "speller/alphabet": ("字母表", "可作为编码输入的全部字符"),
    "speller/delimiter": ("分隔符", "音节分隔符，如撇号与空格"),
    "speller/initials": ("声母表", "声母字符集合"),
    "speller/algebra": ("拼写规则", "每行一条拼写规则"),
    "reverse_lookup/dictionary": ("反查词典", "用于反查的词典名称"),
    "reverse_lookup/enable_completion": ("反查补全", "开启后反查编码可补全"),
    "reverse_lookup/prefix": ("反查前缀键", "进入反查状态的起始按键"),
    "reverse_lookup/suffix": ("反查后缀键", "结束反查的按键"),
    "reverse_lookup/tips": ("反查提示", "显示在候选前的提示文字"),
    "reverse_lookup/comment_format": ("反查注释格式", "每行一条格式化规则"),
    "reverse_lookup/preedit_format": ("反查预编辑格式", "每行一条格式化规则"),
    "custom_phrase/enable_completion": ("自定义短语补全", "自定义短语是否补全"),
    "custom_phrase/enable_sentence": ("自定义短语整句", "自定义短语是否支持整句"),
    "custom_phrase/initial_quality": ("自定义短语权重", "自定义短语的基础权重"),
    "custom_phrase/dictionary": ("自定义短语词典", "自定义短语词典名称"),
    "custom_phrase/user_dict": ("自定义短语用户词库", "自定义短语的用户词库名称"),
    "custom_phrase/db_class": ("自定义短语存储类", "自定义短语的后端存储类型"),
}

_FIELD_LABELS_EN: dict[str, tuple[str, str]] = {
    "translator/enable_user_dict": ("Use user dictionary", "Record and prioritize user-created words and frequencies"),
    "translator/enable_sentence": ("Sentence input", "Allow typing full sentences"),
    "translator/enable_completion": ("Enable completion", "Guess candidates before the code is complete"),
    "translator/contextual_suggestions": ("Contextual suggestions", "Adjust candidate order based on previous text"),
    "translator/max_homophones": ("Max homophones", "Maximum homophone candidates per reading"),
    "translator/dictionary": ("Main dictionary", "Dictionary used by the schema"),
    "translator/prism": ("Spelling prism", "Compiled spelling mapping name for double pinyin etc."),
    "translator/preedit_format": ("Preedit format", "One formatting rule per line"),
    "translator/comment_format": ("Comment format", "One formatting rule per line"),
    "translator/initial_quality": ("Initial quality", "Base weight of custom phrases"),
    "translator/user_dict": ("User dictionary name", "Name of the user dictionary"),
    "grammar/language": ("Language model", "Name of the language model"),
    "grammar/collocation_max_length": ("Max collocation length", "Maximum length of word collocations"),
    "grammar/collocation_min_length": ("Min collocation length", "Minimum length of word collocations"),
    "grammar/collocation_penalty": ("Collocation penalty", "Negative value; lower means less likely to combine"),
    "grammar/non_collocation_penalty": ("Non-collocation penalty", "Penalty for non-collocation pairs"),
    "grammar/weak_collocation_penalty": ("Weak collocation penalty", "Penalty for weak collocations"),
    "grammar/rear_penalty": ("Rear penalty", "Penalty for sentence-final words"),
    "speller/alphabet": ("Alphabet", "All characters accepted as input codes"),
    "speller/delimiter": ("Delimiter", "Syllable delimiters such as apostrophe and space"),
    "speller/initials": ("Initials", "Set of initial consonant characters"),
    "speller/algebra": ("Spelling rules", "One spelling rule per line"),
    "reverse_lookup/dictionary": ("Reverse lookup dictionary", "Dictionary used for reverse lookup"),
    "reverse_lookup/enable_completion": ("Reverse lookup completion", "Allow completion for reverse lookup codes"),
    "reverse_lookup/prefix": ("Reverse lookup prefix", "Key that starts reverse lookup"),
    "reverse_lookup/suffix": ("Reverse lookup suffix", "Key that ends reverse lookup"),
    "reverse_lookup/tips": ("Reverse lookup tips", "Hint text shown before candidates"),
    "reverse_lookup/comment_format": ("Reverse lookup comment format", "One formatting rule per line"),
    "reverse_lookup/preedit_format": ("Reverse lookup preedit format", "One formatting rule per line"),
    "custom_phrase/enable_completion": ("Custom phrase completion", "Whether custom phrases complete"),
    "custom_phrase/enable_sentence": ("Custom phrase sentences", "Whether custom phrases support sentences"),
    "custom_phrase/initial_quality": ("Custom phrase quality", "Base weight of custom phrases"),
    "custom_phrase/dictionary": ("Custom phrase dictionary", "Name of the custom phrase dictionary"),
    "custom_phrase/user_dict": ("Custom phrase user dictionary", "Name of the custom phrase user dictionary"),
    "custom_phrase/db_class": ("Custom phrase storage class", "Backend storage class for custom phrases"),
}


def field_label(path: str) -> tuple[str, str]:
    table = _FIELD_LABELS_EN if current_language() == LANG_EN else _FIELD_LABELS_ZH
    if path in table:
        return table[path]
    leaf = path.split("/")[-1]
    return leaf, path
