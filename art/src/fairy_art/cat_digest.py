"""Single-owner SHA-256 digest over every Blender module imported by the cat studio.

Pure Python 3.11+ standard library with zero third-party or Blender dependencies so
both ``fairy_art.cat_manifest`` (Python 3.14) and Blender's embedded Python 3.11
(``art/blender/cat_sources.py``) compute the exact same digest.
"""

from __future__ import annotations

import ast
import hashlib
from collections import deque
from pathlib import Path
from typing import Final

#: Declared cat Blender entrypoint scripts that must each define top-level ``main``.
CAT_ENTRYPOINTS: Final[tuple[str, ...]] = ("cat_preview.py", "cat_cloth.py", "cat_clips.py")

#: Local Blender modules used exclusively by the Bear studio; excluded from cat's digest.
BEAR_ONLY_MODULES: Final[frozenset[str]] = frozenset({"bear_poses"})


def _parse_module(path: Path) -> ast.Module:
    """Parse one Python source file into an AST."""
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def module_imports(tree: ast.Module) -> set[str]:
    """Return every top-level module stem imported anywhere in ``tree``."""
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root, _, _ = alias.name.partition(".")
                imported.add(root)
        elif isinstance(node, ast.ImportFrom) and node.level in (0,) and node.module:
            root, _, _ = node.module.partition(".")
            imported.add(root)
    return imported


def _seed_entrypoints(
    studio_dir: Path,
    local_files: dict[str, Path],
    entrypoints: tuple[str, ...],
) -> tuple[set[str], deque[str]]:
    """Validate that every entrypoint exists and seed the BFS queue."""
    reached: set[str] = set()
    queue: deque[str] = deque()
    for entry in entrypoints:
        stem = Path(entry).stem
        if stem not in local_files:
            raise FileNotFoundError(f"{entry} is not present in {studio_dir}")
        if stem not in reached:
            reached.add(stem)
            queue.append(stem)
    return reached, queue


def cat_blender_files(
    studio_dir: Path,
    entrypoints: tuple[str, ...] = CAT_ENTRYPOINTS,
    bear_only: frozenset[str] = BEAR_ONLY_MODULES,
) -> tuple[Path, ...]:
    """Return every local Blender module transitively imported by ``entrypoints``.

    Walks all local ``*.py`` imports in ``studio_dir`` starting from ``entrypoints`` and
    stops only at modules listed in ``bear_only``. Any missing entrypoint or missing
    ``cat_*`` module import raises ``FileNotFoundError``.
    """
    local_files = {path.stem: path for path in sorted(studio_dir.glob("*.py"))}
    reached, queue = _seed_entrypoints(studio_dir, local_files, entrypoints)
    while queue:
        current = queue.popleft()
        tree = _parse_module(local_files[current])
        for target in sorted(module_imports(tree)):
            if target in bear_only:
                continue
            if target not in local_files:
                if target.startswith("cat_"):
                    raise FileNotFoundError(
                        f"imported module {target}.py is not present in {studio_dir}"
                    )
                continue
            if target not in reached:
                reached.add(target)
                queue.append(target)

    return tuple(local_files[stem] for stem in sorted(reached))


def cat_blender_manifest(
    studio_dir: Path,
    entrypoints: tuple[str, ...] = CAT_ENTRYPOINTS,
    bear_only: frozenset[str] = BEAR_ONLY_MODULES,
) -> tuple[tuple[str, str], ...]:
    """Return sorted ``(filename, sha256)`` pairs for every module the cat imports."""
    files = cat_blender_files(studio_dir, entrypoints=entrypoints, bear_only=bear_only)
    return tuple((path.name, hashlib.sha256(path.read_bytes()).hexdigest()) for path in files)


def cat_blender_digest(
    studio_dir: Path,
    entrypoints: tuple[str, ...] = CAT_ENTRYPOINTS,
    bear_only: frozenset[str] = BEAR_ONLY_MODULES,
) -> str:
    """Return one canonical lowercase SHA-256 over every Blender file the cat imports."""
    manifest = cat_blender_manifest(studio_dir, entrypoints=entrypoints, bear_only=bear_only)
    payload = "".join(f"{digest}  {name}\n" for name, digest in manifest).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


__all__ = [
    "BEAR_ONLY_MODULES",
    "CAT_ENTRYPOINTS",
    "cat_blender_digest",
    "cat_blender_files",
    "cat_blender_manifest",
    "module_imports",
]
