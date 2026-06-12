from __future__ import annotations

from dataclasses import dataclass

from .scanner import FileType, NamingStyle, ScanResult


@dataclass
class ScoreBreakdown:
    naming_score: float = 0.0
    depth_score: float = 0.0
    config_ratio_score: float = 0.0
    zombie_score: float = 0.0
    structure_score: float = 0.0
    total: int = 0


def compute_chaos_index(result: ScanResult) -> ScoreBreakdown:
    bd = ScoreBreakdown()
    penalties: list[float] = []

    naming_penalty = _naming_penalty(result)
    bd.naming_score = naming_penalty
    penalties.append(naming_penalty * 0.25)

    depth_penalty = _depth_penalty(result)
    bd.depth_score = depth_penalty
    penalties.append(depth_penalty * 0.20)

    config_penalty = _config_ratio_penalty(result)
    bd.config_ratio_score = config_penalty
    penalties.append(config_penalty * 0.15)

    zombie_penalty = _zombie_penalty(result)
    bd.zombie_score = zombie_penalty
    penalties.append(zombie_penalty * 0.25)

    structure_penalty = _structure_penalty(result)
    bd.structure_score = structure_penalty
    penalties.append(structure_penalty * 0.15)

    raw = sum(penalties)
    bd.total = min(100, max(0, int(round(raw))))
    return bd


def _naming_penalty(result: ScanResult) -> float:
    meaningful = {
        k: v for k, v in result.naming_style_distribution.items()
        if k != NamingStyle.UNKNOWN and v > 0
    }
    if len(meaningful) <= 1:
        return 0.0

    total_named = sum(meaningful.values())
    if total_named == 0:
        return 0.0

    dominant_count = max(meaningful.values())
    consistency_ratio = dominant_count / total_named

    num_minor_styles = len(meaningful) - 1
    style_spread_penalty = min(num_minor_styles * 8, 30)

    inconsistency_penalty = (1.0 - consistency_ratio) * 70

    return min(inconsistency_penalty + style_spread_penalty, 100.0)


def _depth_penalty(result: ScanResult) -> float:
    if result.total_files == 0:
        return 0.0

    penalty = 0.0
    if result.max_depth > 6:
        penalty += (result.max_depth - 6) * 12
    if result.avg_depth > 3.5:
        penalty += (result.avg_depth - 3.5) * 10

    deep_count = len(result.deep_folders)
    penalty += deep_count * 8

    return min(penalty, 100.0)


def _config_ratio_penalty(result: ScanResult) -> float:
    if result.total_files == 0:
        return 0.0

    config_ratio = result.config_files / result.total_files
    code_ratio = result.code_files / result.total_files

    penalty = 0.0
    if config_ratio > 0.3:
        penalty += (config_ratio - 0.3) * 200

    if code_ratio < 0.3 and result.total_files > 10:
        penalty += (0.3 - code_ratio) * 100

    build_ratio = result.build_files / result.total_files
    if build_ratio > 0.1:
        penalty += build_ratio * 80

    return min(penalty, 100.0)


def _zombie_penalty(result: ScanResult) -> float:
    zombie_count = len(result.zombie_files)
    if zombie_count == 0:
        return 0.0

    if result.total_files == 0:
        return 0.0

    zombie_ratio = zombie_count / result.total_files
    penalty = min(zombie_ratio * 300, 60)
    penalty += min(zombie_count * 3, 40)

    return min(penalty, 100.0)


def _structure_penalty(result: ScanResult) -> float:
    if not result.subfolders:
        return 0.0

    penalty = 0.0
    file_counts = [sf.file_count for sf in result.subfolders if sf.file_count > 0]

    if file_counts:
        avg = sum(file_counts) / len(file_counts)
        if avg < 2 and len(result.subfolders) > 5:
            over_fragmented = sum(1 for c in file_counts if c <= 2)
            penalty += over_fragmented * 5

    empty_subfolders = sum(1 for sf in result.subfolders if sf.file_count == 0)
    penalty += empty_subfolders * 3

    return min(penalty, 100.0)
