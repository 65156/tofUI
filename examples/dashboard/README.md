# Dashboard

One page listing the latest reports from many repositories. Reports go to each source
repository's GitHub Pages; the dashboard links to them.

1. Create the dashboard repository (such as `myorg/tofui-dashboard`) and copy the
   contents of [static-dashboard/](../../static-dashboard/) to its `gh-pages` branch.
2. Replace its `config.json` with [this one](config.json) and list your repositories and
   folders. Delete the sample files in `reports/`.
3. Enable Pages on the `gh-pages` branch of the dashboard and of each source repository.
4. Create a fine-grained token with **Contents: read and write** on all of them. Save it
   as the secret `REPORTS_TOKEN` in each source repository.
5. Copy [plan.yml](plan.yml) to `.github/workflows/plan.yml` and change the marked
   values.

**Result:** the report appears at `https://myorg.github.io/tofui-dashboard` once Pages has
rebuilt.

Applies, statuses and troubleshooting: [DASHBOARD.md](../../DASHBOARD.md).
