#!/bin/bash
# make logins: where to sign in to the lab's web UIs. Passwords print only with SHOW=1, so the default output
# is safe to show while screen sharing. Every value comes from .env, which make up created with fresh random secrets
# for this clone; .env is git-ignored and readable only by you.
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "No .env yet: run make up first. It creates fresh random secrets for this clone."; exit 1; }
v() { sed -n "s/^$1=//p" .env | sed 's/^"//; s/"$//'; }
pw() { if [ "${SHOW:-}" = 1 ]; then v "$1"; else echo "$1 in .env (make logins SHOW=1 prints it)"; fi; }
echo "LiteLLM Admin UI   http://127.0.0.1:4000/ui   user admin"
echo "                   password: $(pw LITELLM_MASTER_KEY)"
echo "                   This password is the master key: it bypasses every team budget and grant. Keep it to yourself."
if [ -f .lite ]; then
  echo "Langfuse           not running in light mode (plain make up starts it)"
else
  echo "Langfuse           http://127.0.0.1:3000      user $(v LANGFUSE_INIT_USER_EMAIL)"
  echo "                   password: $(pw LANGFUSE_INIT_USER_PASSWORD)"
fi
echo "Open WebUI         http://127.0.0.1:3001      user dev@roic.example (optional: after make webui)"
echo "                   password: $(pw OPENWEBUI_ADMIN_PASSWORD)"
[ "${SHOW:-}" = 1 ] && echo "Clear the terminal before you share your screen." || true
