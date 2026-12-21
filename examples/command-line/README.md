# Command line

For local use and CI systems other than GitHub Actions. `tofui --help` lists every option.

```bash
tofu plan -out=plan.tfplan 2>&1 | tee plan.log
tofu show -json plan.tfplan > plan.json
tofui plan.json --build-name my-plan       # writes my-plan.html
```

## Report types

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
`--config` (see [CONFIGURATION.md](../../CONFIGURATION.md)).

### Logs

`--stdout-tf-log` attaches the log (`-` reads stdin). It is trimmed to start at the
plan; apply and failure logs drop init/refresh lines.

The report loads the log from a `.log` file next to it, which browsers block when the
report is opened from disk. Add `--embed-log` to put the log inside the HTML.

## Uploading

Install the extra first, for example `pip install 'tofui[s3]'`. Credentials and
permissions are described in each setup's folder.

```bash
# AWS S3
tofui plan.json --build-name pr-42 --s3-bucket my-reports --s3-region us-west-2

# S3-compatible
tofui plan.json --build-name pr-42 --s3-bucket my-reports --s3-region auto \
  --s3-endpoint-url https://ACCOUNT_ID.r2.cloudflarestorage.com

# Google Cloud Storage
tofui plan.json --build-name pr-42 --gcs-bucket my-reports

# GitHub Pages (needs GITHUB_TOKEN)
tofui plan.json --build-name pr-42 --github-repo myorg/tofu-reports --folder production
```

Bucket links are signed. `--signed-url-expiry` sets the lifetime (default and maximum
`7d`), and `--no-signed-url` prints a plain URL for public buckets.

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
