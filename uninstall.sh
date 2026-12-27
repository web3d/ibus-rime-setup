#!/bin/sh
# 卸载 ibus-rime-setup（不删除用户的 Rime 配置目录 ~/.config/ibus/rime）。
set -eu

detect_libexecdir() {
    if [ -f /usr/bin/ibus-setup ]; then
        d=$(sed -n 's/^libexecdir=//p' /usr/bin/ibus-setup | head -n 1)
        if [ -n "${d:-}" ]; then
            printf '%s\n' "$d"
            return
        fi
    fi
    printf '%s\n' /usr/libexec
}

REAL_LIBEXEC=$(detect_libexecdir)
DESTDIR=${DESTDIR:-}
DATA_DIR=${DATA_DIR:-$DESTDIR/usr/share/ibus-rime-setup}
LIBEXEC_DIR=${LIBEXEC_DIR:-$DESTDIR$REAL_LIBEXEC}
APPS_DIR=${APPS_DIR:-$DESTDIR/usr/share/applications}

if [ -z "$DESTDIR" ] && [ "$(id -u)" -ne 0 ]; then
    echo "需要 root 权限：请运行 sudo $0" >&2
    exit 1
fi

rm -rf "$DATA_DIR"
rm -f "$LIBEXEC_DIR/ibus-setup-rime"
rm -f "$APPS_DIR/ibus-rime-setup.desktop"
rm -f "$APPS_DIR/ibus-setup-rime.desktop"
ENGINE_DIR="$DESTDIR/usr/lib/ibus-rime"
if [ -f "$ENGINE_DIR/ibus-engine-rime.orig" ]; then
    mv -f "$ENGINE_DIR/ibus-engine-rime.orig" "$ENGINE_DIR/ibus-engine-rime"
    echo "已恢复原始 ibus-rime 引擎。"
fi
echo "已卸载 ibus-rime-setup（未改动 ~/.config/ibus/rime 下的用户配置）。"
