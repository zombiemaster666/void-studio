# VOID STUDIO content package prompt

Create a content package ZIP for the VOID STUDIO personal digital lab website. Do not return HTML, CSS, JavaScript, Python, executable code, or instructions that require running code. Return a ZIP file only.

The ZIP must contain `void-studio-template.json` at its root. Optional image assets may be stored below `assets/images/projects/` or `assets/images/plugins/`. Use unique, lowercase, hyphenated filenames. The importer accepts PNG, JPG, JPEG, WebP, and GIF images only.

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
      "type": "app",
      "status": {"zh": "开发中", "en": "In development"},
      "tags": ["Python", "AI"],
      "featured": false,
      "href": "https://example.com/",
      "linkLabel": "OPEN PROJECT ↗",
      "cover": "assets/images/projects/unique-project-id.webp"
    }
  ]
}
```

Allowed `target` values are `projects`, `plugins`, `laboratory`, `contacts`, and `siteText`.
- Projects: `type` must be `app`, `plugin`, or `experiment`; each item needs a unique id, bilingual name and description. `cover` is optional.
- Plugins: each item uses `id`, bilingual `name` and `description`, `platforms` (array), `version`, `url`, and `repository`.
- Laboratory: each item uses `id`, bilingual `title`, `description`, and `status`.
- Contacts: each item uses `id`, bilingual `name`, `handle`, `url`, and `icon`. Use only `wechat`, `qq`, or `telegram` ids and the existing site icons under `assets/icons/social/`.
- Site text: use a `patch` object containing only fields from `profile`, `sectionText`, or `about`; bilingual text must have `zh` and `en` values.

Use one item per project/plugin/lab entry. Use stable ids with lowercase letters, numbers, and hyphens. Existing ids are updated; new ids are added. Every asset path in JSON must match the ZIP path exactly. Keep descriptions short and factual. Never include secrets, personal data not supplied by the user, or files outside the allowed image formats.
