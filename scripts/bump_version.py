#!/usr/bin/env python3
"""Prepare a release: bump the version and date the changelog.

    python scripts/bump_version.py 1.1.0
    git commit -am "Release 1.1.0" && git tag -a v1.1.0 -m "Seedshelf 1.1.0"
    git push origin main --follow-tags

The tag push runs .github/workflows/release.yml, which checks that the tag,
seedshelf.__version__ and CHANGELOG.md agree before publishing anything.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = ROOT / "seedshelf" / "__init__.py"
CHANGELOG = ROOT / "CHANGELOG.md"
REPO_URL = "https://github.com/lobojoel2003/Seedshelf"
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def current_version() -> str:
    match = re.search(r'__version__ = "(.+?)"', VERSION_FILE.read_text(encoding="utf-8"))
    if not match:
        sys.exit("Could not find __version__ in seedshelf/__init__.py")
    return match.group(1)


def bump(new: str, today: dt.date) -> None:
    old = current_version()
    if not SEMVER.match(new):
        sys.exit(f"{new} is not a MAJOR.MINOR.PATCH version")
    if tuple(map(int, new.split("."))) <= tuple(map(int, old.split("."))):
        sys.exit(f"{new} must be greater than the current version {old}")

    text = CHANGELOG.read_text(encoding="utf-8")
    if "## [Unreleased]" not in text:
        sys.exit("CHANGELOG.md needs an '## [Unreleased]' section")
    text = text.replace("## [Unreleased]", f"## [Unreleased]\n\n## [{new}] - {today.isoformat()}", 1)
    text = re.sub(
        r"^\[Unreleased\]: .*$",
        f"[Unreleased]: {REPO_URL}/compare/v{new}...HEAD\n[{new}]: {REPO_URL}/compare/v{old}...v{new}",
        text,
        count=1,
        flags=re.M,
    )
    CHANGELOG.write_text(text, encoding="utf-8")
    VERSION_FILE.write_text(
        VERSION_FILE.read_text(encoding="utf-8").replace(f'"{old}"', f'"{new}"'), encoding="utf-8"
    )
    print(f"Bumped {old} -> {new}. Review CHANGELOG.md, then commit and tag v{new}.")


def main() -> None:
    formatter = argparse.RawDescriptionHelpFormatter
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=formatter)
    parser.add_argument("version", help="New version, e.g. 1.1.0")
    args = parser.parse_args()
    bump(args.version, dt.date.today())


if __name__ == "__main__":
    main()
