#!/usr/bin/python3
"""直接执行入口（安装后位于 /usr/share/ibus-rime-setup/ibus_rime_setup_main.py）。"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from ibus_rime_setup.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
