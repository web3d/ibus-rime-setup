"""程序入口。"""

from __future__ import annotations

import argparse
import sys

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from . import __version__, i18n  # noqa: E402
from .rimeconfig import RimePaths  # noqa: E402
from .session import Session  # noqa: E402
from .ui.window import RimeSetupWindow  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rime (ibus-rime) 设置面板")
    parser.add_argument("--user-data-dir", help="覆盖 Rime 用户配置目录（默认 ~/.config/ibus/rime）")
    parser.add_argument("--shared-data-dir", help="覆盖 Rime 共享数据目录（默认 /usr/share/rime-data）")
    parser.add_argument("--lang", choices=("zh", "en"), help="界面语言：zh（中文）或 en（English）")
    parser.add_argument("--version", action="version", version=f"ibus-rime-setup {__version__}")
    args, _gtk_args = parser.parse_known_args(argv)

    explicit = args.lang
    if explicit == "zh":
        explicit = "zh_CN"
    elif explicit == "en":
        explicit = "en_US"
    i18n.set_language(i18n.resolve_language(explicit))

    Gtk.init([])
    paths = RimePaths(user_dir=args.user_data_dir, shared_dir=args.shared_data_dir)
    session = Session(paths)
    window = RimeSetupWindow(session)
    window.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
