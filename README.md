# ibus-rime-setup

> GUI虽然容易过时，但我需要先看到它才能懂它。

参照 IBus 设置面板（`ibus-setup`）为 **ibus-rime** 开发的图形化参数设置面板。

ibus-rime 本身没有设置界面，所有配置都要手改 `~/.config/ibus/rime/*.custom.yaml` 再重新部署。
本工具提供一个 GTK3 界面的面板：可以出现在 `ibus-setup` 的 Rime 引擎「首选项」按钮、GNOME 设置的输入源菜单「首选项」、GNOME 顶部通知区域的输入法下拉菜单「设置」，也可以独立启动。

仓库：<https://github.com/web3d/ibus-rime-setup>

## 支持的发行版与依赖

面板本体依赖：Python ≥ 3.10（`from __future__ import annotations` + `X | None` 类型写法）、PyGObject + GTK 3、PyYAML、`rime_deployer` / `rime_dict_manager`（`librime-bin`）、`ibus-rime`（≥ 1.4.0）。
补丁引擎在每个目标发行版内从源码重新编译，链接该发行版自己的 `librime` / `libibus` / `libnotify`，因此不存在跨发行版 ABI 问题。

GitHub Actions（[.github/workflows/build-packages.yml](.github/workflows/build-packages.yml)）按以下矩阵构建 `.deb`（amd64）：

| 目标 | 镜像 | Python | ibus-rime（构建源码版本） | GNOME 输入源首选项入口 |
| --- | --- | --- | --- | --- |
| Ubuntu 22.04 (jammy) | `ubuntu:22.04` | 3.10 | 1.5.0 | 需要 GNOME ≥ 41（Ubuntu 22.04 为 42 ✓） |
| Ubuntu 24.04 (noble) | `ubuntu:24.04` | 3.12 | 1.5.0 | 需要 GNOME ≥ 41（Ubuntu 24.04 为 46 ✓） |
| Ubuntu 26.04 (resolute) | `ubuntu:26.04` | 3.14 | 1.6.0 | 需要 GNOME ≥ 41（Ubuntu 26.04 为 50 ✓） |
| Debian 12 (bookworm) | `debian:12` | 3.11 | 1.5.0 | GNOME 43 ✓ |
| Debian 13 (trixie) | `debian:13` | 3.13 | 1.5.1 | GNOME 48 ✓ |

说明：
- 补丁引擎补丁已验证可无冲突应用到 ibus-rime 的 1.4.0 / 1.5.0 / 1.5.1 / 1.6.0 / 1.6.1 源码标签；构建脚本按目标发行版 `apt-cache policy ibus-rime` 的候选版本自动选择对应的上游源码标签。
- GNOME 设置 → 键盘 → 输入源 → 三点菜单的「首选项」入口需要 gnome-control-center ≥ 41；更老的桌面（如 Debian 11 的 GNOME 3.38）没有该菜单项，但仍可通过输入法下拉菜单的「设置」、IBus 首选项或直接运行 `/usr/libexec/ibus-setup-rime` 打开面板。
- 未列入矩阵的旧版本（Ubuntu 20.04 已 EOL、Python 3.8；Debian 11 已 EOL）不在支持范围内；Debian testing/sid（当前 ibus-rime 1.6.1）理论上可用构建脚本本地构建，但不在正式支持矩阵中。

## 通过 GitHub Actions 构建分发包

- 推送到 `main` 分支或手动 `workflow_dispatch`：在 ubuntu-latest 上用 Docker 分别启动 5 个目标发行版容器，安装依赖、按目标版本拉取 ibus-rime 源码并打补丁、运行补丁验证与核心测试，再生成 `dist/ibus-rime-setup_<版本>-1.<发行版>_amd64.deb`，上传为 Actions artifacts。
- 推送 `v*` 标签：额外创建/更新 GitHub Release 并上传全部 `.deb`。
- 本地可复现单发行版构建（需 Docker）：

```sh
docker run --rm -v "$PWD:/src" -w /src ubuntu:22.04 \
  sh -c './scripts/ci-build-in-container.sh ubuntu22.04'
# 生成 dist/ibus-rime-setup_0.3.0-1.ubuntu22.04_amd64.deb
```

安装构建产物（会自动拉取运行依赖）：

```sh
sudo apt install ./dist/ibus-rime-setup_0.3.0-1.ubuntu24.04_amd64.deb
```

已发布产物可在 <https://github.com/web3d/ibus-rime-setup/releases> 下载。

`.deb` 的 postinst 会把原 `/usr/lib/ibus-rime/ibus-engine-rime` 备份为 `.orig` 后安装补丁引擎；`prerm` 在卸载时恢复原引擎。系统升级 `ibus-rime` 包后，可执行 `sudo dpkg-reconfigure ibus-rime-setup` 重新套用补丁。安装后重启 Rime 引擎使输入法菜单「设置」入口生效。

## 功能

窗口为一个 8 页 Notebook，底部是「放弃更改 / 应用并部署 / 关闭」操作栏：

| 页面 | 编辑文件 | 内容 |
| --- | --- | --- |
| 常规 | `default.custom.yaml` | `menu/page_size`、`switcher/*`（标题、快捷键、记忆选项、折叠/简写、分隔符）、`ascii_composer`（Caps Lock 行为与 6 个切换键行为） |
| 外观 | `ibus_rime.custom.yaml` | `style/horizontal`、`inline_preedit`、`preedit_style`、`cursor_type`、`color_scheme` |
| 输入方案 | `default.custom.yaml` | `schema_list` 增删、排序；查看方案说明；立即切换当前方案；跳转编辑方案选项 |
| 方案选项 | `<方案ID>.custom.yaml` | `switches/@N/reset`；动态生成 `translator` / `grammar` / `speller` / `reverse_lookup` / `custom_phrase` 等 section 下的全部标量、布尔、整数与字符串列表字段 |
| 按键 | `default.custom.yaml` | `key_binder` 8 个预设勾选、自定义绑定增删改（accept / send|select|toggle / when）、`selector/bindings`、`recognizer/patterns` |
| 标点 | `default.custom.yaml` | `punctuator/full_shape` 与 `punctuator/half_shape` 的按键→输出映射（YAML 编辑，带语法校验与回显） |
| 高级 | 任意 `*.custom.yaml` | 直接编辑任意文件的 `patch` 内容（覆盖表单未列出的全部配置项，如 `punctuator/symbols`、引擎组件、模糊音等），按差异合并 |
| 维护 | — | 界面语言切换；目录与组件版本；应用并部署、重新部署、同步用户词库、重载引擎、重启 IBus、打开用户配置目录；带日志输出 |

按钮「…」可捕获按键组合（如 `Control+grave`、`Shift+Tab`、`F4`），与 ibus-setup 的快捷键录入方式一致。

## 界面语言

支持中文（`zh_CN`）与英文（`en_US`）两套完整界面；中文界面不混入英文配置标识符（配置键名只出现在高级/标点 YAML 编辑区和文件路径中）。

- 默认语言：`--lang` 参数 > 环境变量 `IBUS_RIME_SETUP_LANG` > 保存的偏好（`维护` 页可切换，写入 `~/.config/ibus-rime-setup/language`）> 系统 locale（`zh*`→中文，`en*`→英文，无法判断时默认中文）。
- 切换后立即重建全部页面；有未保存修改时会要求先应用或放弃。

```sh
./bin/ibus-setup-rime --lang en
IBUS_RIME_SETUP_LANG=zh_CN ./bin/ibus-setup-rime
```

### 「应用并部署」做了什么

1. 校验各页面待提交内容（标点 YAML、高级 YAML 解析等），失败则中止且不写文件。
2. **预检**：把用户目录的 YAML 与现有 `build/` 复制到临时目录，写入待提交的 custom 文件后调用 `rime_deployer --build` 试部署；失败则不改动真实配置。
3. 写入有变化的 `*.custom.yaml`（原子替换，保留文件头部注释；无修改的键不会丢失）。
4. 对真实用户目录执行 `rime_deployer --build ~/.config/ibus/rime /usr/share/rime-data ~/.config/ibus/rime/build`。
5. 若当前正在使用 Rime，结束 `ibus-engine-rime` 并用 `ibus engine rime` 重新拉起（ibus-rime 会在启动时重新加载默认配置并编译 `ibus_rime.custom.yaml`）；否则清理残留进程，下次切换到 Rime 时生效。

「放弃更改」会丢弃内存中的全部修改并重新从磁盘加载；关闭窗口时如存在未应用修改会询问。

## 安装与卸载

依赖（Ubuntu/Debian 包名）：

```sh
sudo apt install python3-gi gir1.2-gtk-3.0 python3-yaml librime-bin
```

安装（写入 `/usr/libexec/ibus-setup-rime`、`/usr/share/ibus-rime-setup`、桌面入口，需要 root）：

```sh
cd ibus-rime-setup
# 先以普通用户构建带「设置」菜单入口的 ibus-rime 引擎（输出 build/ibus-engine-rime）
./scripts/build-ibus-rime-patched.sh
# 再安装面板、桌面入口及补丁引擎（原始引擎备份为 ibus-engine-rime.orig）
sudo ./install.sh
```

`build-ibus-rime-patched.sh` 会拉取 `rime/ibus-rime` 1.6.0 源码并应用
`patches/ibus-rime-settings-menu.patch`；缺少 `libibus-1.0-dev` / `libnotify-dev` /
`libgdk-pixbuf-2.0-dev` 时，脚本会用 `apt-get download` 解压 `.deb` 中的头文件到
`build/devroot`（不安装到系统、不需要 root），仅 `glib` 与 `librime` 开发文件需要本机已有
（`sudo apt install libglib2.0-dev librime-dev`）。

安装脚本会写入两个桌面文件：

- `/usr/share/applications/ibus-setup-rime.desktop`（`NoDisplay=true`，供 GNOME 设置按 `ibus-setup-<引擎名>.desktop` 规则查找）
- `/usr/share/applications/ibus-rime-setup.desktop`（可出现在应用菜单/搜索中的独立入口）

### 三种打开方式

1. **GNOME 顶部通知区域的输入法下拉菜单**：选中 `Chinese (Rime)` 时，在「部署」「同步」下方新增 **设置** 项，点击直接打开面板。
   该项由补丁后的 ibus-rime 引擎作为 IBus 属性 `setup` 暴露（与「部署」「同步」同一机制），安装在 `/usr/lib/ibus-rime/ibus-engine-rime`；原始二进制备份在 `ibus-engine-rime.orig`。
   安装/更新后需重启 Rime 引擎使新菜单生效（面板「维护 → 重新启动 Rime 引擎」或重新切换输入法）；
   系统更新 `ibus-rime` 包可能覆盖该二进制，届时重新运行 `sudo ./install.sh` 即可。
   `uninstall.sh` 会自动恢复原始引擎。
2. **GNOME 设置**：设置 → 键盘（Keyboard）→ 输入源（Input Sources）→ `Chinese (Rime)` 右侧三点菜单 → **Preferences / 首选项**。
   GNOME Control Center 会按 `ibus-setup-<IBus 引擎名>.desktop` 查找桌面文件（Rime 的引擎名是 `rime`，因此需要 `ibus-setup-rime.desktop`）；安装脚本已经写好该文件，不需要改 `rime.xml` 或 `ibus-setup`。
3. **IBus 首选项**：`ibus-setup` → 输入法 → 选中「中文 (Rime) / rime」→ 点击「首选项」。ibus-setup 检测到 `/usr/libexec/ibus-setup-rime` 后会自动启用该按钮。
4. 直接运行 `/usr/libexec/ibus-setup-rime`，或在应用菜单里找「Rime 输入法设置」。

卸载：

```sh
sudo ./uninstall.sh
```

卸载会移除程序、launcher、桌面入口并恢复原始 ibus-rime 引擎，不会删除 `~/.config/ibus/rime` 下的用户配置。

## 开发与测试

直接运行（无需安装）：

```sh
python3 -m ibus_rime_setup
# 或
./bin/ibus-setup-rime --user-data-dir /path/to/rime --shared-data-dir /usr/share/rime-data
```

测试（核心测试用临时目录跑真实的 `rime_deployer --build`；UI 测试需要图形显示环境，在临时副本上操作，引擎重载被替换为替身）：

```sh
python3 -m unittest discover -s tests -v
# 或分开运行
python3 -m unittest -v tests.test_core           # 配置模型 / 部署 / i18n / 引擎重载逻辑
python3 -m unittest -v tests.test_ui_flow        # 界面流程（编辑、应用、放弃、语言切换）
python3 -m unittest -v tests.test_all_parameters # 全量参数回归：逐页点击/切换每个控件并应用验证
```

`tests/test_all_parameters.py` 是保留的**全量参数点击回归脚本**：
- 在临时用户目录复制你的配置与 `build/`，真实调用 `rime_deployer --build`（引擎重载替换为替身）；
- 依次操作常规、外观、输入方案（含添加/移除方案对话框）、方案选项（遍历当前方案列表中的每个方案、每个开关与每个字段）、按键（预设、自定义绑定/选择器/识别器的新增/编辑/删除对话框）、标点（全角/半角）、高级（每个 custom 文件）、维护（部署/同步/重载/重启/打开目录）；
- 每次应用后核对 `build/` 编译产物与预期值一致，并检查方案选项页的控件集合覆盖该方案所有可表单化的字段；
- 运行后不会触碰真实的 `~/.config/ibus/rime`。

`install.sh` 支持 `DESTDIR=/tmp/stage` 做打包预演。

验证输入法菜单「设置」补丁引擎（会实际初始化引擎属性列表并触发外部启动命令）：

```sh
./scripts/verify-ibus-rime-patched.sh
# 预期输出含 prop[3] key=setup label=设置 与 PATCH_VERIFY_OK
```

## 参数覆盖说明

**已表单可视化：**

- `default.yaml` 全部用户参数：`menu/page_size`、`switcher/*`（6 项）、`ascii_composer/good_old_caps_lock` 与 6 个 `switch_key`、`schema_list`、`key_binder/bindings`（8 个预设 + 自定义绑定）、`selector/bindings`、`recognizer/patterns`、`punctuator/full_shape` 与 `half_shape`（YAML 映射编辑）。
- `ibus_rime.yaml` 全部 5 项 `style/*`。
- 方案级：`switches/@N/reset`，以及 `translator`、`grammar`、`speller`、`reverse_lookup`、`custom_phrase`、`simplifier` 等 section 下全部标量/布尔/整数/字符串列表字段（当前方案的每个叶子都有表单控件）。

**未做表单控件、但可在「高级」页以原始 YAML 编辑**（均为高级/内部项）：

- `engine` 管线（`filters` / `processors` / `segmentors` / `translators`）；
- `punctuator/symbols`（`luna_pinyin` 的数字/符号表，dict-of-list）；
- 方案级 `key_binder` / `recognizer` / `selector` / `menu` / `punctuator` 的 `import_preset` 或全局项的局部覆盖；
- `abc_segmentor/extra_tags`（`stroke` 内部标签）；
- `schema` 元数据（`name` / `schema_id` / `version` / `author` / `description`）只读展示，不属于可调参数；
- `config_version` 为 librime 内部版本号，不提供编辑。

## 重要提示

- 面板直接修改你的 Rime 配置。首次使用前建议自行备份 `~/.config/ibus/rime`（例如 `cp -a ~/.config/ibus/rime ~/.config/ibus/rime.bak`）。
- `ibus_rime.custom.yaml` 不会由 `rime_deployer` 编译：`build/ibus_rime.yaml` 是 ibus-rime 引擎启动时自己读取并编译的，所以修改外观后必须经过「应用并部署」（内部会重启引擎）才生效。
- `key_binder/bindings/__patch` 不能通过 custom patch 直接覆盖（librime 会报 incompatible node type）。本工具在修改按键相关设置时，会把当前启用的预设展开成完整的 `key_binder/bindings` 列表写入 `default.custom.yaml`（这样预设不再随系统 `key_bindings.yaml` 更新，界面中有提示）。
- 方案选项页只列出 `<方案ID>.custom.yaml` 中可表单化的 section 字段；`engine`、`punctuator/symbols` 等未列出的项可在「高级」页直接编辑。
- 方案列表/方案选项覆盖了 `default.custom.yaml` 与 `<方案ID>.custom.yaml`，其余自定义文件（如额外的 `.schema.yaml`）本工具不改动。
