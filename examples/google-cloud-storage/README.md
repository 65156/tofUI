# Google Cloud Storage

1. Create a private bucket, and a service account that can write to it and sign links:

   ```bash
   SA=tofui@my-project.iam.gserviceaccount.com
   gcloud storage buckets create gs://my-reports --uniform-bucket-level-access
   gcloud iam service-accounts create tofui
   gcloud storage buckets add-iam-policy-binding gs://my-reports \
     --member="serviceAccount:$SA" --role=roles/storage.objectUser
   gcloud iam service-accounts add-iam-policy-binding "$SA" \
     --member="serviceAccount:$SA" --role=roles/iam.serviceAccountTokenCreator
   gcloud services enable iamcredentials.googleapis.com
   ```

2. Let GitHub use that service account through Workload Identity Federation
   ([guide](https://github.com/google-github-actions/auth#workload-identity-federation-through-a-service-account)).
3. Copy [plan.yml](plan.yml) to `.github/workflows/plan.yml` and change the marked values.

**Result:** a signed link in the job summary, valid for 7 days. Set `signed-url-expiry`
to shorten it.

If the log says `Could not sign the GCS URL`, the `serviceAccountTokenCreator` role is
missing.
