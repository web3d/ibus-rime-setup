#!/bin/sh
# 安装 ibus-rime-setup：把面板安装为 ibus-setup 的引擎首选项（ibus-setup-rime）。
set -eu

SRC_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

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

missing=""
if command -v dpkg-query >/dev/null 2>&1; then
    for pkg in python3-gi gir1.2-gtk-3.0 python3-yaml librime-bin; do
        if ! dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -q 'install ok installed'; then
            missing="$missing $pkg"
        fi
    done
fi
if [ -n "$missing" ]; then
    echo "警告：缺少运行依赖，请先安装：sudo apt install$missing" >&2
fi

echo "安装程序文件到 $DATA_DIR ..."
mkdir -p "$DATA_DIR"
rm -rf "$DATA_DIR/ibus_rime_setup"
cp "$SRC_DIR/ibus_rime_setup_main.py" "$DATA_DIR/ibus_rime_setup_main.py"
cp -R "$SRC_DIR/ibus_rime_setup" "$DATA_DIR/ibus_rime_setup"
find "$DATA_DIR" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
find "$DATA_DIR" -name '*.pyc' -delete 2>/dev/null || true

echo "安装首选项入口到 $LIBEXEC_DIR/ibus-setup-rime ..."
mkdir -p "$LIBEXEC_DIR"
install -m 755 "$SRC_DIR/bin/ibus-setup-rime" "$LIBEXEC_DIR/ibus-setup-rime"

PATCHED_ENGINE="$SRC_DIR/build/ibus-engine-rime"
if [ -f "$PATCHED_ENGINE" ]; then
    echo "安装带「设置」菜单入口的 ibus-rime 引擎 ..."
    ENGINE_DIR="$DESTDIR/usr/lib/ibus-rime"
    mkdir -p "$ENGINE_DIR"
    STOCK_ENGINE="$ENGINE_DIR/ibus-engine-rime.orig"
    if [ ! -e "$STOCK_ENGINE" ] && [ -e "$ENGINE_DIR/ibus-engine-rime" ]; then
        cp -a "$ENGINE_DIR/ibus-engine-rime" "$STOCK_ENGINE"
    fi
    install -m 755 "$PATCHED_ENGINE" "$ENGINE_DIR/ibus-engine-rime"
    installed_ver=""
    if command -v dpkg-query >/dev/null 2>&1; then
        installed_ver=$(dpkg-query -W -f='${Version}' ibus-rime 2>/dev/null || true)
    fi
    case "$installed_ver" in
        1.6.0*) ;;
        *) echo "提示：补丁引擎基于 ibus-rime 1.6.0 构建，本机 ibus-rime 版本为 '${installed_ver:-未知}'；若不兼容可运行 uninstall.sh 恢复原引擎。" >&2 ;;
    esac
else
    echo
    echo "提示：未找到 build/ibus-engine-rime，跳过输入法菜单「设置」入口的引擎安装。"
    echo "      如需该入口，请先以普通用户运行："
    echo "        $SRC_DIR/scripts/build-ibus-rime-patched.sh"
    echo "      然后重新运行 sudo $0"
fi

mkdir -p "$APPS_DIR"
# GNOME 设置 → 键盘 → 输入源 → 三点菜单 → 首选项，会查找 ibus-setup-<引擎名>.desktop
cat > "$APPS_DIR/ibus-setup-rime.desktop" <<EOF
[Desktop Entry]
Name=IBus Rime Setup
Name[zh_CN]=Rime 输入法设置
Comment=Set Rime Preferences
Comment[zh_CN]=设置 Rime 输入法首选项
Exec=$REAL_LIBEXEC/ibus-setup-rime
Icon=/usr/share/ibus-rime/icons/rime.png
NoDisplay=true
Terminal=false
Type=Application
StartupNotify=true
Categories=Settings;
EOF

# 独立应用入口（可出现在应用菜单/搜索中）
cat > "$APPS_DIR/ibus-rime-setup.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Rime Preferences
Name[zh_CN]=Rime 输入法设置
Comment=Settings panel for ibus-rime
Comment[zh_CN]=ibus-rime 图形化设置面板
Exec=$REAL_LIBEXEC/ibus-setup-rime
Icon=/usr/share/ibus-rime/icons/rime.png
Terminal=false
Categories=Settings;DesktopSettings;
EOF

echo
echo "安装完成。"
echo "使用方式："
echo "  1) GNOME 设置 → 键盘 → 输入源 → Rime 三点菜单 → 首选项"
echo "  2) IBus 首选项 / ibus-setup → 输入法 → 选中 Rime → 点击「首选项」"
echo "  3) 或直接运行：$REAL_LIBEXEC/ibus-setup-rime"
echo
echo "提示：如正在使用 Rime，请重启 Rime 引擎使输入法菜单中的「设置」入口生效："
echo "      打开 Rime 输入法设置 → 维护 → 重新启动 Rime 引擎"
