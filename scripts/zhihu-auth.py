#!/usr/bin/env python3
"""Import Zhihu cookies from macOS clipboard without displaying secret values."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / ".venv" / "bin" / "zhihu"
if not CLI.exists():
    raise SystemExit("Zhihu CLI is missing. Run ./scripts/setup first.")
if subprocess.run(["/usr/bin/which", "pbpaste"], capture_output=True).returncode:
    raise SystemExit("macOS pbpaste is unavailable; this helper requires macOS.")

os.environ.setdefault("ZHIHU_CLI_HOME", str(ROOT / "data" / "zhihu-cli"))
home = Path(os.environ["ZHIHU_CLI_HOME"])
home.mkdir(parents=True, exist_ok=True)
os.chmod(home, 0o700)

print("1. In DevTools, copy the complete Cookie request-header VALUE (not the word Cookie:).")
print("2. Return here and press Enter. The value is read from the clipboard and never displayed.")
try:
    input("Ready? Press Enter to import clipboard (Ctrl+C to cancel): ")
except KeyboardInterrupt:
    raise SystemExit("\nCancelled; no credentials were changed.")

result = subprocess.run(["pbpaste"], capture_output=True, text=True, check=True)
raw = result.stdout.strip()
if not raw:
    raise SystemExit("Clipboard is empty. Copy the Cookie value first; nothing was saved.")
if "\n" in raw or "\r" in raw:
    raise SystemExit("Clipboard must contain one Cookie header value. Nothing was saved.")

# Reuse the upstream Zhihu Toolkit parser and secure credential store.
from zhihu_cli.commands.auth import _parse_pasted_headers
from zhihu_cli.content.handlers.cache_manager import cache_manager

headers = _parse_pasted_headers(raw)
cookie = headers.get("Cookie", "")
names = {part.split("=", 1)[0].strip() for part in cookie.split(";") if "=" in part}
if not cookie or "z_c0" not in names:
    raise SystemExit("Clipboard does not look like a complete Zhihu Cookie (z_c0 missing). Nothing was saved.")

cache_manager.save_headers(headers)
os.chmod(cache_manager.cache_dir, 0o700)
os.chmod(cache_manager.profiles_dir, 0o700)
for path in [cache_manager.header_file, *cache_manager.profiles_dir.glob("*.json")]:
    if path.exists():
        os.chmod(path, 0o600)
if cache_manager.active_profile_file.exists():
    os.chmod(cache_manager.active_profile_file, 0o600)

print(f"Saved Zhihu credentials securely ({len(names)} cookies; values not displayed).")
print("Checking local profile status...")
status = subprocess.run([str(CLI), "auth", "status"], cwd=ROOT, env=os.environ.copy(),
                        text=True, capture_output=True)
print(status.stdout.strip() or status.stderr.strip())
raise SystemExit(status.returncode)
