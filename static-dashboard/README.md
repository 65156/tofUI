# tofUI Static Dashboard

The dashboard site. Setup and publishing: [DASHBOARD.md](https://github.com/65156/tofUI/blob/main/DASHBOARD.md).

| File | Purpose |
|---|---|
| `index.html` | The dashboard. Its Jekyll front matter adds a build timestamp to each fetch so new reports are not served from cache. Keep it. |
| `config.json` | Status types, repositories and folders to show |
| `_config.yml` | Jekyll settings. `keep_files: [reports]` stops builds removing reports. |
| `reports/` | Report metadata written by `tofui --dashboard-repo` |
