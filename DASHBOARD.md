# tofUI Dashboard

A static GitHub Pages site that lists reports from many repositories. tofUI publishes
report metadata to it; the dashboard reads it in the browser, with no server.

## Setup

Follow [examples/dashboard](examples/dashboard/): it has the workflow, the `config.json`
and the steps.

## Publishing

Needs `pip install 'tofui[dashboard]'` and a `GITHUB_TOKEN` with `repo` scope.

```bash
# Pull request: a "test" report
tofui plan.json --build-name pr-456 \
  --github-repo myorg/infrastructure --folder aws_us_east_2 \
  --dashboard-repo myorg/tofui-dashboard \
  --status terraform_plan:2 --status tfsec:0

# Deploy: a "build" report, because of --apply-mode
tofui --apply-mode --stdout-tf-log apply.log --terraform-exit-code 0 \
  --build-name deploy-123 \
  --github-repo myorg/infrastructure --folder aws_us_east_2 \
  --dashboard-repo myorg/tofui-dashboard \
  --status terraform_apply:0
```

| Option | Purpose |
|---|---|
| `--dashboard-repo` | Dashboard repository. Turns publishing on. |
| `--github-repo` | Source repository. The report is uploaded to its GitHub Pages. |
| `--folder` | Groups reports within a repository |
| `--status type:code` | Status badge, repeatable. Any type works if `config.json` maps it. |
| `--github-enterprise-url` | GitHub Enterprise base URL |

## Storage

Each repository, folder and report type keeps its 7 newest reports as
`reports/{repo}-{folder}-{type}-{slot}.json`. A new report overwrites the oldest slot.

## Troubleshooting

| Problem | Check |
|---|---|
| Reports don't show | The repository and folder are in `config.json`, and the Pages build finished (30-60 seconds) |
| Publishing fails | `GITHUB_TOKEN` is set with `repo` scope, and the dashboard's `gh-pages` branch exists |
