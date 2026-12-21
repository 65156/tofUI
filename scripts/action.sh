#!/usr/bin/env bash
# Entry point of the GitHub Action (action.yml): maps INPUT_* variables to CLI flags.
set -euo pipefail

if [ "$INPUT_APPLY_MODE" != "true" ] && [ "$INPUT_EXIT_CODE" != "1" ] && [ ! -f "$INPUT_PLAN_FILE" ]; then
  echo "::error::plan-file '$INPUT_PLAN_FILE' not found. Create it with: tofu show -json plan.tfplan > plan.json"
  exit 1
fi

# The base report needs only the standard library, so run straight from the
# action's checkout and install a package only when a bucket needs one.
python=python3
packages=()
if [ -n "$INPUT_S3_BUCKET" ]; then packages+=("boto3>=1.26.0"); fi
if [ -n "$INPUT_GCS_BUCKET" ]; then packages+=("google-cloud-storage>=2.10.0"); fi
if [ "${#packages[@]}" -gt 0 ]; then
  python3 -m venv "$RUNNER_TEMP/tofui-venv"
  python="$RUNNER_TEMP/tofui-venv/bin/python"
  "$python" -m pip install --quiet --disable-pip-version-check "${packages[@]}"
fi

vars_file="$(mktemp "${RUNNER_TEMP:-/tmp}/tofui-vars.XXXXXX")"
args=("--build-name=$INPUT_BUILD_NAME" "--build-url=$TOFUI_BUILD_URL" "--export-vars-file=$vars_file")
add() { if [ -n "$2" ]; then args+=("$1=$2"); fi; }
add --display-name "$INPUT_DISPLAY_NAME"
add --stdout-tf-log "$INPUT_LOG_FILE"
add --terraform-exit-code "$INPUT_EXIT_CODE"
add --theme "$INPUT_THEME"
add --config "$INPUT_CONFIG"
add --s3-bucket "$INPUT_S3_BUCKET"
add --s3-prefix "$INPUT_S3_PREFIX"
add --s3-region "$INPUT_S3_REGION"
add --s3-endpoint-url "$INPUT_S3_ENDPOINT_URL"
add --gcs-bucket "$INPUT_GCS_BUCKET"
add --gcs-prefix "$INPUT_GCS_PREFIX"
add --signed-url-expiry "$INPUT_SIGNED_URL_EXPIRY"
if [ "$INPUT_EMBED_LOG" = "true" ]; then args+=(--embed-log); fi

stdin=/dev/null
if [ "$INPUT_APPLY_MODE" = "true" ]; then
  args+=(--apply-mode)
elif [ "$INPUT_EXIT_CODE" = "1" ]; then
  # Error reports read the error text from stdin
  stdin="${INPUT_LOG_FILE:-/dev/null}"
elif [ -n "$INPUT_PLAN_FILE" ]; then
  args+=("$INPUT_PLAN_FILE")
fi

PYTHONPATH="$GITHUB_ACTION_PATH" "$python" -m tofui "${args[@]}" < "$stdin"

# shellcheck disable=SC1090
. "$vars_file"

# The CLI reports a failed upload without failing, which would hide it in CI.
if [ -n "$INPUT_S3_BUCKET$INPUT_GCS_BUCKET" ] && [ -z "$TOFUI_HTML_URL" ]; then
  echo "::error::The report was generated but the bucket upload failed; see the log above."
  exit 1
fi

{
  echo "html-file=$TOFUI_HTML_FILE"
  echo "html-url=$TOFUI_HTML_URL"
  echo "log-url=$TOFUI_LOG_URL"
} >> "$GITHUB_OUTPUT"
