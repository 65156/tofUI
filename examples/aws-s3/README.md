# AWS S3

1. Create a private bucket.
2. Create an IAM role that trusts GitHub
   ([guide](https://docs.github.com/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws))
   and attach [iam-policy.json](iam-policy.json), with your bucket name. The same role
   also runs the plan, so add what your providers need.
3. Copy [plan.yml](plan.yml) to `.github/workflows/plan.yml` and change the marked values.

**Result:** a signed link in the job summary. The bucket stays private.

**Link lifetime:** a role's links stop working when its session ends, 1 hour by default,
whatever `signed-url-expiry` says. For links up to 7 days, use an IAM user's access key
instead of the role.
