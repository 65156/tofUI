# tofUI Examples

`tofui --help` lists every option. Plan JSON format 1.x is supported.

## Reports

`--build-name` is required and names the output file. Use a unique one in CI
(such as `build-$BUILD_NUMBER`) so reports don't overwrite each other.

```bash
# Plan with changes
tofui plan.json --build-name my-plan --stdout-tf-log plan.log

# No changes (the plan JSON is optional; it supplies the outputs)
tofui plan.json --build-name my-plan --terraform-exit-code 0

# Failed plan (error text on stdin)
tofui --build-name my-plan --terraform-exit-code 1 < plan.log

# Apply
tofui --build-name my-apply --apply-mode --terraform-exit-code 0 --stdout-tf-log apply.log
```

Also useful: `--display-name` (title), `--build-url` (footer link), `--theme` and
`--config` (see [CONFIGURATION.md](CONFIGURATION.md)).

### Logs

`--stdout-tf-log` attaches the log (`-` reads stdin). It is trimmed to start at the
plan; apply and failure logs drop init/refresh lines.

The report loads the log from a `.log` file next to it, which browsers block when the
report is opened from disk. Add `--embed-log` to put the log inside the HTML.

## GitHub Action

```yaml
# Error report when the plan fails
- id: plan
  continue-on-error: true
  run: |
    set -o pipefail
    tofu plan -no-color -out=plan.tfplan 2>&1 | tee plan.log
- if: steps.plan.outcome == 'failure'
  uses: 65156/tofUI@v2
  with:
    exit-code: 1
    log-file: plan.log

# Apply report
- uses: 65156/tofUI@v2
  with:
    apply-mode: true
    log-file: apply.log
    exit-code: 0

# Private S3-compatible bucket instead of an artifact
- uses: 65156/tofUI@v2
  id: tofui
  env:
    AWS_ACCESS_KEY_ID: ${{ secrets.R2_ACCESS_KEY_ID }}
    AWS_SECRET_ACCESS_KEY: ${{ secrets.R2_SECRET_ACCESS_KEY }}
  with:
    plan-file: plan.json
    upload-artifact: false
    s3-bucket: my-reports
    s3-region: auto
    s3-endpoint-url: https://<account-id>.r2.cloudflarestorage.com
# → steps.tofui.outputs.html-url
```

In a matrix, set a unique `build-name` per job: it is also the artifact name.

## Buckets

The bucket can be private: tofUI prints a signed link to the report, and signs the
log and points the report at it.

```bash
# AWS S3
tofui plan.json --build-name pr-42 \
  --s3-bucket my-reports --s3-prefix plans/pr-42 --s3-region us-west-2

# S3-compatible: Cloudflare R2, Backblaze B2, MinIO
tofui plan.json --build-name pr-42 --s3-bucket my-reports --s3-region auto \
  --s3-endpoint-url https://<account-id>.r2.cloudflarestorage.com

# Google Cloud Storage
tofui plan.json --build-name pr-42 --gcs-bucket my-reports --gcs-prefix plans/pr-42
```

- `--signed-url-expiry` sets the link lifetime (default and maximum `7d`).
  `--no-signed-url` prints a plain URL, for public buckets.
- Signing GCS links needs a service-account key (`GOOGLE_APPLICATION_CREDENTIALS`) or
  `roles/iam.serviceAccountTokenCreator` on the active identity.

## GitHub Pages

```bash
export GITHUB_TOKEN=...
tofui plan.json --build-name production \
  --github-repo owner/terraform-reports --folder aws_us_east_2
```

Uploads to the `gh-pages` branch (`--github-branch` changes it). For GitHub Enterprise
add `--github-enterprise-url https://github.example.com`.

To track reports across repositories, see [DASHBOARD.md](DASHBOARD.md).

## Using the URLs in CI

`--export-vars-file` writes a shell file with where the report ended up. It works with
every backend, and with none.

```bash
tofui plan.json --build-name pr-42 --gcs-bucket my-reports --export-vars-file tofui_vars.sh
. ./tofui_vars.sh
gh pr comment 42 --body "[Plan report]($TOFUI_HTML_URL)"
```

| Variable | Value |
|---|---|
| `TOFUI_HTML_URL` | Published report |
| `TOFUI_JSON_URL` | Published plan JSON (with `--debug-json`) |
| `TOFUI_LOG_URL` | Published log |
| `TOFUI_HTML_FILE` | Local report file |

All four are always set, and empty when that item was not published.
