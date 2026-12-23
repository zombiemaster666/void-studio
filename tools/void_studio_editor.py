from __future__ import annotations

import json
import filecmp
import os
import re
import shutil
import subprocess
import threading
from datetime import datetime, timezone
from urllib.parse import urlparse
import webbrowser
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from tkinter import BooleanVar, StringVar, filedialog, messagebox, ttk
import tkinter as tk


ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "site-content.json"
PROMPT_FILE = ROOT / "tools" / "AI_TEMPLATE_PROMPT.md"
GIT_LOG_FILE = ROOT / "work" / "void-studio-editor.log"
GIT_PATH_FILE = ROOT / ".git" / "void-studio-git-executable"
MAX_ZIP_SIZE = 50 * 1024 * 1024
MAX_UNPACKED_SIZE = 100 * 1024 * 1024
MAX_ZIP_FILES = 300
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
ALLOWED_AUDIO_EXTENSIONS = {".mp3", ".m4a", ".ogg", ".wav", ".flac", ".aac"}


def run_git(*args: str) -> subprocess.CompletedProcess[str]:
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
        result = subprocess.CompletedProcess(["git", *args], 127, "", "Windows 找不到 Git。请安装 Git for Windows，或将 git.exe 加入系统 PATH。")
        output = result.stderr
        code = result.returncode
        try:
            GIT_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            with GIT_LOG_FILE.open("a", encoding="utf-8") as log:
                log.write(f"[{datetime.now(timezone.utc).isoformat()}] git {' '.join(args)} | exit {code}\n{output}\n\n")
        except OSError:
            pass
        return result
    command = [executable, *args]
    try:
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
            for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
                env[name] = git_proxy
        result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        output = (result.stdout or "") + (result.stderr or "")
        code = result.returncode
    except subprocess.TimeoutExpired as error:
        stdout = error.stdout.decode("utf-8", "replace") if isinstance(error.stdout, bytes) else error.stdout or ""
        stderr = error.stderr.decode("utf-8", "replace") if isinstance(error.stderr, bytes) else error.stderr or ""
        output = f"Git command timed out after 180 seconds.\n{stdout}{stderr}"
        code = 124
        result = subprocess.CompletedProcess(command, code, stdout, output)
    except OSError as error:
        output = str(error)
        code = 127
        result = subprocess.CompletedProcess(command, code, "", output)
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
    return result


AI_PROMPT = r"""# VOID STUDIO content package prompt

Create an import package ZIP for the VOID STUDIO personal digital lab website. Return one ZIP file only. Do not return or modify the website HTML, CSS, JavaScript, or editor code.

The outer ZIP must contain `void-studio-template.json` at its root. Optional project/plugin images go under `assets/images/projects/` or `assets/images/plugins/`. A project's downloadable deliverable must be a nested ZIP under `assets/downloads/<project-id>/`; point `downloadUrl` to that exact path. The outer ZIP accepts PNG, JPG, JPEG, WebP, and GIF images plus nested ZIP deliverables under `assets/downloads/`. Keep the entire outer ZIP under 50 MB.

Manifest shape:
```json
{
  "format": "void-studio-template",
  "schemaVersion": 1,
  "target": "projects",
  "items": [
    {
      "id": "unique-project-id",
      "name": {"zh": "中文名称", "en": "English name"},
      "description": {"zh": "中文简介", "en": "English summary"},
      "details": {"zh": "展开卡片后显示的完整介绍", "en": "Full description shown when the card is expanded"},
      "features": {"zh": ["主要功能一", "主要功能二"], "en": ["Main feature one", "Main feature two"]},
      "updates": {"zh": ["最近更新内容"], "en": ["Recent change"]},
      "type": "app",
      "status": {"zh": "开发中", "en": "In development"},
      "tags": ["Python", "AI"],
      "featured": false,
      "href": "https://example.com/",
      "repository": "https://github.com/example/project",
      "downloadUrl": "assets/downloads/unique-project-id/unique-project-id-project.zip",
      "linkLabel": "OPEN PROJECT ↗",
      "cover": "assets/images/projects/unique-project-id.webp"
    }
  ]
}
```

Allowed `target` values are `projects`, `plugins`, `laboratory`, `contacts`, and `siteText`.
- Projects: `type` must be `app`, `plugin`, or `experiment`; each item needs a unique id, bilingual name and description. `details`, bilingual feature arrays, and optional bilingual `updates` arrays appear in project details. `cover` and `downloadUrl` are optional. Use `downloadUrl` for a nested project ZIP so visitors can download it directly from the site.
- Plugins: each item uses `id`, bilingual `name` and `description`, `platforms` (array), `version`, `url`, and `repository`.
- Laboratory: each item uses `id`, bilingual `title`, `description`, and `status`.
- Contacts: each item uses `id`, bilingual `name`, `handle`, `url`, and `icon`. Use only `wechat`, `qq`, or `telegram` ids and the existing site icons under `assets/icons/social/`.
- Site text: use a `patch` object containing only fields from `profile`, `sectionText`, or `about`; bilingual text must have `zh` and `en` values.

For project downloads, package only the source/release files explicitly supplied by the user into the nested ZIP. Do not invent a fake runnable project or use a placeholder download URL; if no deliverable files were supplied, leave `downloadUrl` empty. Include the README and run instructions when supplied. Do not include credentials, tokens, private data, caches, dependencies, or build folders unless specifically needed and supplied. Keep the inner ZIP below the outer 50 MB limit. Every asset path in JSON must match an outer ZIP path exactly. Use stable lowercase hyphenated ids, one item per project/plugin/lab entry, concise factual copy, and bilingual text. Existing ids update the matching entry; new ids add entries.
"""


COLLECTIONS = {
    "项目": {
        "key": "projects",
        "fields": [
            ("id", "唯一 ID", "entry"),
            ("name", "项目名称", "localized"),
            ("description", "项目介绍", "localized_text"),
            ("details", "展开后的详细介绍", "localized_text"),
            ("features", "主要功能（中英文各一项一行）", "localized_list"),
            ("updates", "最近更新（中英文各一项一行）", "localized_list"),
            ("type", "分类", "choice:app,plugin,experiment"),
            ("status", "状态", "localized"),
            ("tags", "技术标签（逗号分隔）", "csv"),
            ("featured", "首页重点项目", "bool"),
            ("href", "项目链接（URL 或 #板块）", "entry"),
            ("repository", "代码仓库链接（可留空）", "entry"),
            ("downloadUrl", "下载 ZIP 路径或 HTTPS（可留空）", "download"),
            ("linkLabel", "链接按钮文字", "entry"),
            ("cover", "封面资源路径（可留空）", "asset"),
        ],
    },
    "插件": {
        "key": "plugins",
        "fields": [
            ("id", "唯一 ID", "entry"),
            ("name", "插件名称", "localized"),
            ("description", "简介", "localized_text"),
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
            ("title", "实验名称", "localized"),
            ("description", "研究内容", "localized_text"),
            ("status", "进度状态", "localized"),
        ],
    },
    "联系入口": {
        "key": "contacts",
        "fields": [
            ("id", "平台 ID（wechat / qq / telegram）", "entry"),
            ("name", "平台名称", "localized"),
            ("handle", "账号", "entry"),
            ("url", "个人页面链接", "entry"),
            ("icon", "图标资源路径", "asset"),
        ],
    },
}

SITE_FIELDS = [
    ("profile.title", "首页主标题（用 | 分隔强调行）", "localized"),
    ("profile.eyebrow", "首页眉题", "localized"),
    ("profile.description", "首页介绍", "localized_text"),
    ("profile.status", "当前状态", "localized"),
    ("profile.featureTitle", "头像旁标题", "localized"),
    ("profile.featureDescription", "头像旁短句", "localized"),
    ("profile.avatar", "头像路径", "entry"),
    ("sectionText.projectsTitle", "项目板块标题", "localized"),
    ("sectionText.projectsDescription", "项目板块介绍", "localized_text"),
    ("sectionText.pluginsTitle", "插件板块标题", "localized"),
    ("sectionText.pluginsDescription", "插件板块介绍", "localized_text"),
    ("sectionText.laboratoryTitle", "实验室板块标题", "localized"),
    ("sectionText.contactTitle", "联系板块标题", "localized"),
    ("sectionText.contactDescription", "联系板块介绍", "localized_text"),
    ("about.title", "关于标题", "localized"),
    ("about.description", "关于介绍", "localized_text"),
    ("about.interests", "兴趣方向（逗号分隔）", "csv"),
    ("about.stack", "技术栈（逗号分隔）", "csv"),
]


def read_data() -> dict:
    with DATA_FILE.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def write_data(data: dict) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = DATA_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, DATA_FILE)


def loc_pair() -> dict:
    return {"zh": "", "en": ""}


def blank_item(target: str, number: int) -> dict:
    slug = f"new-{number}"
    if target == "projects":
        return {"id": slug, "name": loc_pair(), "description": loc_pair(), "details": loc_pair(), "features": loc_pair(), "updates": loc_pair(), "type": "app", "status": loc_pair(), "tags": [], "featured": False, "href": "#lab", "repository": "", "downloadUrl": "", "linkLabel": "VIEW DETAILS ↗", "cover": ""}
    if target == "plugins":
        return {"id": slug, "name": loc_pair(), "description": loc_pair(), "platforms": [], "version": "", "url": "", "repository": ""}
    if target == "laboratory":
        return {"id": slug, "title": loc_pair(), "description": loc_pair(), "status": loc_pair()}
    return {"id": "wechat", "name": loc_pair(), "handle": "", "url": "", "icon": "assets/icons/social/wechat.svg"}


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

        form = ttk.LabelFrame(self, text="内容编辑", padding=12)
        form.grid(row=0, column=1, sticky="nsew")
        form.columnconfigure(1, weight=1)
        for row, (key, label, kind) in enumerate(self.fields):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="nw", padx=(0, 12), pady=5)
            self._add_control(form, row, key, kind)
        self.listbox_refresh()

    def _add_control(self, parent, row: int, key: str, kind: str):
        if kind in {"localized", "localized_text", "localized_list"}:
            wrap = ttk.Frame(parent)
            wrap.grid(row=row, column=1, sticky="ew", pady=3)
            wrap.columnconfigure(1, weight=1)
            wrap.columnconfigure(3, weight=1)
            for col, language, caption in ((0, "zh", "中文"), (2, "en", "English")):
                ttk.Label(wrap, text=caption).grid(row=0, column=col, sticky="nw", padx=(0, 5))
                if kind in {"localized_text", "localized_list"}:
                    widget = tk.Text(wrap, width=30, height=4 if kind == "localized_list" else 3, wrap="word", font=("Segoe UI", 9))
                    widget.grid(row=0, column=col + 1, sticky="ew", padx=(0, 8))
                else:
                    variable = StringVar()
                    widget = ttk.Entry(wrap, textvariable=variable)
                    widget.grid(row=0, column=col + 1, sticky="ew", padx=(0, 8))
                    self.vars[f"{key}.{language}"] = variable
                self.widgets[f"{key}.{language}"] = widget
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
        if kind in {"asset", "download"}:
            wrap = ttk.Frame(parent)
            wrap.grid(row=row, column=1, sticky="ew", pady=5)
            wrap.columnconfigure(0, weight=1)
            variable = StringVar()
            self.vars[key] = variable
            ttk.Entry(wrap, textvariable=variable).grid(row=0, column=0, sticky="ew")
            if kind == "download":
                ttk.Button(wrap, text="选取并复制项目 ZIP…", command=lambda v=variable: self._browse_download(v)).grid(row=0, column=1, padx=(6, 0))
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
            if kind in {"localized", "localized_text", "localized_list"}:
                value = item.get(key) if isinstance(item.get(key), dict) else {}
                for language in ("zh", "en"):
                    widget = self.widgets[f"{key}.{language}"]
                    text = str(value.get(language, ""))
                    if kind in {"localized_text", "localized_list"}:
                        widget.delete("1.0", "end")
                        if kind == "localized_list" and isinstance(value.get(language), list):
                            text = "\n".join(str(part) for part in value[language])
                        widget.insert("1.0", text)
                    else:
                        self.vars[f"{key}.{language}"].set(text)
            elif kind == "bool":
                self.vars[key].set(bool(item.get(key, False)))
            elif kind == "csv":
                value = item.get(key, [])
                self.vars[key].set(", ".join(str(part) for part in value) if isinstance(value, list) else str(value))
            else:
                self.vars[key].set(str(item.get(key, "")))

    def _read_form_into_item(self):
        if self.current_index is None or self.current_index >= len(self.app.data[self.key]):
            return
        item = dict(self.app.data[self.key][self.current_index])
        for key, _label, kind in self.fields:
            if kind in {"localized", "localized_text", "localized_list"}:
                pair = {}
                for language in ("zh", "en"):
                    widget = self.widgets[f"{key}.{language}"]
                    if kind == "localized_text":
                        pair[language] = widget.get("1.0", "end-1c").strip()
                    elif kind == "localized_list":
                        pair[language] = [line.strip() for line in widget.get("1.0", "end-1c").splitlines() if line.strip()]
                    else:
                        pair[language] = self.vars[f"{key}.{language}"].get().strip()
                item[key] = pair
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
                if isinstance(value, dict) and (not value.get("zh", "").strip() or not value.get("en", "").strip()):
                    raise ValueError(f"{item_id}: {field} 的中英文都需要填写。")
            if self.key == "projects":
                details = item.get("details")
                if details is not None and (not isinstance(details, dict) or not all(isinstance(details.get(language, ""), str) for language in ("zh", "en"))):
                    raise ValueError(f"{item_id}: 详细介绍需要同时使用中文和英文文本。")
                features = item.get("features", {"zh": [], "en": []})
                if not isinstance(features, dict) or not all(isinstance(features.get(language, []), list) and all(isinstance(feature, str) for feature in features.get(language, [])) for language in ("zh", "en")):
                    raise ValueError(f"{item_id}: 主要功能需要是中英文字符串列表。")
            if self.key == "projects" and item.get("type") not in {"app", "plugin", "experiment"}:
                raise ValueError(f"{item_id}: 项目分类无效。")
            if self.key == "projects" and item.get("cover"):
                cover = str(item["cover"])
                if not cover.startswith("assets/") or ".." in cover or not (ROOT / cover).is_file():
                    raise ValueError(f"{item_id}: 封面必须是网站 assets/ 目录中的现有图片。")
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
        
    def flush(self):
        self._read_form_into_item()
        self._validate()
        self.listbox_refresh(select=self.current_index)


class SiteTextPage(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.entries: dict[str, object] = {}
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.form = ttk.Frame(self.canvas, padding=14)
        self.window_id = self.canvas.create_window((0, 0), window=self.form, anchor="nw")
        self.form.bind("<Configure>", lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(self.window_id, width=event.width))
        self.form.columnconfigure(1, weight=1)
        for row, (path, label, kind) in enumerate(SITE_FIELDS):
            ttk.Label(self.form, text=label).grid(row=row, column=0, sticky="nw", padx=(0, 14), pady=5)
            value = self._get(path)
            if kind == "localized" or kind == "localized_text":
                wrap = ttk.Frame(self.form)
                wrap.grid(row=row, column=1, sticky="ew", pady=4)
                wrap.columnconfigure(1, weight=1)
                wrap.columnconfigure(3, weight=1)
                for col, lang, caption in ((0, "zh", "中文"), (2, "en", "English")):
                    ttk.Label(wrap, text=caption).grid(row=0, column=col, sticky="nw", padx=(0, 5))
                    if kind == "localized_text":
                        widget = tk.Text(wrap, width=30, height=3, wrap="word", font=("Segoe UI", 9))
                        widget.grid(row=0, column=col + 1, sticky="ew", padx=(0, 8))
                        widget.insert("1.0", str((value or {}).get(lang, "")))
                    else:
                        variable = StringVar(value=str((value or {}).get(lang, "")))
                        widget = ttk.Entry(wrap, textvariable=variable)
                        widget.grid(row=0, column=col + 1, sticky="ew", padx=(0, 8))
                        self.entries[f"{path}.{lang}"] = variable
                    if kind == "localized_text":
                        self.entries[f"{path}.{lang}"] = widget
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
            if key.endswith((".zh", ".en")):
                value = self._get(key.rsplit(".", 1)[0]).get(key.rsplit(".", 1)[1], "")
            else:
                value = self._get(key)
            if isinstance(widget, tk.Text):
                widget.delete("1.0", "end")
                widget.insert("1.0", str(value or ""))
            elif key.endswith((".zh", ".en")):
                widget.set(str(value or ""))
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
            if parts[-1] in ("zh", "en") and isinstance(target, dict):
                target[parts[-1]] = value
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
        self.columnconfigure(1, weight=1)
        self.columnconfigure(3, weight=1)

        ttk.Label(self, text="网站起始状态", font=("Segoe UI", 16, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ttk.Label(self, text="仅作用于没有保存个人偏好的新访客；已保存的语言、主题、玻璃和壁纸选择仍优先。", wraplength=800).grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 18))
        fields = [
            ("起始语言", self.language, (("中文", "zh"), ("English", "en"))),
            ("起始主题", self.theme, (("浅色", "light"), ("深色", "dark"))),
            ("起始玻璃", self.glass, (("磨砂玻璃", "frosted"), ("极透玻璃", "clear"))),
            ("默认壁纸场景", self.wallpaper, (("网站插画", "artwork"), ("冰蓝静景", "ice"), ("缓慢流光", "aurora"), ("自定义图片", "custom"))),
        ]
        for row, (label, variable, options) in enumerate(fields, start=2):
            ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", padx=(0, 18), pady=7)
            labels = [caption for caption, _value in options]
            mapping = {caption: value for caption, value in options}
            reverse = {value: caption for caption, value in options}
            combo_var = StringVar(value=reverse.get(variable.get(), labels[0]))
            combo = ttk.Combobox(self, textvariable=combo_var, values=labels, state="readonly", width=24)
            combo.grid(row=row, column=1, sticky="w", pady=7)
            combo.bind("<<ComboboxSelected>>", lambda _event, v=variable, cv=combo_var, mapping=mapping: v.set(mapping[cv.get()]))
            if variable is self.wallpaper:
                self.wallpaper_combo = combo_var

        ttk.Label(self, text="自定义壁纸图片").grid(row=6, column=0, sticky="w", padx=(0, 18), pady=7)
        asset_row = ttk.Frame(self)
        asset_row.grid(row=6, column=1, columnspan=2, sticky="ew", pady=7)
        asset_row.columnconfigure(0, weight=1)
        ttk.Entry(asset_row, textvariable=self.wallpaper_asset).grid(row=0, column=0, sticky="ew")
        ttk.Button(asset_row, text="选择并复制图片…", command=self._browse_wallpaper).grid(row=0, column=1, padx=(8, 0))
        ttk.Label(self, text="面板跟随幅度").grid(row=7, column=0, sticky="w", padx=(0, 18), pady=7)
        motion_row = ttk.Frame(self)
        motion_row.grid(row=7, column=1, sticky="ew", pady=7)
        motion_row.columnconfigure(0, weight=1)
        ttk.Scale(motion_row, from_=0, to=10, variable=self.motion, command=lambda _value: self.motion_label.configure(text=f"{self.motion.get()} / 10")).grid(row=0, column=0, sticky="ew")
        self.motion_label = ttk.Label(motion_row, text=f"{self.motion.get()} / 10", width=8)
        self.motion_label.grid(row=0, column=1, padx=(10, 0))
        ttk.Checkbutton(self, text="每次刷新页面时播放板块弹跳入场", variable=self.entry_bounce_enabled).grid(row=8, column=0, columnspan=2, sticky="w", pady=(14, 4))
        ttk.Label(self, text="弹跳幅度").grid(row=9, column=0, sticky="w", padx=(0, 18), pady=7)
        bounce_row = ttk.Frame(self)
        bounce_row.grid(row=9, column=1, sticky="ew", pady=7)
        bounce_row.columnconfigure(0, weight=1)
        ttk.Scale(bounce_row, from_=0, to=10, variable=self.entry_bounce_strength, command=lambda _value: self.bounce_label.configure(text=f"{self.entry_bounce_strength.get()} / 10")).grid(row=0, column=0, sticky="ew")
        self.bounce_label = ttk.Label(bounce_row, text=f"{self.entry_bounce_strength.get()} / 10", width=8)
        self.bounce_label.grid(row=0, column=1, padx=(10, 0))
        ttk.Label(self, text="项目卡片方正度").grid(row=10, column=0, sticky="w", padx=(0, 18), pady=7)
        shape_row = ttk.Frame(self)
        shape_row.grid(row=10, column=1, sticky="ew", pady=7)
        shape_row.columnconfigure(0, weight=1)
        ttk.Scale(shape_row, from_=0, to=10, variable=self.project_card_shape, command=lambda _value: self.shape_label.configure(text=f"{self.project_card_shape.get()} / 10")).grid(row=0, column=0, sticky="ew")
        self.shape_label = ttk.Label(shape_row, text=f"{self.project_card_shape.get()} / 10", width=8)
        self.shape_label.grid(row=0, column=1, padx=(10, 0))
        ttk.Label(self, text="全部项目卡片大小").grid(row=11, column=0, sticky="w", padx=(0, 18), pady=7)
        size_row = ttk.Frame(self)
        size_row.grid(row=11, column=1, sticky="ew", pady=7)
        size_row.columnconfigure(0, weight=1)
        ttk.Scale(size_row, from_=0, to=10, variable=self.project_card_size, command=lambda _value: self.size_label.configure(text=f"{self.project_card_size.get()} / 10")).grid(row=0, column=0, sticky="ew")
        self.size_label = ttk.Label(size_row, text=f"{self.project_card_size.get()} / 10", width=8)
        self.size_label.grid(row=0, column=1, padx=(10, 0))

        ttk.Label(self, text="背景音乐文件或 HTTPS 链接").grid(row=12, column=0, sticky="w", padx=(0, 18), pady=7)
        music_row = ttk.Frame(self)
        music_row.grid(row=12, column=1, columnspan=2, sticky="ew", pady=7)
        music_row.columnconfigure(0, weight=1)
        ttk.Entry(music_row, textvariable=self.music_source).grid(row=0, column=0, sticky="ew")
        ttk.Button(music_row, text="选择并复制本地音乐…", command=self._browse_music).grid(row=0, column=1, padx=(8, 0))
        ttk.Checkbutton(self, text="访客打开网站时自动尝试播放背景音乐（浏览器可能要求先点击播放）", variable=self.music_autoplay).grid(row=13, column=0, columnspan=3, sticky="w", pady=(7, 2))
        ttk.Label(self, text="全部项目卡片最小宽度（像素）").grid(row=14, column=0, sticky="w", padx=(0, 18), pady=7)
        width_row = ttk.Frame(self)
        width_row.grid(row=14, column=1, sticky="ew", pady=7)
        width_row.columnconfigure(0, weight=1)
        ttk.Scale(width_row, from_=220, to=480, variable=self.project_card_min_width, command=lambda _value: self.width_label.configure(text=f"{self.project_card_min_width.get()} px")).grid(row=0, column=0, sticky="ew")
        self.width_label = ttk.Label(width_row, text=f"{self.project_card_min_width.get()} px", width=8)
        self.width_label.grid(row=0, column=1, padx=(10, 0))
        ttk.Label(self, text="项目卡片展开与尺寸", font=("Segoe UI", 11, "bold")).grid(row=15, column=0, columnspan=3, sticky="w", pady=(14, 5))
        ttk.Checkbutton(self, text="启用三级方格视效：五列项目方格，点击按一级 / 4×4 二级 / 玻璃面板三级展开（覆盖常规卡片布局设置）", variable=self.project_three_level_visual_mode).grid(row=16, column=0, columnspan=4, sticky="w", pady=(3, 7))
        ttk.Checkbutton(self, text="允许小卡片在格子内展开", variable=self.project_small_expand_enabled).grid(row=17, column=0, sticky="w", pady=3)
        ttk.Checkbutton(self, text="允许大卡片在格子内展开", variable=self.project_large_expand_enabled).grid(row=17, column=1, sticky="w", pady=3)
        ttk.Checkbutton(self, text="小卡片默认展开", variable=self.project_small_default_expanded).grid(row=18, column=0, sticky="w", pady=3)
        ttk.Checkbutton(self, text="大卡片默认展开", variable=self.project_large_default_expanded).grid(row=18, column=1, sticky="w", pady=3)
        size_specs = [
            ("小卡片默认宽度", self.project_small_width), ("小卡片默认高度", self.project_small_height),
            ("小卡片展开宽度", self.project_small_expanded_width), ("小卡片展开高度", self.project_small_expanded_height),
            ("大卡片默认宽度", self.project_large_width), ("大卡片默认高度", self.project_large_height),
            ("大卡片展开宽度", self.project_large_expanded_width), ("大卡片展开高度", self.project_large_expanded_height),
        ]
        for offset in range(4):
            row = 19 + offset
            for side, (label, variable) in enumerate(size_specs[offset * 2:offset * 2 + 2]):
                label_col = side * 2
                ttk.Label(self, text=label).grid(row=row, column=label_col, sticky="w", padx=(0, 7 if side == 0 else 10), pady=3)
                size_row = ttk.Frame(self)
                size_row.grid(row=row, column=label_col + 1, sticky="ew", pady=3)
                size_row.columnconfigure(0, weight=1)
                scale = ttk.Scale(size_row, from_=180, to=1100, variable=variable)
                scale.grid(row=0, column=0, sticky="ew")
                value_label = ttk.Label(size_row, text=f"{variable.get()} px", width=8)
                value_label.grid(row=0, column=1, padx=(5, 0))
                scale.configure(command=lambda _value, v=variable, value=value_label: value.configure(text=f"{v.get()} px"))
        ttk.Checkbutton(self, text="封面优先排版：有插图的项目用大卡片，无插图项目用小卡片", variable=self.project_cover_priority_layout).grid(row=23, column=0, columnspan=3, sticky="w", pady=5)
        ttk.Checkbutton(self, text="实验性：使用音乐频谱驱动全站板块律动", variable=self.music_reactive_enabled).grid(row=24, column=0, columnspan=3, sticky="w", pady=(8, 2))
        ttk.Label(self, text="音乐律动幅度").grid(row=25, column=0, sticky="w", padx=(0, 18), pady=7)
        reactive_row = ttk.Frame(self)
        reactive_row.grid(row=25, column=1, sticky="ew", pady=7)
        reactive_row.columnconfigure(0, weight=1)
        ttk.Scale(reactive_row, from_=0, to=10, variable=self.music_reactive_strength, command=lambda _value: self.reactive_label.configure(text=f"{self.music_reactive_strength.get()} / 10")).grid(row=0, column=0, sticky="ew")
        self.reactive_label = ttk.Label(reactive_row, text=f"{self.music_reactive_strength.get()} / 10", width=8)
        self.reactive_label.grid(row=0, column=1, padx=(10, 0))
        ttk.Label(self, text="本地音乐复制到 assets/audio/；云端请填写 HTTPS 音频直链。启用三级方格视效后，网页上的其他卡片布局开关将由该模式覆盖。", wraplength=800).grid(row=26, column=0, columnspan=4, sticky="w", pady=(6, 0))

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
        self.root.geometry("1180x800")
        self.root.minsize(970, 660)
        self.data = read_data()
        self.server: ThreadingHTTPServer | None = None
        self.pages: list[object] = []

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
        toolbar.pack(fill="x", pady=(0, 10))
        ttk.Label(toolbar, textvariable=self.status, anchor="w").pack(side="left", fill="x", expand=True)
        for label, command in (("AI 模板提示词", self.copy_prompt), ("导入 AI ZIP…", self.import_zip), ("预览网站", self.preview), ("保存内容", self.save), ("查看推送日志", self.open_git_log), ("一键推送 GitHub…", self.push)):
            ttk.Button(toolbar, text=label, command=command).pack(side="right", padx=(7, 0))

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

    def flush(self):
        for page in self.pages:
            page.flush()

    def save(self):
        try:
            self.flush()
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
            self.flush()
            result = self._read_template_zip(Path(path))
            target = result["target"]
            if target == "siteText":
                summary = "将更新首页 / 关于文案"
            else:
                summary = f"将导入 {len(result['items'])} 条内容到 {target}"
            image_count=sum(1 for filename,_content in result["assets"] if filename.startswith("assets/images/"))
            download_count=len(result["assets"])-image_count
            if image_count:summary+=f"，并添加 {image_count} 张图片"
            if download_count:summary+=f"，并添加 {download_count} 个项目 ZIP 下载包"
            if not messagebox.askyesno("确认导入 ZIP", summary + "。图片会显示在网站上；内层项目 ZIP 只作为公开下载文件保存，不会在编辑器中解压或运行。继续吗？", parent=self.root):
                return
            self._apply_template(result)
            write_data(self.data)
            for page in self.pages:
                if isinstance(page, CollectionPage) and page.key == target:
                    page.listbox_refresh()
                elif isinstance(page, SiteTextPage) and target == "siteText":
                    self.data = read_data()
                    page.refresh()
            self.status.set("AI 模板 ZIP 已导入并保存。")
            messagebox.showinfo("导入完成", "内容已加入网站数据。点击“预览网站”检查，或“一键推送 GitHub”发布。", parent=self.root)
        except Exception as error:
            messagebox.showerror("导入失败", str(error), parent=self.root)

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
                if not image_asset and not download_asset:
                    raise ValueError(f"只允许 assets/images/ 下的 PNG/JPG/WebP/GIF 图片，或 assets/downloads/ 下的 ZIP 项目包：{entry.filename}")
                if entry.filename in names:
                    raise ValueError(f"ZIP 内有重复文件：{entry.filename}")
                names.add(entry.filename)
                destination = (ROOT / Path(*member.parts)).resolve()
                if ROOT.resolve() not in destination.parents:
                    raise ValueError(f"ZIP 路径越界：{entry.filename}")
                if destination.exists():
                    raise ValueError(f"网站资源已存在：{entry.filename}。请在 ZIP 中为资源换一个唯一文件名。")
                assets.append((entry.filename, archive.read(entry)))
            if target == "siteText":
                patch = manifest.get("patch")
                if not isinstance(patch, dict) or set(patch) - {"profile", "sectionText", "about"}:
                    raise ValueError("siteText 模板只能修改 profile、sectionText 或 about。")
                self._validate_text_patch(patch)
                return {"target": target, "patch": patch, "assets": assets}
            items = manifest.get("items")
            if not isinstance(items, list) or not items:
                raise ValueError("items 必须是非空数组。")
            for item in items:
                self._validate_template_item(target, item, names)
            return {"target": target, "items": items, "assets": assets}

    def _validate_localized(self, value, field: str):
        if not isinstance(value, dict) or not isinstance(value.get("zh"), str) or not isinstance(value.get("en"), str):
            raise ValueError(f"{field} 必须同时提供 zh 和 en 文本。")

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
            features=item.get("features", {"zh": [], "en": []})
            if not isinstance(features, dict) or not all(isinstance(features.get(language, []), list) and all(isinstance(feature, str) for feature in features.get(language, [])) for language in ("zh", "en")):
                raise ValueError("features 必须包含 zh 与 en 字符串数组。")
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
            self._merge_dict(self.data, result["patch"])
            return
        existing = self.data[target]
        indexes = {item["id"]: index for index, item in enumerate(existing)}
        for item in result["items"]:
            if item["id"] in indexes:
                existing[indexes[item["id"]]] = item
            else:
                existing.append(item)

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
        if not self.save():
            return
        add_paths = ["README.md", "index.html", "css", "js", "data", "assets", "versions", ".github", "tools", "Start VOID Studio Editor.bat"]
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
            preview = "\n".join(files[:18]) + (f"\n…还有 {len(files) - 18} 个文件" if len(files) > 18 else "")
            if not messagebox.askyesno("确认发布到 GitHub", f"将提交并推送 {len(files)} 个文件到当前 GitHub 仓库：\n\n{preview}\n\n确认发布吗？", parent=self.root):
                return
            commit = run_git("commit", "-m", "Update VOID STUDIO content")
            if commit.returncode:
                messagebox.showerror("Git 提交失败", (commit.stderr or commit.stdout) + f"\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
                return

        fetch = run_git("fetch", "origin")
        if fetch.returncode:
            messagebox.showerror("GitHub 同步检查失败", (fetch.stderr or fetch.stdout) + f"\n\n本地提交仍保留，可以稍后重试。详细日志：{GIT_LOG_FILE}", parent=self.root)
            return
        ahead_check = run_git("rev-list", "--left-right", "--count", "origin/main...HEAD")
        if ahead_check.returncode:
            messagebox.showerror("Git 分支检查失败", (ahead_check.stderr or ahead_check.stdout) + f"\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
            return
        try:
            behind, ahead = (int(part) for part in ahead_check.stdout.split())
        except (ValueError, TypeError):
            messagebox.showerror("Git 分支检查失败", f"无法识别本地与 GitHub 的提交状态。\n{ahead_check.stdout}\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
            return
        if behind:
            messagebox.showerror("GitHub 有新提交", f"GitHub 上有 {behind} 个本地尚未包含的提交。为避免覆盖远程内容，请先同步仓库后再推送。\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)
            return
        if not ahead:
            self.status.set("GitHub 已是最新；没有待推送的提交。")
            messagebox.showinfo("无需推送", "当前没有待发布的更改，GitHub 已经是最新版本。", parent=self.root)
            return
        push = run_git("push", "origin", "HEAD:main")
        if push.returncode:
            messagebox.showerror("推送失败", (push.stderr or push.stdout) + f"\n\n本地提交已保留，再次点“一键推送 GitHub”可重试。详细日志：{GIT_LOG_FILE}", parent=self.root)
            return
        self.status.set("GitHub 推送成功。Pages 会自动开始部署。")
        messagebox.showinfo("发布完成", f"网站内容已推送到 GitHub。GitHub Pages 将自动部署这次更新。\n\n详细日志：{GIT_LOG_FILE}", parent=self.root)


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
