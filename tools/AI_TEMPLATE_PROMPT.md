# VOID STUDIO complete project package prompt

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
- [ ] No external resources, no symlinks, no `..`, no duplicate paths, no credentials.