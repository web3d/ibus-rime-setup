#!/bin/sh
# 构建带「设置」菜单入口的 ibus-rime 引擎（基于 ibus-rime 1.6.0 源码 + 补丁），
# 输出到 build/ibus-engine-rime。普通用户即可运行，无需 root；apt-get download 仅用于
# 缺少开发头文件时下载 .deb 并解压到 build/devroot（不安装到系统）。
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
IBUS_RIME_VERSION=${IBUS_RIME_VERSION:-1.6.0}
BUILD_DIR=${BUILD_DIR:-$ROOT_DIR/build}
SRC_DIR=$BUILD_DIR/ibus-rime-src-$IBUS_RIME_VERSION
DEVROOT=$BUILD_DIR/devroot
DEB_DIR=$BUILD_DIR/debs
OUT=$BUILD_DIR/ibus-engine-rime
PATCH_FILE=$ROOT_DIR/patches/ibus-rime-settings-menu.patch

mkdir -p "$BUILD_DIR"

if [ ! -f "$SRC_DIR/rime_engine.c" ]; then
    echo ">>> 克隆 ibus-rime $IBUS_RIME_VERSION 源码 ..."
    rm -rf "$SRC_DIR"
    git clone --depth 1 --branch "$IBUS_RIME_VERSION" \
        https://github.com/rime/ibus-rime.git "$SRC_DIR"
fi

if ! grep -q '"setup"' "$SRC_DIR/rime_engine.c"; then
    echo ">>> 应用设置菜单补丁 ..."
    patch -p1 -d "$SRC_DIR" < "$PATCH_FILE"
fi

MULTIARCH=$(gcc -print-multiarch 2>/dev/null || true)
if [ -z "$MULTIARCH" ]; then
    MULTIARCH=$(ls /usr/lib 2>/dev/null | grep -m1 'linux-gnu$' || true)
fi

CFLAGS_EXTRA=""
LIBS_EXTRA=""

if pkg-config --exists ibus-1.0 libnotify 2>/dev/null; then
    CFLAGS_EXTRA="$(pkg-config --cflags ibus-1.0 libnotify)"
    LIBS_EXTRA="$(pkg-config --libs ibus-1.0 libnotify)"
else
    echo ">>> 未找到 ibus-1.0 / libnotify 开发包，改用 apt-get download 解压头文件（不需要 root）..."
    if ! command -v apt-get >/dev/null 2>&1 || ! command -v dpkg-deb >/dev/null 2>&1; then
        echo "缺少 apt-get/dpkg-deb。请安装 libibus-1.0-dev libnotify-dev libgdk-pixbuf-2.0-dev 后重试。" >&2
        exit 1
    fi
    mkdir -p "$DEB_DIR" "$DEVROOT"
    if [ ! -f "$DEVROOT/usr/include/ibus-1.0/ibus.h" ] || \
       [ ! -f "$DEVROOT/usr/include/libnotify/notify.h" ] || \
       [ ! -f "$DEVROOT/usr/include/gdk-pixbuf-2.0/gdk-pixbuf/gdk-pixbuf.h" ]; then
        (cd "$DEB_DIR" && apt-get download libibus-1.0-dev libnotify-dev libgdk-pixbuf-2.0-dev)
        for deb in "$DEB_DIR"/*.deb; do
            dpkg-deb -x "$deb" "$DEVROOT"
        done
    fi
    CFLAGS_EXTRA="-I$DEVROOT/usr/include/ibus-1.0 -I$DEVROOT/usr/include -I$DEVROOT/usr/include/gdk-pixbuf-2.0"
    LIBIBUS=$(ls /usr/lib/"$MULTIARCH"/libibus-1.0.so.5* 2>/dev/null | head -n 1 || true)
    LIBNOTIFY=$(ls /usr/lib/"$MULTIARCH"/libnotify.so.[0-9]* 2>/dev/null | head -n 1 || true)
    if [ -z "$LIBIBUS" ] || [ -z "$LIBNOTIFY" ]; then
        echo "缺少 ibus/libnotify 运行时库，请先安装 ibus 和 libnotify4。" >&2
        exit 1
    fi
    LIBS_EXTRA="$LIBIBUS $LIBNOTIFY"
fi

if pkg-config --exists glib-2.0 gobject-2.0 gio-2.0; then
    GLIB_CFLAGS="$(pkg-config --cflags glib-2.0 gobject-2.0 gio-2.0)"
    GLIB_LIBS="$(pkg-config --libs glib-2.0 gobject-2.0 gio-2.0)"
else
    echo "缺少 glib 开发包。请安装 libglib2.0-dev 后重试。" >&2
    exit 1
fi

if pkg-config --exists rime 2>/dev/null; then
    RIME_CFLAGS="$(pkg-config --cflags rime)"
    RIME_LIBS="$(pkg-config --libs rime)"
else
    echo ">>> 未找到 librime 开发包，尝试 apt-get download librime-dev ..."
    mkdir -p "$DEB_DIR" "$DEVROOT"
    if [ ! -f "$DEVROOT/usr/include/rime_api.h" ]; then
        (cd "$DEB_DIR" && apt-get download librime-dev)
        for deb in "$DEB_DIR"/librime-dev_*.deb; do
            dpkg-deb -x "$deb" "$DEVROOT"
        done
    fi
    RIME_CFLAGS="-I$DEVROOT/usr/include"
    LIBRIME=$(ls /usr/lib/"$MULTIARCH"/librime.so.1* 2>/dev/null | head -n 1 || true)
    if [ -z "$LIBRIME" ]; then
        echo "缺少 librime 运行时库。" >&2
        exit 1
    fi
    RIME_LIBS="$LIBRIME"
fi

cat > "$BUILD_DIR/rime_config.h" <<EOF
#ifndef RIME_CONFIG_H_
#define RIME_CONFIG_H_
#define IBUS_RIME_VERSION "$IBUS_RIME_VERSION"
#define IBUS_RIME_ICONS_DIR "/usr/share/ibus-rime/icons"
#define IBUS_RIME_SHARED_DATA_DIR "/usr/share/rime-data"
#endif
EOF

echo ">>> 编译 ibus-engine-rime ..."
# shellcheck disable=SC2086
gcc -O2 -fPIC \
    -I"$SRC_DIR" -I"$BUILD_DIR" $GLIB_CFLAGS $RIME_CFLAGS $CFLAGS_EXTRA \
    "$SRC_DIR/rime_engine.c" "$SRC_DIR/rime_settings.c" "$SRC_DIR/rime_main.c" \
    -o "$OUT" \
    $GLIB_LIBS $RIME_LIBS $LIBS_EXTRA

chmod 755 "$OUT"
echo ">>> 构建完成：$OUT"
