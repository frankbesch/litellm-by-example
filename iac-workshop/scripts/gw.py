"""Admin helper for host-side scripts: talks to the gateway with the master key from .env. Never prints keys."""

import sys
import json
import pathlib
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = {}
if not (ROOT / ".env").is_file():
    sys.exit("No .env yet: run make up first (it creates the lab's secrets), then try again.")
for line in (ROOT / ".env").read_text().splitlines():
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        ENV[k] = v.strip().strip('"')
GW = "http://127.0.0.1:4000"
MK = ENV["LITELLM_MASTER_KEY"]


def call(path, body=None, method=None, key=None, timeout=60):
    """Returns parsed JSON. Raises urllib.error.HTTPError on 4xx/5xx."""
    req = urllib.request.Request(
        GW + path,
        data=json.dumps(body).encode() if body is not None else None,
        method=method or ("POST" if body is not None else "GET"),
        headers={"Authorization": f"Bearer {key or MK}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def teams_by_alias():
    return {t["team_alias"]: t for t in call("/team/list")}


def delete_keys(aliases):
    """Delete keys by alias, one at a time. A missing alias (HTTP 404 'No keys found') is fine;
    any other failure stops the script, so an old key is never silently left alive."""
    for a in aliases:
        try:
            call("/key/delete", {"key_aliases": [a]})
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            raise RuntimeError(f"could not delete key alias {a!r}: HTTP {e.code}") from e


def key_aliases():
    out = call("/key/list?return_full_object=true&size=100")
    keys = out.get("keys", out) if isinstance(out, dict) else out
    return [k.get("key_alias") for k in keys if isinstance(k, dict) and k.get("key_alias")]


def write_env(path, pairs):
    path.write_text("".join(f"{k}={v}\n" for k, v in pairs))
    path.chmod(0o600)
