# Complete pipeline

| Event | What happens |
|---|---|
| Pull request | Plan report, linked in a PR comment |
| Merge to `main` | **Applies automatically**, then an apply report |
| Plan or apply fails | Error report, then the job fails |

Each report is a GitHub artifact, with a copy in a private S3 bucket.

1. Set up the bucket and role from [aws-s3](../aws-s3/). The role also needs the
   permissions your configuration manages.
2. Copy [infrastructure.yml](infrastructure.yml) to `.github/workflows/` and change the
   marked values.
3. Copy [tofui.json](tofui.json) to `.github/tofui.json`. Its options are in
   [CONFIGURATION.md](../../CONFIGURATION.md).

To approve applies first, move the job to a GitHub environment with required reviewers.
