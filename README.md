# tofUI

[![Install](https://img.shields.io/badge/brew%20install-tofui-orange?logo=homebrew&logoColor=white)](https://github.com/65156/homebrew-tofui)
[![Release](https://img.shields.io/github/v/release/65156/tofUI?label=release)](https://github.com/65156/tofUI/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://opensource.org/licenses/MIT)

Interactive HTML reports from OpenTofu and Terraform plans and applies.

**[See the live gallery](https://65156.github.io/tofUI/theme-gallery-example.html)**: every report type in every theme.

## Quick start: GitHub Actions

Save as `.github/workflows/plan.yml`. This is the minimum; nothing else to set up
beyond the credentials your providers need.

```yaml
name: plan
on: pull_request
jobs:
  plan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: opentofu/setup-opentofu@v2
        with:
          tofu_wrapper: false   # required: the wrapper breaks plan.json
      - run: |
          tofu init
          tofu plan -out=plan.tfplan
          tofu show -json plan.tfplan > plan.json
      - uses: 65156/tofUI@v2
        with:
          plan-file: plan.json
```

**Result:** a report link in the job summary that opens in the browser. The report is
stored as a GitHub artifact.

For Terraform, use `hashicorp/setup-terraform` with `terraform_wrapper: false`.

Anyone who can read the repository can open the report, and plans can contain sensitive
values.

## Other setups

Each folder has the files to copy and a short README:

| Setup | |
|---|---|
| [AWS S3](examples/aws-s3/), [S3-compatible](examples/s3-compatible/), [Google Cloud Storage](examples/google-cloud-storage/) | Private bucket, signed links |
| [GitHub Pages](examples/github-pages/), [dashboard](examples/dashboard/) | A site for one or many repositories |
| [Complete pipeline](examples/complete/) | Plan, apply and error reports, PR comments, bucket and config file |

All action inputs are in [action.yml](action.yml).

## Quick start: command line

```bash
brew install 65156/tofui/tofui             # or: pip install tofui
tofu plan -out=plan.tfplan                 # or: terraform plan ...
tofu show -json plan.tfplan > plan.json    # or: terraform show ...
tofui plan.json --build-name my-plan       # writes my-plan.html
```

Homebrew 6.0+ may refuse the untrusted tap: run `brew trust 65156/tofui` and retry.

Uploading from the command line needs an extra, for example `pip install 'tofui[s3]'`:

| Extra | Needed for |
|---|---|
| `s3` | `--s3-bucket` (AWS S3, Cloudflare R2, Backblaze B2, MinIO) |
| `gcs` | `--gcs-bucket` |
| `ghpages` | `--github-repo` |
| `dashboard` | `--dashboard-repo` |

## Documentation

| Doc | Covers |
|---|---|
| [examples/](examples/) | Ready-to-copy setups, from minimal to complete |
| [Command line](examples/command-line/) | Report types, logs, uploads and other CI systems |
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
