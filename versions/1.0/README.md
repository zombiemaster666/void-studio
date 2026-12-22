# VOID STUDIO

Responsive bilingual personal digital lab with ice glass surfaces, project filtering, local theme preferences, and pointer-reactive panels. The site uses native HTML, CSS, and JavaScript with no build step.

## Run locally

Open `index.html` directly, or serve the folder with `python -m http.server 8080` and visit `http://localhost:8080`.

## Deploy with GitHub Pages

Push this folder to a GitHub repository. In **Settings → Pages**, choose **Deploy from a branch**, select the branch and `/ (root)` folder, then save.

## Replace the avatar

The hero portrait area is a designed placeholder in `index.html` (`.avatar-frame`). Replace its placeholder spans with an image, for example `<img src="assets/images/avatar/portrait.webp" alt="Portrait">`, and add your file at `assets/images/avatar/portrait.webp`. The ring accents remain separate CSS decoration.

## Main files

- `index.html`: semantic page sections and project content
- `css/base.css`: original layout and responsive rules
- `css/polish.css`: liquid glass, theme tuning, avatar frame, and wide screen refinements
- `js/main.js`: language, theme, glass, filtering, navigation, and pointer interactions

The language, theme, and glass mode preferences are stored locally when browser storage is available. Controls still work when storage access is unavailable.

## Background scenes

The backdrop is fixed behind the page, so it stays still while the content scrolls. Use the round background button in the header to switch between the ice scene and a slow aurora, or import an image, GIF, or video. Imported media is stored locally in IndexedDB when supported, never uploaded; videos keep their audio track and expose a sound toggle. To use a WallpaperGlass `.pkg`, export its original image or video from WallpaperGlass first, then import that media here. Imported images and videos use `object-fit: contain` so the complete original frame stays visible.
