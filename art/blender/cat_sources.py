"""Room-source SHA-256 verification and render provenance helpers (no Blender dependency)."""

from __future__ import annotations

import hashlib
import hmac
import subprocess
from pathlib import Path
from typing import Final

#: Repository root above ``art/blender/cat_sources.py``.
REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]

#: Default manifest pinning every public room source file.
DEFAULT_SOURCES_FILE: Final[Path] = REPO_ROOT / "assets" / "room-sources" / "sources.sha256"

_HEX_DIGITS: Final[str] = "0123456789abcdef"


def _require_hex_digest(value: str, expected_len: int, label: str) -> str:
    """Refuse anything other than a lowercase hexadecimal digest of ``expected_len``."""
    if len(value) != expected_len or value.strip(_HEX_DIGITS):
        raise RuntimeError(f"{label} {value!r} is not a {expected_len}-char lowercase hex digest")
    return value


def parse_sources_manifest(sources_file: Path = DEFAULT_SOURCES_FILE) -> dict[str, str]:
    """Parse ``sources.sha256`` into ``{repo-relative posix path: lowercase sha256}``."""
    if not sources_file.is_file():
        raise RuntimeError(f"room sources manifest is missing: {sources_file}")
    entries: dict[str, str] = {}
    lines = sources_file.read_text(encoding="utf-8").splitlines()
    if not lines:
        raise RuntimeError(f"room sources manifest is empty: {sources_file}")
    for line_no, line in enumerate(lines, start=1):
        digest, sep, relpath = line.partition("  ")
        if sep != "  " or not relpath:
            raise RuntimeError(f"{sources_file}:{line_no}: expected '<sha256>  <path>'")
        _require_hex_digest(digest, 64, f"{sources_file}:{line_no}")
        candidate = Path(relpath)
        if candidate.is_absolute() or ".." in candidate.parts:
            raise RuntimeError(f"{sources_file}:{line_no}: illegal path {relpath!r}")
        normalized = candidate.as_posix()
        if normalized in entries:
            raise RuntimeError(f"{sources_file}:{line_no}: duplicate path {normalized!r}")
        entries[normalized] = digest
    return entries


def verify_room_source(
    path: Path,
    repo_root: Path | None = None,
    sources_file: Path | None = None,
) -> str:
    """Verify ``path`` against ``sources.sha256`` before loading it, returning its SHA-256."""
    root = (REPO_ROOT if repo_root is None else repo_root).resolve()
    manifest_path = (
        root / "assets" / "room-sources" / "sources.sha256"
        if sources_file is None
        else sources_file
    ).resolve()
    entries = parse_sources_manifest(manifest_path)
    target = path.resolve()
    if not target.is_relative_to(root):
        raise RuntimeError(f"room source {path} lies outside repository root {root}")
    rel = target.relative_to(root).as_posix()
    if rel not in entries:
        raise RuntimeError(f"room source {rel!r} is not pinned in {manifest_path}")
    if not target.is_file():
        raise RuntimeError(f"room source {rel!r} is missing")
    actual = hashlib.sha256(target.read_bytes()).hexdigest()
    expected = entries[rel]
    if not hmac.compare_digest(actual, expected):
        raise RuntimeError(f"room source {rel!r} has sha256 {actual}, not {expected}")
    return actual


def sources_manifest_sha256(sources_file: Path = DEFAULT_SOURCES_FILE) -> str:
    """Return the lowercase SHA-256 digest of ``sources.sha256``."""
    if not sources_file.is_file():
        raise RuntimeError(f"room sources manifest is missing: {sources_file}")
    return hashlib.sha256(sources_file.read_bytes()).hexdigest()


#: Paths that must match ``HEAD`` cleanly before recording render provenance.
CLEAN_PROVENANCE_PATHS: Final[tuple[str, ...]] = ("art/blender", "assets")


def git_dirty_paths(
    repo_root: Path = REPO_ROOT,
    paths: tuple[str, ...] = CLEAN_PROVENANCE_PATHS,
) -> tuple[str, ...]:
    """Return any modified, staged, deleted, or untracked paths under ``paths``."""
    done = subprocess.run(
        [
            "git",
            "-C",
            str(repo_root),
            "status",
            "--porcelain=v1",
            "--untracked-files=all",
            "--",
            *paths,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise RuntimeError(f"git status failed in {repo_root}: {done.stderr.strip()}")
    dirty: list[str] = []
    for line in done.stdout.splitlines():
        if len(line) > 3:
            dirty.append(line[3:])
    return tuple(sorted(dirty))


def git_commit_sha(repo_root: Path = REPO_ROOT) -> str:
    """Return the 40-hex HEAD commit SHA of ``repo_root``."""
    done = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise RuntimeError(f"git rev-parse HEAD failed in {repo_root}: {done.stderr.strip()}")
    return _require_hex_digest(done.stdout.strip(), 40, "git HEAD")


def render_provenance(
    sculpt_sha256: str,
    tones_sha256: str,
    repo_root: Path = REPO_ROOT,
    sources_file: Path | None = None,
) -> dict[str, str]:
    """Build the provenance fields recorded in ``render.json``.

    Refuses when ``art/blender`` or ``assets`` has uncommitted or untracked changes so
    ``render.json`` never names a commit that did not make the picture.
    """
    dirty = git_dirty_paths(repo_root)
    if dirty:
        joined = ", ".join(dirty)
        raise RuntimeError(
            f"refusing render provenance on dirty tree in {repo_root}: "
            f"uncommitted or untracked path(s) under art/blender or assets: {joined}"
        )
    manifest_path = (
        repo_root / "assets" / "room-sources" / "sources.sha256"
        if sources_file is None
        else sources_file
    )
    return {
        "commit": git_commit_sha(repo_root),
        "sculpt_sha256": _require_hex_digest(sculpt_sha256, 64, "sculpt_sha256"),
        "tones_sha256": _require_hex_digest(tones_sha256, 64, "tones_sha256"),
        "sources_sha256": sources_manifest_sha256(manifest_path),
    }
