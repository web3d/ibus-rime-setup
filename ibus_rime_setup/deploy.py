"""调用外部 Rime / IBus 工具：部署、同步、切换方案、重载引擎。"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from .i18n import t
from .rimeconfig import RimePaths


@dataclass
class CommandResult:
    ok: bool
    output: str
    returncode: int = 0


def _find_tool(name: str, fallbacks: tuple[str, ...] = ()) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    for cand in fallbacks:
        if Path(cand).exists():
            return cand
    return None


def rime_deployer_path() -> str | None:
    return _find_tool("rime_deployer", ("/usr/bin/rime_deployer",))


def rime_dict_manager_path() -> str | None:
    return _find_tool("rime_dict_manager", ("/usr/bin/rime_dict_manager",))


def _run(cmd: list[str], *, cwd: str | os.PathLike | None = None,
         timeout: float = 60.0) -> CommandResult:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        return CommandResult(False, t("deploy.missing_exe", filename=exc.filename), 127)
    except subprocess.TimeoutExpired:
        return CommandResult(False, t("deploy.timeout", cmd=" ".join(cmd)), 124)
    except OSError as exc:
        return CommandResult(False, t("deploy.exec_failed", error=str(exc)), 1)
    output = ((proc.stdout or "") + (proc.stderr or "")).strip()
    return CommandResult(proc.returncode == 0, output, proc.returncode)


def run_deploy(paths: RimePaths, *, user_dir: Path | None = None,
               shared_dir: Path | None = None,
               build_dir: Path | None = None) -> CommandResult:
    exe = rime_deployer_path()
    if not exe:
        return CommandResult(False, t("deploy.not_found_deployer"), 127)
    user = user_dir or paths.user_dir
    shared = shared_dir or paths.shared_dir
    build = build_dir or (user / "build" if user_dir else paths.build_dir)
    if not shared.exists():
        return CommandResult(False, t("deploy.shared_missing", path=shared), 1)
    build.mkdir(parents=True, exist_ok=True)
    res = _run([exe, "--build", str(user), str(shared), str(build)], timeout=120)
    if res.ok and not res.output:
        res.output = t("deploy.deploy_done")
    return res


def preflight_deploy(paths: RimePaths, pending_writes: dict[Path, str]) -> CommandResult:
    """把用户目录的 YAML 复制到临时目录，写入待提交内容后试部署，避免写坏真实配置。"""
    exe = rime_deployer_path()
    if not exe:
        return CommandResult(False, t("deploy.not_found_deployer"), 127)
    if not paths.user_dir.exists():
        return CommandResult(False, t("deploy.user_missing", path=paths.user_dir), 1)
    with tempfile.TemporaryDirectory(prefix="rime-setup-preflight-") as tmp:
        tmp_dir = Path(tmp)
        for entry in paths.user_dir.iterdir():
            if entry.is_file() and entry.suffix in (".yaml", ".txt"):
                try:
                    shutil.copy2(entry, tmp_dir / entry.name)
                except OSError:
                    pass
        # 复用现有 build 产物（prism/table 二进制）以加快预检；配置源变化仍会触发重编
        build_dir = tmp_dir / "build"
        if paths.build_dir.is_dir():
            try:
                shutil.copytree(paths.build_dir, build_dir, dirs_exist_ok=True)
            except OSError:
                build_dir.mkdir(parents=True, exist_ok=True)
        # 把待写入内容按相对路径放到临时目录
        for path, text in pending_writes.items():
            try:
                rel = Path(path).resolve().relative_to(paths.user_dir.resolve())
            except ValueError:
                return CommandResult(False, t("deploy.pending_outside", path=path), 1)
            target = tmp_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        rel = _run([exe, "--build", str(tmp_dir), str(paths.shared_dir), str(build_dir)], timeout=120)
        if rel.ok and not rel.output:
            rel.output = t("deploy.preflight_done")
        return rel


def run_sync(paths: RimePaths) -> CommandResult:
    exe = rime_dict_manager_path()
    if not exe:
        return CommandResult(False, t("deploy.not_found_dict_manager"), 127)
    res = _run([exe, "--sync"], cwd=paths.user_dir, timeout=120)
    if res.ok and not res.output:
        res.output = t("deploy.sync_done")
    return res


def set_active_schema(paths: RimePaths, schema_id: str) -> CommandResult:
    exe = rime_deployer_path()
    if not exe:
        return CommandResult(False, t("deploy.not_found_deployer"), 127)
    res = _run([exe, "--set-active-schema", schema_id], cwd=paths.user_dir, timeout=30)
    if res.ok and not res.output:
        res.output = t("deploy.active_set", schema=schema_id)
    return res


def ibus_current_engine() -> str | None:
    exe = shutil.which("ibus")
    if not exe:
        return None
    res = _run([exe, "engine"], timeout=10)
    if not res.ok:
        return None
    return res.output.strip().splitlines()[-1].strip() if res.output.strip() else ""


def rime_engine_pids() -> list[int]:
    """扫描 /proc 找 ibus-engine-rime 进程。"""
    pids: list[int] = []
    proc = Path("/proc")
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            cmdline = (entry / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        for arg in cmdline:
            if arg.endswith(b"/ibus-engine-rime"):
                pids.append(int(entry.name))
                break
    return pids


def reload_engine() -> CommandResult:
    """重启独立引擎进程让新的 build 生效。

    若当前正使用 rime，先结束 ibus-engine-rime，再用 `ibus engine rime` 重新拉起；
    若当前不是 rime，只需结束残留引擎进程，下次切换时自然加载新配置。
    """
    ibus = shutil.which("ibus")
    current = ibus_current_engine() or ""
    killed = rime_engine_pids()
    for pid in killed:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except PermissionError:
            return CommandResult(False, t("deploy.kill_failed", pid=pid), 1)
    deadline = time.time() + 2.0
    while time.time() < deadline and rime_engine_pids():
        time.sleep(0.05)
    for pid in rime_engine_pids():
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    if not ibus:
        return CommandResult(False, t("deploy.no_ibus"), 127)
    if current.split(":")[0] == "rime" or current == "rime":
        # 注意：ibus CLI 在「引擎已经是 rime」时通常返回 1（无输出），但输入上下文重建
        # 仍会重新拉起已退出的引擎进程；因此以「引擎进程是否重新出现」为判据。
        res = _run([ibus, "engine", "rime"], timeout=15)
        deadline = time.time() + 3.0
        while time.time() < deadline and not rime_engine_pids():
            time.sleep(0.05)
        if rime_engine_pids():
            return CommandResult(True, t("deploy.engine_reloaded"))
        detail = res.output or f"exit={res.returncode}"
        return CommandResult(False, t("deploy.reactivate_failed", output=detail), res.returncode or 1)
    return CommandResult(True, t("deploy.engine_cleaned"))


def restart_ibus() -> CommandResult:
    exe = shutil.which("ibus")
    if not exe:
        return CommandResult(False, t("deploy.no_ibus_plain"), 127)
    res = _run([exe, "restart"], timeout=30)
    if res.ok:
        res.output = res.output or t("deploy.ibus_restarted")
    return res


def package_version(pkg: str) -> str:
    exe = shutil.which("dpkg-query")
    if not exe:
        return ""
    res = _run([exe, "-W", "-f=${Version}", pkg], timeout=10)
    if res.ok:
        return res.output.strip()
    return ""


def tool_versions() -> dict[str, str]:
    return {
        "ibus-rime": package_version("ibus-rime") or t("maint.not_found"),
        "librime": package_version("librime1t64") or package_version("librime1") or t("maint.unknown"),
        "rime_deployer": rime_deployer_path() or t("maint.not_found"),
        "rime_dict_manager": rime_dict_manager_path() or t("maint.not_found"),
    }
