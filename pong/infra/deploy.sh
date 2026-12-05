#!/usr/bin/env bash
# Build and deploy Pong: Lambda API + DynamoDB + S3/CloudFront, in one CloudFormation stack.
#
#   ARTIFACT_BUCKET=my-cfn-artifacts ./pong/infra/deploy.sh [stack-name]
#
# ARTIFACT_BUCKET   existing S3 bucket where `aws cloudformation package` uploads the Lambda zip
# stack-name        defaults to "pong"
# AWS credentials/region come from the usual AWS CLI chain (AWS_PROFILE, AWS_REGION, ...).
#
# BUILD_ONLY=1 builds the Lambda package and the frontend without touching AWS.
# PYTHON=/path/to/python overrides the interpreter used for pip (default: python3).
#
# Needs: bash, python3.12 + pip, node + npm, and (unless BUILD_ONLY) the AWS CLI v2.

set -euo pipefail

STACK="${1:-pong}"
INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PONG_DIR="$(dirname "$INFRA_DIR")"
BUILD_DIR="$INFRA_DIR/build"
FRONTEND_DIR="$PONG_DIR/frontend"

log() { printf '\n==> %s\n' "$*"; }

if [[ -z "${BUILD_ONLY:-}" ]]; then
  : "${ARTIFACT_BUCKET:?Set ARTIFACT_BUCKET to an S3 bucket for the Lambda package}"
  command -v aws >/dev/null || { echo "The AWS CLI is required" >&2; exit 1; }
fi

log "Building the Lambda package"
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR/api"
# Wheels for Lambda's platform (Linux arm64, CPython 3.12), whatever machine this runs on.
"${PYTHON:-python3}" -m pip install --quiet --disable-pip-version-check \
  --requirement "$PONG_DIR/backend/requirements.txt" \
  --target "$BUILD_DIR/api" \
  --platform manylinux2014_aarch64 --implementation cp --python-version 3.12 \
  --only-binary=:all:
cp -R "$PONG_DIR/backend/leaderboard" "$BUILD_DIR/api/"
find "$BUILD_DIR/api" -name '__pycache__' -type d -prune -exec rm -rf {} +

log "Building the frontend"
(cd "$FRONTEND_DIR" && npm ci --no-audit --no-fund && npm run build)

if [[ -n "${BUILD_ONLY:-}" ]]; then
  log "BUILD_ONLY set: built $BUILD_DIR/api and $FRONTEND_DIR/dist; skipping deploy"
  exit 0
fi

log "Packaging and deploying stack $STACK"
aws cloudformation package \
  --template-file "$INFRA_DIR/template.yaml" \
  --s3-bucket "$ARTIFACT_BUCKET" \
  --output-template-file "$BUILD_DIR/packaged.yaml"
aws cloudformation deploy \
  --template-file "$BUILD_DIR/packaged.yaml" \
  --stack-name "$STACK" \
  --capabilities CAPABILITY_IAM \
  --no-fail-on-empty-changeset

output() {
  aws cloudformation describe-stacks --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
SITE_BUCKET="$(output SiteBucketName)"
DISTRIBUTION_ID="$(output DistributionId)"
SITE_URL="$(output SiteUrl)"

log "Uploading the frontend to s3://$SITE_BUCKET"
# Hashed assets never change, so cache them for a year; index.html must always revalidate.
aws s3 sync "$FRONTEND_DIR/dist/assets" "s3://$SITE_BUCKET/assets" --delete \
  --cache-control "public, max-age=31536000, immutable"
aws s3 sync "$FRONTEND_DIR/dist" "s3://$SITE_BUCKET" --delete --exclude "assets/*" \
  --cache-control "no-cache"

log "Invalidating CloudFront"
aws cloudfront create-invalidation --distribution-id "$DISTRIBUTION_ID" --paths "/index.html" "/" >/dev/null

log "Done. Play at $SITE_URL"
