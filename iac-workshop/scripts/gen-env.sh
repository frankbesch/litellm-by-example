#!/bin/bash
# Create .env with fresh random secrets. Never overwrites an existing .env. Values are never printed.
set -euo pipefail
cd "$(dirname "$0")/.."
add_missing() {   # add a secret to an existing .env without touching other values
  grep -q "^$1=" .env || { echo "$1=$2" >> .env; echo "added $1 to .env"; }
}
if [ -f .env ]; then
  add_missing OPENWEBUI_ADMIN_PASSWORD "$(openssl rand -hex 12)"
  add_missing OPENWEBUI_SECRET_KEY "$(openssl rand -hex 32)"
  exit 0
fi
r() { openssl rand -hex "${1:-16}"; }
PG=$(r); MINIO=$(r)
cat > .env <<EOF
LITELLM_MASTER_KEY=sk-$(r 24)
LITELLM_SALT_KEY=sk-$(r 24)
LITELLM_DB_PASSWORD=$(r)
TELEMETRY_ENABLED=false
NEXTAUTH_URL=http://localhost:3000
NEXTAUTH_SECRET=$(r 32)
SALT=$(r 16)
ENCRYPTION_KEY=$(r 32)
POSTGRES_PASSWORD=$PG
DATABASE_URL=postgresql://postgres:$PG@postgres:5432/postgres
CLICKHOUSE_PASSWORD=$(r)
MINIO_ROOT_PASSWORD=$MINIO
LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY=$MINIO
LANGFUSE_S3_MEDIA_UPLOAD_SECRET_ACCESS_KEY=$MINIO
LANGFUSE_S3_BATCH_EXPORT_SECRET_ACCESS_KEY=$MINIO
REDIS_AUTH=$(r)
LANGFUSE_INIT_ORG_ID=roic
LANGFUSE_INIT_ORG_NAME=ROIC
LANGFUSE_INIT_PROJECT_ID=roic-ai-platform
LANGFUSE_INIT_PROJECT_NAME="ROIC AI platform"
LANGFUSE_INIT_PROJECT_PUBLIC_KEY=pk-lf-$(r)
LANGFUSE_INIT_PROJECT_SECRET_KEY=sk-lf-$(r)
LANGFUSE_INIT_USER_EMAIL=admin@roic.example
LANGFUSE_INIT_USER_NAME="ROIC admin"
LANGFUSE_INIT_USER_PASSWORD=$(r 12)
OPENWEBUI_ADMIN_PASSWORD=$(r 12)
OPENWEBUI_SECRET_KEY=$(r 32)
EOF
chmod 600 .env
echo ".env created (values not shown)"
