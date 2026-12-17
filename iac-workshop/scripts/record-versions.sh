#!/usr/bin/env bash
# Record exactly what ran: image digests of every running roic container and the Ollama model IDs.
# Read-only: inspects containers and images; pulls, starts and stops nothing.
# Writes results/<UTC date>/versions.txt. Usage: bash scripts/record-versions.sh
set -euo pipefail
cd "$(dirname "$0")/.."

# Same rule as the Makefile: use the Colima socket only when DOCKER_HOST is unset and the socket exists.
if [ -z "${DOCKER_HOST:-}" ] && [ -S "$HOME/.colima/default/docker.sock" ]; then
  export DOCKER_HOST="unix://$HOME/.colima/default/docker.sock"
fi

[ -n "${ROIC_PROJECT:-}" ] || ROIC_PROJECT=$(sed -n 's/^ROIC_PROJECT ?= *//p' project.env)   # compose project name (project.env)
PROJECT=$ROIC_PROJECT
DAY=$(date -u +%Y-%m-%d)
OUT="results/$DAY/versions.txt"
mkdir -p "results/$DAY"

containers=$(docker ps --filter "label=com.docker.compose.project=$PROJECT" --format '{{.Names}}' | sort)
if [ -z "$containers" ]; then
  echo "error: no running containers in compose project '$PROJECT'" >&2
  exit 1
fi

{
  echo "# Versions recorded $(date -u +%Y-%m-%dT%H:%M:%SZ) by scripts/record-versions.sh"
  echo "# docker server $(docker version --format '{{.Server.Version}}' 2>/dev/null || echo unknown), client $(docker version --format '{{.Client.Version}}' 2>/dev/null || echo unknown)"
  echo
  echo "## Containers (project $PROJECT): name | image as configured | image ID | repo digest"
  for c in $containers; do
    ref=$(docker inspect --format '{{.Config.Image}}' "$c")
    id=$(docker inspect --format '{{.Image}}' "$c")
    digest=$(docker image inspect --format '{{if .RepoDigests}}{{index .RepoDigests 0}}{{else}}(local build, no repo digest){{end}}' "$id" 2>/dev/null || echo "(image not found)")
    printf '%s | %s | %s | %s\n' "$c" "$ref" "$id" "$digest"
  done
  echo
  echo "## Ollama models (docker exec ${PROJECT}-ollama-1 ollama list)"
  docker exec "${PROJECT}-ollama-1" ollama list 2>&1 || echo "(ollama list failed)"
} > "$OUT"

cat "$OUT"
echo "wrote $OUT" >&2
