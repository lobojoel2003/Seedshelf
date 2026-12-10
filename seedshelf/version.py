"""Version and build metadata.

The semantic version lives in ``seedshelf/__init__.py``. CI injects the build
number (the commit count on the default branch) and the commit SHA as
environment variables, so a running instance can always say exactly which
build it is.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from . import __version__


@dataclass(frozen=True)
class BuildInfo:
    version: str
    build: str
    commit: str

    @property
    def short_commit(self) -> str:
        return self.commit[:7]

    @property
    def full(self) -> str:
        """PEP 440 style local version, e.g. ``1.0.0+42``."""
        if self.build and self.build != "dev":
            return f"{self.version}+{self.build}"
        return f"{self.version}+dev"

    def as_dict(self) -> dict[str, str]:
        return {
            "version": self.version,
            "build": self.build,
            "commit": self.commit,
            "full": self.full,
        }


def build_info() -> BuildInfo:
    return BuildInfo(
        version=__version__,
        build=os.environ.get("SEEDSHELF_BUILD", "dev") or "dev",
        commit=os.environ.get("SEEDSHELF_COMMIT", ""),
    )
