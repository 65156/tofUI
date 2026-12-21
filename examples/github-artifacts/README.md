# GitHub artifacts (bare minimum)

Copy [plan.yml](plan.yml) to `.github/workflows/plan.yml`. No storage to set up.

**Result:** a link in the job summary that opens the report in the browser.

| Optional input | Purpose |
|---|---|
| `log-file` | Add the plan log to the report |
| `retention-days` | How long GitHub keeps it (default: the repository setting) |
| `theme` | `auto`, `light`, `dark` or `cream` |

Not available on GitHub Enterprise Server, which lacks `upload-artifact@v7`. Use a bucket
setup there.
