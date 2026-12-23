#!/bin/bash
# Models are loaded once by a temporary container with internet access, into the volume the
# real model server mounts. The model server itself never has internet. (On a disconnected
# site, the same step runs against an internal model registry or a copied volume.)
set -euo pipefail
# roic_ollama is shared with the main lab. A copy with another project name (project.env) refuses to write to it.
[ -n "${ROIC_PROJECT:-}" ] || ROIC_PROJECT=$(sed -n 's/^ROIC_PROJECT ?= *//p' "$(dirname "$0")/../project.env")
OLLAMA_IMAGE=$(sed -n 's/^ *image: *\(ollama\/ollama:[^ ]*\).*/\1/p' "$(dirname "$0")/../compose.yaml")   # pinned in compose.yaml
if [ "$ROIC_PROJECT" != roic ] && [ "${SHARED_MODELS_OK:-}" != 1 ]; then
  echo "Refused: roic_ollama is shared with the main lab; this copy is project $ROIC_PROJECT. Set SHARED_MODELS_OK=1 to pull into it anyway." >&2; exit 1
fi
docker volume create roic_ollama >/dev/null
docker run -d --rm --name roic-ollama-pull -v roic_ollama:/root/.ollama "$OLLAMA_IMAGE" >/dev/null
trap 'docker stop roic-ollama-pull >/dev/null' EXIT
# Wait for the model server to answer (up to about 60 s), instead of a fixed sleep.
ready=0
for _ in $(seq 1 30); do
  if docker exec roic-ollama-pull ollama list >/dev/null 2>&1; then ready=1; break; fi
  sleep 2
done
if [ "$ready" -ne 1 ]; then echo "FAILED: the model server did not become ready within 60 s" >&2; exit 1; fi
for m in qwen3:4b-instruct granite3.3:2b nomic-embed-text; do
  docker exec roic-ollama-pull ollama pull "$m" >/dev/null || { echo "FAILED to pull $m" >&2; exit 1; }
  echo "pulled $m"
done
docker exec roic-ollama-pull ollama list
