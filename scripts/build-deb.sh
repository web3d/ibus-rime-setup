#!/bin/sh
# 打包当前构建（面板 + 补丁 ibus-rime 引擎）为 .deb
# 用法：scripts/build-deb.sh [distro-suffix]
# 环境变量：VERSION（默认读取 ibus_rime_setup/__init__.py）、ARCH（默认 dpkg 架构）
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
SUFFIX=${1:-local}
PKG_NAME=ibus-rime-setup
VERSION=${VERSION:-$(python3 - "$ROOT_DIR" <<'PY'
import re
import sys
from pathlib import Path
text = (Path(sys.argv[1]) / "ibus_rime_setup" / "__init__.py").read_text(encoding="utf-8")
m = re.search(r'__version__\s*=\s*"([^"]+)"', text)
print(m.group(1) if m else "0.0.0")
PY
)}
ARCH=${ARCH:-$(dpkg --print-architecture)}
DEB_VERSION="${VERSION}-1~${SUFFIX}"
DIST_DIR=$ROOT_DIR/dist
STAGE=$ROOT_DIR/build/deb/$SUFFIX
OUT=$DIST_DIR/${PKG_NAME}_${DEB_VERSION}_${ARCH}.deb
PATCHED_ENGINE=$ROOT_DIR/build/ibus-engine-rime

if [ ! -f "$PATCHED_ENGINE" ]; then
    echo "缺少补丁引擎 $PATCHED_ENGINE；请先运行 scripts/build-ibus-rime-patched.sh" >&2
    exit 1
fi

rm -rf "$STAGE"
mkdir -p "$STAGE/DEBIAN" \
         "$STAGE/usr/share/ibus-rime-setup" \
         "$STAGE/usr/libexec" \
         "$STAGE/usr/share/applications" \
         "$STAGE/usr/lib/ibus-rime-setup" \
         "$STAGE/usr/share/doc/ibus-rime-setup"

# 程序与启动器
cp "$ROOT_DIR/ibus_rime_setup_main.py" "$STAGE/usr/share/ibus-rime-setup/"
cp -R "$ROOT_DIR/ibus_rime_setup" "$STAGE/usr/share/ibus-rime-setup/"
find "$STAGE/usr/share/ibus-rime-setup" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
find "$STAGE/usr/share/ibus-rime-setup" -name '*.pyc' -delete 2>/dev/null || true
install -m 755 "$ROOT_DIR/bin/ibus-setup-rime" "$STAGE/usr/libexec/ibus-setup-rime"

# 桌面入口
sed 's#@LIBEXEC_DIR@#/usr/libexec#g' "$ROOT_DIR/data/ibus-setup-rime.desktop.in" \
    > "$STAGE/usr/share/applications/ibus-setup-rime.desktop"
sed 's#@LIBEXEC_DIR@#/usr/libexec#g' "$ROOT_DIR/data/ibus-rime-setup.desktop.in" \
    > "$STAGE/usr/share/applications/ibus-rime-setup.desktop"
chmod 644 "$STAGE/usr/share/applications/"*.desktop

# 补丁 ibus-rime 引擎（放在独立路径，避免与 ibus-rime 包文件冲突；由 postinst 安装并备份原引擎）
install -m 755 "$PATCHED_ENGINE" "$STAGE/usr/lib/ibus-rime-setup/ibus-engine-rime"

# 文档
cp "$ROOT_DIR/README.md" "$STAGE/usr/share/doc/ibus-rime-setup/README.md"
cat > "$STAGE/usr/share/doc/ibus-rime-setup/copyright" <<'EOF'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: ibus-rime-setup
Source: https://github.com/web3d/ibus-rime-setup

Files: *
Copyright: 2026 web3d
License: GPL-3.0-or-later

Files: usr/lib/ibus-rime-setup/ibus-engine-rime
Copyright: 2007-2024 Rime developers
License: GPL-3.0-or-later
Comment: Patched build of ibus-rime (https://github.com/rime/ibus-rime)
 with an extra "Settings" menu property.
EOF

# maintainer scripts
cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e

ENGINE=/usr/lib/ibus-rime/ibus-engine-rime
PATCHED=/usr/lib/ibus-rime-setup/ibus-engine-rime
BACKUP="$ENGINE.orig"

if [ "$1" = "configure" ] && [ -x "$PATCHED" ] && [ -d /usr/lib/ibus-rime ]; then
    stock_md5=""
    if [ -f /var/lib/dpkg/info/ibus-rime.md5sums ]; then
        stock_md5=$(awk '$2 == "usr/lib/ibus-rime/ibus-engine-rime" {print $1}' \
            /var/lib/dpkg/info/ibus-rime.md5sums | head -n 1 || true)
    fi
    current_md5=""
    if [ -f "$ENGINE" ]; then
        current_md5=$(md5sum "$ENGINE" | awk '{print $1}')
    fi
    if [ -f "$ENGINE" ] && [ -n "$stock_md5" ] && [ "$current_md5" = "$stock_md5" ]; then
        # 当前是 ibus-rime 原版引擎：更新备份后安装补丁版
        cp -a "$ENGINE" "$BACKUP"
    elif [ -f "$ENGINE" ] && { [ -z "$stock_md5" ] || [ "$current_md5" != "$stock_md5" ]; } \
         && ! cmp -s "$ENGINE" "$PATCHED" && [ ! -e "$BACKUP" ]; then
        # 既不是原版也不是当前补丁版且没有备份：保留该文件作为备份，避免丢失
        cp -a "$ENGINE" "$BACKUP"
    fi
    install -m 755 "$PATCHED" "$ENGINE"
fi
exit 0
EOF

cat > "$STAGE/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e

ENGINE=/usr/lib/ibus-rime/ibus-engine-rime
PATCHED=/usr/lib/ibus-rime-setup/ibus-engine-rime
BACKUP="$ENGINE.orig"

case "$1" in
    remove|deconfigure)
        if [ -f "$BACKUP" ]; then
            if [ ! -e "$ENGINE" ] || { [ -f "$PATCHED" ] && cmp -s "$ENGINE" "$PATCHED"; }; then
                mv -f "$BACKUP" "$ENGINE"
            else
                rm -f "$BACKUP"
            fi
        fi
        ;;
esac
exit 0
EOF
chmod 755 "$STAGE/DEBIAN/postinst" "$STAGE/DEBIAN/prerm"

INSTALLED_SIZE=$(du -sk "$STAGE" | awk '{print $1}')
cat > "$STAGE/DEBIAN/control" <<EOF
Package: $PKG_NAME
Version: $DEB_VERSION
Architecture: $ARCH
Maintainer: web3d <web3d@live.cn>
Section: utils
Priority: optional
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, python3-yaml, librime-bin, ibus-rime (>= 1.4.0)
Recommends: gnome-control-center
Installed-Size: $INSTALLED_SIZE
Homepage: https://github.com/web3d/ibus-rime-setup
Description: graphical settings panel for ibus-rime
 A GTK3 configuration panel for ibus-rime modeled after the IBus
 preferences, with Chinese and English UI. It also ships a patched
 ibus-rime engine adding a Settings entry to the input-source menu.
EOF

mkdir -p "$DIST_DIR"
rm -f "$OUT"
dpkg-deb --build --root-owner-group "$STAGE" "$OUT" >/dev/null
echo "已生成：$OUT"
