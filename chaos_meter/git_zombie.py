from __future__ import annotations

import subprocess
from pathlib import Path

from .scanner import ScanResult


def detect_zombie_files(result: ScanResult) -> list[str]:
    root = result.root
    git_dir = root / ".git"
    if not git_dir.exists():
        return []

    try:
        tracked = _get_tracked_files(root)
    except (subprocess.SubprocessError, FileNotFoundError, OSError):
        return []

    scanned = {f.rel_path for f in result.files}
    zombies = sorted(scanned - tracked)
    result.zombie_files = zombies
    return zombies


def _get_tracked_files(root: Path) -> set[str]:
    try:
        proc = subprocess.run(
            ["git", "ls-files"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0:
            return set()
        return set(proc.stdout.splitlines())
    except (subprocess.SubprocessError, FileNotFoundError, OSError):
        return set()
