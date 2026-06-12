from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


class FileType(Enum):
    CODE = "code"
    CONFIG = "config"
    DOC = "doc"
    BUILD = "build"
    OTHER = "other"


class NamingStyle(Enum):
    SNAKE = "snake_case"
    CAMEL = "camelCase"
    PASCAL = "PascalCase"
    KEBAB = "kebab-case"
    UPPER_SNAKE = "UPPER_SNAKE"
    UNKNOWN = "unknown"


CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".h", ".hpp",
    ".cs", ".go", ".rs", ".rb", ".php", ".swift", ".kt", ".scala", ".r",
    ".m", ".mm", ".lua", ".pl", ".sh", ".bash", ".zsh", ".fish", ".ps1",
    ".vue", ".svelte", ".dart", ".ex", ".exs", ".erl", ".hs", ".ml", ".fs",
    ".clj", ".lisp", ".el", ".vim", ".sql",
}

CONFIG_EXTENSIONS = {
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".env",
    ".xml", ".properties", ".rc", ".editorconfig", ".prettierrc",
    ".eslintrc", ".babelrc", ".npmrc",
}

CONFIG_FILENAMES = {
    "Makefile", "Dockerfile", "Vagrantfile", "Gemfile", "Rakefile",
    "Procfile", "Cargo.toml", "go.mod", "go.sum", "package.json",
    "tsconfig.json", "pyproject.toml", "setup.py", "setup.cfg",
    "requirements.txt", "Pipfile", "Pipfile.lock", ".gitignore",
    ".gitattributes", ".dockerignore", ".env", ".env.local",
    ".env.production", ".env.development",
}

DOC_EXTENSIONS = {".md", ".rst", ".txt", ".adoc", ".tex", ".pdf", ".docx"}

BUILD_EXTENSIONS = {".lock", ".map", ".pyc", ".pyo", ".class", ".o", ".so", ".dll", ".exe"}

SKIP_DIRS = {
    ".git", ".svn", ".hg", "node_modules", "__pycache__", ".tox",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", "dist", "build",
    ".next", ".nuxt", ".cache", ".gradle", "target", "bin", "obj",
    ".venv", "venv", "env", ".idea", ".vscode",
}


def classify_file(filepath: Path) -> FileType:
    ext = filepath.suffix.lower()
    name = filepath.name
    if ext in CODE_EXTENSIONS:
        return FileType.CODE
    if ext in CONFIG_EXTENSIONS or name in CONFIG_FILENAMES:
        return FileType.CONFIG
    if ext in DOC_EXTENSIONS:
        return FileType.DOC
    if ext in BUILD_EXTENSIONS:
        return FileType.BUILD
    return FileType.OTHER


def detect_naming_style(stem: str) -> NamingStyle:
    if not stem or stem.startswith("."):
        return NamingStyle.UNKNOWN
    if re.match(r'^[A-Z][a-zA-Z0-9]*$', stem):
        return NamingStyle.PASCAL
    if re.match(r'^[a-z][a-zA-Z0-9]*$', stem):
        if any(c.isupper() for c in stem):
            return NamingStyle.CAMEL
        return NamingStyle.SNAKE
    if re.match(r'^[A-Z][A-Z0-9_]*$', stem) and '_' in stem:
        return NamingStyle.UPPER_SNAKE
    if re.match(r'^[a-z][a-z0-9_]*$', stem) and '_' in stem:
        return NamingStyle.SNAKE
    if re.match(r'^[a-z][a-z0-9\-]*$', stem) and '-' in stem:
        return NamingStyle.KEBAB
    return NamingStyle.UNKNOWN


@dataclass
class FileInfo:
    path: Path
    rel_path: str
    file_type: FileType
    naming_style: NamingStyle
    depth: int
    size: int


@dataclass
class SubfolderInfo:
    rel_path: str
    depth: int
    file_count: int
    code_count: int
    config_count: int
    naming_styles: dict[NamingStyle, int] = field(default_factory=dict)


@dataclass
class ScanResult:
    root: Path
    total_files: int = 0
    code_files: int = 0
    config_files: int = 0
    doc_files: int = 0
    build_files: int = 0
    other_files: int = 0
    max_depth: int = 0
    avg_depth: float = 0.0
    naming_style_distribution: dict[NamingStyle, int] = field(default_factory=dict)
    files: list[FileInfo] = field(default_factory=list)
    subfolders: list[SubfolderInfo] = field(default_factory=list)
    naming_inconsistencies: list[dict] = field(default_factory=list)
    deep_folders: list[SubfolderInfo] = field(default_factory=list)
    zombie_files: list[str] = field(default_factory=list)


def scan_directory(root: Path, max_depth_limit: Optional[int] = None) -> ScanResult:
    root = root.resolve()
    result = ScanResult(root=root)

    subfolder_map: dict[str, SubfolderInfo] = {}

    for dirpath, dirnames, filenames in os.walk(root):
        dirpath_path = Path(dirpath)
        rel_dir = dirpath_path.relative_to(root)
        depth = len(rel_dir.parts) if str(rel_dir) != "." else 0

        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]

        if max_depth_limit is not None and depth > max_depth_limit:
            dirnames.clear()
            continue

        dir_key = str(rel_dir)
        if dir_key not in subfolder_map:
            subfolder_map[dir_key] = SubfolderInfo(
                rel_path=dir_key,
                depth=depth,
                file_count=0,
                code_count=0,
                config_count=0,
            )
        current_sf = subfolder_map[dir_key]

        for fname in filenames:
            fpath = dirpath_path / fname
            try:
                size = fpath.stat().st_size
            except OSError:
                size = 0

            file_type = classify_file(fpath)
            stem = fpath.stem
            naming = detect_naming_style(stem)
            rel_file = str(fpath.relative_to(root))

            fi = FileInfo(
                path=fpath,
                rel_path=rel_file,
                file_type=file_type,
                naming_style=naming,
                depth=depth,
                size=size,
            )
            result.files.append(fi)

            result.total_files += 1
            if file_type == FileType.CODE:
                result.code_files += 1
                current_sf.code_count += 1
            elif file_type == FileType.CONFIG:
                result.config_files += 1
                current_sf.config_count += 1
            elif file_type == FileType.DOC:
                result.doc_files += 1
            elif file_type == FileType.BUILD:
                result.build_files += 1
            else:
                result.other_files += 1

            current_sf.file_count += 1
            result.naming_style_distribution[naming] = (
                result.naming_style_distribution.get(naming, 0) + 1
            )
            current_sf.naming_styles[naming] = current_sf.naming_styles.get(naming, 0) + 1

    if result.files:
        depths = [f.depth for f in result.files]
        result.max_depth = max(depths)
        result.avg_depth = sum(depths) / len(depths)

    result.subfolders = list(subfolder_map.values())

    _detect_naming_inconsistencies(result)
    _detect_deep_folders(result)

    return result


def _detect_naming_inconsistencies(result: ScanResult) -> None:
    meaningful_styles = {
        k: v for k, v in result.naming_style_distribution.items()
        if k not in (NamingStyle.UNKNOWN,) and v > 0
    }
    if len(meaningful_styles) <= 1:
        return

    dominant = max(meaningful_styles, key=lambda k: meaningful_styles[k])
    minor_styles = {k: v for k, v in meaningful_styles.items() if k != dominant}

    for sf in result.subfolders:
        sf_styles = {
            k: v for k, v in sf.naming_styles.items()
            if k not in (NamingStyle.UNKNOWN,) and v > 0
        }
        for style in minor_styles:
            if style in sf_styles:
                offending = [
                    f.rel_path for f in result.files
                    if f.naming_style == style
                    and f.rel_path.startswith(sf.rel_path if sf.rel_path != "." else "")
                ]
                if offending:
                    result.naming_inconsistencies.append({
                        "subfolder": sf.rel_path,
                        "style": style.value,
                        "dominant_style": dominant.value,
                        "files": offending[:10],
                        "count": len(offending),
                    })


def _detect_deep_folders(result: ScanResult, threshold: int = 5) -> None:
    for sf in result.subfolders:
        if sf.depth >= threshold:
            result.deep_folders.append(sf)
