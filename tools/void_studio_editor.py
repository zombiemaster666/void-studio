from __future__ import annotations

import json
import filecmp
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from urllib.parse import urlparse
import webbrowser
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from tkinter import BooleanVar, StringVar, filedialog, messagebox, simpledialog, ttk
import tkinter as tk


def _resolve_root() -> Path:
    if not getattr(sys, "frozen", False):
        return Path(__file__).resolve().parents[1]
    exe_dir = Path(sys.executable).resolve().parent
    config_file = Path(os.environ.get("APPDATA") or Path.home()) / "VOID Studio" / "config.json"
    candidates = [exe_dir, Path.cwd()]
    try:
        saved = json.loads(config_file.read_text(encoding="utf-8")).get("project_root", "")
        if saved:
            candidates.append(Path(saved))
    except (OSError, ValueError, AttributeError):
        pass
    for candidate in candidates:
        try:
            if (candidate / "data" / "site-content.json").is_file():
                return candidate.resolve()
        except OSError:
            continue
    picker = tk.Tk()
    picker.withdraw()
    messagebox.showinfo("VOID STUDIO", "请选择 VOID STUDIO 项目文件夹（包含 data\\site-content.json 的文件夹）。", parent=picker)
    selected = filedialog.askdirectory(title="选择 VOID STUDIO 项目文件夹", parent=picker)
    picker.destroy()
    if selected:
        chosen = Path(selected).resolve()
        if (chosen / "data" / "site-content.json").is_file():
            try:
                config_file.parent.mkdir(parents=True, exist_ok=True)
                config_file.write_text(json.dumps({"project_root": str(chosen)}, ensure_ascii=False, indent=2), encoding="utf-8")
            except OSError:
                pass
            return chosen
        messagebox.showerror("VOID STUDIO", "所选文件夹里没有 data\\site-content.json，无法作为 VOID STUDIO 项目文件夹。")
    raise SystemExit(1)


ROOT = _resolve_root()
DATA_FILE = ROOT / "data" / "site-content.json"
PROMPT_FILE = ROOT / "tools" / "AI_TEMPLATE_PROMPT.md"
GIT_LOG_FILE = ROOT / "work" / "void-studio-editor.log"
GIT_PATH_FILE = (ROOT / ".git" if (ROOT / ".git").is_dir() else ROOT / "work") / "void-studio-git-executable"
DEFAULT_REMOTE_URL = "https://github.com/zombiemaster666/void-studio.git"
MAX_ZIP_SIZE = 50 * 1024 * 1024
MAX_UNPACKED_SIZE = 100 * 1024 * 1024
MAX_ZIP_FILES = 300
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
ALLOWED_HTML_EXTENSIONS = {".html", ".htm"}
MAX_HTML_SIZE = 2 * 1024 * 1024
ALLOWED_AUDIO_EXTENSIONS = {".mp3", ".m4a", ".ogg", ".wav", ".flac", ".aac"}
GITHUB_MAX_FILE_SIZE = 100 * 1024 * 1024
PUSH_TIMEOUT = 30 * 60


def gcm_proxy_for(git_proxy: str) -> str:
    if git_proxy.lower().startswith(("socks5h://", "socks5://")):
        return "http://" + git_proxy.split("://", 1)[1]
    return git_proxy


def _prepare_git(args: tuple[str, ...]) -> tuple[list[str], dict[str, str], str] | None:
    executable = shutil.which("git")
    if not executable:
        try:
            cached = GIT_PATH_FILE.read_text(encoding="utf-8").strip()
            if cached and Path(cached).is_file():
                executable = cached
        except OSError:
            pass
    if not executable:
        candidates = [
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git" / "cmd" / "git.exe",
            Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Git" / "cmd" / "git.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Git" / "cmd" / "git.exe",
        ]
        windows_apps = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "WindowsApps"
        try:
            candidates.extend(windows_apps.glob("OpenAI.CodexPrimaryRuntime.*/dependencies/native/git/cmd/git.exe"))
        except OSError:
            pass
        executable = next((str(candidate) for candidate in candidates if candidate.is_file()), None)
    if executable:
        try:
            GIT_PATH_FILE.parent.mkdir(parents=True, exist_ok=True)
            GIT_PATH_FILE.write_text(executable, encoding="utf-8")
        except OSError:
            pass
    if not executable:
        return None
    command = [executable, *args]
    env = os.environ.copy()
    # Git's http.proxy setting is used by Git itself, but credential helpers
    # such as GitHub CLI refresh OAuth tokens in a separate process and may
    # not read Git's config. Pass the repository proxy through standard
    # proxy environment variables so token refresh follows the same route.
    try:
        proxy_result = subprocess.run(
            [executable, "config", "--get", "http.proxy"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        git_proxy = proxy_result.stdout.strip() if proxy_result.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        git_proxy = ""
    if git_proxy:
        gcm_proxy = gcm_proxy_for(git_proxy)
        if gcm_proxy != git_proxy:
            # Git Credential Manager (.NET) rejects the socks5h scheme with
            # "ServicePointManager does not support proxies with the socks5h scheme".
            # Git itself keeps using http.proxy (libcurl supports SOCKS), while GCM
            # gets an HTTP proxy on the same host/port through its own settings.
            command = [executable, "-c", f"credential.httpsProxy={gcm_proxy}", "-c", f"credential.httpProxy={gcm_proxy}", *args]
        for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
            env[name] = gcm_proxy
    return command, env, executable


def _log_git(executable: str, args: tuple[str, ...], code: int, output: str) -> None:
    safe_output = re.sub(r"(https?://)[^/@\s]+@", r"\1[credentials]@", output)
    try:
        GIT_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with GIT_LOG_FILE.open("a", encoding="utf-8") as log:
            log.write(f"[{datetime.now(timezone.utc).isoformat()}] {executable} {' '.join(args)} | exit {code}\n")
            if safe_output.strip():
                log.write(safe_output.rstrip() + "\n")
            log.write("\n")
    except OSError:
        pass


def _missing_git_result(args: tuple[str, ...]) -> subprocess.CompletedProcess[str]:
    message = "Windows 找不到 Git。请安装 Git for Windows，或将 git.exe 加入系统 PATH。"
    result = subprocess.CompletedProcess(["git", *args], 127, "", message)
    _log_git("git", args, 127, message)
    return result


def run_git(*args: str, timeout: int = 180) -> subprocess.CompletedProcess[str]:
    prepared = _prepare_git(args)
    if prepared is None:
        return _missing_git_result(args)
    command, env, executable = prepared
    try:
        result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        output = (result.stdout or "") + (result.stderr or "")
        code = result.returncode
    except subprocess.TimeoutExpired as error:
        stdout = error.stdout.decode("utf-8", "replace") if isinstance(error.stdout, bytes) else error.stdout or ""
        stderr = error.stderr.decode("utf-8", "replace") if isinstance(error.stderr, bytes) else error.stderr or ""
        output = f"Git command timed out after {timeout} seconds.\n{stdout}{stderr}"
        code = 124
        result = subprocess.CompletedProcess(command, code, stdout, output)
    except OSError as error:
        output = str(error)
        code = 127
        result = subprocess.CompletedProcess(command, code, "", output)
    _log_git(executable, args, code, output)
    return result


def run_git_stream(args: tuple[str, ...], on_progress=None, timeout: int = 180, cancel_event: threading.Event | None = None) -> subprocess.CompletedProcess[str]:
    prepared = _prepare_git(args)
    if prepared is None:
        return _missing_git_result(args)
    command, env, executable = prepared
    try:
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except OSError as error:
        result = subprocess.CompletedProcess(command, 127, "", str(error))
        _log_git(executable, args, 127, str(error))
        return result
    output_parts: list[str] = []

    def emit(segment: str) -> None:
        text = segment.strip()
        if not text:
            return
        output_parts.append(text)
        if on_progress is not None:
            try:
                on_progress(text)
            except Exception:
                pass

    def reader() -> None:
        buffer = ""
        try:
            while True:
                data = os.read(process.stdout.fileno(), 4096)
                if not data:
                    break
                buffer += data.decode("utf-8", "replace")
                parts = re.split(r"[\r\n]", buffer)
                buffer = parts.pop()
                for part in parts:
                    emit(part)
            if buffer.strip():
                emit(buffer)
        except (OSError, ValueError):
            pass

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    deadline = time.monotonic() + timeout
    cancelled = False
    timed_out = False
    while True:
        try:
            code = process.wait(timeout=0.2)
            break
        except subprocess.TimeoutExpired:
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                process.kill()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
                code = 130
                break
            if time.monotonic() >= deadline:
                timed_out = True
                process.kill()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
                code = 124
                break
    thread.join(timeout=5)
    try:
        process.stdout.close()
    except OSError:
        pass
    output = "\n".join(output_parts)
    if timed_out:
        output = f"Git command timed out after {timeout} seconds.\n{output}"
    if cancelled:
        output = "已取消上传。\n" + output
    result = subprocess.CompletedProcess(command, code, "", output)
    _log_git(executable, args, code, output)
    return result


def parse_push_progress(line: str, state: dict) -> dict | None:
    text = line.strip()
    if not text:
        return None
    body = text[7:].strip() if text.startswith("remote:") else text
    if not body:
        return None
    match = re.search(r"(Counting objects|Compressing objects|Writing objects|Resolving deltas):\s*(\d+)%\s*\((\d+)/(\d+)\)(.*)", body)
    if match:
        label, percent_text, done, total, rest = match.groups()
        phase = {
            "Counting objects": "counting",
            "Compressing objects": "compressing",
            "Writing objects": "writing",
            "Resolving deltas": "resolving",
        }[label]
        percent = int(percent_text)
        detail = f"{done}/{total}"
        size_match = re.search(r",\s*([\d.]+\s*[KMGT]?i?B)\s*\|\s*([\d.]+\s*[KMGT]?i?B/s)", rest)
        if size_match:
            detail += f" · {size_match.group(1)} · {size_match.group(2)}"
        elif "done." in rest:
            detail += " · 完成"
    elif body.startswith("Enumerating objects:"):
        phase, percent, detail = "counting", 0, ""
    elif body.startswith("Total "):
        phase, percent, detail = "finalizing", 92, ""
    elif body.startswith("To ") or body.startswith("Everything up-to-date"):
        phase, percent, detail = "finalizing", 100, ""
    elif re.search(r"error:|fatal:|rejected|exceeds GitHub|Large files detected", body, re.I):
        state["error"] = body
        return {"phase": "error", "percent": state.get("percent", 0.0), "text": f"GitHub 返回错误：{body}"}
    else:
        return None
    if phase == "counting":
        overall = percent * 0.05
    elif phase == "compressing":
        overall = 5 + percent * 0.10
    elif phase == "writing":
        overall = 15 + percent * 0.75
    elif phase == "resolving":
        overall = 95 + percent * 0.04
    elif phase == "finalizing":
        overall = float(percent)
    else:
        overall = 100.0
    state["phase"] = phase
    state["percent"] = overall
    labels = {"counting": "统计对象", "compressing": "压缩对象", "writing": "上传对象", "resolving": "解析增量", "finalizing": "收尾"}
    if phase == "finalizing":
        text_out = "正在上传：收尾（等待 GitHub 确认）" if percent < 100 else "正在上传：收尾 100%"
    else:
        text_out = f"正在上传：{labels.get(phase, '上传')} {percent}%"
        if detail:
            text_out += f"（{detail}）"
    return {"phase": phase, "percent": overall, "text": text_out}


def _git_batch_sizes(shas: list[str]) -> dict[str, int]:
    prepared = _prepare_git(("cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"))
    if prepared is None:
        return {}
    command, env, _executable = prepared
    try:
        result = subprocess.run(command, cwd=ROOT, env=env, input="\n".join(shas) + "\n", capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    sizes: dict[str, int] = {}
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[1] == "blob":
            try:
                sizes[parts[0]] = int(parts[2])
            except ValueError:
                pass
    return sizes


def oversized_staged_files() -> list[tuple[str, int]]:
    staged = run_git("diff", "--cached", "--name-only", "-z")
    if staged.returncode:
        return []
    oversized: list[tuple[str, int]] = []
    for name in staged.stdout.split("\0"):
        if not name:
            continue
        path = ROOT / Path(*PurePosixPath(name).parts)
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > GITHUB_MAX_FILE_SIZE:
            oversized.append((name, size))
    return oversized


def oversized_committed_files(base: str = "origin/main") -> list[tuple[str, int]]:
    listing = run_git("-c", "core.quotePath=false", "rev-list", "--objects", f"{base}..HEAD")
    if listing.returncode:
        return []
    entries: list[tuple[str, str]] = []
    for line in listing.stdout.splitlines():
        sha, _, path = line.partition(" ")
        if path:
            entries.append((sha, path))
    if not entries:
        return []
    sizes = _git_batch_sizes(list(dict.fromkeys(sha for sha, _ in entries)))
    oversized: list[tuple[str, int]] = []
    seen: set[str] = set()
    for sha, path in entries:
        size = sizes.get(sha)
        if size is not None and size > GITHUB_MAX_FILE_SIZE and path not in seen:
            seen.add(path)
            oversized.append((path, size))
    return oversized


SYNC_STASH_MESSAGE = "void-studio-editor auto-sync"


def _stash_ref() -> str:
    result = run_git("rev-parse", "--verify", "refs/stash")
    return result.stdout.strip() if result.returncode == 0 else ""


def repository_root() -> str:
    result = run_git("rev-parse", "--show-toplevel")
    return result.stdout.strip() if result.returncode == 0 else ""


def is_project_repository() -> bool:
    root = repository_root()
    if not root:
        return False
    try:
        return os.path.normcase(str(Path(root).resolve())) == os.path.normcase(str(ROOT.resolve()))
    except OSError:
        return False


def origin_url() -> str:
    result = run_git("remote", "get-url", "origin")
    return result.stdout.strip() if result.returncode == 0 else ""


def set_origin_remote(url: str) -> dict:
    if origin_url():
        result = run_git("remote", "set-url", "origin", url)
    else:
        result = run_git("remote", "add", "origin", url)
    if result.returncode:
        return {"state": "error", "message": (result.stderr or result.stdout or "无法配置 origin 远程仓库").strip()}
    return {"state": "ok"}


def git_identity_defaults() -> tuple[str, str]:
    name = run_git("config", "--get", "user.name").stdout.strip()
    email = run_git("config", "--get", "user.email").stdout.strip()
    if not name:
        name = run_git("log", "-1", "--format=%an").stdout.strip()
    if not email:
        email = run_git("log", "-1", "--format=%ae").stdout.strip()
    owner = ""
    match = re.search(r"github\.com[:/]([^/]+)/", origin_url())
    if match:
        owner = match.group(1)
    if not name:
        name = owner or "VOID STUDIO"
    if not email:
        email = f"{owner}@users.noreply.github.com" if owner else "void-studio@users.noreply.github.com"
    return name, email


def ensure_git_identity() -> dict:
    name = run_git("config", "--get", "user.name").stdout.strip()
    email = run_git("config", "--get", "user.email").stdout.strip()
    if name and email:
        return {"state": "ok", "name": name, "email": email}
    default_name, default_email = git_identity_defaults()
    name = name or default_name
    email = email or default_email
    set_name = run_git("config", "--local", "user.name", name)
    set_email = run_git("config", "--local", "user.email", email)
    if set_name.returncode or set_email.returncode:
        return {"state": "error", "message": (set_name.stderr or set_email.stderr or set_name.stdout or set_email.stdout or "无法设置 Git 提交身份").strip()}
    return {"state": "ok", "name": name, "email": email}


def push_local_to_empty_remote() -> dict:
    add = run_git("add", "-A")
    if add.returncode:
        return {"state": "error", "message": (add.stderr or add.stdout or "无法检查本地文件").strip()}
    oversized = oversized_staged_files()
    if oversized:
        lines = "\n".join(f"• {path}（{size / (1024 * 1024):.2f} MB）" for path, size in oversized[:10])
        return {"state": "error", "message": f"以下文件超过 GitHub 的 100 MB 单文件上限，无法推送：\n{lines}\n\n请移除或压缩这些文件后再试。"}
    diff = run_git("diff", "--cached", "--quiet")
    if diff.returncode not in (0, 1):
        return {"state": "error", "message": (diff.stderr or diff.stdout or "无法检查本地文件").strip()}
    if diff.returncode == 1:
        identity = ensure_git_identity()
        if identity["state"] != "ok":
            return {"state": "error", "message": "远程仓库为空，但无法设置 Git 提交身份：" + identity["message"]}
        commit = run_git("commit", "-m", "Initial VOID STUDIO content")
        if commit.returncode:
            return {"state": "error", "message": "远程仓库为空，但无法创建本地首次提交：" + (commit.stderr or commit.stdout or "git commit 失败").strip()}
    head = run_git("rev-parse", "--verify", "HEAD")
    if head.returncode:
        return {"state": "error", "message": "远程仓库为空，且本地没有可推送的内容。"}
    push = run_git("push", "-u", "origin", "HEAD:main")
    if push.returncode:
        return {"state": "error", "message": "远程仓库为空，但推送本地内容失败：" + (push.stderr or push.stdout or "git push 失败").strip()}
    sha = run_git("rev-parse", "--short", "HEAD").stdout.strip()
    return {"state": "connected_pushed", "sha": sha}


def switch_repository(url: str) -> dict:
    if not is_project_repository():
        init = run_git("init", "-b", "main")
        if init.returncode:
            init = run_git("init")
            if init.returncode:
                return {"state": "error", "message": (init.stderr or init.stdout or "无法初始化 Git 仓库").strip()}
            run_git("symbolic-ref", "HEAD", "refs/heads/main")
    remote = set_origin_remote(url)
    if remote["state"] != "ok":
        return remote
    fetch = run_git("fetch", "origin")
    if fetch.returncode:
        return {"state": "error", "message": (fetch.stderr or fetch.stdout or "无法从 GitHub 获取数据").strip()}
    verify = run_git("rev-parse", "--verify", "origin/main")
    if verify.returncode:
        return push_local_to_empty_remote()
    head = run_git("rev-parse", "--verify", "HEAD")
    if head.returncode:
        reset = run_git("reset", "--hard", "origin/main")
        if reset.returncode:
            return {"state": "error", "message": (reset.stderr or reset.stdout or "无法切换到新仓库内容").strip()}
        sha = run_git("rev-parse", "--short", "HEAD").stdout.strip()
        return {"state": "connected", "sha": sha}
    counts = run_git("rev-list", "--left-right", "--count", "origin/main...HEAD")
    if counts.returncode:
        return {"state": "error", "message": (counts.stderr or counts.stdout or "无法比较本地与新仓库分支").strip()}
    try:
        behind, ahead = (int(part) for part in counts.stdout.split())
    except (TypeError, ValueError):
        return {"state": "error", "message": f"无法识别本地与新仓库的提交状态：{counts.stdout.strip()}"}
    sha = run_git("rev-parse", "--short", "HEAD").stdout.strip()
    return {"state": "switched", "behind": behind, "ahead": ahead, "sha": sha}


def connect_repository(url: str) -> dict:
    init = run_git("init", "-b", "main")
    if init.returncode:
        init = run_git("init")
        if init.returncode:
            return {"state": "error", "message": (init.stderr or init.stdout or "无法初始化 Git 仓库").strip()}
        run_git("symbolic-ref", "HEAD", "refs/heads/main")
    remote = set_origin_remote(url)
    if remote["state"] != "ok":
        return remote
    fetch = run_git("fetch", "origin")
    if fetch.returncode:
        return {"state": "error", "message": (fetch.stderr or fetch.stdout or "无法从 GitHub 获取数据").strip()}
    verify = run_git("rev-parse", "--verify", "origin/main")
    if verify.returncode:
        return push_local_to_empty_remote()
    add = run_git("add", "-A")
    if add.returncode:
        return {"state": "error", "message": (add.stderr or add.stdout or "无法检查本地文件").strip()}
    diff = run_git("diff", "--cached", "--quiet", "origin/main")
    if diff.returncode not in (0, 1):
        return {"state": "error", "message": (diff.stderr or diff.stdout or "无法比较本地文件与 GitHub 内容").strip()}
    if diff.returncode == 1:
        identity = ensure_git_identity()
        if identity["state"] != "ok":
            return {"state": "error", "message": "无法设置 Git 提交身份：" + identity["message"]}
        commit = run_git("commit", "-m", "Local snapshot before connecting to GitHub")
        if commit.returncode:
            return {"state": "error", "message": "无法备份本地文件：" + (commit.stderr or commit.stdout or "git commit 失败").strip()}
        backup = f"local-backup-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        run_git("branch", backup)
    editor_path = ROOT / "tools" / "void_studio_editor.py"
    local_editor = editor_path.read_text(encoding="utf-8", errors="replace") if editor_path.is_file() else ""
    reset = run_git("reset", "--hard", "origin/main")
    if reset.returncode:
        return {"state": "error", "message": (reset.stderr or reset.stdout or "无法切换到 GitHub 最新内容").strip()}
    remote_editor = editor_path.read_text(encoding="utf-8", errors="replace") if editor_path.is_file() else ""
    if local_editor and local_editor != remote_editor and "git_remote_status" in local_editor and "git_remote_status" not in remote_editor:
        editor_path.write_text(local_editor, encoding="utf-8")
    head = run_git("rev-parse", "--short", "HEAD")
    sha = head.stdout.strip() if head.returncode == 0 else ""
    return {"state": "connected", "sha": sha}


def git_remote_status() -> dict:
    fetch = run_git("fetch", "origin")
    if fetch.returncode:
        return {"state": "error", "message": (fetch.stderr or fetch.stdout or "git fetch 失败").strip()}
    counts = run_git("rev-list", "--left-right", "--count", "origin/main...HEAD")
    if counts.returncode:
        return {"state": "error", "message": (counts.stderr or counts.stdout or "无法比较本地与远程分支").strip()}
    try:
        behind, ahead = (int(part) for part in counts.stdout.split())
    except (TypeError, ValueError):
        return {"state": "error", "message": f"无法识别本地与 GitHub 的提交状态：{counts.stdout.strip()}"}
    head = run_git("rev-parse", "--short", "HEAD")
    sha = head.stdout.strip() if head.returncode == 0 else ""
    return {"state": "ok", "behind": behind, "ahead": ahead, "sha": sha}


def working_tree_dirty() -> bool:
    result = run_git("status", "--porcelain", "--untracked-files=no")
    if result.returncode:
        return True
    return bool(result.stdout.strip())


def fast_forward_remote() -> subprocess.CompletedProcess[str]:
    return run_git("merge", "--ff-only", "origin/main")


def stash_and_fast_forward() -> dict:
    before = _stash_ref()
    stash = run_git("stash", "push", "-m", SYNC_STASH_MESSAGE)
    if stash.returncode:
        return {"state": "error", "message": (stash.stderr or stash.stdout or "无法暂存本地修改").strip()}
    after = _stash_ref()
    stashed = bool(after) and after != before
    merge = fast_forward_remote()
    if merge.returncode:
        if stashed:
            run_git("stash", "pop")
        return {"state": "error", "message": (merge.stderr or merge.stdout or "无法快进到 GitHub 最新提交").strip()}
    if not stashed:
        return {"state": "ok"}
    pop = run_git("stash", "pop")
    if pop.returncode:
        run_git("reset", "--hard", "HEAD")
        return {"state": "conflict", "message": (pop.stderr or pop.stdout or "本地修改与 GitHub 最新数据冲突").strip()}
    return {"state": "ok"}


def discard_and_fast_forward() -> dict:
    reset = run_git("reset", "--hard", "origin/main")
    if reset.returncode:
        return {"state": "error", "message": (reset.stderr or reset.stdout or "无法放弃本地修改").strip()}
    return {"state": "ok"}


def localized_text(value) -> str:
    if isinstance(value, dict):
        for key in ("zh", "en"):
            text = value.get(key)
            if isinstance(text, str) and text.strip():
                return text
        return ""
    if isinstance(value, list):
        return "\n".join(str(part) for part in value)
    return "" if value is None else str(value)


def loc_list(lines: list[str] | None = None) -> dict:
    items = [str(line) for line in (lines or [])]
    return {"zh": items, "en": items}


def normalize_localized(value) -> dict:
    return loc_pair(localized_text(value))


def normalize_localized_list(value) -> dict:
    if isinstance(value, dict):
        parts = value.get("zh") if isinstance(value.get("zh"), list) else value.get("en")
    else:
        parts = value
    if isinstance(parts, str):
        parts = [parts]
    if not isinstance(parts, list):
        parts = []
    lines = []
    for part in parts:
        lines.extend(line.strip() for line in str(part).splitlines() if line.strip())
    return loc_list(lines)


def normalize_template_item(target: str, item: dict) -> dict:
    item = dict(item)
    fields = {"projects": ("name", "description", "status", "details"), "plugins": ("name", "description"), "laboratory": ("title", "description", "status"), "contacts": ("name",)}[target]
    for field in fields:
        if field in item and item[field] is not None:
            item[field] = normalize_localized(item[field])
    if target == "projects":
        item["features"] = normalize_localized_list(item.get("features", []))
        item["updates"] = normalize_localized_list(item.get("updates", []))
    return item


def validate_embed_html(content: bytes, filename: str) -> None:
    if len(content) > MAX_HTML_SIZE:
        raise ValueError(f"架构图 HTML 超过 2 MB：{filename}")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(f"架构图 HTML 必须使用 UTF-8 编码：{filename}") from error
    stripped = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    forbidden = (
        (r"<script\b[^>]*\bsrc\s*=", "外部脚本"),
        (r"<link\b", "外部样式表或链接"),
        (r"<iframe\b", "iframe"),
        (r"<object\b|<embed\b", "object/embed"),
        (r"<img\b[^>]*\bsrc\s*=\s*[\"']?(?:https?:)?//", "远程图片"),
        (r"@import\b", "@import"),
        (r"url\(\s*[\"']?(?:https?:)?//", "远程资源"),
        (r"\bfetch\s*\(|new\s+XMLHttpRequest\b|new\s+WebSocket\b|new\s+EventSource\b|sendBeacon\s*\(", "网络请求"),
    )
    for pattern, label in forbidden:
        if re.search(pattern, stripped, re.I):
            raise ValueError(f"架构图 HTML 必须自包含，不能包含{label}：{filename}")


def normalize_text_patch(patch: dict) -> dict:
    normalized = {}
    for group, fields in patch.items():
        if not isinstance(fields, dict):
            normalized[group] = fields
            continue
        normalized[group] = {}
        for key, value in fields.items():
            if key in {"interests", "stack"}:
                normalized[group][key] = value
            else:
                normalized[group][key] = normalize_localized(value)
    return normalized


AI_PROMPT = r"""# VOID STUDIO complete project package prompt

You are creating a complete, ready-to-import content package for the VOID STUDIO personal digital lab website. Return exactly one ZIP file. Do not modify the website's HTML, CSS, JavaScript, or editor code.

The package must contain everything needed to publish one project in one shot:
1. `void-studio-template.json` at the ZIP root — the manifest.
2. The project body — a nested ZIP at `assets/downloads/<project-id>/<project-id>-project.zip` containing the project's real source/release files.
3. A high-quality interactive system architecture diagram — a self-contained HTML file at `assets/embeds/<project-id>-architecture.html`, matching the VOID STUDIO architecture diagram style described below.
4. Optional cover image — `assets/images/projects/<project-id>.<png|jpg|jpeg|webp|gif>` when the user supplies one or you can generate one; otherwise omit `cover`.

All content text must be Simplified Chinese only. Text fields are plain Chinese strings; list fields are arrays of Chinese strings (one entry per line/item).

## 1. Outer ZIP layout

```
void-studio-template.json
assets/embeds/<project-id>-architecture.html
assets/downloads/<project-id>/<project-id>-project.zip
assets/images/projects/<project-id>.webp        (optional cover)
```

Rules:
- Outer ZIP under 50 MB, at most 300 files, unpacked under 100 MB.
- Only these files are accepted: `void-studio-template.json`, PNG/JPG/JPEG/WebP/GIF images under `assets/images/`, nested `.zip` files under `assets/downloads/` (projects only), and self-contained `.html`/`.htm` files under `assets/embeds/` (projects only).
- No symlinks, no `..`, no absolute paths, and no duplicate filenames inside the ZIP. If a filename already exists on the site, the editor automatically renames the new file (for example `-2`) and updates `cover`, `downloadUrl`, and `architectureHtml` in the manifest, so you do not need to guess existing site filenames.
- Every path referenced in the manifest must match an outer ZIP path exactly.
- The architecture HTML must be self-contained: no external `<script src>`, no external stylesheets, no `<iframe>`, no remote images, no network requests. Keep it under 2 MB.

## 2. Manifest

```json
{
  "format": "void-studio-template",
  "schemaVersion": 1,
  "target": "projects",
  "items": [
    {
      "id": "unique-project-id",
      "name": "中文名称",
      "description": "中文简介",
      "details": "展开卡片后显示的完整介绍",
      "features": ["主要功能一", "主要功能二"],
      "updates": ["最近更新一", "最近更新二"],
      "type": "app",
      "status": "开发中",
      "tags": ["Python", "AI"],
      "featured": false,
      "href": "https://example.com/",
      "repository": "https://github.com/example/project",
      "downloadUrl": "assets/downloads/unique-project-id/unique-project-id-project.zip",
      "linkLabel": "VIEW DETAILS ↗",
      "cover": "assets/images/projects/unique-project-id.webp",
      "architectureHtml": "assets/embeds/unique-project-id-architecture.html"
    }
  ]
}
```

Field rules:
- `id`: lowercase letters, digits, hyphens; 1-64 chars; stable.
- `name`, `description`, `details`, `status`: Chinese strings; `name` and `description` required.
- `features`, `updates`: arrays of Chinese strings; each entry becomes one list item on the site.
- `type`: `app`, `plugin`, or `experiment`.
- `tags`: array of short strings (tech stack / platform).
- `featured`: boolean.
- `href`: `#section` anchor or `https://` URL (or empty).
- `repository`: `https://` URL or empty.
- `downloadUrl`: `assets/downloads/<id>/<id>-project.zip` (the nested ZIP you include) or an `https://` URL, or empty.
- `linkLabel`: button text, e.g. `VIEW DETAILS ↗` or `下载项目 ↗`.
- `cover`: optional; `assets/images/projects/<id>.<ext>` included in the ZIP.
- `architectureHtml`: `assets/embeds/<id>-architecture.html` included in the ZIP.

## 3. Project body (nested ZIP)

Package the project's actual source/release files into `assets/downloads/<project-id>/<project-id>-project.zip`:
- Include the real source code, README, run/build instructions, configuration examples, and release files that the user supplied.
- Do not invent fake runnable code or placeholder downloads. If the user did not supply any project files, omit the nested ZIP and leave `downloadUrl` empty (or ask the user for the files first).
- Exclude credentials, tokens, private data, caches, `node_modules`, build outputs, `.git`, and anything the user did not intend to publish.
- Keep the nested ZIP under 50 MB.

## 4. System architecture diagram HTML (must match the VOID STUDIO test card)

The HTML is embedded in the middle column of the project's three-level glass panel (an iframe on the same origin). It must look like the text and boxes are printed directly on the site's liquid glass panel, with the blurred background showing through.

Hard requirements:
- One self-contained `.html` file: inline `<style>` and `<script>` only. No external scripts, stylesheets, fonts, images, or iframes. No network requests.
- Use the CSS variables below for all colors. Provide light-theme defaults in `:root` and dark-theme defaults in `@media (prefers-color-scheme: dark)`. When embedded, the site injects its own theme variables (`--surface` becomes translucent white, `--border`/`--grid` become translucent white) and overrides `html, body, .diagram { background: transparent !important; }`, so the diagram blends into the glass panel. When opened standalone, the light/dark defaults keep it readable.
- No animations or transitions at all: no `@keyframes`, no `animation`, no `transition`, no `requestAnimationFrame`-driven motion. Clicking a tab must switch the view instantly.
- No visible scrollbars: hide them with `scrollbar-width: none` and `::-webkit-scrollbar { display: none; }`.
- Responsive width: draw into an `<svg>` whose `viewBox` width is `Math.max(300, Math.min(760, document.body.clientWidth || 720))`; redraw on `resize` only when the width actually changes. Set `svg.style.height = result.height + 'px'` and `svg.setAttribute('width', '100%')`.
- Tabs: generate **1 to 4 tabs** (at least 1, at most 4) depending on what the project actually needs. Choose tab names and views that fit the project — `系统架构`, `自动下载流程`, `数据与接口` are good defaults for a desktop/downloader app, but a small tool or plugin may only need `系统架构` or `系统架构` + `数据与接口`. Each tab renders a different SVG view. The active tab uses `background: var(--accent); color: #fff; font-weight: 600;`; inactive tabs use `color: var(--muted)` and transparent background. Tabs are a small glass pill: `border: 1px solid var(--border); border-radius: 9px; background: var(--surface);`.
- Header: `<h1>` with the project name + `系统架构图`, and a `.sub` line with version, author, and the actual tech stack.
- SVG visual language (match the test card):
  - Section headers: a numbered circle (`<circle r="9" fill="accent" opacity="0.16">` + number text in accent color) followed by a bold 13px title and a 10.5px subtitle.
  - Cards: `<rect rx="4" fill="var(--surface)" stroke="var(--grid)" stroke-width="1"/>` with a 2.5px accent bar on the left (`fill` = chart color), an 11.5px bold title, and 10.5px muted body lines.
  - Arrows: 1.2px lines in `var(--subtle)` with an arrowhead marker; label text 10.5px in `var(--subtle)`.
  - Use the 8 chart accent colors (`--chart-1`…`--chart-8`) to distinguish layers/modules.
  - Text wrapping: measure CJK characters as `fontSize` wide and ASCII as `fontSize * 0.56`; wrap lines to the card width.
  - Layout: compute `y` positions dynamically and return `{ markup, height }`; the SVG height is `height + padding`.
- Content: derive the diagram from the project's actual implementation — modules, processes, data flow, APIs, storage, security boundaries. Do not invent features that do not exist. Keep labels concise and factual in Chinese.
- Suggested views (pick 1-4 that fit the project; do not pad with views the project does not have):
  1. `系统架构`: layered architecture (renderer/UI, preload/IPC, main process, services, storage, external APIs) with cards and arrows.
  2. `自动下载流程`: the end-to-end flow as numbered steps with branches/loops where applicable.
  3. `数据与接口`: data models, API endpoints, IPC channels, files/databases, and external interfaces.
  4. A fourth view only if the project has another distinct dimension worth showing (for example `安全与权限`, `部署与运行`, `插件与扩展`).
- Include a short footer note (`.foot`) explaining the diagram matches the actual implementation.

### Reference CSS (copy this structure)

```css
:root {
  --text: #111827; --muted: #4b5563; --subtle: #6b7280; --faint: #9ca3af;
  --border: #e5e7eb; --grid: #e5e7eb; --accent: #2563eb; --surface: #f9fafb;
  --chart-1: #2563eb; --chart-2: #7c3aed; --chart-3: #0891b2; --chart-4: #059669;
  --chart-5: #d97706; --chart-6: #dc2626; --chart-7: #db2777; --chart-8: #65a30d;
  --font: "Microsoft YaHei", "PingFang SC", "Segoe UI", system-ui, sans-serif;
  --mono: "Cascadia Code", Consolas, "Courier New", monospace;
}
@media (prefers-color-scheme: dark) {
  :root {
    --text: #f3f4f6; --muted: #cbd5e1; --subtle: #94a3b8; --faint: #64748b;
    --border: #334155; --grid: #334155; --accent: #60a5fa; --surface: #111827;
    --chart-1: #60a5fa; --chart-2: #a78bfa; --chart-3: #22d3ee; --chart-4: #34d399;
    --chart-5: #fbbf24; --chart-6: #f87171; --chart-7: #f472b6; --chart-8: #a3e635;
  }
}
* { box-sizing: border-box; }
html, body { scrollbar-width: none; -ms-overflow-style: none; }
html::-webkit-scrollbar, body::-webkit-scrollbar { display: none; width: 0; height: 0; }
body { margin: 0; padding: 24px 16px 40px; background: var(--surface); color: var(--text); font-family: var(--font); }
.wrap { max-width: 860px; margin: 0 auto; }
h1 { margin: 0 0 4px; font-size: 20px; }
.sub { margin: 0 0 16px; font-size: 12px; color: var(--subtle); }
.tabs { display: inline-flex; flex-wrap: wrap; gap: 2px; padding: 3px; border: 1px solid var(--border); border-radius: 9px; background: var(--surface); margin-bottom: 14px; }
.tabs button { font-family: var(--font); font-size: 12px; padding: 6px 12px; border-radius: 6px; border: 0; background: transparent; color: var(--muted); cursor: pointer; }
.tabs button:hover { color: var(--text); background: var(--grid); }
.tabs button.active { background: var(--accent); color: #fff; font-weight: 600; }
.tabs button:focus-visible { outline: 2px solid var(--accent); outline-offset: 1px; }
.diagram { background: var(--surface); }
.foot { margin-top: 16px; font-size: 11px; color: var(--subtle); line-height: 1.7; }
```

### Complete HTML skeleton (copy it, then replace the example content in the draw functions)

```html
<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>项目名称 系统架构图</title>
<style>
/* paste the reference CSS above */
</style>
</head>
<body>
<div class="wrap">
  <h1>项目名称 系统架构图</h1>
  <p class="sub">版本 … · 作者 … · 技术栈 …</p>
  <!-- 1-4 tabs total: keep only the tabs the project needs, delete the rest, or add a 4th -->
  <div class="tabs" role="tablist" aria-label="架构图视图">
    <button type="button" role="tab" data-view="系统架构" aria-selected="true" class="active">系统架构</button>
    <button type="button" role="tab" data-view="自动下载流程" aria-selected="false">自动下载流程</button>
    <button type="button" role="tab" data-view="数据与接口" aria-selected="false">数据与接口</button>
  </div>
  <svg id="arch-svg" class="diagram" width="100%" role="img" aria-label="项目名称 系统架构图" style="display:block"></svg>
  <div class="foot">说明：本图与项目实际实现一致。</div>
</div>
<script>
(function () {
  const svg = document.getElementById('arch-svg');
  const tabs = Array.from(document.querySelectorAll('[data-view]'));
  const state = { view: tabs[0].getAttribute('data-view') };
  const FONT = 'var(--font)';
  const MONO = 'var(--mono)';
  const C = {
    text: 'var(--text)', muted: 'var(--muted)', subtle: 'var(--subtle)', faint: 'var(--faint)',
    border: 'var(--border)', grid: 'var(--grid)', accent: 'var(--accent)', surface: 'var(--surface)',
    c1: 'var(--chart-1)', c2: 'var(--chart-2)', c3: 'var(--chart-3)', c4: 'var(--chart-4)',
    c5: 'var(--chart-5)', c6: 'var(--chart-6)', c7: 'var(--chart-7)', c8: 'var(--chart-8)'
  };
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function charW(ch, fs) { return ch.charCodeAt(0) > 255 ? fs : fs * 0.56; }
  function wrap(text, maxW, fs) {
    const lines = [];
    for (const para of String(text).split('\n')) {
      const tokens = [];
      let buf = '';
      for (const ch of para) {
        const code = ch.charCodeAt(0);
        if (code > 255) { if (buf) { tokens.push(buf); buf = ''; } tokens.push(ch); }
        else if (ch === ' ' || ch === '/' || ch === '·' || ch === ',' || ch === ';' || ch === ':') { buf += ch; tokens.push(buf); buf = ''; }
        else { buf += ch; }
      }
      if (buf) tokens.push(buf);
      let line = '', w = 0;
      for (const tok of tokens) {
        const tw = Array.from(tok).reduce(function (sum, ch) { return sum + charW(ch, fs); }, 0);
        if (w + tw > maxW && line) { lines.push(line.trimEnd()); line = ''; w = 0; }
        if (tok === ' ' && line === '') continue;
        if (tw > maxW) {
          for (const ch of tok) { const cw = charW(ch, fs); if (w + cw > maxW && line) { lines.push(line); line = ''; w = 0; } line += ch; w += cw; }
        } else { line += tok; w += tw; }
      }
      lines.push(line.trimEnd());
    }
    return lines;
  }
  function textEl(x, y, str, opts) {
    opts = opts || {};
    const fs = opts.fs || 11;
    const family = opts.mono ? MONO : FONT;
    const fill = opts.fill || C.muted;
    const weight = opts.weight ? 'font-weight:' + opts.weight + ';' : '';
    const anchor = opts.anchor ? 'text-anchor:' + opts.anchor + ';' : '';
    return '<text x="' + x + '" y="' + y + '" style="font-family:' + family + ';font-size:' + fs + 'px;' + weight + anchor + '" fill="' + fill + '">' + esc(str) + '</text>';
  }
  function defs() {
    return '<defs><marker id="arrowhead" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6 Z" fill="' + C.subtle + '"/></marker></defs>';
  }
  function card(x, y, w, spec) {
    const pad = 7;
    const fs = spec.fs || 10.5;
    const lineH = fs + 3;
    const titleFs = 11.5;
    const lines = [];
    for (const raw of spec.lines || []) for (const l of wrap(raw, w - pad * 2, fs)) lines.push(l);
    const titleLines = spec.title ? wrap(spec.title, w - pad * 2, titleFs) : [];
    const h = pad + titleLines.length * (titleFs + 2.5) + (titleLines.length && lines.length ? 1.5 : 0) + lines.length * lineH + pad - 1.5;
    let out = '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="4" fill="' + C.surface + '" stroke="' + C.grid + '" stroke-width="1"/>';
    if (spec.accent) out += '<rect x="' + x + '" y="' + (y + 4) + '" width="2.5" height="' + Math.max(0, h - 8) + '" rx="1.25" fill="' + spec.accent + '"/>';
    const tx = x + pad + (spec.accent ? 4 : 0);
    let ty = y + pad + titleFs - 1;
    for (const t of titleLines) { out += textEl(tx, ty, t, { fs: titleFs, fill: C.text, weight: 600, mono: spec.titleMono }); ty += titleFs + 2.5; }
    if (titleLines.length && lines.length) ty += 1.5;
    for (const l of lines) { out += textEl(tx, ty, l, { fs: fs, fill: spec.fill || C.muted, mono: spec.mono }); ty += lineH; }
    return { svg: out, h: h };
  }
  function row(cards, x, y, width, cols, gap) {
    const cw = (width - gap * (cols - 1)) / cols;
    let out = '', rowY = y, maxH = 0, col = 0;
    for (let i = 0; i < cards.length; i++) {
      const c = card(x + col * (cw + gap), rowY, cw, cards[i]);
      out += c.svg; if (c.h > maxH) maxH = c.h; col += 1;
      if (col === cols || i === cards.length - 1) { rowY += maxH + gap; maxH = 0; col = 0; }
    }
    return { svg: out, h: rowY - y - gap };
  }
  function vArrow(x, y1, y2) {
    return '<line x1="' + x + '" y1="' + y1 + '" x2="' + x + '" y2="' + y2 + '" stroke="' + C.subtle + '" stroke-width="1.2" marker-end="url(#arrowhead)"/>';
  }

  function drawArch(W) {
    const pad = 8;
    const cw = W - pad * 2;
    const cols = cw >= 620 ? 3 : cw >= 420 ? 2 : 1;
    const gap = 8;
    let y = pad;
    let out = defs();
    const header = function (num, title, sub, accent) {
      let s = '<circle cx="' + (pad + 9) + '" cy="' + (y + 9) + '" r="9" fill="' + accent + '" opacity="0.16"/>';
      s += '<text x="' + (pad + 9) + '" y="' + (y + 12.5) + '" text-anchor="middle" style="font-family:' + FONT + ';font-size:10px;font-weight:700" fill="' + accent + '">' + num + '</text>';
      s += textEl(pad + 24, y + 13, title, { fs: 13, fill: C.text, weight: 700 });
      if (sub) s += textEl(pad + 24, y + 27, sub, { fs: 10.5, fill: C.subtle });
      return { svg: s, h: sub ? 35 : 20 };
    };
    const connector = function (label) {
      let s = '<line x1="' + (pad + 9) + '" y1="' + y + '" x2="' + (pad + 9) + '" y2="' + (y + 18) + '" stroke="' + C.subtle + '" stroke-width="1.2" marker-end="url(#arrowhead)"/>';
      s += textEl(pad + 20, y + 13, label, { fs: 10.5, fill: C.subtle });
      return s;
    };
    let h = header('1', '渲染层 Renderer', '技术栈 …', C.c1);
    out += h.svg; y += h.h + 4;
    let r = row([
      { title: '页面 Pages', accent: C.c1, lines: ['…'] },
      { title: '组件 Components', accent: C.c1, lines: ['…'] },
      { title: '状态与 API', accent: C.c1, lines: ['…'] }
    ], pad, y, cw, cols, gap);
    out += r.svg; y += r.h + 4;
    out += connector('window.api.* 调用（contextBridge 暴露）'); y += 22;
    /* repeat header + row + connector for every layer of the real project */
    return { markup: out, height: y + pad };
  }

  function drawFlow(W) {
    const pad = 8;
    const cw = W - pad * 2;
    const cols = cw >= 620 ? 3 : cw >= 420 ? 2 : 1;
    const gap = 8;
    let y = pad;
    let out = defs();
    const header = function (num, title, sub, accent) {
      let s = '<circle cx="' + (pad + 9) + '" cy="' + (y + 9) + '" r="9" fill="' + accent + '" opacity="0.16"/>';
      s += '<text x="' + (pad + 9) + '" y="' + (y + 12.5) + '" text-anchor="middle" style="font-family:' + FONT + ';font-size:10px;font-weight:700" fill="' + accent + '">' + num + '</text>';
      s += textEl(pad + 24, y + 13, title, { fs: 13, fill: C.text, weight: 700 });
      if (sub) s += textEl(pad + 24, y + 27, sub, { fs: 10.5, fill: C.subtle });
      return { svg: s, h: sub ? 35 : 20 };
    };
    const connector = function (label) {
      let s = '<line x1="' + (pad + 9) + '" y1="' + y + '" x2="' + (pad + 9) + '" y2="' + (y + 18) + '" stroke="' + C.subtle + '" stroke-width="1.2" marker-end="url(#arrowhead)"/>';
      s += textEl(pad + 20, y + 13, label, { fs: 10.5, fill: C.subtle });
      return s;
    };
    let h = header('1', '步骤标题', '说明 …', C.c1);
    out += h.svg; y += h.h + 4;
    let r = row([{ title: '步骤一', accent: C.c1, lines: ['…'] }], pad, y, cw, cols, gap);
    out += r.svg; y += r.h + 4;
    out += connector('下一步 …'); y += 22;
    /* repeat for every step; use branches/loops where the real flow has them */
    return { markup: out, height: y + pad };
  }

  function drawData(W) {
    const pad = 8;
    const cw = W - pad * 2;
    const cols = cw >= 620 ? 3 : cw >= 420 ? 2 : 1;
    const gap = 8;
    let y = pad;
    let out = defs();
    const header = function (num, title, sub, accent) {
      let s = '<circle cx="' + (pad + 9) + '" cy="' + (y + 9) + '" r="9" fill="' + accent + '" opacity="0.16"/>';
      s += '<text x="' + (pad + 9) + '" y="' + (y + 12.5) + '" text-anchor="middle" style="font-family:' + FONT + ';font-size:10px;font-weight:700" fill="' + accent + '">' + num + '</text>';
      s += textEl(pad + 24, y + 13, title, { fs: 13, fill: C.text, weight: 700 });
      if (sub) s += textEl(pad + 24, y + 27, sub, { fs: 10.5, fill: C.subtle });
      return { svg: s, h: sub ? 35 : 20 };
    };
    const connector = function (label) {
      let s = '<line x1="' + (pad + 9) + '" y1="' + y + '" x2="' + (pad + 9) + '" y2="' + (y + 18) + '" stroke="' + C.subtle + '" stroke-width="1.2" marker-end="url(#arrowhead)"/>';
      s += textEl(pad + 20, y + 13, label, { fs: 10.5, fill: C.subtle });
      return s;
    };
    let h = header('1', '数据模型', '…', C.c1);
    out += h.svg; y += h.h + 4;
    let r = row([{ title: '模型名称', accent: C.c1, lines: ['字段 …'] }], pad, y, cw, cols, gap);
    out += r.svg; y += r.h + 4;
    out += connector('读写 …'); y += 22;
    /* repeat for APIs, IPC channels, files/databases, external interfaces */
    return { markup: out, height: y + pad };
  }

  const VIEWS = {
    '系统架构': drawArch,
    '自动下载流程': drawFlow,
    '数据与接口': drawData
    /* keep only the views whose tabs exist; keys must match the button data-view values */
  };
  let lastWidth = 0;
  function draw() {
    const W = Math.max(300, Math.min(760, document.body.clientWidth || 720));
    lastWidth = W;
    const render = VIEWS[state.view] || VIEWS[Object.keys(VIEWS)[0]];
    const result = render(W);
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + result.height);
    svg.setAttribute('width', '100%');
    svg.style.height = result.height + 'px';
    svg.innerHTML = result.markup;
  }
  function setView(view) {
    state.view = view;
    tabs.forEach(function (b) { const on = b.getAttribute('data-view') === view; b.classList.toggle('active', on); b.setAttribute('aria-selected', on ? 'true' : 'false'); });
    draw();
  }
  tabs.forEach(function (btn) { btn.addEventListener('click', function () { setView(btn.getAttribute('data-view')); }); });
  window.addEventListener('resize', function () { const W = Math.max(300, Math.min(760, document.body.clientWidth || 720)); if (W !== lastWidth) draw(); });
  draw();
})();
</script>
</body>
</html>
```

Keep the helper functions, tab wiring, and draw/resize logic unchanged. Generate **1 to 4 tabs** total: keep only the buttons and `VIEWS` entries the project needs (delete unused draw functions, or add a 4th), and replace the example content inside the draw functions with the project's real modules, steps, and interfaces.

## 5. Other targets (only when the user asks for them)

- `plugins`: `id`, Chinese `name` and `description`, `platforms` (array), `version`, `url`, `repository`.
- `laboratory`: `id`, Chinese `title`, `description`, `status`.
- `contacts`: `id` (`wechat`, `qq`, or `telegram`), Chinese `name`, `handle`, `url`, `icon` (existing `assets/icons/social/` icon).
- `siteText`: a `patch` object with only fields from `profile`, `sectionText`, or `about`; text fields are Chinese strings; `interests` and `stack` are string arrays.

## 6. Final checklist

- [ ] One ZIP file with `void-studio-template.json` at the root.
- [ ] `target: "projects"` and one item with a stable lowercase id.
- [ ] All text in Simplified Chinese; `features` and `updates` are arrays of Chinese strings.
- [ ] `assets/downloads/<id>/<id>-project.zip` contains the real project files (or `downloadUrl` is empty if none were supplied).
- [ ] `assets/embeds/<id>-architecture.html` is self-contained, transparent, animation-free, scrollbar-free, has 1-4 tabs that fit the project, and matches the test card's SVG style.
- [ ] `downloadUrl` and `architectureHtml` match the exact outer ZIP paths.
- [ ] Optional cover image under `assets/images/projects/` matches `cover`.
- [ ] No external resources, no symlinks, no `..`, no duplicate paths, no credentials."""


COLLECTIONS = {
    "项目": {
        "key": "projects",
        "fields": [
            ("id", "唯一 ID", "entry"),
            ("name", "项目名称", "text"),
            ("description", "项目介绍", "text_area"),
            ("details", "展开后的详细介绍", "text_area"),
            ("architectureHtml", "架构图 HTML（可留空）", "html"),
            ("features", "主要功能（每项一行）", "list_area"),
            ("updates", "最近更新（每项一行，回车换行）", "list_area"),
            ("type", "分类", "choice:app,plugin,experiment"),
            ("status", "状态", "text"),
            ("tags", "技术标签（逗号分隔）", "csv"),
            ("featured", "首页重点项目", "bool"),
            ("href", "项目链接（URL 或 #板块）", "entry"),
            ("repository", "代码仓库链接（可留空）", "entry"),
            ("downloadUrl", "下载 ZIP 路径或 HTTPS（可留空）", "download"),
            ("quarkUrl", "夸克网盘链接（可留空）", "entry"),
            ("linkLabel", "链接按钮文字", "entry"),
            ("cover", "封面资源路径（可留空）", "asset"),
        ],
    },
    "插件": {
        "key": "plugins",
        "fields": [
            ("id", "唯一 ID", "entry"),
            ("name", "插件名称", "text"),
            ("description", "简介", "text_area"),
            ("platforms", "支持平台（逗号分隔）", "csv"),
            ("version", "版本 / 状态", "entry"),
            ("url", "官网或下载链接", "entry"),
            ("repository", "仓库链接", "entry"),
        ],
    },
    "实验室": {
        "key": "laboratory",
        "fields": [
            ("id", "唯一 ID", "entry"),
            ("title", "实验名称", "text"),
            ("description", "研究内容", "text_area"),
            ("status", "进度状态", "text"),
        ],
    },
    "联系入口": {
        "key": "contacts",
        "fields": [
            ("id", "平台 ID（wechat / qq / telegram）", "entry"),
            ("name", "平台名称", "text"),
            ("handle", "账号", "entry"),
            ("url", "个人页面链接", "entry"),
            ("icon", "图标资源路径", "asset"),
        ],
    },
}

SITE_FIELDS = [
    ("profile.title", "首页主标题（用 | 分隔强调行）", "text"),
    ("profile.eyebrow", "首页眉题", "text"),
    ("profile.description", "首页介绍", "text_area"),
    ("profile.status", "当前状态", "text"),
    ("profile.featureTitle", "头像旁标题", "text"),
    ("profile.featureDescription", "头像旁短句", "text"),
    ("profile.avatar", "头像路径", "entry"),
    ("sectionText.projectsTitle", "项目板块标题", "text"),
    ("sectionText.projectsDescription", "项目板块介绍", "text_area"),
    ("sectionText.pluginsTitle", "插件板块标题", "text"),
    ("sectionText.pluginsDescription", "插件板块介绍", "text_area"),
    ("sectionText.laboratoryTitle", "实验室板块标题", "text"),
    ("sectionText.contactTitle", "联系板块标题", "text"),
    ("sectionText.contactDescription", "联系板块介绍", "text_area"),
    ("about.title", "关于标题", "text"),
    ("about.description", "关于介绍", "text_area"),
    ("about.interests", "兴趣方向（逗号分隔）", "csv"),
    ("about.stack", "技术栈（逗号分隔）", "csv"),
]

SITE_FIELD_KINDS = {path: kind for path, _label, kind in SITE_FIELDS}


def read_data() -> dict:
    with DATA_FILE.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def write_data(data: dict) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = DATA_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, DATA_FILE)


def loc_pair(text: str = "") -> dict:
    return {"zh": text, "en": text}


def blank_item(target: str, number: int) -> dict:
    slug = f"new-{number}"
    if target == "projects":
        return {"id": slug, "name": loc_pair(), "description": loc_pair(), "details": loc_pair(), "architectureHtml": "", "features": loc_list(), "updates": loc_list(), "type": "app", "status": loc_pair(), "tags": [], "featured": False, "href": "#lab", "repository": "", "downloadUrl": "", "quarkUrl": "", "linkLabel": "VIEW DETAILS ↗", "cover": ""}
    if target == "plugins":
        return {"id": slug, "name": loc_pair(), "description": loc_pair(), "platforms": [], "version": "", "url": "", "repository": ""}
    if target == "laboratory":
        return {"id": slug, "title": loc_pair(), "description": loc_pair(), "status": loc_pair()}
    return {"id": "wechat", "name": loc_pair(), "handle": "", "url": "", "icon": "assets/icons/social/wechat.svg"}


def is_blank_item(item: dict) -> bool:
    if not isinstance(item, dict):
        return False
    item_id = str(item.get("id", "")).strip()
    if item_id and not re.fullmatch(r"new-\d+", item_id) and item_id not in {"wechat", "qq", "telegram"}:
        return False

    def empty(value) -> bool:
        if isinstance(value, dict):
            return all(empty(part) for part in value.values())
        if isinstance(value, list):
            return all(empty(part) for part in value)
        if isinstance(value, bool):
            return True
        return not str(value or "").strip()

    for key, value in item.items():
        if key in {"id", "type", "featured", "href", "linkLabel", "icon"}:
            continue
        if not empty(value):
            return False
    return True


class ScrollableFrame(ttk.Frame):
    def __init__(self, master, padding: int = 0, **kwargs):
        super().__init__(master, **kwargs)
        background = ttk.Style().lookup("TFrame", "background") or "#f0f0f0"
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0, background=background)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.inner = ttk.Frame(self.canvas, padding=padding)
        self.window_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(self.window_id, width=event.width))

    def scroll(self, delta: int):
        if not delta:
            return
        steps = -int(delta / 120) if abs(delta) >= 120 else (-1 if delta > 0 else 1)
        self.canvas.yview_scroll(steps, "units")


class CollectionPage(ttk.Frame):
    def __init__(self, master, app, title: str, definition: dict):
        super().__init__(master, padding=12)
        self.app = app
        self.key = definition["key"]
        self.fields = definition["fields"]
        self.widgets: dict[str, object] = {}
        self.vars: dict[str, object] = {}
        self.current_index: int | None = None
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        left = ttk.Frame(self, padding=(0, 0, 12, 0))
        left.grid(row=0, column=0, sticky="ns")
        ttk.Label(left, text=title, font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 8))
        self.listbox = tk.Listbox(left, width=28, height=25, activestyle="dotbox", exportselection=False)
        self.listbox.pack(fill="y", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self._select)
        controls = ttk.Frame(left)
        controls.pack(fill="x", pady=(8, 0))
        ttk.Button(controls, text="＋ 新建", command=self.add_item).pack(side="left", fill="x", expand=True)
        ttk.Button(controls, text="删除", command=self.delete_item).pack(side="left", padx=(6, 0))

        scroll = ScrollableFrame(self)
        scroll.grid(row=0, column=1, sticky="nsew")
        form = ttk.LabelFrame(scroll.inner, text="内容编辑", padding=12)
        form.pack(fill="both", expand=True)
        form.columnconfigure(1, weight=1)
        for row, (key, label, kind) in enumerate(self.fields):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="nw", padx=(0, 12), pady=5)
            self._add_control(form, row, key, kind)
        self.listbox_refresh()

    def _add_control(self, parent, row: int, key: str, kind: str):
        if kind in {"text_area", "list_area"}:
            widget = tk.Text(parent, width=60, height=4 if kind == "list_area" else 3, wrap="word", font=("Segoe UI", 9))
            widget.grid(row=row, column=1, sticky="ew", pady=3)
            self.widgets[key] = widget
            return
        if kind == "bool":
            variable = BooleanVar()
            self.vars[key] = variable
            ttk.Checkbutton(parent, variable=variable, text="显示为重点项目").grid(row=row, column=1, sticky="w", pady=5)
            return
        if kind.startswith("choice:"):
            variable = StringVar()
            self.vars[key] = variable
            options = kind.split(":", 1)[1].split(",")
            ttk.Combobox(parent, textvariable=variable, values=options, state="readonly", width=24).grid(row=row, column=1, sticky="w", pady=5)
            return
        if kind in {"asset", "download", "html"}:
            wrap = ttk.Frame(parent)
            wrap.grid(row=row, column=1, sticky="ew", pady=5)
            wrap.columnconfigure(0, weight=1)
            variable = StringVar()
            self.vars[key] = variable
            ttk.Entry(wrap, textvariable=variable).grid(row=0, column=0, sticky="ew")
            if kind == "download":
                ttk.Button(wrap, text="选取并复制项目 ZIP…", command=lambda v=variable: self._browse_download(v)).grid(row=0, column=1, padx=(6, 0))
            elif kind == "html":
                ttk.Button(wrap, text="选择并复制 HTML…", command=lambda v=variable: self._browse_html(v)).grid(row=0, column=1, padx=(6, 0))
            else:
                ttk.Button(wrap, text="选择文件…", command=lambda v=variable: self._browse_asset(v)).grid(row=0, column=1, padx=(6, 0))
            return
        if kind == "csv":
            variable = StringVar()
            self.vars[key] = variable
            ttk.Entry(parent, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=5)
            return
        variable = StringVar()
        self.vars[key] = variable
        ttk.Entry(parent, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=5)

    def _browse_asset(self, variable: StringVar):
        path = filedialog.askopenfilename(title="选择项目图片", filetypes=[("图片", "*.png *.jpg *.jpeg *.webp *.gif"), ("所有文件", "*.*")])
        if not path:
            return
        selected = Path(path).resolve()
        if selected.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
            messagebox.showerror("图片格式不支持", "请选择 PNG、JPG、WebP 或 GIF 图片。", parent=self)
            return
        try:
            relative = selected.relative_to(ROOT)
            variable.set(relative.as_posix())
            return
        except ValueError:
            pass
        destination = ROOT / "assets" / "images" / "projects" / selected.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and destination.read_bytes() != selected.read_bytes():
            messagebox.showerror("文件已存在", "同名图片已存在。请先重命名图片再导入。", parent=self)
            return
        if not destination.exists():
            shutil.copy2(selected, destination)
        variable.set(destination.relative_to(ROOT).as_posix())

    def _browse_download(self, variable: StringVar):
        path = filedialog.askopenfilename(title="选择项目发布包（ZIP）", filetypes=[("项目 ZIP", "*.zip")])
        if not path:
            return
        selected = Path(path).resolve()
        if selected.suffix.lower() != ".zip":
            messagebox.showerror("项目包格式无效", "请选择 ZIP 文件。", parent=self)
            return
        try:
            relative = selected.relative_to(ROOT)
            if relative.as_posix().startswith("assets/downloads/"):
                variable.set(relative.as_posix())
                return
        except ValueError:
            pass
        project_id = self.vars.get("id").get().strip() if self.vars.get("id") else "project"
        slug = re.sub(r"[^a-z0-9-]+", "-", project_id.lower()).strip("-") or "project"
        destination_dir = ROOT / "assets" / "downloads" / slug
        try:
            destination_dir.mkdir(parents=True, exist_ok=True)
            destination = destination_dir / f"{slug}-project.zip"
            if selected != destination.resolve():
                if destination.exists() and not filecmp.cmp(selected, destination, shallow=False):
                    index = 2
                    while True:
                        candidate = destination_dir / f"{slug}-project-{index}.zip"
                        if not candidate.exists() or filecmp.cmp(selected, candidate, shallow=False):
                            destination = candidate
                            break
                        index += 1
                if not destination.exists():
                    shutil.copy2(selected, destination)
            if not destination.is_file() or not filecmp.cmp(selected, destination, shallow=False):
                raise OSError("复制后的文件与所选 ZIP 不一致。")
        except Exception as error:
            messagebox.showerror("项目 ZIP 添加失败", f"无法复制项目 ZIP：\n{error}", parent=self)
            return
        relative = destination.relative_to(ROOT).as_posix()
        variable.set(relative)
        self.app.status.set(f"项目 ZIP 已复制：{relative}。点击“保存内容”写入项目。")

    def _browse_html(self, variable: StringVar):
        path = filedialog.askopenfilename(title="选择架构图 HTML", filetypes=[("HTML 文件", "*.html *.htm"), ("所有文件", "*.*")])
        if not path:
            return
        selected = Path(path).resolve()
        if selected.suffix.lower() not in {".html", ".htm"}:
            messagebox.showerror("文件格式不支持", "请选择 .html 或 .htm 文件。", parent=self)
            return
        try:
            relative = selected.relative_to(ROOT)
            if relative.as_posix().startswith("assets/embeds/"):
                variable.set(relative.as_posix())
                return
        except ValueError:
            pass
        destination_dir = ROOT / "assets" / "embeds"
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / selected.name
        if destination.exists() and destination.read_bytes() != selected.read_bytes():
            destination = destination_dir / f"{selected.stem}-{datetime.now().strftime('%Y%m%d-%H%M%S')}{selected.suffix.lower()}"
        if not destination.exists():
            shutil.copy2(selected, destination)
        variable.set(destination.relative_to(ROOT).as_posix())

    def _select(self, _event=None):
        selected = self.listbox.curselection()
        if not selected:
            return
        index = selected[0]
        if index == self.current_index:
            return
        self._read_form_into_item()
        self.current_index = index
        self._load_item(self.app.data[self.key][index])

    def _load_item(self, item: dict):
        for key, _label, kind in self.fields:
            if kind in {"text_area", "list_area"}:
                widget = self.widgets[key]
                widget.delete("1.0", "end")
                value = item.get(key)
                if kind == "list_area":
                    if isinstance(value, dict):
                        parts = value.get("zh") if isinstance(value.get("zh"), list) else value.get("en")
                    else:
                        parts = value
                    text = "\n".join(str(part) for part in parts) if isinstance(parts, list) else localized_text(value)
                else:
                    text = localized_text(value)
                widget.insert("1.0", text)
            elif kind == "bool":
                self.vars[key].set(bool(item.get(key, False)))
            elif kind == "csv":
                value = item.get(key, [])
                self.vars[key].set(", ".join(str(part) for part in value) if isinstance(value, list) else str(value))
            elif kind == "text":
                self.vars[key].set(localized_text(item.get(key, "")))
            else:
                self.vars[key].set(str(item.get(key, "")))

    def _read_form_into_item(self):
        if self.current_index is None or self.current_index >= len(self.app.data[self.key]):
            return
        item = dict(self.app.data[self.key][self.current_index])
        for key, _label, kind in self.fields:
            if kind == "text":
                item[key] = loc_pair(self.vars[key].get().strip())
            elif kind == "text_area":
                item[key] = loc_pair(self.widgets[key].get("1.0", "end-1c").strip())
            elif kind == "list_area":
                lines = [line.strip() for line in self.widgets[key].get("1.0", "end-1c").splitlines() if line.strip()]
                item[key] = loc_list(lines)
            elif kind == "bool":
                item[key] = bool(self.vars[key].get())
            elif kind == "csv":
                item[key] = [part.strip() for part in self.vars[key].get().split(",") if part.strip()]
            else:
                item[key] = self.vars[key].get().strip()
        self.app.data[self.key][self.current_index] = item

    def listbox_refresh(self, select: int | None = None):
        self.listbox.delete(0, "end")
        for item in self.app.data[self.key]:
            title = item.get("name") or item.get("title") or {}
            label = title.get("zh") if isinstance(title, dict) else str(title)
            self.listbox.insert("end", f"{label or item.get('id','未命名')}  ·  {item.get('id','')}")
        if self.app.data[self.key]:
            index = min(select if select is not None else (self.current_index or 0), len(self.app.data[self.key]) - 1)
            self.current_index = index
            self.listbox.selection_set(index)
            self._load_item(self.app.data[self.key][index])
        else:
            self.current_index = None

    def add_item(self):
        self._read_form_into_item()
        item = blank_item(self.key, len(self.app.data[self.key]) + 1)
        if self.key == "contacts":
            used = {entry.get("id") for entry in self.app.data[self.key]}
            if len(used) >= 3:
                messagebox.showinfo("联系入口", "网站目前支持微信、QQ 和 Telegram 三个原生联系入口。", parent=self)
                return
            item["id"] = next(platform for platform in ("wechat", "qq", "telegram") if platform not in used)
        self.app.data[self.key].append(item)
        self.current_index = len(self.app.data[self.key]) - 1
        self.listbox_refresh(select=self.current_index)

    def delete_item(self):
        if self.current_index is None:
            return
        item = self.app.data[self.key][self.current_index]
        if not messagebox.askyesno("删除内容", f"确定删除“{item.get('id', '此条内容')}”吗？", parent=self):
            return
        del self.app.data[self.key][self.current_index]
        self.current_index = min(self.current_index, len(self.app.data[self.key]) - 1) if self.app.data[self.key] else None
        self.listbox_refresh(select=self.current_index)

    def _validate(self) -> None:
        seen = set()
        for item in self.app.data[self.key]:
            item_id = item.get("id", "")
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", item_id):
                raise ValueError(f"{self.key}: ID '{item_id}' 只能包含小写字母、数字和连字符。")
            if item_id in seen:
                raise ValueError(f"{self.key}: ID '{item_id}' 重复。")
            seen.add(item_id)
            for field in ("name", "title", "description", "status"):
                value = item.get(field)
                if isinstance(value, dict) and not localized_text(value).strip():
                    raise ValueError(f"{item_id}: {field} 不能为空。")
            if self.key == "projects":
                details = item.get("details")
                if details is not None and (not isinstance(details, dict) or not all(isinstance(details.get(language, ""), str) for language in ("zh", "en"))):
                    raise ValueError(f"{item_id}: 详细介绍需要使用文本格式。")
                features = item.get("features", {"zh": [], "en": []})
                if not isinstance(features, dict) or not all(isinstance(features.get(language, []), list) and all(isinstance(feature, str) for feature in features.get(language, [])) for language in ("zh", "en")):
                    raise ValueError(f"{item_id}: 主要功能需要是字符串列表。")
            if self.key == "projects" and item.get("type") not in {"app", "plugin", "experiment"}:
                raise ValueError(f"{item_id}: 项目分类无效。")
            if self.key == "projects" and item.get("cover"):
                cover = str(item["cover"])
                if not cover.startswith("assets/") or ".." in cover or not (ROOT / cover).is_file():
                    raise ValueError(f"{item_id}: 封面必须是网站 assets/ 目录中的现有图片。")
            if self.key == "projects" and item.get("architectureHtml"):
                architecture = str(item["architectureHtml"])
                if not (architecture.startswith("assets/embeds/") and ".." not in architecture and "\\" not in architecture and architecture.lower().endswith((".html", ".htm")) and (ROOT / architecture).is_file()):
                    raise ValueError(f"{item_id}: 架构图 HTML 必须是网站 assets/embeds/ 下现有的 HTML 文件。")
            if self.key == "projects" and item.get("href"):
                href = str(item["href"])
                if not (href.startswith("#") or href.startswith("https://")):
                    raise ValueError(f"{item_id}: 项目链接应使用板块锚点或 HTTPS 地址。")
            if self.key == "projects":
                repository = str(item.get("repository", ""))
                if repository and not repository.startswith("https://"):
                    raise ValueError(f"{item_id}: 仓库链接必须使用 HTTPS 地址。")
                download = str(item.get("downloadUrl", ""))
                if download and not (download.startswith("https://") or (download.startswith("assets/downloads/") and ".." not in download and "\\" not in download and download.lower().endswith(".zip") and (ROOT / download).is_file())):
                    raise ValueError(f"{item_id}: 下载项必须是 HTTPS 链接或网站 assets/downloads/ 下现有的 ZIP 文件。")
                quark = str(item.get("quarkUrl", ""))
                if quark and not quark.startswith("https://"):
                    raise ValueError(f"{item_id}: 夸克网盘链接必须使用 HTTPS 地址。")
            if self.key == "plugins":
                for field in ("url", "repository"):
                    link = str(item.get(field, ""))
                    if link and not (link.startswith("#") or link.startswith("https://")):
                        raise ValueError(f"{item_id}: {field} 应使用 HTTPS 地址。")
            if self.key == "contacts":
                if item_id not in {"wechat", "qq", "telegram"}:
                    raise ValueError("联系入口 ID 只支持 wechat、qq、telegram。")
                icon = str(item.get("icon", ""))
                if not icon.startswith("assets/icons/social/") or ".." in icon or not (ROOT / icon).is_file():
                    raise ValueError(f"{item_id}: 图标必须使用网站 assets/icons/social/ 中的文件。")
                link = str(item.get("url", ""))
                if link and not link.startswith("https://"):
                    raise ValueError(f"{item_id}: 联系链接必须使用 HTTPS。")
        
    def _drop_blank_items(self):
        items = self.app.data[self.key]
        current = self.current_index
        kept = []
        new_index = None
        for index, item in enumerate(items):
            if is_blank_item(item):
                continue
            if index == current:
                new_index = len(kept)
            kept.append(item)
        if len(kept) == len(items):
            return
        self.app.data[self.key] = kept
        if not kept:
            self.current_index = None
        elif new_index is not None:
            self.current_index = new_index
        elif current is not None:
            self.current_index = min(current, len(kept) - 1)

    def flush(self, drop_blank: bool = False):
        self._read_form_into_item()
        if drop_blank:
            self._drop_blank_items()
        self._validate()
        self.listbox_refresh(select=self.current_index)


class SiteTextPage(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.entries: dict[str, object] = {}
        self.scroll = ScrollableFrame(self)
        self.scroll.pack(fill="both", expand=True)
        self.form = self.scroll.inner
        self.form.configure(padding=14)
        self.form.columnconfigure(1, weight=1)
        for row, (path, label, kind) in enumerate(SITE_FIELDS):
            ttk.Label(self.form, text=label).grid(row=row, column=0, sticky="nw", padx=(0, 14), pady=5)
            value = self._get(path)
            if kind == "text_area":
                widget = tk.Text(self.form, width=60, height=3, wrap="word", font=("Segoe UI", 9))
                widget.grid(row=row, column=1, sticky="ew", pady=4)
                widget.insert("1.0", localized_text(value))
                self.entries[path] = widget
            elif kind == "text":
                variable = StringVar(value=localized_text(value))
                self.entries[path] = variable
                ttk.Entry(self.form, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=4)
            elif kind == "csv":
                variable = StringVar(value=", ".join(value or []))
                self.entries[path] = variable
                ttk.Entry(self.form, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=4)
            elif path == "profile.avatar":
                row_frame = ttk.Frame(self.form)
                row_frame.grid(row=row, column=1, sticky="ew", pady=4)
                row_frame.columnconfigure(0, weight=1)
                variable = StringVar(value=str(value or ""))
                self.entries[path] = variable
                ttk.Entry(row_frame, textvariable=variable).grid(row=0, column=0, sticky="ew")
                ttk.Button(row_frame, text="选择并复制头像…", command=self._browse_avatar).grid(row=0, column=1, padx=(8, 0))
            else:
                variable = StringVar(value=str(value or ""))
                self.entries[path] = variable
                ttk.Entry(self.form, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=4)

    def _get(self, path: str):
        value = self.app.data
        for key in path.split("."):
            value = value[key]
        return value

    def refresh(self):
        for key, widget in self.entries.items():
            value = self._get(key)
            if isinstance(widget, tk.Text):
                widget.delete("1.0", "end")
                widget.insert("1.0", localized_text(value))
            elif SITE_FIELD_KINDS.get(key) in {"text", "text_area"}:
                widget.set(localized_text(value))
            elif isinstance(value, list):
                widget.set(", ".join(value))
            else:
                widget.set(str(value or ""))

    def flush(self):
        for key, widget in self.entries.items():
            if isinstance(widget, tk.Text):
                value = widget.get("1.0", "end-1c").strip()
            else:
                value = widget.get().strip()
            parts = key.split(".")
            target = self.app.data
            for part in parts[:-1]:
                target = target[part]
            if SITE_FIELD_KINDS.get(key) in {"text", "text_area"}:
                target[parts[-1]] = loc_pair(value)
            elif key.endswith("interests") or key.endswith("stack"):
                target[parts[-1]] = [part.strip() for part in value.split(",") if part.strip()]
            else:
                target[parts[-1]] = value
        avatar = str(self.app.data["profile"].get("avatar", ""))
        if not avatar.startswith("assets/images/avatar/") or ".." in avatar or "\\" in avatar or Path(avatar).suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS or not (ROOT / avatar).is_file():
            raise ValueError("头像路径必须指向 assets/images/avatar/ 中的现有图片。")

    def _browse_avatar(self):
        filename = filedialog.askopenfilename(title="选择网站头像", filetypes=[("图片", "*.png *.jpg *.jpeg *.webp *.gif")], parent=self)
        if not filename:
            return
        selected = Path(filename).resolve()
        if selected.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
            messagebox.showerror("图片格式不支持", "请选择 PNG、JPG、WebP 或 GIF 图片。", parent=self)
            return
        destination_dir = ROOT / "assets" / "images" / "avatar"
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / selected.name
        if selected != destination.resolve():
            if destination.exists() and destination.read_bytes() != selected.read_bytes():
                destination = destination_dir / f"{selected.stem}-avatar{selected.suffix.lower()}"
            shutil.copy2(selected, destination)
        self.entries["profile.avatar"].set(destination.relative_to(ROOT).as_posix())


class StartupSettingsPage(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=20)
        self.app = app
        self.scroll = ScrollableFrame(self)
        self.scroll.pack(fill="both", expand=True)
        body = self.scroll.inner
        defaults = app.data.setdefault("defaults", {})
        self.language = StringVar(value=defaults.get("language", "zh"))
        self.theme = StringVar(value=defaults.get("theme", "light"))
        self.glass = StringVar(value=defaults.get("glass", "frosted"))
        self.wallpaper = StringVar(value=defaults.get("wallpaper", "artwork"))
        self.wallpaper_asset = StringVar(value=defaults.get("wallpaperAsset", "assets/images/backgrounds/default-artwork.webp"))
        self.motion = tk.IntVar(value=int(defaults.get("motionStrength", 4)))
        self.entry_bounce_enabled = BooleanVar(value=bool(defaults.get("entryBounceEnabled", True)))
        self.entry_bounce_strength = tk.IntVar(value=int(defaults.get("entryBounceStrength", 5)))
        self.project_card_shape = tk.IntVar(value=int(defaults.get("projectCardShape", 6)))
        self.project_card_size = tk.IntVar(value=int(defaults.get("projectCardSize", 2)))
        self.project_card_min_width = tk.IntVar(value=int(defaults.get("projectCardMinWidth", 300)))
        self.project_cover_priority_layout = BooleanVar(value=bool(defaults.get("projectCoverPriorityLayout", True)))
        self.project_click_expand_enabled = BooleanVar(value=bool(defaults.get("projectClickExpandEnabled", True)))
        self.project_small_expand_enabled = BooleanVar(value=bool(defaults.get("projectSmallExpandEnabled", defaults.get("projectClickExpandEnabled", True))))
        self.project_large_expand_enabled = BooleanVar(value=bool(defaults.get("projectLargeExpandEnabled", False)))
        self.project_small_default_expanded = BooleanVar(value=bool(defaults.get("projectSmallDefaultExpanded", False)))
        self.project_large_default_expanded = BooleanVar(value=bool(defaults.get("projectLargeDefaultExpanded", True)))
        self.project_small_width = tk.IntVar(value=int(defaults.get("projectSmallWidth", 300)))
        self.project_small_height = tk.IntVar(value=int(defaults.get("projectSmallHeight", 260)))
        self.project_small_expanded_width = tk.IntVar(value=int(defaults.get("projectSmallExpandedWidth", 760)))
        self.project_small_expanded_height = tk.IntVar(value=int(defaults.get("projectSmallExpandedHeight", 420)))
        self.project_large_width = tk.IntVar(value=int(defaults.get("projectLargeWidth", 620)))
        self.project_large_height = tk.IntVar(value=int(defaults.get("projectLargeHeight", 340)))
        self.project_large_expanded_width = tk.IntVar(value=int(defaults.get("projectLargeExpandedWidth", 860)))
        self.project_large_expanded_height = tk.IntVar(value=int(defaults.get("projectLargeExpandedHeight", 480)))
        self.project_three_level_visual_mode = BooleanVar(value=bool(defaults.get("projectThreeLevelVisualMode", False)))
        self.music_source = StringVar(value=defaults.get("musicSource", ""))
        self.music_autoplay = BooleanVar(value=bool(defaults.get("musicAutoplay", False)))
        self.music_reactive_enabled = BooleanVar(value=bool(defaults.get("musicReactiveMotion", False)))
        self.music_reactive_strength = tk.IntVar(value=int(defaults.get("musicReactiveStrength", 3)))
        body.columnconfigure(1, weight=1)
        body.columnconfigure(3, weight=1)

        ttk.Label(body, text="网站起始状态", font=("Segoe UI", 16, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ttk.Label(body, text="仅作用于没有保存个人偏好的新访客；已保存的语言、主题、玻璃和壁纸选择仍优先。", wraplength=800).grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 18))
        fields = [
            ("起始语言", self.language, (("中文", "zh"), ("English", "en"))),
            ("起始主题", self.theme, (("浅色", "light"), ("深色", "dark"))),
            ("起始玻璃", self.glass, (("磨砂玻璃", "frosted"), ("极透玻璃", "clear"))),
            ("默认壁纸场景", self.wallpaper, (("网站插画", "artwork"), ("冰蓝静景", "ice"), ("缓慢流光", "aurora"), ("自定义图片", "custom"))),
        ]
        self.combos: list[tuple[StringVar, StringVar, dict]] = []
        for row, (label, variable, options) in enumerate(fields, start=2):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", padx=(0, 18), pady=7)
            labels = [caption for caption, _value in options]
            mapping = {caption: value for caption, value in options}
            reverse = {value: caption for caption, value in options}
            combo_var = StringVar(value=reverse.get(variable.get(), labels[0]))
            combo = ttk.Combobox(body, textvariable=combo_var, values=labels, state="readonly", width=24)
            combo.grid(row=row, column=1, sticky="w", pady=7)
            combo.bind("<<ComboboxSelected>>", lambda _event, v=variable, cv=combo_var, mapping=mapping: v.set(mapping[cv.get()]))
            self.combos.append((variable, combo_var, reverse))
            if variable is self.wallpaper:
                self.wallpaper_combo = combo_var

        ttk.Label(body, text="自定义壁纸图片").grid(row=6, column=0, sticky="w", padx=(0, 18), pady=7)
        asset_row = ttk.Frame(body)
        asset_row.grid(row=6, column=1, columnspan=2, sticky="ew", pady=7)
        asset_row.columnconfigure(0, weight=1)
        ttk.Entry(asset_row, textvariable=self.wallpaper_asset).grid(row=0, column=0, sticky="ew")
        ttk.Button(asset_row, text="选择并复制图片…", command=self._browse_wallpaper).grid(row=0, column=1, padx=(8, 0))
        ttk.Label(body, text="面板跟随幅度").grid(row=7, column=0, sticky="w", padx=(0, 18), pady=7)
        motion_row = ttk.Frame(body)
        motion_row.grid(row=7, column=1, sticky="ew", pady=7)
        motion_row.columnconfigure(0, weight=1)
        ttk.Scale(motion_row, from_=0, to=10, variable=self.motion, command=lambda _value: self.motion_label.configure(text=f"{self.motion.get()} / 10")).grid(row=0, column=0, sticky="ew")
        self.motion_label = ttk.Label(motion_row, text=f"{self.motion.get()} / 10", width=8)
        self.motion_label.grid(row=0, column=1, padx=(10, 0))
        ttk.Checkbutton(body, text="每次刷新页面时播放板块弹跳入场", variable=self.entry_bounce_enabled).grid(row=8, column=0, columnspan=2, sticky="w", pady=(14, 4))
        ttk.Label(body, text="弹跳幅度").grid(row=9, column=0, sticky="w", padx=(0, 18), pady=7)
        bounce_row = ttk.Frame(body)
        bounce_row.grid(row=9, column=1, sticky="ew", pady=7)
        bounce_row.columnconfigure(0, weight=1)
        ttk.Scale(bounce_row, from_=0, to=10, variable=self.entry_bounce_strength, command=lambda _value: self.bounce_label.configure(text=f"{self.entry_bounce_strength.get()} / 10")).grid(row=0, column=0, sticky="ew")
        self.bounce_label = ttk.Label(bounce_row, text=f"{self.entry_bounce_strength.get()} / 10", width=8)
        self.bounce_label.grid(row=0, column=1, padx=(10, 0))
        ttk.Label(body, text="项目卡片方正度").grid(row=10, column=0, sticky="w", padx=(0, 18), pady=7)
        shape_row = ttk.Frame(body)
        shape_row.grid(row=10, column=1, sticky="ew", pady=7)
        shape_row.columnconfigure(0, weight=1)
        ttk.Scale(shape_row, from_=0, to=10, variable=self.project_card_shape, command=lambda _value: self.shape_label.configure(text=f"{self.project_card_shape.get()} / 10")).grid(row=0, column=0, sticky="ew")
        self.shape_label = ttk.Label(shape_row, text=f"{self.project_card_shape.get()} / 10", width=8)
        self.shape_label.grid(row=0, column=1, padx=(10, 0))
        ttk.Label(body, text="全部项目卡片大小").grid(row=11, column=0, sticky="w", padx=(0, 18), pady=7)
        size_row = ttk.Frame(body)
        size_row.grid(row=11, column=1, sticky="ew", pady=7)
        size_row.columnconfigure(0, weight=1)
        ttk.Scale(size_row, from_=0, to=10, variable=self.project_card_size, command=lambda _value: self.size_label.configure(text=f"{self.project_card_size.get()} / 10")).grid(row=0, column=0, sticky="ew")
        self.size_label = ttk.Label(size_row, text=f"{self.project_card_size.get()} / 10", width=8)
        self.size_label.grid(row=0, column=1, padx=(10, 0))

        ttk.Label(body, text="背景音乐文件或 HTTPS 链接").grid(row=12, column=0, sticky="w", padx=(0, 18), pady=7)
        music_row = ttk.Frame(body)
        music_row.grid(row=12, column=1, columnspan=2, sticky="ew", pady=7)
        music_row.columnconfigure(0, weight=1)
        ttk.Entry(music_row, textvariable=self.music_source).grid(row=0, column=0, sticky="ew")
        ttk.Button(music_row, text="选择并复制本地音乐…", command=self._browse_music).grid(row=0, column=1, padx=(8, 0))
        ttk.Checkbutton(body, text="访客打开网站时自动尝试播放背景音乐（浏览器可能要求先点击播放）", variable=self.music_autoplay).grid(row=13, column=0, columnspan=3, sticky="w", pady=(7, 2))
        ttk.Label(body, text="全部项目卡片最小宽度（像素）").grid(row=14, column=0, sticky="w", padx=(0, 18), pady=7)
        width_row = ttk.Frame(body)
        width_row.grid(row=14, column=1, sticky="ew", pady=7)
        width_row.columnconfigure(0, weight=1)
        ttk.Scale(width_row, from_=220, to=480, variable=self.project_card_min_width, command=lambda _value: self.width_label.configure(text=f"{self.project_card_min_width.get()} px")).grid(row=0, column=0, sticky="ew")
        self.width_label = ttk.Label(width_row, text=f"{self.project_card_min_width.get()} px", width=8)
        self.width_label.grid(row=0, column=1, padx=(10, 0))
        ttk.Label(body, text="项目卡片展开与尺寸", font=("Segoe UI", 11, "bold")).grid(row=15, column=0, columnspan=3, sticky="w", pady=(14, 5))
        ttk.Checkbutton(body, text="启用三级方格视效：五列项目方格，点击按一级 / 4×4 二级 / 玻璃面板三级展开（覆盖常规卡片布局设置）", variable=self.project_three_level_visual_mode).grid(row=16, column=0, columnspan=4, sticky="w", pady=(3, 7))
        ttk.Checkbutton(body, text="允许小卡片在格子内展开", variable=self.project_small_expand_enabled).grid(row=17, column=0, sticky="w", pady=3)
        ttk.Checkbutton(body, text="允许大卡片在格子内展开", variable=self.project_large_expand_enabled).grid(row=17, column=1, sticky="w", pady=3)
        ttk.Checkbutton(body, text="小卡片默认展开", variable=self.project_small_default_expanded).grid(row=18, column=0, sticky="w", pady=3)
        ttk.Checkbutton(body, text="大卡片默认展开", variable=self.project_large_default_expanded).grid(row=18, column=1, sticky="w", pady=3)
        size_specs = [
            ("小卡片默认宽度", self.project_small_width), ("小卡片默认高度", self.project_small_height),
            ("小卡片展开宽度", self.project_small_expanded_width), ("小卡片展开高度", self.project_small_expanded_height),
            ("大卡片默认宽度", self.project_large_width), ("大卡片默认高度", self.project_large_height),
            ("大卡片展开宽度", self.project_large_expanded_width), ("大卡片展开高度", self.project_large_expanded_height),
        ]
        self.dimension_labels: list[tuple[tk.IntVar, ttk.Label]] = []
        for offset in range(4):
            row = 19 + offset
            for side, (label, variable) in enumerate(size_specs[offset * 2:offset * 2 + 2]):
                label_col = side * 2
                ttk.Label(body, text=label).grid(row=row, column=label_col, sticky="w", padx=(0, 7 if side == 0 else 10), pady=3)
                size_row = ttk.Frame(body)
                size_row.grid(row=row, column=label_col + 1, sticky="ew", pady=3)
                size_row.columnconfigure(0, weight=1)
                scale = ttk.Scale(size_row, from_=180, to=1100, variable=variable)
                scale.grid(row=0, column=0, sticky="ew")
                value_label = ttk.Label(size_row, text=f"{variable.get()} px", width=8)
                value_label.grid(row=0, column=1, padx=(5, 0))
                scale.configure(command=lambda _value, v=variable, value=value_label: value.configure(text=f"{v.get()} px"))
                self.dimension_labels.append((variable, value_label))
        ttk.Checkbutton(body, text="封面优先排版：有插图的项目用大卡片，无插图项目用小卡片", variable=self.project_cover_priority_layout).grid(row=23, column=0, columnspan=3, sticky="w", pady=5)
        ttk.Checkbutton(body, text="实验性：使用音乐频谱驱动全站板块律动", variable=self.music_reactive_enabled).grid(row=24, column=0, columnspan=3, sticky="w", pady=(8, 2))
        ttk.Label(body, text="音乐律动幅度").grid(row=25, column=0, sticky="w", padx=(0, 18), pady=7)
        reactive_row = ttk.Frame(body)
        reactive_row.grid(row=25, column=1, sticky="ew", pady=7)
        reactive_row.columnconfigure(0, weight=1)
        ttk.Scale(reactive_row, from_=0, to=10, variable=self.music_reactive_strength, command=lambda _value: self.reactive_label.configure(text=f"{self.music_reactive_strength.get()} / 10")).grid(row=0, column=0, sticky="ew")
        self.reactive_label = ttk.Label(reactive_row, text=f"{self.music_reactive_strength.get()} / 10", width=8)
        self.reactive_label.grid(row=0, column=1, padx=(10, 0))
        ttk.Label(body, text="本地音乐复制到 assets/audio/；云端请填写 HTTPS 音频直链。启用三级方格视效后，网页上的其他卡片布局开关将由该模式覆盖。", wraplength=800).grid(row=26, column=0, columnspan=4, sticky="w", pady=(6, 0))

    def _browse_wallpaper(self):
        filename = filedialog.askopenfilename(title="选择网站默认壁纸", filetypes=[("图片", "*.png *.jpg *.jpeg *.webp *.gif")])
        if not filename:
            return
        selected = Path(filename).resolve()
        if selected.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
            messagebox.showerror("图片格式不支持", "请选择 PNG、JPG、WebP 或 GIF 图片。", parent=self)
            return
        destination_dir = ROOT / "assets" / "images" / "backgrounds"
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / selected.name
        if selected != destination.resolve():
            if destination.exists() and destination.read_bytes() != selected.read_bytes():
                destination = destination_dir / f"{selected.stem}-startup{selected.suffix.lower()}"
            shutil.copy2(selected, destination)
        self.wallpaper_asset.set(destination.relative_to(ROOT).as_posix())
        self.wallpaper.set("custom")
        self.wallpaper_combo.set("自定义图片")

    def _browse_music(self):
        filename = filedialog.askopenfilename(title="选择背景音乐", filetypes=[("音频", "*.mp3 *.m4a *.ogg *.wav *.flac *.aac")])
        if not filename:
            return
        selected = Path(filename).resolve()
        if selected.suffix.lower() not in ALLOWED_AUDIO_EXTENSIONS:
            messagebox.showerror("音频格式不支持", "请选择 MP3、M4A、OGG、WAV、FLAC 或 AAC 音频。", parent=self)
            return
        destination_dir = ROOT / "assets" / "audio"
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / selected.name
        if selected != destination.resolve():
            if destination.exists() and destination.read_bytes() != selected.read_bytes():
                destination = destination_dir / f"{selected.stem}-background{selected.suffix.lower()}"
            shutil.copy2(selected, destination)
        self.music_source.set(destination.relative_to(ROOT).as_posix())

    def refresh(self):
        defaults = self.app.data.get("defaults", {})
        self.language.set(defaults.get("language", "zh"))
        self.theme.set(defaults.get("theme", "light"))
        self.glass.set(defaults.get("glass", "frosted"))
        self.wallpaper.set(defaults.get("wallpaper", "artwork"))
        self.wallpaper_asset.set(defaults.get("wallpaperAsset", "assets/images/backgrounds/default-artwork.webp"))
        self.motion.set(int(defaults.get("motionStrength", 4)))
        self.entry_bounce_enabled.set(bool(defaults.get("entryBounceEnabled", True)))
        self.entry_bounce_strength.set(int(defaults.get("entryBounceStrength", 5)))
        self.project_card_shape.set(int(defaults.get("projectCardShape", 6)))
        self.project_card_size.set(int(defaults.get("projectCardSize", 2)))
        self.project_card_min_width.set(int(defaults.get("projectCardMinWidth", 300)))
        self.project_cover_priority_layout.set(bool(defaults.get("projectCoverPriorityLayout", True)))
        self.project_click_expand_enabled.set(bool(defaults.get("projectClickExpandEnabled", True)))
        self.project_small_expand_enabled.set(bool(defaults.get("projectSmallExpandEnabled", defaults.get("projectClickExpandEnabled", True))))
        self.project_large_expand_enabled.set(bool(defaults.get("projectLargeExpandEnabled", False)))
        self.project_small_default_expanded.set(bool(defaults.get("projectSmallDefaultExpanded", False)))
        self.project_large_default_expanded.set(bool(defaults.get("projectLargeDefaultExpanded", True)))
        self.project_small_width.set(int(defaults.get("projectSmallWidth", 300)))
        self.project_small_height.set(int(defaults.get("projectSmallHeight", 260)))
        self.project_small_expanded_width.set(int(defaults.get("projectSmallExpandedWidth", 760)))
        self.project_small_expanded_height.set(int(defaults.get("projectSmallExpandedHeight", 420)))
        self.project_large_width.set(int(defaults.get("projectLargeWidth", 620)))
        self.project_large_height.set(int(defaults.get("projectLargeHeight", 340)))
        self.project_large_expanded_width.set(int(defaults.get("projectLargeExpandedWidth", 860)))
        self.project_large_expanded_height.set(int(defaults.get("projectLargeExpandedHeight", 480)))
        self.project_three_level_visual_mode.set(bool(defaults.get("projectThreeLevelVisualMode", False)))
        self.music_source.set(defaults.get("musicSource", ""))
        self.music_autoplay.set(bool(defaults.get("musicAutoplay", False)))
        self.music_reactive_enabled.set(bool(defaults.get("musicReactiveMotion", False)))
        self.music_reactive_strength.set(int(defaults.get("musicReactiveStrength", 3)))
        for variable, combo_var, reverse in self.combos:
            combo_var.set(reverse.get(variable.get(), ""))
        self.motion_label.configure(text=f"{self.motion.get()} / 10")
        self.bounce_label.configure(text=f"{self.entry_bounce_strength.get()} / 10")
        self.shape_label.configure(text=f"{self.project_card_shape.get()} / 10")
        self.size_label.configure(text=f"{self.project_card_size.get()} / 10")
        self.width_label.configure(text=f"{self.project_card_min_width.get()} px")
        self.reactive_label.configure(text=f"{self.music_reactive_strength.get()} / 10")
        for variable, label in self.dimension_labels:
            label.configure(text=f"{variable.get()} px")

    def flush(self):
        if self.language.get() not in {"zh", "en"} or self.theme.get() not in {"light", "dark"} or self.glass.get() not in {"frosted", "clear"}:
            raise ValueError("网站起始语言、主题或玻璃模式无效。")
        if self.wallpaper.get() not in {"artwork", "ice", "aurora", "custom"}:
            raise ValueError("默认壁纸场景无效。")
        asset = self.wallpaper_asset.get().strip()
        if self.wallpaper.get() == "custom" and (not asset.startswith("assets/images/backgrounds/") or ".." in asset or "\\" in asset or Path(asset).suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS or not (ROOT / asset).is_file()):
            raise ValueError("自定义壁纸必须是 assets/images/backgrounds/ 中的现有图片。")
        music = self.music_source.get().strip()
        if music:
            parsed = urlparse(music)
            local_ok = music.startswith("assets/audio/") and ".." not in music and "\\" not in music and Path(music).suffix.lower() in ALLOWED_AUDIO_EXTENSIONS and (ROOT / music).is_file()
            remote_ok = parsed.scheme == "https" and bool(parsed.netloc)
            if not (local_ok or remote_ok):
                raise ValueError("背景音乐请使用 assets/audio/ 中的音频文件，或填写有效的 HTTPS 音频直链。")
        elif self.music_autoplay.get():
            raise ValueError("启用自动播放前，请先选择本地音乐或填写 HTTPS 音频直链。")
        if self.music_reactive_enabled.get() and not music:
            raise ValueError("启用音乐频谱律动前，请先选择本地音乐或填写 HTTPS 音频直链。")
        self.app.data["defaults"] = {
            "language": self.language.get(),
            "theme": self.theme.get(),
            "glass": self.glass.get(),
            "wallpaper": self.wallpaper.get(),
            "wallpaperAsset": asset or "assets/images/backgrounds/default-artwork.webp",
            "motionStrength": max(0, min(10, int(self.motion.get()))),
            "entryBounceEnabled": bool(self.entry_bounce_enabled.get()),
            "entryBounceStrength": max(0, min(10, int(self.entry_bounce_strength.get()))),
            "projectCardShape": max(0, min(10, int(self.project_card_shape.get()))),
            "projectCardSize": max(0, min(10, int(self.project_card_size.get()))),
            "projectCardMinWidth": max(220, min(480, int(self.project_card_min_width.get()))),
            "projectCoverPriorityLayout": bool(self.project_cover_priority_layout.get()),
            "projectClickExpandEnabled": bool(self.project_click_expand_enabled.get()),
            "projectSmallExpandEnabled": bool(self.project_small_expand_enabled.get()),
            "projectLargeExpandEnabled": bool(self.project_large_expand_enabled.get()),
            "projectSmallDefaultExpanded": bool(self.project_small_default_expanded.get()),
            "projectLargeDefaultExpanded": bool(self.project_large_default_expanded.get()),
            "projectSmallWidth": max(180, min(1100, int(self.project_small_width.get()))),
            "projectSmallHeight": max(180, min(1100, int(self.project_small_height.get()))),
            "projectSmallExpandedWidth": max(180, min(1100, int(self.project_small_expanded_width.get()))),
            "projectSmallExpandedHeight": max(180, min(1100, int(self.project_small_expanded_height.get()))),
            "projectLargeWidth": max(180, min(1100, int(self.project_large_width.get()))),
            "projectLargeHeight": max(180, min(1100, int(self.project_large_height.get()))),
            "projectLargeExpandedWidth": max(180, min(1100, int(self.project_large_expanded_width.get()))),
            "projectLargeExpandedHeight": max(180, min(1100, int(self.project_large_expanded_height.get()))),
            "projectThreeLevelVisualMode": bool(self.project_three_level_visual_mode.get()),
            "musicSource": music,
            "musicAutoplay": bool(self.music_autoplay.get()),
            "musicReactiveMotion": bool(self.music_reactive_enabled.get()),
            "musicReactiveStrength": max(0, min(10, int(self.music_reactive_strength.get()))),
        }


class EditorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("VOID STUDIO · 内容编辑器")
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        width = int(screen_width * 0.7)
        height = int(screen_height * 0.7)
        self.root.geometry(f"{width}x{height}+{(screen_width - width) // 2}+{(screen_height - height) // 2}")
        self.root.minsize(900, 600)
        self.data = read_data()
        self.server: ThreadingHTTPServer | None = None
        self.pages: list[object] = []
        self.syncing = False
        self.pushing = False
        self.speed_checking = False
        self.push_cancel = threading.Event()
        self.sync_queue: queue.Queue = queue.Queue()
        self.sync_buttons: list[ttk.Button] = []
        self.poll_after_id: str | None = None

        style = ttk.Style()
        if "vista" in style.theme_names():
            style.theme_use("vista")
        outer = ttk.Frame(root, padding=14)
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="VOID STUDIO", font=("Segoe UI", 19, "bold")).pack(side="left")
        ttk.Label(header, text="网站内容工作台 · 本地编辑，确认后发布", font=("Segoe UI", 10)).pack(side="left", padx=14, pady=(8, 0))
        self.status = StringVar(value="内容已载入。保存后网页数据会即时更新；发布会推送到 GitHub。")

        toolbar = ttk.Frame(outer)
        toolbar.pack(fill="x", pady=(0, 6))
        ttk.Label(toolbar, textvariable=self.status, anchor="w").pack(side="left", fill="x", expand=True)
        for label, command in (("AI 模板提示词", self.copy_prompt), ("导入 AI ZIP…", self.import_zip), ("预览网站", self.preview), ("保存内容", self.save), ("查看推送日志", self.open_git_log), ("连接 GitHub 仓库…", self.connect_repo_dialog), ("同步 GitHub", self.sync_now), ("一键推送 GitHub…", self.push)):
            button = ttk.Button(toolbar, text=label, command=command)
            button.pack(side="right", padx=(7, 0))
            if label in {"同步 GitHub", "一键推送 GitHub…"}:
                self.sync_buttons.append(button)

        conn_bar = ttk.Frame(outer)
        conn_bar.pack(fill="x", pady=(0, 10))
        ttk.Label(conn_bar, text="SOCKS 代理端口：").pack(side="left")
        self.proxy_port_var = StringVar()
        self.proxy_entry = ttk.Entry(conn_bar, textvariable=self.proxy_port_var, width=7)
        self.proxy_entry.pack(side="left")
        self.proxy_entry.bind("<Return>", lambda _event: self.apply_proxy_port())
        ttk.Button(conn_bar, text="应用代理", command=self.apply_proxy_port).pack(side="left", padx=(6, 0))
        self.speed_var = StringVar(value="连接速度：未检测")
        ttk.Label(conn_bar, textvariable=self.speed_var).pack(side="left", padx=(18, 0))
        self.repo_var = StringVar(value="仓库：未连接")
        ttk.Label(conn_bar, textvariable=self.repo_var).pack(side="left", padx=(18, 0))

        self.progress_frame = ttk.Frame(outer)
        self.progress_var = tk.DoubleVar(value=0.0)
        self.progress_text = StringVar(value="")
        self.progress_bar = ttk.Progressbar(self.progress_frame, variable=self.progress_var, maximum=100, mode="determinate", length=280)
        self.progress_bar.pack(side="left")
        self.progress_label = ttk.Label(self.progress_frame, textvariable=self.progress_text, anchor="w")
        self.progress_label.pack(side="left", padx=(10, 0), fill="x", expand=True)
        self.progress_cancel_button = ttk.Button(self.progress_frame, text="取消上传", command=self.cancel_push)
        self.progress_cancel_button.pack(side="right")

        self.notebook = ttk.Notebook(outer)
        self.notebook.pack(fill="both", expand=True)
        for title, definition in COLLECTIONS.items():
            page = CollectionPage(self.notebook, self, title, definition)
            self.pages.append(page)
            self.notebook.add(page, text=title)
        self.site_page = SiteTextPage(self.notebook, self)
        self.pages.append(self.site_page)
        self.notebook.add(self.site_page, text="首页与关于")
        self.settings_page = StartupSettingsPage(self.notebook, self)
        self.pages.append(self.settings_page)
        self.notebook.add(self.settings_page, text="启动设置")
        self.root.bind_all("<MouseWheel>", self._on_mousewheel, add="+")
        self.root.bind_all("<Button-4>", lambda event: self._on_mousewheel(event, 120), add="+")
        self.root.bind_all("<Button-5>", lambda event: self._on_mousewheel(event, -120), add="+")
        self.load_proxy_port()
        self.update_repo_label()
        self.poll_after_id = self.root.after(100, self._poll_sync_queue)
        self.root.bind("<Destroy>", self._on_root_destroy, add="+")
        self.root.after(300, self.start_sync_check)

    def _on_mousewheel(self, event, delta: int | None = None):
        widget = self.root.winfo_containing(event.x_root, event.y_root)
        if widget is None:
            return
        if isinstance(widget, (tk.Text, tk.Listbox)):
            first, last = widget.yview()
            if first > 0.0 or last < 1.0:
                return
        current = widget
        while current is not None:
            if isinstance(current, ScrollableFrame):
                current.scroll(event.delta if delta is None else delta)
                return
            current = getattr(current, "master", None)

    def load_proxy_port(self):
        result = run_git("config", "--get", "http.proxy")
        proxy = result.stdout.strip() if result.returncode == 0 else ""
        match = re.search(r":(\d+)/?$", proxy)
        self.proxy_port_var.set(match.group(1) if match else "")

    def apply_proxy_port(self):
        port = self.proxy_port_var.get().strip()
        if not port:
            for key in ("http.proxy", "https.proxy"):
                run_git("config", "--local", "--unset", key)
            self.status.set("已清除 Git 代理设置，正在检测连接速度…")
            self.start_speed_check()
            return
        if not port.isdigit() or not 1 <= int(port) <= 65535:
            messagebox.showerror("代理端口无效", "请输入 1-65535 之间的端口号，或留空清除代理设置。", parent=self.root)
            return
        proxy = f"socks5h://127.0.0.1:{int(port)}"
        for key in ("http.proxy", "https.proxy"):
            result = run_git("config", "--local", key, proxy)
            if result.returncode:
                messagebox.showerror("代理设置失败", (result.stderr or result.stdout or "无法写入 Git 代理设置").strip(), parent=self.root)
                return
        self.proxy_port_var.set(str(int(port)))
        self.status.set(f"已设置 SOCKS 代理端口 {int(port)}，正在检测连接速度…")
        self.start_speed_check()

    def update_repo_label(self):
        if not is_project_repository():
            self.repo_var.set("仓库：未连接")
            return
        url = origin_url()
        if not url:
            self.repo_var.set("仓库：未配置远程")
            return
        match = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", url)
        self.repo_var.set(f"仓库：{match.group(1) if match else url}")

    def start_speed_check(self):
        if self.speed_checking:
            return
        self.speed_checking = True
        self.speed_var.set("连接速度：检测中…")
        threading.Thread(target=self._speed_worker, daemon=True).start()

    def _speed_worker(self):
        if not is_project_repository() or not origin_url():
            self.sync_queue.put(("speed", (False, "未连接 GitHub 仓库")))
            return
        started = time.perf_counter()
        result = run_git("ls-remote", "origin", "refs/heads/main", timeout=25)
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        if result.returncode == 0:
            self.sync_queue.put(("speed", (True, elapsed_ms)))
        else:
            message = (result.stderr or result.stdout or "无法连接 GitHub").strip()
            self.sync_queue.put(("speed", (False, message)))

    def _finish_speed(self, ok: bool, payload):
        self.speed_checking = False
        if ok:
            ms = int(payload)
            if ms < 500:
                quality = "很快"
            elif ms < 1500:
                quality = "正常"
            elif ms < 4000:
                quality = "较慢"
            else:
                quality = "很慢"
            self.speed_var.set(f"连接速度：{ms} ms（{quality}）")
        else:
            text = str(payload)
            if text == "未连接 GitHub 仓库":
                self.speed_var.set("连接速度：未连接")
                return
            first_line = text.splitlines()[0] if text else "未知错误"
            self.speed_var.set(f"连接速度：连接失败（{first_line}）")

    def connect_repo_dialog(self):
        if self.syncing or self.pushing:
            messagebox.showinfo("正在同步", "正在同步或推送，请稍候。", parent=self.root)
            return
        current = origin_url() if is_project_repository() else ""
        url = simpledialog.askstring("连接 GitHub 仓库", "请输入要连接或切换到的 GitHub 仓库地址：", initialvalue=current or DEFAULT_REMOTE_URL, parent=self.root)
        if not url:
            return
        url = url.strip()
        if not re.match(r"^(https?://|ssh://|git@)", url) and not Path(url).exists():
            messagebox.showerror("仓库地址无效", "请输入以 https://、http://、ssh:// 或 git@ 开头的 Git 仓库地址。", parent=self.root)
            return
        if current and current != url:
            if not messagebox.askyesno("切换 GitHub 仓库", f"当前仓库：\n{current}\n\n新仓库：\n{url}\n\n切换后，“同步 GitHub”和“一键推送 GitHub…”都会使用新仓库。是否继续？", parent=self.root):
                return
        self.syncing = True
        self._set_sync_busy(True)
        self.status.set("正在连接 GitHub 仓库并检查远程状态…")
        threading.Thread(target=self._switch_repo_worker, args=(url,), daemon=True).start()

    def _switch_repo_worker(self, url: str):
        try:
            outcome = switch_repository(url)
        except Exception as error:
            outcome = {"state": "error", "message": str(error)}
        self.sync_queue.put(("done", (outcome, True)))

    def _force_push_worker(self):
        try:
            oversized = oversized_committed_files()
            if oversized:
                lines = "\n".join(f"• {path}（{size / (1024 * 1024):.2f} MB）" for path, size in oversized[:10])
                outcome = {"state": "error", "message": f"以下文件超过 GitHub 的 100 MB 单文件上限，无法推送：\n{lines}\n\n请移除或压缩这些文件后再试。"}
            else:
                push = run_git("push", "--force", "origin", "HEAD:main")
                if push.returncode:
                    outcome = {"state": "error", "message": (push.stderr or push.stdout or "强制推送失败").strip()}
                else:
                    sha = run_git("rev-parse", "--short", "HEAD").stdout.strip()
                    outcome = {"state": "force_pushed", "sha": sha}
        except Exception as error:
            outcome = {"state": "error", "message": str(error)}
        self.sync_queue.put(("done", (outcome, True)))

    def _on_root_destroy(self, event):
        if event.widget is self.root and self.poll_after_id:
            try:
                self.root.after_cancel(self.poll_after_id)
            except tk.TclError:
                pass
            self.poll_after_id = None

    def flush(self, drop_blank: bool = False):
        for page in self.pages:
            if isinstance(page, CollectionPage):
                page.flush(drop_blank=drop_blank)
            else:
                page.flush()

    def reload_data(self):
        self.data = read_data()
        for page in self.pages:
            if isinstance(page, CollectionPage):
                page.current_index = None
                page.listbox_refresh()
            elif isinstance(page, (SiteTextPage, StartupSettingsPage)):
                page.refresh()

    def _set_sync_busy(self, busy: bool):
        state = "disabled" if busy else "normal"
        for button in self.sync_buttons:
            button.configure(state=state)

    def _show_progress(self, text: str = "", value: float | None = None, indeterminate: bool = False, cancellable: bool = False):
        if not self.progress_frame.winfo_ismapped():
            self.progress_frame.pack(fill="x", pady=(0, 8), before=self.notebook)
        self.progress_text.set(text)
        if indeterminate:
            self.progress_bar.configure(mode="indeterminate")
            self.progress_bar.start(12)
        else:
            self.progress_bar.stop()
            self.progress_bar.configure(mode="determinate")
            if value is not None:
                self.progress_var.set(max(0.0, min(100.0, float(value))))
        self.progress_cancel_button.configure(state="normal" if cancellable and self.pushing else "disabled")

    def _hide_progress(self):
        try:
            self.progress_bar.stop()
        except tk.TclError:
            pass
        self.progress_frame.pack_forget()
        self.progress_text.set("")
        self.progress_var.set(0.0)

    def cancel_push(self):
        if self.pushing:
            self.push_cancel.set()
            self.progress_text.set("正在取消上传…")
            self.progress_cancel_button.configure(state="disabled")
            self.status.set("正在取消上传，本地提交会保留…")

    def sync_now(self):
        self.start_sync_check(interactive=True)

    def start_sync_check(self, interactive: bool = False):
        if self.syncing or self.pushing:
            if interactive:
                messagebox.showinfo("正在同步", "正在同步或推送，请稍候。", parent=self.root)
            return
        self.syncing = True
        self._set_sync_busy(True)
        self.status.set("正在检查 GitHub 上的最新数据…")
        threading.Thread(target=self._sync_worker, args=(interactive,), daemon=True).start()

    def _sync_worker(self, interactive: bool):
        try:
            outcome = self._sync_with_remote(interactive)
        except Exception as error:
            outcome = {"state": "error", "message": str(error)}
        self.sync_queue.put(("done", (outcome, interactive)))

    def _sync_with_remote(self, interactive: bool) -> dict:
        if not is_project_repository():
            return {"state": "not_repo"}
        if not origin_url():
            return {"state": "no_remote"}
        head = run_git("rev-parse", "--verify", "HEAD")
        if head.returncode:
            return {"state": "unborn"}
        status = git_remote_status()
        if status["state"] != "ok":
            return {"state": "error", "message": status["message"]}
        behind, ahead, sha = status["behind"], status["ahead"], status["sha"]
        if behind == 0:
            if ahead:
                return {"state": "local_ahead", "ahead": ahead, "sha": sha}
            return {"state": "up_to_date", "sha": sha}
        if ahead:
            return {"state": "diverged", "behind": behind, "ahead": ahead}
        if not working_tree_dirty():
            merge = fast_forward_remote()
            if merge.returncode:
                return {"state": "error", "message": (merge.stderr or merge.stdout or "无法快进到 GitHub 最新提交").strip()}
            return {"state": "pulled", "behind": behind, "sha": sha}
        choice = self._ask_on_main(lambda: self._ask_dirty_sync(behind))
        if choice == "stash":
            result = stash_and_fast_forward()
            if result["state"] == "ok":
                return {"state": "pulled", "behind": behind, "sha": sha, "stashed": True}
            if result["state"] == "conflict":
                return {"state": "pulled_conflict", "behind": behind, "sha": sha, "message": result["message"]}
            return {"state": "error", "message": result["message"]}
        if choice == "discard":
            result = discard_and_fast_forward()
            if result["state"] == "ok":
                return {"state": "pulled", "behind": behind, "sha": sha, "discarded": True}
            return {"state": "error", "message": result["message"]}
        return {"state": "skipped", "behind": behind, "ahead": ahead}

    def start_connect_flow(self, needs_remote_only: bool, interactive: bool):
        if needs_remote_only:
            question = "当前 Git 仓库没有配置 origin 远程仓库，无法与 GitHub 同步。\n\n是否现在填写 GitHub 仓库地址并连接？"
        else:
            question = "当前文件夹不是 Git 仓库，无法与 GitHub 同步。\n\n是否现在连接 GitHub 仓库？连接后会以 GitHub 上的最新内容为准更新本地文件，本地原有文件会先备份到 local-backup 分支。"
        if not messagebox.askyesno("连接 GitHub 仓库", question, parent=self.root):
            self.status.set("未连接 GitHub 仓库，继续使用本地数据。")
            return
        url = simpledialog.askstring("GitHub 仓库地址", "请输入 GitHub 仓库地址：", initialvalue=DEFAULT_REMOTE_URL, parent=self.root)
        if not url:
            self.status.set("已取消连接 GitHub 仓库。")
            return
        url = url.strip()
        if not re.match(r"^(https?://|ssh://|git@)", url) and not Path(url).exists():
            messagebox.showerror("仓库地址无效", "请输入以 https://、http://、ssh:// 或 git@ 开头的 Git 仓库地址。", parent=self.root)
            return
        self.syncing = True
        self._set_sync_busy(True)
        self.status.set("正在连接 GitHub 仓库并拉取最新数据（网络慢或需要代理时请稍候）…")
        threading.Thread(target=self._connect_worker, args=(url, needs_remote_only, interactive), daemon=True).start()

    def _connect_worker(self, url: str, needs_remote_only: bool, interactive: bool):
        try:
            if needs_remote_only:
                remote = set_origin_remote(url)
                if remote["state"] != "ok":
                    outcome = {"state": "error", "message": remote["message"]}
                else:
                    outcome = self._sync_with_remote(interactive)
            else:
                outcome = connect_repository(url)
        except Exception as error:
            outcome = {"state": "error", "message": str(error)}
        self.sync_queue.put(("done", (outcome, interactive)))

    def _ask_dirty_sync(self, behind: int) -> str:
        answer = messagebox.askyesnocancel(
            "本地有未提交的修改",
            f"GitHub 上有 {behind} 个新提交，但本地还有未提交的修改。\n\n"
            "“是”：暂存本地修改，拉取 GitHub 最新数据后再恢复本地修改（推荐）。\n"
            "“否”：放弃本地修改，直接拉取 GitHub 最新数据。\n"
            "“取消”：暂不同步，保留本地现状。",
            parent=self.root,
        )
        if answer is True:
            return "stash"
        if answer is False:
            return "discard"
        return "skip"

    def _ask_on_main(self, callback):
        done = threading.Event()
        box: dict[str, object] = {}
        self.sync_queue.put(("ask", (callback, done, box)))
        done.wait()
        return box.get("value")

    def _poll_sync_queue(self):
        try:
            while True:
                try:
                    kind, payload = self.sync_queue.get_nowait()
                except queue.Empty:
                    break
                if kind == "ask":
                    callback, done, box = payload
                    try:
                        box["value"] = callback()
                    finally:
                        done.set()
                elif kind == "done":
                    outcome, interactive = payload
                    self._finish_sync(outcome, interactive)
                elif kind == "speed":
                    ok, payload_value = payload
                    self._finish_speed(ok, payload_value)
                elif kind == "push_progress":
                    self._update_push_progress(payload)
                elif kind == "push_done":
                    self._finish_push(payload)
        finally:
            try:
                self.poll_after_id = self.root.after(100, self._poll_sync_queue)
            except tk.TclError:
                pass

    def _finish_sync(self, outcome: dict, interactive: bool):
        self.syncing = False
        self._set_sync_busy(False)
        state = outcome.get("state")
        if state in {"pulled", "pulled_conflict", "connected", "connected_pushed"}:
            try:
                self.reload_data()
            except Exception as error:
                self.status.set(f"已拉取 GitHub 最新数据，但重新载入编辑器数据失败：{error}")
                messagebox.showerror("重新载入失败", f"已拉取 GitHub 最新数据，但读取本地内容失败：\n{error}", parent=self.root)
                return
        if state == "not_repo":
            self.status.set("当前文件夹不是 Git 仓库，无法与 GitHub 同步。")
            self.start_connect_flow(False, interactive)
        elif state == "no_remote":
            self.status.set("当前 Git 仓库没有配置 origin 远程，无法与 GitHub 同步。")
            self.start_connect_flow(True, interactive)
        elif state == "unborn":
            self.status.set("本地仓库还没有提交，正在对齐 GitHub 最新数据（网络慢或需要代理时请稍候）…")
            self.syncing = True
            self._set_sync_busy(True)
            threading.Thread(target=self._connect_worker, args=(origin_url(), False, interactive), daemon=True).start()
        elif state == "connected":
            self.status.set(f"已连接 GitHub 仓库并拉取最新数据（main @ {outcome.get('sha', '')}）。")
            messagebox.showinfo("连接完成", f"已连接 GitHub 仓库并拉取最新数据（main @ {outcome.get('sha', '')}），编辑器数据已更新。", parent=self.root)
        elif state == "connected_pushed":
            self.status.set(f"已连接 GitHub 仓库并把本地内容推送到 main（{outcome.get('sha', '')}）。")
            messagebox.showinfo("连接完成", f"已连接 GitHub 仓库，并把本地内容推送到 main 分支（{outcome.get('sha', '')}）。", parent=self.root)
        elif state == "switched":
            behind, ahead = outcome.get("behind", 0), outcome.get("ahead", 0)
            if behind == 0 and ahead == 0:
                self.status.set("已切换到新仓库，本地内容与新仓库一致。")
                messagebox.showinfo("仓库已切换", "已切换到新仓库，本地内容与新仓库一致。", parent=self.root)
            elif behind == 0:
                self.status.set(f"已切换到新仓库，本地有 {ahead} 个提交待推送。")
                self.push()
            elif ahead == 0:
                self.status.set(f"已切换到新仓库；新仓库比本地多 {behind} 个提交，请点击“同步 GitHub”拉取。")
                messagebox.showinfo("仓库已切换", f"已切换到新仓库。新仓库比本地多 {behind} 个提交，请点击“同步 GitHub”拉取新仓库内容。", parent=self.root)
            else:
                self.status.set(f"已切换到新仓库，但新仓库与本地历史不同（新仓库领先 {behind}，本地领先 {ahead}）。")
                if messagebox.askyesno("用本地内容覆盖新仓库？", f"新仓库与本地有不同的提交历史：\n新仓库领先 {behind} 个提交，本地领先 {ahead} 个提交。\n\n是否用本地内容覆盖新仓库的 main 分支？\n注意：新仓库原有的提交历史会被本地内容替换。", parent=self.root):
                    self.syncing = True
                    self._set_sync_busy(True)
                    self.status.set("正在用本地内容覆盖新仓库的 main 分支…")
                    threading.Thread(target=self._force_push_worker, daemon=True).start()
                    return
        elif state == "force_pushed":
            self.status.set(f"已用本地内容覆盖新仓库的 main 分支（{outcome.get('sha', '')}）。")
            messagebox.showinfo("推送完成", f"已用本地内容覆盖新仓库的 main 分支（{outcome.get('sha', '')}）。", parent=self.root)
        elif state == "up_to_date":
            self.status.set(f"已与 GitHub 同步（main @ {outcome.get('sha', '')}）。")
            if interactive:
                messagebox.showinfo("已是最新", "本地数据与 GitHub 上的 main 分支一致，无需更新。", parent=self.root)
        elif state == "local_ahead":
            self.status.set(f"本地有 {outcome['ahead']} 个提交尚未推送到 GitHub。")
            if interactive:
                messagebox.showinfo("本地有新提交", f"本地有 {outcome['ahead']} 个提交尚未推送到 GitHub。\n可以点击“一键推送 GitHub…”发布。", parent=self.root)
        elif state == "pulled":
            extra = ""
            if outcome.get("stashed"):
                extra = "本地未提交的修改已恢复。"
            elif outcome.get("discarded"):
                extra = "本地未提交的修改已放弃。"
            self.status.set(f"已从 GitHub 拉取 {outcome['behind']} 个新提交并更新编辑器数据。{extra}")
            if interactive:
                messagebox.showinfo("同步完成", f"已从 GitHub 拉取 {outcome['behind']} 个新提交，编辑器数据已更新。\n{extra}", parent=self.root)
        elif state == "pulled_conflict":
            self.status.set("已拉取 GitHub 最新数据；本地修改与远程内容冲突，已保存在 git stash 中。")
            messagebox.showwarning("同步完成，但本地修改有冲突", "已拉取 GitHub 最新数据并更新编辑器。\n\n本地未提交的修改与远程内容冲突，无法自动合并，已保存在 git stash 中（可用 git stash list 查看、git stash pop 手动恢复）。", parent=self.root)
        elif state == "diverged":
            self.status.set(f"本地与 GitHub 已分叉（本地领先 {outcome['ahead']}，远程领先 {outcome['behind']}），未自动同步。")
            if interactive:
                messagebox.showwarning("分支已分叉", f"本地与 GitHub 的 main 分支已经分叉：\n本地领先 {outcome['ahead']} 个提交，GitHub 领先 {outcome['behind']} 个提交。\n\n为避免覆盖内容，编辑器没有自动合并。请手动执行 git pull --rebase origin main 处理后再使用。", parent=self.root)
        elif state == "skipped":
            self.status.set("已跳过同步，继续使用本地数据。")
        else:
            message = str(outcome.get("message", "未知错误"))
            first_line = message.splitlines()[0] if message else "未知错误"
            self.status.set(f"无法从 GitHub 同步：{first_line}")
            if interactive:
                messagebox.showerror("同步失败", f"无法从 GitHub 获取最新数据：\n\n{message}\n\n本地数据未受影响，可以稍后点击“同步 GitHub”重试。\n如果直连 GitHub 超时，可在编辑器顶部填写 SOCKS 代理端口（例如 7890）并点击“应用代理”后再重试。", parent=self.root)
        self.update_repo_label()
        if not self.syncing:
            self.start_speed_check()

    def save(self):
        try:
            self.flush(drop_blank=True)
            write_data(self.data)
            self.status.set(f"已保存：{DATA_FILE.relative_to(ROOT)}")
            return True
        except Exception as error:
            messagebox.showerror("无法保存", str(error), parent=self.root)
            return False

    def copy_prompt(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(AI_PROMPT)
        PROMPT_FILE.write_text(AI_PROMPT, encoding="utf-8")
        self.status.set(f"AI ZIP 规范已复制，并保存到 {PROMPT_FILE.relative_to(ROOT)}")
        messagebox.showinfo("提示词已复制", "已复制到剪贴板。粘贴到其他 AI 后，让它按规范返回 ZIP 文件。", parent=self.root)

    def import_zip(self):
        path = filedialog.askopenfilename(title="选择 AI 生成的 VOID STUDIO ZIP", filetypes=[("ZIP 文件", "*.zip")])
        if not path:
            return
        try:
            self.flush(drop_blank=True)
            result = self._read_template_zip(Path(path))
            target = result["target"]
            if target == "siteText":
                summary = "将更新首页 / 关于文案"
            else:
                summary = f"将导入 {len(result['items'])} 条内容到 {target}"
            image_count=sum(1 for filename,_content in result["assets"] if filename.startswith("assets/images/"))
            html_count=sum(1 for filename,_content in result["assets"] if filename.startswith("assets/embeds/"))
            download_count=len(result["assets"])-image_count-html_count
            if image_count:summary+=f"，并添加 {image_count} 张图片"
            if html_count:summary+=f"，并添加 {html_count} 个架构图 HTML"
            if download_count:summary+=f"，并添加 {download_count} 个项目 ZIP 下载包"
            renames = result.get("renames", {})
            confirm_text = summary + "。图片会显示在网站上；架构图 HTML 会嵌入项目三级玻璃面板；内层项目 ZIP 只作为公开下载文件保存，不会在编辑器中解压或运行。继续吗？"
            if renames:
                rename_lines = "\n".join(f"{old} → {new}" for old, new in list(renames.items())[:8])
                if len(renames) > 8:
                    rename_lines += f"\n…还有 {len(renames) - 8} 个"
                confirm_text = summary + f"。\n\n检测到同名资源，将自动重命名：\n{rename_lines}\n\n图片会显示在网站上；架构图 HTML 会嵌入项目三级玻璃面板；内层项目 ZIP 只作为公开下载文件保存，不会在编辑器中解压或运行。继续吗？"
            if not messagebox.askyesno("确认导入 ZIP", confirm_text, parent=self.root):
                return
            self._apply_template(result)
            write_data(self.data)
            imported_ids = [item.get("id") for item in result.get("items", [])]
            for page in self.pages:
                if isinstance(page, CollectionPage) and page.key == target:
                    select = next((index for index, item in enumerate(self.data[target]) if item.get("id") in imported_ids), None)
                    page.listbox_refresh(select=select)
                elif isinstance(page, SiteTextPage) and target == "siteText":
                    self.data = read_data()
                    page.refresh()
            self.status.set("AI 模板 ZIP 已导入并保存。")
            messagebox.showinfo("导入完成", "内容已加入网站数据。点击“预览网站”检查，或“一键推送 GitHub”发布。", parent=self.root)
        except Exception as error:
            messagebox.showerror("导入失败", str(error), parent=self.root)

    def _resolve_asset_name(self, filename: str, content: bytes, taken: set[str]) -> tuple[str, bool]:
        member = PurePosixPath(filename)
        index = 1
        while index < 1000:
            candidate = filename if index == 1 else str(member.parent / f"{member.stem}-{index}{member.suffix}")
            index += 1
            if candidate in taken:
                continue
            path = ROOT / Path(*PurePosixPath(candidate).parts)
            if not path.exists():
                return candidate, False
            if path.is_file() and path.stat().st_size == len(content) and path.read_bytes() == content:
                return candidate, True
        raise ValueError(f"无法为资源生成唯一文件名：{filename}")

    @staticmethod
    def _rewrite_template_asset_paths(item: dict, renames: dict[str, str]):
        if not isinstance(item, dict) or not renames:
            return
        for field in ("cover", "downloadUrl", "architectureHtml"):
            value = item.get(field)
            if isinstance(value, str) and value in renames:
                item[field] = renames[value]

    def _read_template_zip(self, path: Path) -> dict:
        if path.stat().st_size > MAX_ZIP_SIZE:
            raise ValueError("ZIP 大于 50 MB。请压缩图片后再导入。")
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ZIP_FILES:
                raise ValueError("ZIP 文件数量超过 300 个。")
            manifest_info = next((entry for entry in entries if entry.filename == "void-studio-template.json"), None)
            if manifest_info is None:
                raise ValueError("ZIP 根目录缺少 void-studio-template.json。")
            total_size = sum(entry.file_size for entry in entries)
            if total_size > MAX_UNPACKED_SIZE:
                raise ValueError("ZIP 解压后超过 100 MB。")
            manifest = json.loads(archive.read(manifest_info).decode("utf-8-sig"))
            if manifest.get("format") != "void-studio-template" or manifest.get("schemaVersion") != 1:
                raise ValueError("模板标记或 schemaVersion 不正确。请用编辑器中的 AI 提示词生成 ZIP。")
            target = manifest.get("target")
            if target not in {"projects", "plugins", "laboratory", "contacts", "siteText"}:
                raise ValueError("模板 target 无效。")
            assets = []
            names = set()
            zip_names = set()
            renames = {}
            for entry in entries:
                if entry.is_dir() or entry.filename == "void-studio-template.json":
                    continue
                member = PurePosixPath(entry.filename)
                if member.is_absolute() or ".." in member.parts or "\\" in entry.filename:
                    raise ValueError(f"ZIP 路径不安全：{entry.filename}")
                mode = entry.external_attr >> 16
                if mode and (mode & 0o170000) == 0o120000:
                    raise ValueError("ZIP 中不允许符号链接。")
                image_asset=entry.filename.startswith("assets/images/") and Path(entry.filename).suffix.lower() in ALLOWED_IMAGE_EXTENSIONS
                download_asset=target=="projects" and entry.filename.startswith("assets/downloads/") and Path(entry.filename).suffix.lower()==".zip"
                html_asset=target=="projects" and entry.filename.startswith("assets/embeds/") and Path(entry.filename).suffix.lower() in ALLOWED_HTML_EXTENSIONS
                if not image_asset and not download_asset and not html_asset:
                    raise ValueError(f"只允许 assets/images/ 下的 PNG/JPG/WebP/GIF 图片、assets/downloads/ 下的 ZIP 项目包，或 assets/embeds/ 下的自包含 HTML 架构图：{entry.filename}")
                if entry.filename in zip_names:
                    raise ValueError(f"ZIP 内有重复文件：{entry.filename}")
                zip_names.add(entry.filename)
                destination = (ROOT / Path(*member.parts)).resolve()
                if ROOT.resolve() not in destination.parents:
                    raise ValueError(f"ZIP 路径越界：{entry.filename}")
                content = archive.read(entry)
                if html_asset:
                    validate_embed_html(content, entry.filename)
                final_name, reuse = self._resolve_asset_name(entry.filename, content, names)
                if final_name != entry.filename:
                    renames[entry.filename] = final_name
                names.add(final_name)
                if not reuse:
                    assets.append((final_name, content))
            if target == "siteText":
                patch = manifest.get("patch")
                if not isinstance(patch, dict) or set(patch) - {"profile", "sectionText", "about"}:
                    raise ValueError("siteText 模板只能修改 profile、sectionText 或 about。")
                self._validate_text_patch(patch)
                return {"target": target, "patch": patch, "assets": assets, "renames": renames}
            items = manifest.get("items")
            if not isinstance(items, list) or not items:
                raise ValueError("items 必须是非空数组。")
            for item in items:
                self._rewrite_template_asset_paths(item, renames)
                self._validate_template_item(target, item, names)
            return {"target": target, "items": items, "assets": assets, "renames": renames}

    def _validate_localized(self, value, field: str):
        if isinstance(value, str):
            if not value.strip():
                raise ValueError(f"{field} 不能为空。")
            return
        if isinstance(value, dict) and isinstance(value.get("zh", ""), str) and isinstance(value.get("en", ""), str) and (value.get("zh", "").strip() or value.get("en", "").strip()):
            return
        raise ValueError(f"{field} 必须是中文文本（字符串）。")

    def _validate_localized_list(self, value, field: str):
        if isinstance(value, str):
            return
        if isinstance(value, list) and all(isinstance(part, str) for part in value):
            return
        if isinstance(value, dict) and all(isinstance(value.get(language, []), list) and all(isinstance(part, str) for part in value.get(language, [])) for language in ("zh", "en")):
            return
        raise ValueError(f"{field} 必须是中文字符串数组。")

    def _validate_template_item(self, target: str, item: dict, asset_names: set[str]):
        if not isinstance(item, dict) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", str(item.get("id", ""))):
            raise ValueError("每条内容都需要合法的小写英文 ID（字母、数字和连字符）。")
        localized_fields = {"projects": ("name", "description", "status"), "plugins": ("name", "description"), "laboratory": ("title", "description", "status"), "contacts": ("name",)}[target]
        for field in localized_fields:
            self._validate_localized(item.get(field), field)
        if target == "projects":
            if item.get("type") not in {"app", "plugin", "experiment"}:
                raise ValueError("项目 type 只能是 app、plugin 或 experiment。")
            if not isinstance(item.get("tags", []), list):
                raise ValueError("项目 tags 必须是数组。")
            if item.get("details") is not None:
                self._validate_localized(item["details"], "details")
            self._validate_localized_list(item.get("features", []), "features")
            self._validate_localized_list(item.get("updates", []), "updates")
            cover = item.get("cover", "")
            if cover:
                if not str(cover).startswith("assets/images/") or ".." in str(cover) or "\\" in str(cover):
                    raise ValueError("cover 必须指向 assets/images/ 下的图片。")
                if cover not in asset_names and not (ROOT / cover).is_file():
                    raise ValueError(f"cover 图片未包含在 ZIP 中，也不在网站目录：{cover}")
            link = str(item.get("href", ""))
            if link and not (link.startswith("#") or link.startswith("https://")):
                raise ValueError("项目 href 必须是板块锚点或 HTTPS 地址。")
            repository=str(item.get("repository", ""))
            if repository and not repository.startswith("https://"):
                raise ValueError("项目 repository 必须是 HTTPS 地址。")
            download=str(item.get("downloadUrl", ""))
            if download and not (download.startswith("https://") or (download.startswith("assets/downloads/") and ".." not in download and "\\" not in download and download.lower().endswith(".zip") and (download in asset_names or (ROOT / download).is_file()))):
                raise ValueError("downloadUrl 必须是 HTTPS 地址，或 ZIP 中 / 网站 assets/downloads/ 下的 ZIP 文件。")
            quark=str(item.get("quarkUrl", ""))
            if quark and not quark.startswith("https://"):
                raise ValueError("项目 quarkUrl 必须是 HTTPS 地址。")
            architecture=str(item.get("architectureHtml", ""))
            if architecture and not (architecture.startswith("assets/embeds/") and ".." not in architecture and "\\" not in architecture and architecture.lower().endswith((".html", ".htm")) and (architecture in asset_names or (ROOT / architecture).is_file())):
                raise ValueError("architectureHtml 必须是 ZIP 中或网站 assets/embeds/ 下现有的 HTML 文件。")
        elif target == "plugins":
            if not isinstance(item.get("platforms", []), list):
                raise ValueError("platforms 必须是数组。")
            for field in ("url", "repository"):
                link = str(item.get(field, ""))
                if link and not (link.startswith("#") or link.startswith("https://")):
                    raise ValueError(f"{field} 必须是板块锚点或 HTTPS 地址。")
        elif target == "contacts":
            if item.get("id") not in {"wechat", "qq", "telegram"}:
                raise ValueError("联系入口 id 只支持 wechat、qq、telegram。")
            icon = str(item.get("icon", ""))
            if not icon.startswith("assets/icons/social/") or ".." in icon or not (ROOT / icon).is_file():
                raise ValueError("联系入口 icon 必须使用已有的 assets/icons/social/ 图标。")
            if item.get("id") != "wechat" and item.get("url") and not str(item["url"]).startswith("https://"):
                raise ValueError("联系入口链接必须使用 HTTPS。")

    def _validate_text_patch(self, value: dict):
        allowed = {"profile": {"eyebrow", "title", "description", "status", "featureTitle", "featureDescription"}, "sectionText": {"projectsTitle", "projectsDescription", "pluginsTitle", "pluginsDescription", "laboratoryTitle", "contactTitle", "contactDescription", "aboutTitle", "aboutDescription"}, "about": {"title", "description", "interests", "stack"}}
        for group, fields in value.items():
            if not isinstance(value[group], dict) or set(value[group]) - allowed[group]:
                raise ValueError(f"siteText 的 {group} 含有不支持的字段。")
            for key, field_value in value[group].items():
                if key in {"interests", "stack"}:
                    if not isinstance(field_value, list) or not all(isinstance(item, str) for item in field_value):
                        raise ValueError(f"{group}.{key} 必须是字符串数组。")
                else:
                    self._validate_localized(field_value, f"{group}.{key}")

    def _apply_template(self, result: dict):
        for filename, content in result["assets"]:
            destination = ROOT / Path(*PurePosixPath(filename).parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        target = result["target"]
        if target == "siteText":
            self._merge_dict(self.data, normalize_text_patch(result["patch"]))
            return
        existing = self.data[target]
        indexes = {item["id"]: index for index, item in enumerate(existing)}
        for item in result["items"]:
            normalized = normalize_template_item(target, item)
            if normalized["id"] in indexes:
                existing[indexes[normalized["id"]]] = normalized
            else:
                existing.append(normalized)

    @staticmethod
    def _merge_dict(destination: dict, patch: dict):
        for key, value in patch.items():
            if isinstance(value, dict) and isinstance(destination.get(key), dict):
                EditorApp._merge_dict(destination[key], value)
            else:
                destination[key] = value

    def preview(self):
        if not self.save():
            return
        if self.server is None:
            handler = lambda *args, **kwargs: SimpleHTTPRequestHandler(*args, directory=str(ROOT), **kwargs)
            self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{self.server.server_port}/"
        webbrowser.open(url)
        self.status.set(f"预览已打开：{url}")

    def open_git_log(self):
        if not GIT_LOG_FILE.exists():
            messagebox.showinfo("Git 推送日志", "暂时没有 Git 操作日志。下一次保存、提交或推送会记录在：\n\n" + str(GIT_LOG_FILE), parent=self.root)
            return
        try:
            os.startfile(GIT_LOG_FILE)
        except OSError as error:
            messagebox.showerror("无法打开日志", f"{error}\n\n日志位置：{GIT_LOG_FILE}", parent=self.root)

    def push(self):
        if self.syncing or self.pushing:
            messagebox.showinfo("正在同步", "正在同步或推送，请稍候再试。", parent=self.root)
            return
        if not self.save():
            return
        add_paths = [path for path in ["README.md", "使用与推送排障说明.md", "index.html", "css", "js", "data", "assets", "versions", ".github", "tools", "Start VOID Studio Editor.bat"] if (ROOT / path).exists()]
        add_result = run_git("add", "--", *add_paths)
        if add_result.returncode:
            messagebox.showerror("Git 添加失败", add_result.stderr or add_result.stdout, parent=self.root)
            return
        staged_result = run_git("diff", "--cached", "--name-only")
        if staged_result.returncode:
            messagebox.showerror("Git 检查失败", staged_result.stderr or staged_result.stdout, parent=self.root)
            return
        changed = staged_result.stdout.strip()
        if changed:
            files = changed.splitlines()
            oversized = oversized_staged_files()
            if oversized:
                oversized_paths = [path for path, _size in oversized]
                reset = run_git("reset", "--", *oversized_paths)
                if reset.returncode:
                    run_git("rm", "--cached", "--ignore-unmatch", "--", *oversized_paths)
                self._show_oversized_error(oversized)
                return
            preview = "\n".join(files[:18]) + (f"\n…还有 {len(files) - 18} 个文件" if len(files) > 18 else "")
            if not messagebox.askyesno("确认发布到 GitHub", f"将提交并推送 {len(files)} 个文件到当前 GitHub 仓库：\n\n{preview}\n\n确认发布吗？", parent=self.root):
                return
            identity = ensure_git_identity()
            if identity["state"] != "ok":
                messagebox.showerror("Git 提交身份设置失败", identity["message"] + f"\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
                return
            commit = run_git("commit", "-m", "Update VOID STUDIO content")
            if commit.returncode:
                messagebox.showerror("Git 提交失败", (commit.stderr or commit.stdout) + f"\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
                return
        self._start_push_worker()

    def _show_oversized_error(self, files: list[tuple[str, int]]):
        lines = "\n".join(f"• {path}（{size / (1024 * 1024):.2f} MB）" for path, size in files[:10])
        if len(files) > 10:
            lines += f"\n…还有 {len(files) - 10} 个文件"
        self.status.set("未提交：存在超过 GitHub 100 MB 限制的文件。")
        messagebox.showerror(
            "文件超过 GitHub 100 MB 限制",
            f"以下文件超过 GitHub 的 100 MB 单文件上限，无法提交和推送：\n\n{lines}\n\n"
            "请把文件移出项目文件夹、压缩到 100 MB 以内，或上传到 GitHub Releases 等外部地址后把项目下载链接改成 HTTPS 地址。",
            parent=self.root,
        )

    def _start_push_worker(self):
        self.pushing = True
        self.push_cancel = threading.Event()
        self._set_sync_busy(True)
        self._show_progress("正在检查 GitHub 远程状态…", indeterminate=True)
        self.status.set("正在检查 GitHub 远程状态…")
        threading.Thread(target=self._push_worker, daemon=True).start()

    def _on_push_progress(self, line: str, state: dict):
        snapshot = parse_push_progress(line, state)
        if snapshot is not None:
            self.sync_queue.put(("push_progress", snapshot))

    def _update_push_progress(self, snapshot: dict):
        if not self.pushing:
            return
        phase = snapshot.get("phase")
        percent = snapshot.get("percent")
        text = str(snapshot.get("text", ""))
        if phase == "error":
            short = text if len(text) <= 80 else text[:77] + "…"
            self.status.set(short)
            self._show_progress(short, value=percent if percent is not None else self.progress_var.get(), cancellable=True)
            return
        self.status.set(text)
        self._show_progress(text, value=float(percent or 0.0), cancellable=True)

    def _push_worker(self):
        outcome: dict
        try:
            fetch = run_git("fetch", "origin")
            if fetch.returncode:
                outcome = {"state": "error", "message": (fetch.stderr or fetch.stdout or "无法连接 GitHub").strip() + "\n\n本地提交仍保留，可以稍后重试。"}
                self.sync_queue.put(("push_done", outcome))
                return
            ahead_check = run_git("rev-list", "--left-right", "--count", "origin/main...HEAD")
            if ahead_check.returncode:
                outcome = {"state": "error", "message": (ahead_check.stderr or ahead_check.stdout or "无法检查本地与 GitHub 的提交状态").strip()}
                self.sync_queue.put(("push_done", outcome))
                return
            try:
                behind, ahead = (int(part) for part in ahead_check.stdout.split())
            except (ValueError, TypeError):
                outcome = {"state": "error", "message": f"无法识别本地与 GitHub 的提交状态。\n{ahead_check.stdout}"}
                self.sync_queue.put(("push_done", outcome))
                return
            if behind:
                if ahead:
                    outcome = {"state": "diverged", "behind": behind, "ahead": ahead}
                elif working_tree_dirty():
                    outcome = {"state": "behind_dirty", "behind": behind}
                else:
                    merge = fast_forward_remote()
                    if merge.returncode:
                        outcome = {"state": "error", "message": (merge.stderr or merge.stdout or "无法快进到 GitHub 最新提交").strip()}
                    else:
                        outcome = {"state": "pulled", "behind": behind}
                self.sync_queue.put(("push_done", outcome))
                return
            if not ahead:
                self.sync_queue.put(("push_done", {"state": "up_to_date"}))
                return
            oversized = oversized_committed_files()
            if oversized:
                self.sync_queue.put(("push_done", {"state": "oversized", "files": oversized}))
                return
            if self.push_cancel.is_set():
                self.sync_queue.put(("push_done", {"state": "cancelled"}))
                return
            self.sync_queue.put(("push_progress", {"phase": "start", "percent": 0.0, "text": "正在上传到 GitHub…"}))
            state: dict = {}
            push = run_git_stream(
                ("push", "--progress", "origin", "HEAD:main"),
                on_progress=lambda line: self._on_push_progress(line, state),
                timeout=PUSH_TIMEOUT,
                cancel_event=self.push_cancel,
            )
            if push.returncode == 0:
                sha = run_git("rev-parse", "--short", "HEAD").stdout.strip()
                outcome = {"state": "pushed", "sha": sha}
            elif push.returncode == 130:
                outcome = {"state": "cancelled"}
            else:
                outcome = {"state": "error", "message": (push.stderr or push.stdout or "推送失败").strip()}
        except Exception as error:
            outcome = {"state": "error", "message": str(error)}
        self.sync_queue.put(("push_done", outcome))

    def _finish_push(self, outcome: dict):
        self.pushing = False
        self._set_sync_busy(False)
        self._hide_progress()
        state = outcome.get("state")
        if state == "pushed":
            sha = outcome.get("sha", "")
            self.status.set(f"GitHub 推送成功（main @ {sha}）。Pages 会自动开始部署。")
            messagebox.showinfo("发布完成", f"网站内容已推送到 GitHub（main @ {sha}）。GitHub Pages 将自动部署这次更新。\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
        elif state == "cancelled":
            self.status.set("已取消上传，本地提交已保留。")
        elif state == "up_to_date":
            self.status.set("GitHub 已是最新；没有待推送的提交。")
            messagebox.showinfo("无需推送", "当前没有待发布的更改，GitHub 已经是最新版本。", parent=self.root)
        elif state == "pulled":
            behind = outcome.get("behind", 0)
            try:
                self.reload_data()
            except Exception as error:
                self.status.set(f"已拉取 GitHub 最新数据，但重新载入编辑器数据失败：{error}")
                messagebox.showerror("重新载入失败", f"已拉取 GitHub 最新数据，但读取本地内容失败：\n{error}", parent=self.root)
                return
            self.status.set(f"已拉取 GitHub 上 {behind} 个新提交，没有需要推送的本地更改。")
            messagebox.showinfo("已同步最新数据", f"GitHub 上有 {behind} 个新提交，已自动拉取并更新编辑器数据；本地没有需要推送的更改。", parent=self.root)
        elif state == "behind_dirty":
            behind = outcome.get("behind", 0)
            self.status.set(f"GitHub 上有 {behind} 个新提交，本地还有未提交的修改。")
            messagebox.showerror("GitHub 有新提交", f"GitHub 上有 {behind} 个本地尚未包含的提交，且本地还有未提交的修改。请先点击“同步 GitHub”拉取最新数据后再推送。\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
        elif state == "diverged":
            behind, ahead = outcome.get("behind", 0), outcome.get("ahead", 0)
            self.status.set(f"本地与 GitHub 已分叉（本地领先 {ahead}，远程领先 {behind}）。")
            messagebox.showerror("GitHub 有新提交", f"GitHub 上有 {behind} 个本地尚未包含的提交，本地也有 {ahead} 个尚未推送的提交，两边已经分叉。为避免覆盖远程内容，请先手动同步仓库（例如 git pull --rebase origin main）后再推送。\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
        elif state == "oversized":
            self._handle_oversized_committed(outcome.get("files", []))
        else:
            message = str(outcome.get("message", "未知错误"))
            first_line = message.splitlines()[0] if message else "未知错误"
            self.status.set(f"推送失败：{first_line}")
            messagebox.showerror("推送失败", message + f"\n\n本地提交已保留，再次点“一键推送 GitHub”可重试。详细日志：{GIT_LOG_FILE}", parent=self.root)
        self.update_repo_label()
        if not self.syncing and not self.pushing:
            self.start_speed_check()

    def _handle_oversized_committed(self, files: list[tuple[str, int]]):
        lines = "\n".join(f"• {path}（{size / (1024 * 1024):.2f} MB）" for path, size in files[:10])
        if len(files) > 10:
            lines += f"\n…还有 {len(files) - 10} 个文件"
        self.status.set("推送已阻止：存在超过 GitHub 100 MB 限制的文件。")
        if not messagebox.askyesno(
            "文件超过 GitHub 100 MB 限制",
            f"以下已提交的文件超过 GitHub 的 100 MB 单文件上限，无法推送：\n\n{lines}\n\n"
            "GitHub 会拒绝包含这些文件的推送。你可以：\n"
            "1. 从本地尚未推送的提交中移除这些文件（磁盘上的原文件保留），然后继续推送其余内容；\n"
            "2. 把安装包压缩到 100 MB 以内，或上传到 GitHub Releases 等外部地址，再把项目下载链接改成 HTTPS 地址。\n\n"
            "是否从本地尚未推送的提交中移除这些文件并继续推送？\n"
            "（指向这些文件的项目下载链接会被清空；本地未推送的提交会合并为一个新提交。）",
            parent=self.root,
        ):
            return
        self._remove_oversized_and_retry(files)

    def _clear_download_links_for(self, removed_paths: set[str]) -> list[str]:
        cleared: list[str] = []
        for project in self.data.get("projects", []):
            if str(project.get("downloadUrl", "")) in removed_paths:
                project["downloadUrl"] = ""
                cleared.append(str(project.get("id", "")))
        if cleared:
            write_data(self.data)
            for page in self.pages:
                if isinstance(page, CollectionPage) and page.key == "projects":
                    page.listbox_refresh()
        return cleared

    def _remove_oversized_and_retry(self, files: list[tuple[str, int]]):
        paths = [path for path, _size in files]
        reset = run_git("reset", "--soft", "origin/main")
        if reset.returncode:
            messagebox.showerror("移除超大文件失败", (reset.stderr or reset.stdout or "无法重置本地提交").strip() + f"\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
            return
        rm = run_git("rm", "--cached", "--ignore-unmatch", "--", *paths)
        if rm.returncode:
            messagebox.showerror("移除超大文件失败", (rm.stderr or rm.stdout or "无法从提交中移除文件").strip() + f"\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
            return
        cleared = self._clear_download_links_for(set(paths))
        if cleared:
            run_git("add", "--", "data/site-content.json")
        staged = run_git("diff", "--cached", "--quiet")
        if staged.returncode != 0:
            identity = ensure_git_identity()
            if identity["state"] != "ok":
                messagebox.showerror("Git 提交身份设置失败", identity["message"] + f"\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
                return
            commit = run_git("commit", "-m", "Update VOID STUDIO content")
            if commit.returncode:
                messagebox.showerror("Git 提交失败", (commit.stderr or commit.stdout) + f"\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
                return
        note = f"已清空 {len(cleared)} 个项目的下载链接（{', '.join(cleared)}）。" if cleared else ""
        self.status.set(f"已从本地提交中移除 {len(paths)} 个超大文件，正在继续推送…{note}")
        self._start_push_worker()


def main():
    root = tk.Tk()
    try:
        EditorApp(root)
    except Exception as error:
        messagebox.showerror("VOID STUDIO Editor", f"无法打开编辑器：\n{error}", parent=root)
        root.destroy()
        return
    root.mainloop()


if __name__ == "__main__":
    main()
