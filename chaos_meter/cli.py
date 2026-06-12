from __future__ import annotations

import os
import sys
from pathlib import Path

import click
from rich.console import Console

from .git_zombie import detect_zombie_files
from .reporter import render_report
from .scanner import scan_directory
from .scorer import compute_chaos_index
from .snapshot import compare_with_latest, save_snapshot as _save_snapshot

if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass


@click.command()
@click.argument("directory", type=click.Path(exists=True, file_okay=False), default=".")
@click.option("--threshold", "-t", type=int, default=50, help="CI failure threshold (0-100). Exit with code 1 if chaos index exceeds this.")
@click.option("--ci", is_flag=True, default=False, help="CI mode: exit with non-zero code if chaos index exceeds threshold.")
@click.option("--save-snapshot", is_flag=True, default=False, help="Save scan result as a snapshot for future comparison.")
@click.option("--diff", is_flag=True, default=False, help="Compare with the latest snapshot and show trend.")
@click.option("--max-depth", type=int, default=None, help="Maximum directory depth to scan.")
@click.option("--no-zombie", is_flag=True, default=False, help="Skip zombie file detection (faster).")
@click.option("--json-output", is_flag=True, default=False, help="Output results as JSON (for programmatic use).")
def main(
    directory: str,
    threshold: int,
    ci: bool,
    save_snapshot: bool,
    diff: bool,
    max_depth: int | None,
    no_zombie: bool,
    json_output: bool,
) -> None:
    root = Path(directory).resolve()
    console = Console()

    console.print(f"\n[bold]Scanning:[/] {root}\n")

    result = scan_directory(root, max_depth_limit=max_depth)

    if not no_zombie:
        detect_zombie_files(result)

    score = compute_chaos_index(result)

    snapshot_diff = None
    if diff:
        snapshot_diff = compare_with_latest(result, score)

    if json_output:
        import json
        from .snapshot import _serialize_result
        data = _serialize_result(result, score)
        if snapshot_diff:
            data["diff"] = snapshot_diff
        console.print_json(json.dumps(data, ensure_ascii=False))
    else:
        render_report(console, result, score, diff=snapshot_diff)

    if save_snapshot:
        path = _save_snapshot(result, score)
        console.print(f"[dim]Snapshot saved to: {path}[/]")

    if ci and score.total > threshold:
        console.print(f"\n[bold red][X] CI FAILED:[/] Chaos index {score.total} exceeds threshold {threshold}")
        sys.exit(1)
    elif ci:
        console.print(f"\n[bold green][+] CI PASSED:[/] Chaos index {score.total} is within threshold {threshold}")

    sys.exit(0)


if __name__ == "__main__":
    main()
