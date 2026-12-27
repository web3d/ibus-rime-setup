#!/bin/sh
# 在目标发行版容器内执行：安装依赖 -> 拉取对应版本 ibus-rime 源构建补丁引擎 ->
# 验证补丁 -> 基础测试 -> 生成 .deb
# 用法：ci-build-in-container.sh <distro-suffix>
set -eu

SUFFIX=${1:?usage: $0 <distro-suffix>}
export DEBIAN_FRONTEND=noninteractive

apt-get update
apt-get install -y --no-install-recommends \
    ca-certificates git patch build-essential pkg-config \
    python3 python3-gi gir1.2-gtk-3.0 python3-yaml \
    librime-bin ibus-rime \
    libglib2.0-dev librime-dev libibus-1.0-dev libnotify-dev libgdk-pixbuf-2.0-dev \
    dpkg-dev

RIME_VER=$(apt-cache policy ibus-rime | awk '/Candidate:/ {print $2}' | cut -d- -f1)
if [ -z "$RIME_VER" ] || [ "$RIME_VER" = "(none)" ]; then
    echo "无法从 apt 获取 ibus-rime 候选版本" >&2
    exit 1
fi
export IBUS_RIME_VERSION="$RIME_VER"
echo ">>> 目标发行版 ibus-rime 版本: $RIME_VER"

./scripts/build-ibus-rime-patched.sh
./scripts/verify-ibus-rime-patched.sh

python3 -m py_compile ibus_rime_setup_main.py $(find ibus_rime_setup -name '*.py')
python3 -m unittest -v \
    tests.test_core.I18nTest \
    tests.test_core.CustomFileTest \
    tests.test_core.ReloadEngineTest

./scripts/build-deb.sh "$SUFFIX"

# 安装/卸载冒烟测试：验证 postinst 安装补丁引擎并备份原引擎、prerm 正确恢复
DEB=$(ls dist/ibus-rime-setup_*~"${SUFFIX}"_*.deb | head -n 1)
ENGINE=/usr/lib/ibus-rime/ibus-engine-rime
ORIG_MD5=$(md5sum "$ENGINE" | awk '{print $1}')
apt-get install -y "$PWD/$DEB"
test -x /usr/libexec/ibus-setup-rime
cmp -s "$ENGINE" /usr/lib/ibus-rime-setup/ibus-engine-rime
test -f "$ENGINE.orig"
test "$(md5sum "$ENGINE.orig" | awk '{print $1}')" = "$ORIG_MD5"
/usr/libexec/ibus-setup-rime --version
grep -q '^Exec=/usr/libexec/ibus-setup-rime' /usr/share/applications/ibus-setup-rime.desktop
apt-get purge -y ibus-rime-setup
test "$(md5sum "$ENGINE" | awk '{print $1}')" = "$ORIG_MD5"
test ! -e "$ENGINE.orig"
echo "DEB_INSTALL_VERIFY_OK"
