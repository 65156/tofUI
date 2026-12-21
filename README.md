# tofUI

[![Install](https://img.shields.io/badge/brew%20install-tofui-orange?logo=homebrew&logoColor=white)](https://github.com/65156/homebrew-tofui)
[![Release](https://img.shields.io/github/v/release/65156/tofUI?label=release)](https://github.com/65156/tofUI/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://opensource.org/licenses/MIT)

Interactive HTML reports from OpenTofu and Terraform plans and applies.

**[See the live gallery](https://65156.github.io/tofUI/theme-gallery-example.html)**: every report type in every theme.

## GitHub Action

Builds the report, uploads it to GitHub's artifact storage and links it in the job
summary. The link opens in the browser. No bucket, cloud account or token needed.

```yaml
- run: |
    set -o pipefail
    tofu plan -out=plan.tfplan | tee plan.log
    tofu show -json plan.tfplan > plan.json
- uses: 65156/tofUI@v2
  with:
    plan-file: plan.json
    log-file: plan.log
```

- **Clean JSON:** set `tofu_wrapper: false` on `opentofu/setup-opentofu`, or
  `terraform_wrapper: false` on `hashicorp/setup-terraform`.
- **Access:** plans and logs can contain sensitive values, and anyone who can read
  the repository can download its artifacts. To restrict that, set
  `upload-artifact: false` and use a private bucket.
- **GitHub Enterprise Server** is not supported (no `upload-artifact@v7`).

Inputs and outputs: [action.yml](action.yml). Apply reports, error reports and
buckets: [examples.md](examples.md#github-action).

## Command line

```bash
brew install 65156/tofui/tofui   # or: pip install tofui
```

Homebrew 6.0+ may refuse the untrusted tap: run `brew trust 65156/tofui` and retry.

```bash
tofu plan -out=plan.tfplan                 # or: terraform plan ...
tofu show -json plan.tfplan > plan.json    # or: terraform show ...
tofui plan.json --build-name my-plan       # writes my-plan.html
```

Reports need no dependencies. Publishing backends are optional extras, for example
`pip install 'tofui[s3,ghpages]'`:

| Extra | Needed for |
|---|---|
| `s3` | `--s3-bucket` (AWS S3, Cloudflare R2, Backblaze B2, MinIO) |
| `gcs` | `--gcs-bucket` |
| `ghpages` | `--github-repo` |
| `dashboard` | `--dashboard-repo` |

## Documentation

| Doc | Covers |
|---|---|
| [examples.md](examples.md) | Reports, logs, uploads, CI and the GitHub Action |
| [CONFIGURATION.md](CONFIGURATION.md) | Themes, presets and config file |
| [DASHBOARD.md](DASHBOARD.md) | Tracking reports across repositories |
| [CHANGELOG.md](CHANGELOG.md) | Release notes |

## Contributing

```bash
git clone https://github.com/65156/tofUI.git && cd tofUI
python -m venv venv && source venv/bin/activate
pip install -e '.[dev]'
python -m pytest test_tofui.py
python scripts/build_theme_gallery.py   # after a visual change
```

<details>
<summary>Releasing (maintainers)</summary>

1. Set `__version__` in `tofui/__init__.py` and rename "Unreleased" in the changelog.
2. Push the tag `vX.Y.Z`. This publishes to PyPI.
3. Create a GitHub release from the tag with **Publish this Action to the GitHub
   Marketplace** ticked (needs 2FA and the Marketplace terms).
4. Move the major tag: `git tag -f v2 vX.Y.Z && git push -f origin v2`.

</details>

## License

[MIT](LICENSE)
