"""Find the infrastructure files in a directory.

The scanned directory is untrusted input: symlinks are not followed and large files are skipped.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from pydantic import BaseModel

from .models import Platform

MAX_BYTES = 1_000_000
IGNORED_DIRS = {".git", ".terraform", ".venv", "node_modules", "__pycache__", ".copilot"}
DOCKERFILE = re.compile(r"^(Dockerfile|Containerfile)(\..+)?$|\.Dockerfile$", re.IGNORECASE)


class SourceFile(BaseModel):
    path: str
    platform: Platform
    text: str


class Skipped(BaseModel):
    path: str
    reason: str


def platform_for(name: str) -> Platform | None:
    if name.endswith(".tf"):
        return Platform.TERRAFORM
    if name.endswith((".yaml", ".yml")):
        return Platform.KUBERNETES
    if DOCKERFILE.search(name) and not name.endswith(".dockerignore"):
        return Platform.DOCKERFILE
    return None


def discover(root: Path) -> tuple[list[SourceFile], list[Skipped]]:
    files: list[SourceFile] = []
    skipped: list[Skipped] = []
    for directory, subdirs, names in os.walk(root, followlinks=False):
        subdirs[:] = sorted(d for d in subdirs if d not in IGNORED_DIRS)
        for name in sorted(names):
            platform = platform_for(name)
            if platform is None:
                continue
            full = Path(directory) / name
            rel = full.relative_to(root).as_posix()
            if full.is_symlink():
                skipped.append(Skipped(path=rel, reason="symlink"))
            elif full.stat().st_size > MAX_BYTES:
                skipped.append(Skipped(path=rel, reason="larger than 1 MB"))
            else:
                try:
                    text = full.read_bytes().decode("utf-8")
                except UnicodeDecodeError:
                    skipped.append(Skipped(path=rel, reason="not UTF-8"))
                    continue
                files.append(SourceFile(path=rel, platform=platform, text=text))
    return files, skipped
