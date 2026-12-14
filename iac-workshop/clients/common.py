"""Shared helpers for workshop clients. Reads team keys from keys.env (created by `make seed`)."""
import pathlib
import warnings

warnings.filterwarnings("ignore", message=".*deprecat.*", category=Warning)  # FastMCP deprecation notices are noise on screen
GW = "http://litellm:4000"
KEYS = dict(l.split("=", 1) for l in (pathlib.Path(__file__).parent / "keys.env").read_text().splitlines() if "=" in l)
