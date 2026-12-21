# GitHub Pages

Pages sites on public repositories are **public**. Use a bucket if plans are sensitive.

1. Create a repository for reports (such as `myorg/tofu-reports`) with a `gh-pages`
   branch, and enable Pages for that branch.
2. Create a fine-grained token with **Contents: read and write** on that repository. Save
   it as the secret `REPORTS_TOKEN` in the repository that runs the plan.
3. Copy [plan.yml](plan.yml) to `.github/workflows/plan.yml` and change the marked
   values.

**Result:** a link in the job summary. It works once Pages has rebuilt, about a minute.

| Option | Purpose |
|---|---|
| `--github-branch` | Branch to publish to (default `gh-pages`) |
| `--github-enterprise-url` | GitHub Enterprise base URL |
