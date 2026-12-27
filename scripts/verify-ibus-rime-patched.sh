#!/bin/sh
# 编译并运行 patches/test_rime_engine.c，验证补丁引擎的「设置」属性与激活行为。
# 需先运行 scripts/build-ibus-rime-patched.sh 生成源码与头文件缓存。
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
IBUS_RIME_VERSION=${IBUS_RIME_VERSION:-1.6.0}
BUILD_DIR=${BUILD_DIR:-$ROOT_DIR/build}
SRC_DIR=$BUILD_DIR/ibus-rime-src-$IBUS_RIME_VERSION
DEVROOT=$BUILD_DIR/devroot

if [ ! -f "$SRC_DIR/rime_engine.c" ]; then
    echo "请先运行 $ROOT_DIR/scripts/build-ibus-rime-patched.sh" >&2
    exit 1
fi

MULTIARCH=$(gcc -print-multiarch 2>/dev/null || true)
[ -n "$MULTIARCH" ] || MULTIARCH=$(ls /usr/lib 2>/dev/null | grep -m1 'linux-gnu$' || true)

if pkg-config --exists ibus-1.0 2>/dev/null; then
    IBUS_CFLAGS="$(pkg-config --cflags ibus-1.0)"
    IBUS_LIBS="$(pkg-config --libs ibus-1.0)"
else
    IBUS_CFLAGS="-I$DEVROOT/usr/include/ibus-1.0 -I$DEVROOT/usr/include"
    IBUS_LIBS=$(ls /usr/lib/"$MULTIARCH"/libibus-1.0.so.5* 2>/dev/null | head -n 1 || true)
    if [ -z "$IBUS_LIBS" ]; then
        echo "缺少 ibus 开发头文件或运行时库。" >&2
        exit 1
    fi
fi

if pkg-config --exists rime 2>/dev/null; then
    RIME_CFLAGS="$(pkg-config --cflags rime)"
    RIME_LIBS="$(pkg-config --libs rime)"
else
    RIME_CFLAGS="-I$DEVROOT/usr/include"
    RIME_LIBS=$(ls /usr/lib/"$MULTIARCH"/librime.so.1* 2>/dev/null | head -n 1 || true)
fi

TMP_DIR=$(mktemp -d /tmp/ibus-rime-patch-test-XXXXXX)
trap 'rm -rf "$TMP_DIR"' EXIT

# shellcheck disable=SC2086
gcc -O1 -I"$SRC_DIR" -I"$BUILD_DIR" \
    $IBUS_CFLAGS $RIME_CFLAGS $(pkg-config --cflags glib-2.0 gobject-2.0 gio-2.0) \
    "$ROOT_DIR/patches/test_rime_engine.c" "$SRC_DIR/rime_settings.c" \
    -o "$TMP_DIR/test_rime_engine" \
    $RIME_LIBS $(pkg-config --libs glib-2.0 gobject-2.0 gio-2.0) $IBUS_LIBS

MARKER=$TMP_DIR/marker
cat > "$TMP_DIR/launch.sh" <<EOF
#!/bin/sh
echo launched > "$MARKER"
EOF
chmod +x "$TMP_DIR/launch.sh"
"$TMP_DIR/test_rime_engine" "$MARKER" "$TMP_DIR/launch.sh"
echo "PATCH_VERIFY_OK"
