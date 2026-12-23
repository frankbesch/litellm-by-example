#!/bin/bash
# Host check, before the 4.3 GB model download: tools, Docker engine size, disk, free ports.
# Prints one PASS / WARN / FIX line per check. Exit 1 if any FIX line is printed.
# LITE=1 checks for the light stack (no Langfuse). The Makefile sets DOCKER_HOST and COMPOSE the same way as `make up`.
cd "$(dirname "$0")/.."
fix=0
[ -n "${ROIC_PROJECT:-}" ] || ROIC_PROJECT=$(sed -n 's/^ROIC_PROJECT ?= *//p' project.env)   # compose project name (project.env)
OLLAMA_IMAGE=$(sed -n 's/^ *image: *\(ollama\/ollama:[^ ]*\).*/\1/p' compose.yaml)   # pinned in compose.yaml
pass() { printf 'PASS  %s\n' "$1"; }
warn() { printf 'WARN  %s\n' "$1"; }
bad()  { printf 'FIX   %s\n' "$1"; fix=1; }

# Windows: the lab runs inside WSL2 (a real Linux), not in PowerShell or Git Bash.
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) bad "this shell is not Linux: open your WSL2 Ubuntu terminal and run make check there"
                        echo; echo "NOT READY: fix the lines marked FIX, then run make check again"; exit 1 ;;
esac
if grep -qi microsoft /proc/version 2>/dev/null; then
  pass "WSL2 Linux detected"
  case "$PWD" in /mnt/*) warn "repo is on the Windows drive ($PWD): clone it inside WSL (for example ~/litellm-by-example) for speed and Linux line endings";; esac
fi
# Line endings: a CRLF clone (Git for Windows default) breaks the scripts and the Makefile.
if grep -lI $'\r' Makefile scripts/*.sh scripts/*.py clients/*.py >/dev/null 2>&1; then
  bad "Windows line endings (CRLF) in the scripts: run git config --global core.autocrlf false, then make a fresh clone inside the Linux filesystem (for example ~/litellm-by-example); keep this copy until the new one works"
else
  pass "line endings are LF"
fi

# Tools
for t in make curl jq openssl; do
  command -v "$t" >/dev/null 2>&1 && pass "$t found" || bad "$t not found: install it (Ubuntu or WSL2: sudo apt install -y $t)"
done
if command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
  pass "python3 $(python3 -c 'import platform; print(platform.python_version())')"
else
  bad "python3 3.10 or newer not found"
fi

# Docker engine
if ! docker info >/dev/null 2>&1; then
  if grep -qi microsoft /proc/version 2>/dev/null && case "$(command -v docker)" in /mnt/*) true;; *) false;; esac; then
    bad "Docker Desktop's WSL integration is off for this Ubuntu: Docker Desktop, Settings, Resources, WSL integration, switch on this distro, then Apply and restart."
  else
    bad "Docker engine not reachable (DOCKER_HOST=${DOCKER_HOST:-unset}). Start Docker Desktop or Colima, or set DOCKER_HOST."
  fi
  echo; echo "NOT READY: fix the lines marked FIX, then run make check again"; exit 1
fi
pass "Docker engine reachable ($(docker info --format '{{.OperatingSystem}}, {{.Architecture}}' 2>/dev/null))"
COMPOSE=${COMPOSE:-docker compose}
v=$($COMPOSE version --short 2>/dev/null)
case "$v" in 2.*|v2.*|[3-9].*) pass "Compose $v ($COMPOSE)";; *) bad "Compose v2 not found: install the docker compose plugin";; esac

cpus=$(docker info --format '{{.NCPU}}'); mem=$(docker info --format '{{.MemTotal}}')
gb=$(( mem / 1024 / 1024 / 1024 ))
need_mem=14; wsl_mem=16; [ "${LITE:-0}" = 1 ] && { need_mem=11; wsl_mem=12; }
[ "$cpus" -ge 6 ] && pass "Docker CPUs: $cpus" || warn "Docker CPUs: $cpus (6 recommended; calls will be slower)"
# MemTotal reports a little under the configured size, so allow 1 GB of slack.
if [ "$gb" -ge $(( need_mem - 1 )) ]; then pass "Docker memory: ~${gb} GB"
else bad "Docker memory: ~${gb} GB; give the Docker VM ${need_mem} GB (Colima: colima start --cpu 6 --memory ${need_mem}; Docker Desktop on macOS: Settings, Resources; on Windows with WSL2: memory=${wsl_mem}GB in %UserProfile%\\.wslconfig, then wsl --shutdown)"; fi

# Disk: models (4.3 GB) plus images and data. The models count as present only if all three model manifests
# are in the roic_ollama volume (checked with the model server image, and only if that image is already here).
free=$(df -Pk . | awk 'NR==2{print int($4/1024/1024)}')
models_ok=0
if docker volume inspect roic_ollama >/dev/null 2>&1 && docker image inspect "$OLLAMA_IMAGE" >/dev/null 2>&1; then
  lib=/m/models/manifests/registry.ollama.ai/library
  docker run --rm --entrypoint sh -v roic_ollama:/m:ro "$OLLAMA_IMAGE" -c \
    "test -f $lib/qwen3/4b-instruct && test -f $lib/granite3.3/2b && test -f $lib/nomic-embed-text/latest" \
    >/dev/null 2>&1 && models_ok=1
fi
if [ "$models_ok" = 1 ] && [ "$free" -ge 5 ]; then pass "models already in roic_ollama; disk free here: ${free} GB (about 5 GB needed for images and data)"
elif [ "$models_ok" = 1 ]; then bad "disk free: ${free} GB; models are present, but about 5 GB is still needed for images and data"
elif [ "$free" -ge 10 ]; then pass "disk free: ${free} GB"
else bad "disk free: ${free} GB; about 10 GB needed"; fi
# Docker's own disk (the VM disk on Colima or Docker Desktop) can fill up even when the host has room.
# Measured only if the model server image is already here, so make check never downloads anything.
dfree=
docker image inspect "$OLLAMA_IMAGE" >/dev/null 2>&1 &&
  dfree=$(docker run --rm --entrypoint df "$OLLAMA_IMAGE" -Pk / 2>/dev/null | awk 'NR==2{print int($4/1024/1024)}')
if [ -n "$dfree" ] && [ "$dfree" -lt 10 ]; then warn "Docker's own disk has ${dfree} GB free; models, images and data need up to about 10 GB (docker system df shows what to prune)"
elif [ -n "$dfree" ]; then pass "Docker's own disk: ${dfree} GB free"; fi

# Colima shares only the home folder with its VM
if [ -n "${DOCKER_HOST:-}" ] && [[ "$DOCKER_HOST" == *colima* ]] && [[ "$PWD" != "$HOME"/* ]]; then
  bad "repo is outside your home folder; Colima will not see its config files. Clone it under ~"
fi

# Host ports the stack publishes (all on 127.0.0.1)
ports="4000 3001 4100"; [ "${LITE:-0}" = 1 ] || ports="$ports 3000"
for p in $ports; do
  if python3 -c "import socket,sys; s=socket.socket(); s.settimeout(1); sys.exit(0 if s.connect_ex(('127.0.0.1',$p)) else 1)"; then
    pass "port $p free"
  elif [ -n "$(docker ps -q --filter "publish=$p" --filter "label=com.docker.compose.project=$ROIC_PROJECT")" ]; then
    pass "port $p used by this workshop's own container"
  elif [ "$p" = 4100 ] && curl -s -m 2 http://127.0.0.1:4100/ | grep -q 'ROIC workshop console'; then
    pass "port 4100 used by this workshop's own console"
  else
    case "$p" in
      3001) warn "port 3001 is in use by another program; only the optional chat UI (make webui) needs it";;
      4100) warn "port 4100 is in use by another program; only the optional browser console (make console) needs it";;
      *)    bad "port $p is in use by another program; stop it before make up";;
    esac
  fi
done

echo
[ $fix -eq 0 ] && echo "READY: run make models, then make up" || echo "NOT READY: fix the lines marked FIX, then run make check again"
exit $fix
