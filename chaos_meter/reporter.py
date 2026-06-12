from __future__ import annotations

from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.columns import Columns
from rich.progress import BarColumn, Progress

from .scanner import ScanResult
from .scorer import ScoreBreakdown


def _chaos_color(score: int) -> str:
    if score <= 25:
        return "green"
    if score <= 50:
        return "yellow"
    if score <= 75:
        return "red"
    return "bold red"


def _chaos_label(score: int) -> str:
    if score <= 10:
        return "Spotless"
    if score <= 25:
        return "Tidy"
    if score <= 40:
        return "Moderate"
    if score <= 55:
        return "Messy"
    if score <= 70:
        return "Chaotic"
    if score <= 85:
        return "Disaster"
    return "Nuclear"


def render_summary(console: Console, result: ScanResult, score: ScoreBreakdown) -> None:
    color = _chaos_color(score.total)
    label = _chaos_label(score.total)

    chaos_text = Text()
    chaos_text.append("CHAOS INDEX: ", style="bold white")
    chaos_text.append(f"{score.total}", style=f"bold {color}")
    chaos_text.append(f" / 100  ", style="white")
    chaos_text.append(f"{label}", style=f"bold {color}")

    bar_filled = score.total
    bar_empty = 100 - score.total
    bar = Text()
    bar.append("#" * bar_filled, style=color)
    bar.append("-" * bar_empty, style="dim")

    console.print()
    console.print(Panel(
        Text.assemble(chaos_text, "\n\n", bar),
        title="[bold]Chaos Meter[/bold]",
        border_style=color,
        padding=(1, 2),
    ))

    table = Table(title="Score Breakdown", show_header=True, header_style="bold cyan")
    table.add_column("Dimension", style="white")
    table.add_column("Penalty", justify="right")
    table.add_column("Weight", justify="right")

    dimensions = [
        ("Naming Consistency", score.naming_score, "25%"),
        ("Directory Depth", score.depth_score, "20%"),
        ("Config Ratio", score.config_ratio_score, "15%"),
        ("Zombie Files", score.zombie_score, "25%"),
        ("Structure", score.structure_score, "15%"),
    ]

    for name, val, weight in dimensions:
        val_color = _chaos_color(int(val))
        table.add_row(name, f"[{val_color}]{val:.1f}[/]", weight)

    table.add_row(
        "[bold]TOTAL[/]", f"[bold {color}]{score.total}[/]", "[bold]100%[/]"
    )
    console.print(table)
    console.print()


def render_file_stats(console: Console, result: ScanResult) -> None:
    table = Table(title="File Statistics", show_header=True, header_style="bold cyan")
    table.add_column("Category", style="white")
    table.add_column("Count", justify="right", style="bold")
    table.add_column("Ratio", justify="right")

    total = result.total_files or 1
    rows = [
        ("Code", result.code_files, result.code_files / total),
        ("Config", result.config_files, result.config_files / total),
        ("Docs", result.doc_files, result.doc_files / total),
        ("Build Artifacts", result.build_files, result.build_files / total),
        ("Other", result.other_files, result.other_files / total),
    ]

    for name, count, ratio in rows:
        table.add_row(name, str(count), f"{ratio:.1%}")

    table.add_row("[bold]Total[/]", f"[bold]{result.total_files}[/]", "")
    console.print(table)

    console.print(f"\n  Max depth: [bold]{result.max_depth}[/]  |  Avg depth: [bold]{result.avg_depth:.1f}[/]")


def render_naming_analysis(console: Console, result: ScanResult) -> None:
    if not result.naming_style_distribution:
        return

    table = Table(title="Naming Style Distribution", show_header=True, header_style="bold cyan")
    table.add_column("Style", style="white")
    table.add_column("Count", justify="right")
    table.add_column("Ratio", justify="right")

    total_named = sum(v for k, v in result.naming_style_distribution.items() if k.value != "unknown")
    for style, count in sorted(result.naming_style_distribution.items(), key=lambda x: -x[1]):
        if style.value == "unknown":
            continue
        ratio = count / total_named if total_named else 0
        table.add_row(style.value, str(count), f"{ratio:.1%}")

    console.print(table)

    if result.naming_inconsistencies:
        console.print("\n[bold yellow]![/][bold yellow] Naming Inconsistencies:[/]")
        for inc in result.naming_inconsistencies:
            console.print(
                f"  • [dim]{inc['subfolder'] or './'}[/]: "
                f"[red]{inc['count']}[/] files use [red]{inc['style']}[/] "
                f"(dominant: [green]{inc['dominant_style']}[/])"
            )
            for f in inc["files"][:5]:
                console.print(f"      [dim]- {f}[/]")
            if inc["count"] > 5:
                console.print(f"      [dim]... and {inc['count'] - 5} more[/]")


def render_zombie_files(console: Console, result: ScanResult) -> None:
    if not result.zombie_files:
        console.print("\n[green][+] No zombie files detected[/]")
        return

    console.print(f"\n[bold red][X] Zombie Files (never committed to Git): {len(result.zombie_files)}[/]")
    for zf in result.zombie_files[:20]:
        console.print(f"  [red]• {zf}[/]")
    if len(result.zombie_files) > 20:
        console.print(f"  [dim]... and {len(result.zombie_files) - 20} more[/]")


def render_deep_folders(console: Console, result: ScanResult) -> None:
    if not result.deep_folders:
        return

    console.print(f"\n[bold yellow][D] Deep Folders (depth >= 5):[/]")
    for sf in sorted(result.deep_folders, key=lambda x: -x.depth):
        console.print(f"  [yellow]• {sf.rel_path}[/] (depth: {sf.depth}, files: {sf.file_count})")


def render_suggestions(console: Console, result: ScanResult, score: ScoreBreakdown) -> None:
    suggestions: list[str] = []

    if score.naming_score > 30:
        meaningful = {
            k: v for k, v in result.naming_style_distribution.items()
            if k.value != "unknown" and v > 0
        }
        if len(meaningful) > 1:
            dominant = max(meaningful, key=lambda k: meaningful[k])
            suggestions.append(
                f"Rename files to follow a consistent naming style. "
                f"Your dominant style is [bold green]{dominant.value}[/]. "
                f"Consider converting {sum(v for k, v in meaningful.items() if k != dominant)} "
                f"files to match."
            )

    if score.zombie_score > 20:
        suggestions.append(
            f"You have [bold red]{len(result.zombie_files)}[/] zombie files never committed to Git. "
            f"Review them: either add to version control, add to .gitignore, or delete."
        )

    if score.depth_score > 30:
        suggestions.append(
            f"Directory nesting is too deep (max: {result.max_depth}, avg: {result.avg_depth:.1f}). "
            f"Consider flattening deep subdirectories into fewer levels."
        )

    if score.config_ratio_score > 30:
        suggestions.append(
            f"Configuration files make up an unusually high ratio "
            f"({result.config_files}/{result.total_files}). "
            f"Consider consolidating configs or removing unused ones."
        )

    if score.structure_score > 20:
        empty = sum(1 for sf in result.subfolders if sf.file_count == 0)
        if empty:
            suggestions.append(f"Found {empty} empty subdirectories. Clean them up.")
        sparse = sum(1 for sf in result.subfolders if 0 < sf.file_count <= 2 and sf.depth > 0)
        if sparse > 3:
            suggestions.append(
                f"Found {sparse} subdirectories with only 1-2 files. "
                f"Consider merging sparse directories."
            )

    if not suggestions:
        console.print("\n[green][+] No major suggestions. Your project looks well-organized![/]")
        return

    console.print("\n[bold]Suggestions:[/]")
    for i, s in enumerate(suggestions, 1):
        console.print(f"  {i}. {s}")


def render_diff(console: Console, diff: dict) -> None:
    console.print("\n[bold]Snapshot Comparison[/]")
    console.print(f"  Previous: {diff['previous_timestamp']}")
    console.print(f"  Current:  {diff['current_timestamp']}")

    delta = diff["chaos_index_delta"]
    prev = diff["previous_chaos_index"]
    curr = diff["current_chaos_index"]

    if delta > 0:
        console.print(f"  Chaos index: [red]{prev} -> {curr} (+{delta})[/] [red]^ Worsened[/]")
    elif delta < 0:
        console.print(f"  Chaos index: [green]{prev} -> {curr} ({delta})[/] [green]v Improved[/]")
    else:
        console.print(f"  Chaos index: {curr} (=) - No change")

    metrics = [
        ("Files", diff["total_files_delta"]),
        ("Code files", diff["code_files_delta"]),
        ("Config files", diff["config_files_delta"]),
        ("Zombie files", diff["zombie_delta"]),
        ("Max depth", diff["max_depth_delta"]),
    ]
    for name, val in metrics:
        if val != 0:
            color = "red" if val > 0 else "green"
            sign = "+" if val > 0 else ""
            console.print(f"  {name}: [{color}]{sign}{val}[/]")

    if diff["naming_styles_added"]:
        console.print(f"  New naming styles: [red]{', '.join(diff['naming_styles_added'])}[/]")
    if diff["naming_styles_removed"]:
        console.print(f"  Removed naming styles: [green]{', '.join(diff['naming_styles_removed'])}[/]")

    if diff["new_zombie_files"]:
        console.print(f"  [red]New zombie files ({len(diff['new_zombie_files'])}):[/]")
        for f in diff["new_zombie_files"][:10]:
            console.print(f"    [red]• {f}[/]")

    if diff["resolved_zombie_files"]:
        console.print(f"  [green]Resolved zombie files ({len(diff['resolved_zombie_files'])}):[/]")
        for f in diff["resolved_zombie_files"][:10]:
            console.print(f"    [green]• {f}[/]")


def render_report(console: Console, result: ScanResult, score: ScoreBreakdown, diff: Optional[dict] = None) -> None:
    console.print()
    console.rule("[bold blue]Chaos Meter Report[/]")
    console.print()

    render_summary(console, result, score)
    render_file_stats(console, result)
    render_naming_analysis(console, result)
    render_zombie_files(console, result)
    render_deep_folders(console, result)
    render_suggestions(console, result, score)

    if diff:
        render_diff(console, diff)

    console.print()
    console.rule()
    console.print()
