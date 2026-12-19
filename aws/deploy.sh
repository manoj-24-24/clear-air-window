#!/usr/bin/env bash
# Build and deploy the Clear Air Window AWS backend with AWS SAM.
#
# Usage:
#   bash aws/deploy.sh
#   ALLOWED_ORIGINS="https://main.abc123.amplifyapp.com" bash aws/deploy.sh
#
# Optional environment variables:
#   STACK_NAME        (default: clear-air-window)
#   AWS_REGION        (default: ap-southeast-2)  - SAM reads the region from here
#   STAGE_NAME        (default: prod)
#   ALLOWED_ORIGINS   (default: *)
#
# The snapshot schedule is the SnapshotSchedule default in aws/template.yaml
# (rate(1 hour)). SAM CLI splits parameter values at spaces, so do not pass
# "rate(1 hour)" on the command line.
#
# This script calls AWS only through `sam deploy`. Run it yourself when ready.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

STACK_NAME="${STACK_NAME:-clear-air-window}"
REGION="${AWS_REGION:-ap-southeast-2}"
STAGE_NAME="${STAGE_NAME:-prod}"
ALLOWED_ORIGINS="${ALLOWED_ORIGINS:-*}"

PYTHON="${PYTHON:-.venv/Scripts/python.exe}"
if [ ! -f "$PYTHON" ]; then
  PYTHON="python"
fi

echo "==> Building Lambda package..."
"$PYTHON" scripts/build_aws.py

SAM_BIN="sam"
if ! command -v sam >/dev/null 2>&1; then
  if [ -x ".venv/Scripts/sam.exe" ]; then
    SAM_BIN=".venv/Scripts/sam.exe"
  elif [ -x ".venv/bin/sam" ]; then
    SAM_BIN=".venv/bin/sam"
  else
    echo "ERROR: AWS SAM CLI is not installed. See docs/AWS_DEPLOY.md step 2."
    exit 1
  fi
fi

echo "==> Deploying stack '$STACK_NAME' in $REGION..."
"$SAM_BIN" deploy \
  --template-file aws/template.yaml \
  --stack-name "$STACK_NAME" \
  --region "$REGION" \
  --parameter-overrides \
    "StageName=$STAGE_NAME" \
    "AllowedOrigins=$ALLOWED_ORIGINS" \
  --resolve-s3 \
  --capabilities CAPABILITY_IAM \
  --no-confirm-changeset

echo
echo "==> Deploy finished. API URL:"
aws cloudformation describe-stacks \
  --stack-name "$STACK_NAME" \
  --region "$REGION" \
  --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" \
  --output text
