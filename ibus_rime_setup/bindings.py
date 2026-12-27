"""key_binder 预设与自定义绑定的展开 / 读取 / 写回逻辑。"""

from __future__ import annotations

from dataclasses import dataclass, field

from .i18n import LANG_EN, current_language
from .rimeconfig import CustomFile, RimePaths, load_effective_default, load_key_bindings_presets, load_yaml_file


@dataclass
class KeyBindingsState:
    presets: list[str] = field(default_factory=list)
    custom: list[dict] = field(default_factory=list)


_PRESET_DESC_ZH = {
    "emacs_editing": "Emacs 编辑键",
    "move_by_word_with_tab": "用 Tab 或 Shift+Tab 移动",
    "paging_with_minus_equal": "用减号和等号翻页",
    "paging_with_comma_period": "用逗号和句号翻页",
    "paging_with_brackets": "用方括号翻页",
    "numbered_mode_switch": "用控制键加数字切换状态",
    "windows_compatible_mode_switch": "Windows 兼容的切换键",
    "optimized_mode_switch": "快捷中英与标点切换",
}

_PRESET_DESC_EN = {
    "emacs_editing": "Emacs-style editing keys",
    "move_by_word_with_tab": "Move by word with Tab / Shift+Tab",
    "paging_with_minus_equal": "Page with - and =",
    "paging_with_comma_period": "Page with , and .",
    "paging_with_brackets": "Page with [ and ]",
    "numbered_mode_switch": "Ctrl+Shift+number switches states",
    "windows_compatible_mode_switch": "Windows-compatible mode switch",
    "optimized_mode_switch": "Optimized ASCII/punctuation switching",
}


def preset_label(name: str) -> str:
    table = _PRESET_DESC_EN if current_language() == LANG_EN else _PRESET_DESC_ZH
    desc = table.get(name)
    return desc if desc else name


def parse_preset_ref(ref: object) -> str | None:
    if not isinstance(ref, str):
        return None
    if ":/" in ref:
        return ref.split(":/", 1)[1]
    if ref.startswith("/"):
        return ref[1:]
    return ref


def default_preset_names(paths: RimePaths) -> list[str]:
    data = load_yaml_file(paths.shared_path("default.yaml"))
    kb = data.get("key_binder") or {}
    bindings = kb.get("bindings") if isinstance(kb, dict) else None
    if not isinstance(bindings, dict):
        return []
    refs = bindings.get("__patch")
    if not isinstance(refs, list):
        return []
    names: list[str] = []
    for ref in refs:
        name = parse_preset_ref(ref)
        if name and name not in names:
            names.append(name)
    return names


def expand_preset(paths: RimePaths, name: str) -> list[dict]:
    table = load_key_bindings_presets(paths)
    entry = table.get(name)
    if entry is None:
        return []
    if isinstance(entry, list):
        return [b for b in entry if isinstance(b, dict)]
    if isinstance(entry, dict):
        items = entry.get("__append")
        if items is None:
            items = entry.get("__patch")
        if items is None:
            # 形如 when: accept: ... 的单条绑定
            if "accept" in entry:
                return [entry]
            return []
        if not isinstance(items, list):
            return []
        result: list[dict] = []
        for item in items:
            if isinstance(item, dict):
                if set(item.keys()) <= {"when", "accept", "send", "select", "toggle"}:
                    result.append(item)
                elif "accept" in item:
                    result.append(item)
                else:
                    ref = parse_preset_ref(item.get("__patch")) if isinstance(item, dict) else None
                    if ref:
                        result.extend(expand_preset(paths, ref))
        return result
    return []


def expand_presets(paths: RimePaths, names: list[str]) -> list[dict]:
    out: list[dict] = []
    for name in names:
        out.extend(expand_preset(paths, name))
    return out


def decompose_bindings(paths: RimePaths, bindings: list[dict]) -> tuple[list[str], list[dict]]:
    """把显式绑定列表还原成「预设名 + 自定义绑定」；无法匹配的部分归入自定义。"""
    table = load_key_bindings_presets(paths)
    default_order = default_preset_names(paths)
    order = default_order + [n for n in table.keys() if n not in default_order]
    expansions = {n: expand_preset(paths, n) for n in order if n in table}
    presets: list[str] = []
    pos = 0
    while pos < len(bindings):
        best: str | None = None
        for name in order:
            exp = expansions.get(name)
            if exp and bindings[pos:pos + len(exp)] == exp:
                if best is None or len(exp) > len(expansions[best]):
                    best = name
        if best is None:
            break
        presets.append(best)
        pos += len(expansions[best])
    return presets, bindings[pos:]


def read_keybindings_state(paths: RimePaths, model: CustomFile) -> KeyBindingsState:
    default_names = default_preset_names(paths)
    found_plus, plus_value = model.get("key_binder/bindings/+")
    custom_extra = [b for b in plus_value if isinstance(b, dict)] if found_plus and isinstance(plus_value, list) else []

    found, value = model.get("key_binder/bindings")
    if found:
        if isinstance(value, dict) and isinstance(value.get("__patch"), list):
            names: list[str] = []
            for ref in value["__patch"]:
                name = parse_preset_ref(ref)
                if name and name not in names:
                    names.append(name)
            return KeyBindingsState(presets=names, custom=list(custom_extra))
        if isinstance(value, list):
            explicit = [b for b in value if isinstance(b, dict)]
            presets, cost = decompose_bindings(paths, explicit)
            return KeyBindingsState(presets=presets, custom=cost)
    return KeyBindingsState(presets=list(default_names), custom=list(custom_extra))


def write_keybindings_state(paths: RimePaths, model: CustomFile,
                            presets: list[str], custom: list[dict],
                            initial: KeyBindingsState) -> None:
    if presets == initial.presets and custom == initial.custom:
        model.restore_key("key_binder/bindings")
        model.restore_key("key_binder/bindings/+")
        return
    full = expand_presets(paths, presets) + [dict(b) for b in custom]
    model.set("key_binder/bindings", full)
    model.delete("key_binder/bindings/+")


def effective_bindings(paths: RimePaths) -> list[dict]:
    """当前生效的完整绑定列表（用于只读展示或调试）。"""
    data = load_effective_default(paths)
    kb = data.get("key_binder") or {}
    if isinstance(kb, dict) and isinstance(kb.get("bindings"), list):
        return [b for b in kb["bindings"] if isinstance(b, dict)]
    return []
