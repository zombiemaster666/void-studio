# VOID STUDIO content package prompt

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
- Projects: `type` must be `app`, `plugin`, or `experiment`; each item needs a unique id, bilingual name and description. `details` and bilingual feature arrays are shown in the expanded project panel. `cover` and `downloadUrl` are optional. Use `downloadUrl` for a nested project ZIP so visitors can download it directly from the site.
- Plugins: each item uses `id`, bilingual `name` and `description`, `platforms` (array), `version`, `url`, and `repository`.
- Laboratory: each item uses `id`, bilingual `title`, `description`, and `status`.
- Contacts: each item uses `id`, bilingual `name`, `handle`, `url`, and `icon`. Use only `wechat`, `qq`, or `telegram` ids and the existing site icons under `assets/icons/social/`.
- Site text: use a `patch` object containing only fields from `profile`, `sectionText`, or `about`; bilingual text must have `zh` and `en` values.

For project downloads, package only the source/release files explicitly supplied by the user into the nested ZIP. Do not invent a fake runnable project or use a placeholder download URL; if no deliverable files were supplied, leave `downloadUrl` empty. Include the README and run instructions when supplied. Do not include credentials, tokens, private data, caches, dependencies, or build folders unless specifically needed and supplied. Keep the inner ZIP below the outer 50 MB limit. Every asset path in JSON must match an outer ZIP path exactly. Use stable lowercase hyphenated ids, one item per project/plugin/lab entry, concise factual copy, and bilingual text. Existing ids update the matching entry; new ids add entries.
