from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Optional

from .scanner import NamingStyle, ScanResult
from .scorer import ScoreBreakdown


SNAPSHOT_DIR = Path(".chaos-meter")


def _serialize_result(result: ScanResult, score: ScoreBreakdown) -> dict:
    def _convert_naming(obj):
        if isinstance(obj, dict):
            return {k.value if isinstance(k, NamingStyle) else k: v for k, v in obj.items()}
        if isinstance(obj, NamingStyle):
            return obj.value
        return obj

    return {
        "timestamp": datetime.now().isoformat(),
        "root": str(result.root),
        "total_files": result.total_files,
        "code_files": result.code_files,
        "config_files": result.config_files,
        "doc_files": result.doc_files,
        "build_files": result.build_files,
        "other_files": result.other_files,
        "max_depth": result.max_depth,
        "avg_depth": round(result.avg_depth, 2),
        "naming_style_distribution": _convert_naming(result.naming_style_distribution),
        "naming_inconsistencies": result.naming_inconsistencies,
        "deep_folders": [
            {"rel_path": sf.rel_path, "depth": sf.depth, "file_count": sf.file_count}
            for sf in result.deep_folders
        ],
        "zombie_files": result.zombie_files,
        "zombie_count": len(result.zombie_files),
        "score": asdict(score),
    }


def save_snapshot(result: ScanResult, score: ScoreBreakdown, snapshot_dir: Optional[Path] = None) -> Path:
    target_dir = snapshot_dir or (result.root / SNAPSHOT_DIR)
    target_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"snapshot_{ts}.json"
    filepath = target_dir / filename

    data = _serialize_result(result, score)
    filepath.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    latest = target_dir / "latest.json"
    latest.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    return filepath


def compare_with_latest(result: ScanResult, score: ScoreBreakdown, snapshot_dir: Optional[Path] = None) -> Optional[dict]:
    target_dir = snapshot_dir or (result.root / SNAPSHOT_DIR)
    latest_path = target_dir / "latest.json"

    if not latest_path.exists():
        return None

    try:
        previous = json.loads(latest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None

    current = _serialize_result(result, score)

    prev_score = previous.get("score", {}).get("total", 0)
    curr_score = current["score"]["total"]

    prev_naming = set(previous.get("naming_style_distribution", {}).keys())
    curr_naming = set(current.get("naming_style_distribution", {}).keys())

    prev_zombies = set(previous.get("zombie_files", []))
    curr_zombies = set(current.get("zombie_files", []))

    return {
        "chaos_index_delta": curr_score - prev_score,
        "total_files_delta": current["total_files"] - previous.get("total_files", 0),
        "code_files_delta": current["code_files"] - previous.get("code_files", 0),
        "config_files_delta": current["config_files"] - previous.get("config_files", 0),
        "zombie_delta": len(curr_zombies) - len(prev_zombies),
        "max_depth_delta": current["max_depth"] - previous.get("max_depth", 0),
        "naming_styles_added": sorted(curr_naming - prev_naming),
        "naming_styles_removed": sorted(prev_naming - curr_naming),
        "new_zombie_files": sorted(curr_zombies - prev_zombies),
        "resolved_zombie_files": sorted(prev_zombies - curr_zombies),
        "previous_timestamp": previous.get("timestamp", "unknown"),
        "current_timestamp": current["timestamp"],
        "previous_chaos_index": prev_score,
        "current_chaos_index": curr_score,
    }
