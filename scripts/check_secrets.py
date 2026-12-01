#!/usr/bin/env python3
"""Fail if the .env secret values (ESPN_S2, SWID) appear in any tracked or not-ignored file.

Prints file names only, never the values.
Usage: .venv/bin/python scripts/check_secrets.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))

from hof.config import ROOT, load_config  # noqa: E402


def main() -> int:
    config = load_config()
    secrets = config.secrets()
    if not secrets:
        print("no secrets configured in .env; nothing to check")
        return 0
    needles = set()
    for s in secrets:
        needles |= {s, quote(s, safe=""), quote(s), s.strip("{}")}
    files = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.splitlines()
    hits = []
    for name in files:
        path = ROOT / name
        if not path.is_file():
            continue
        text = path.read_bytes().decode("utf-8", errors="ignore")
        if any(n and n in text for n in needles):
            hits.append(name)
    for name in hits:
        print("secret value found in: %s" % name)
    print("checked %d files, %d with secrets" % (len(files), len(hits)))
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
