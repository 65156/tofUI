# S3-compatible storage

For Cloudflare R2, Backblaze B2, MinIO and similar.

1. Create a private bucket and an access key that can read and write it.
2. Save the key as the repository secrets `S3_ACCESS_KEY_ID` and `S3_SECRET_ACCESS_KEY`.
3. Copy [plan.yml](plan.yml) to `.github/workflows/plan.yml` and set the endpoint:

| Store | `s3-endpoint-url` | `s3-region` |
|---|---|---|
| Cloudflare R2 | `https://ACCOUNT_ID.r2.cloudflarestorage.com` | `auto` |
| Backblaze B2 | `https://s3.REGION.backblazeb2.com` | The same `REGION` |
| MinIO | Your server's URL | `us-east-1`, unless you changed it |

**Result:** a signed link in the job summary, valid for 7 days. Set `signed-url-expiry`
to shorten it.
