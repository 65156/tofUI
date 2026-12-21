# Setups

Pick a folder, copy its files and change the values marked `CHANGE`. Start with
`github-artifacts` if you are unsure.

| Folder | Reports are stored in | You need |
|---|---|---|
| [github-artifacts](github-artifacts/) | GitHub artifacts | Nothing (**bare minimum**) |
| [aws-s3](aws-s3/) | Private S3 bucket | Bucket, IAM role |
| [s3-compatible](s3-compatible/) | Cloudflare R2, Backblaze B2, MinIO | Bucket, access key |
| [google-cloud-storage](google-cloud-storage/) | Private GCS bucket | Bucket, service account |
| [github-pages](github-pages/) | A GitHub Pages site | Repository, token |
| [dashboard](dashboard/) | GitHub Pages, listed in one dashboard | Two repositories, token |
| [complete](complete/) | GitHub artifacts and S3 | Bucket, IAM role (**every feature**) |
| [command-line](command-line/) | Your disk | tofUI installed |

These apply to every workflow here:

- Add the credentials your providers and state backend need.
- For Terraform, use `hashicorp/setup-terraform` with `terraform_wrapper: false`, and
  `terraform` instead of `tofu`.
- Pull requests from forks get no secrets or cloud login, so only `github-artifacts`
  works for them.
- In a matrix, set a unique `build-name` per job.
- Reports can contain sensitive values. Artifacts, and signed bucket links shown in the
  job, open for anyone who can read the repository. Shorten links with
  `signed-url-expiry: 1h`.
