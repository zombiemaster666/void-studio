# VOID STUDIO

中文完整说明与推送故障排查：[使用与推送排障说明.md](使用与推送排障说明.md)。

Responsive bilingual personal digital lab with ice glass surfaces, project filtering, local theme preferences, and pointer-reactive panels. The site uses native HTML, CSS, and JavaScript with no build step.

## Run locally

Run `python -m http.server 8080` in this folder and visit `http://localhost:8080`. The page loads editable content from `data/site-content.json`, so use a local server instead of opening the HTML with `file://`.

## Deploy with GitHub Pages

The repository includes a GitHub Actions workflow in `.github/workflows/pages.yml`. After pushing `main`, open **Settings → Pages** and choose **GitHub Actions** as the build and deployment source if GitHub has not selected it automatically. Each push to `main` then publishes the site.

The public repository is `zombiemaster666/void-studio` and its deployed address is `https://zombiemaster666.github.io/void-studio/`.

## Graphical content editor

On Windows, double-click `Start VOID Studio Editor.bat`. The editor uses Python's built-in Tkinter and has no extra packages to install. It opens centered at 70% of the primary screen and every tab scrolls with the mouse wheel. It edits `data/site-content.json`, which the live site reads for projects, plugins, laboratory notes, contact cards, and the home/about text.

- Use the tabs to add, edit, or remove items; project covers can be selected from disk and copied into the site's `assets/` folder. Editor content is Chinese-only: each field has a single Chinese input, and saving writes the same text to both `zh` and `en` in `data/site-content.json`. List fields such as **主要功能** and **最近更新** use one line per entry, and each line renders as its own list item on the website.
- Projects have an optional **架构图 HTML** field. Pick an `.html` file in the editor and it is copied to `assets/embeds/`; the file is embedded in the middle column of the three-level glass panel. In the three-level grid visual mode, level 2 expands a card to a 2×2 cell with the cover image in a top-left box (`object-fit: cover`, aspect ratio preserved) and the detailed introduction flowing to the right of the image and below it; level 3 opens the glass panel with the project name, tags, and main features on the left (no project description or long details), the architecture HTML in the middle, and the latest updates and download button on the right; the cover image is not repeated in level 3.
- Projects have an optional **夸克网盘链接** (`quarkUrl`) field, filled in manually in the editor and not part of the AI template. In the three-level project visual mode, the level-1 card's download button opens this Quark netdisk link in a new tab, the level-2 expanded card hides the download button, and the level-3 glass panel's right-side button is **下载源码** and downloads the project's `downloadUrl` (the source ZIP filled by the AI template).
- **AI 模板提示词** copies the complete-package prompt and saves a copy to `tools/AI_TEMPLATE_PROMPT.md`. The prompt asks another AI to return one ZIP containing the manifest, the project body as a nested ZIP under `assets/downloads/<id>/`, a self-contained architecture diagram HTML under `assets/embeds/` matching the test card's SVG style with 1-4 tabs chosen to fit the project, and an optional cover image. It includes the reference CSS, HTML skeleton, and SVG helper functions so the generated diagram matches the site's glass panel.
- **导入 AI ZIP** validates `void-studio-template.json`, optional raster images, nested project ZIPs, and self-contained architecture HTML files under `assets/embeds/` before merging them into the selected content section. Architecture HTML must be UTF-8, under 2 MB, and free of external scripts, stylesheets, iframes, remote images, and network requests. When an asset filename already exists on the site, the importer automatically renames the new file (for example `-2`) and updates `cover`, `downloadUrl`, and `architectureHtml` in the manifest; identical existing files are reused. The importer does not run scripts from the ZIP.
- **预览网站** saves the current content, starts a local preview server, and opens the site in your browser.
- **连接 GitHub 仓库…** lets you connect or switch to another GitHub repository. It initializes Git when needed, sets `origin`, fetches the target repository, and pushes local content when the target is empty or when local commits are ahead; if the target has an unrelated history it asks before replacing the target `main` branch.
- **一键推送 GitHub** saves changes, shows the staged file list, asks for confirmation, then commits and pushes to the configured `origin/main`. The push runs in the background with a progress bar showing Git's upload progress (phase, percentage, transferred size, and speed) and a **取消上传** button. Files over GitHub's 100 MB per-file limit are detected before committing or pushing; if an unpushed local commit already contains such a file, the editor offers to remove it from the local commit (keeping the file on disk) and continue pushing. The editor locates and caches the Git executable for this checkout so desktop launchers work even when Git is missing from their PATH. If this repository has `http.proxy` configured, the editor also passes it to Git credential helpers so OAuth token refresh uses the same proxy. It retries already-created local commits after a previous push failure. Use **查看推送日志** to inspect Git output at `work/void-studio-editor.log`.
- The header connection bar shows the current repository and a **SOCKS 代理端口** field. Enter a port (for example `7890`) and click **应用代理** to set `http.proxy` and `https.proxy` to `socks5h://127.0.0.1:<port>` for this repository; leave it empty to clear the proxy. The **连接速度** label measures GitHub round-trip latency with `git ls-remote` and refreshes after each sync or proxy change.
- **启动同步** runs in the background when the editor opens: it fetches `origin`, compares local `HEAD` with `origin/main`, and fast-forwards to the latest GitHub data when the remote is ahead and the working tree is clean, then reloads every editor page. If there are uncommitted local changes it asks whether to stash them, discard them, or skip syncing; diverged branches are never merged automatically. Network or Git failures only update the status bar and never block editing. The **同步 GitHub** toolbar button re-runs the same check on demand. If the folder is not a Git repository or has no `origin` remote, the editor offers to connect to the GitHub repository (default `https://github.com/zombiemaster666/void-studio.git`): it initializes Git, fetches `origin/main`, backs up differing local files to a `local-backup-<timestamp>` branch, then aligns the folder with GitHub's latest content and reloads the editor data.
- **启动设置** controls defaults for new visitors: Chinese or English, light or dark theme, frosted or clear glass, default wallpaper, panel follow strength, entry bounce, card shape and overall project card size. The project card section includes an editor-only switch for the five-column, three-level project visual mode. Select a local audio file to copy it to `assets/audio/`, or enter an HTTPS audio URL; you can choose whether the site attempts playback on load. Browsers may require the visitor to click the music button first.
- Each project card keeps a download control in its lower-right corner; it is disabled when no file is configured. Startup settings control whether small and large cards can expand in the grid, their initial expanded state, and each size's default and expanded width and height. When in-grid expansion is disabled for a card size, clicking a card opens a centered glass details panel with its cover, features, and latest updates. Update notes are entered as one Chinese line per item; the website splits them into separate list entries so line breaks are preserved. The importer validates and copies project assets without opening or running their contents. GitHub Pages serves configured downloads as public files, so include only files you intend to publish.
- The editor has a quick avatar picker that copies the selected image into `assets/images/avatar/`. Its optional music-spectrum experiment uses Web Audio to gently move glass panels while music plays. Enable it in **启动设置**; it follows reduced-motion preferences and remains off by default.

Earlier version snapshots are preserved. Version 1.12 adds per-card download controls, minimum card width and click-expansion settings, cover-priority card sizing, a quick avatar picker, and opt-in music-spectrum panel motion. Version 1.13 keeps cover cards in their expanded home layout with data tags at the lower left. The current editor adds per-size expansion defaults and dimensions, plus a modal project detail view with update notes.

## Replace the avatar

The hero portrait area is a designed placeholder in `index.html` (`.avatar-frame`). Replace its placeholder spans with an image, for example `<img src="assets/images/avatar/portrait.webp" alt="Portrait">`, and add your file at `assets/images/avatar/portrait.webp`. The ring accents remain separate CSS decoration.

## Main files

- `index.html`: semantic page sections and project content
- `css/base.css`: original layout and responsive rules
- `css/polish.css`: liquid glass, theme tuning, avatar frame, and wide screen refinements
- `js/main.js`: language, theme, glass, filtering, navigation, and pointer interactions

The language, theme, glass mode, wallpaper choice, and panel follow strength are stored locally when browser storage is available. A visitor's saved choices take priority over the defaults in `data/site-content.json`; new visitors start with those configured defaults. Controls still work when storage access is unavailable.

## Background scenes

The backdrop is fixed behind the page, so it stays still while the content scrolls. Version 1.7 uses the blue floral portrait artwork in `assets/images/backgrounds/default-artwork.webp` as its default background. Use the round background button in the header to switch to the ice scene or a slow aurora, or import an image, GIF, or video. Imported media is stored locally in IndexedDB when supported, never uploaded; videos keep their audio track and expose a sound toggle. Imported images and videos fill the viewport with `object-fit: cover`, keeping their aspect ratio and avoiding letterbox bars. This can crop the edges of images whose aspect ratio differs from the screen. To use a WallpaperGlass `.pkg`, export its original image or video from WallpaperGlass first, then import that media here.

The Contact section adds WeChat, QQ, and Telegram cards above Selected Projects. WeChat copies `zombie-master`; QQ opens the Qzone profile for `3633285102`; Telegram opens the public username `@zombiemaster2`. Social marks are local SVG assets from Simple Icons under `assets/icons/social/`.

The header order is Home, Contact, Projects, Plugins, Laboratory, and About. The selected section follows scroll position, and navigation/filter controls use layered glass styling. Project filters apply different bento arrangements; All reshuffles the card order, while category changes animate their layout.

Version 1.5 makes the header links more transparent and adds a thin raised lens edge with a small upper specular highlight for a water-drop glass appearance.

Version 1.6 unifies per-surface pointer translation and adds a persistent 0–10 follow-strength slider inside the backdrop/settings menu. Project filter changes use a per-card Web Animations pop/reflow sequence so every visible card participates.

Version 1.7 adds the optimized blue floral portrait artwork as the default fixed full-screen backdrop and adds an option to restore it from the background menu.

### WallpaperGlass `.pkg` feasibility

WallpaperGlass 1.4.4 includes a `repkg-rs` WebAssembly parser that can extract PKG entries and convert TEX image/video assets in a browser worker. A site could bundle that parser and extract a contained MP4/WebM or image for this backdrop. A full Wallpaper Engine scene is more involved: it can contain multiple layers and shaders, and WallpaperGlass itself notes its preview cannot reproduce those scene effects. This release keeps the direct `.pkg` route as research only and uses WallpaperGlass export as the reliable path; extracted video audio can remain in the imported media file.
