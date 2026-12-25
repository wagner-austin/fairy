"""Room-source SHA-256 verification and render provenance helpers (no Blender dependency)."""

from __future__ import annotations

import hashlib
import hmac
import json
import subprocess
import sys
from pathlib import Path
from typing import Final

#: Repository root above ``art/blender/cat_sources.py``.
REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]

#: Default studio directory holding ``cat_*.py`` and shared Blender modules.
DEFAULT_STUDIO_DIR: Final[Path] = Path(__file__).resolve().parent

#: Default manifest pinning every public room source file.
DEFAULT_SOURCES_FILE: Final[Path] = REPO_ROOT / "assets" / "room-sources" / "sources.sha256"

#: Default committed build record pinning ``cat_code_sha256`` and reference pose hashes.
DEFAULT_BUILD_RECORD: Final[Path] = REPO_ROOT / "assets" / "cat-sources" / "build-record.json"


def _ensure_art_src() -> None:
    """Ensure ``art/src`` is importable when running inside Blender's embedded Python."""
    art_src = str(REPO_ROOT / "art" / "src")
    if art_src not in sys.path:
        sys.path.insert(0, art_src)


def cat_blender_files(studio_dir: Path = DEFAULT_STUDIO_DIR) -> tuple[Path, ...]:
    """Return every Blender module imported by the cat studio via ``fairy_art.cat_digest``."""
    _ensure_art_src()
    from fairy_art.cat_digest import cat_blender_files as _files

    return _files(studio_dir)


def cat_blender_digest(studio_dir: Path = DEFAULT_STUDIO_DIR) -> str:
    """Return the canonical cat Blender code digest via ``fairy_art.cat_digest``."""
    _ensure_art_src()
    from fairy_art.cat_digest import cat_blender_digest as _digest

    return _digest(studio_dir)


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
CLEAN_PROVENANCE_PATHS: Final[tuple[str, ...]] = (
    "art/blender",
    "art/src/fairy_art/cat_digest.py",
    "assets",
)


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


#: Synthetic commit identity written by fleet's ``stage_repository.py``.
FLEET_EXPORT_AUTHOR_NAME: Final[str] = "fleet"
FLEET_EXPORT_AUTHOR_EMAIL: Final[str] = "fleet@corvis.invalid"
FLEET_EXPORT_SUBJECT_PREFIX: Final[str] = "fleet export "


def _is_fleet_export_commit(author_name: str, author_email: str, subject: str) -> bool:
    """Return True when commit metadata matches a fleet ``stage_repository`` export commit."""
    if author_name != FLEET_EXPORT_AUTHOR_NAME or author_email != FLEET_EXPORT_AUTHOR_EMAIL:
        return False
    if not subject.startswith(FLEET_EXPORT_SUBJECT_PREFIX):
        return False
    run_id = subject.removeprefix(FLEET_EXPORT_SUBJECT_PREFIX)
    return bool(run_id) and len(run_id.split()) == 1


def _git_tree_sha(repo_root: Path, rev: str) -> str:
    """Return the 40-hex tree SHA of ``rev`` in ``repo_root``."""
    done = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", f"{rev}^{{tree}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise RuntimeError(
            f"git rev-parse {rev}^{{tree}} failed in {repo_root}: {done.stderr.strip()}"
        )
    return _require_hex_digest(done.stdout.strip(), 40, f"git {rev} tree")


def git_commit_sha(repo_root: Path = REPO_ROOT) -> str:
    """Return the 40-hex source commit SHA of ``repo_root``.

    When ``HEAD`` is a synthetic ``fleet export <run id>`` commit created by fleet staging
    (matching ``fleet <fleet@corvis.invalid>`` and identical tree to its single parent),
    unwraps it to its parent commit so render records name the pushed commit. Refuses a
    parentless synthetic stage commit rather than recording it.
    """
    done = subprocess.run(
        [
            "git",
            "-C",
            str(repo_root),
            "show",
            "-s",
            "--format=%H%x00%T%x00%P%x00%an%x00%ae%x00%s",
            "HEAD",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise RuntimeError(f"git show HEAD failed in {repo_root}: {done.stderr.strip()}")
    fields = done.stdout.removesuffix("\n").split("\x00")
    if len(fields) != 6:
        raise RuntimeError(f"unexpected git show output in {repo_root}: {done.stdout!r}")
    head_sha = _require_hex_digest(fields[0], 40, "git HEAD")
    head_tree = _require_hex_digest(fields[1], 40, "git HEAD tree")
    parents = fields[2].split()
    author_name, author_email, subject = fields[3], fields[4], fields[5]

    if not _is_fleet_export_commit(author_name, author_email, subject):
        return head_sha
    if not parents:
        raise RuntimeError(
            f"refusing parentless synthetic fleet export commit {head_sha} in {repo_root}"
        )
    if len(parents) != 1:
        return head_sha
    parent_sha = _require_hex_digest(parents[0], 40, "git HEAD parent")
    parent_tree = _git_tree_sha(repo_root, parent_sha)
    if hmac.compare_digest(head_tree, parent_tree):
        return parent_sha
    return head_sha


def read_build_record_digest(record_path: Path = DEFAULT_BUILD_RECORD) -> str:
    """Read and validate ``cat_code_sha256`` from ``build-record.json``."""
    if not record_path.is_file():
        raise RuntimeError(f"cat build record is missing: {record_path}")
    raw: object = json.loads(record_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise RuntimeError(f"cat build record is not a JSON object: {record_path}")
    value = raw.get("cat_code_sha256")
    if not isinstance(value, str):
        raise RuntimeError(f"cat build record {record_path} is missing string 'cat_code_sha256'")
    return _require_hex_digest(value, 64, "cat_code_sha256")


def require_matching_cat_digest(
    studio_dir: Path = DEFAULT_STUDIO_DIR,
    record_path: Path = DEFAULT_BUILD_RECORD,
) -> str:
    """Refuse if the live cat Blender code digest disagrees with ``build-record.json``."""
    expected = read_build_record_digest(record_path)
    actual = cat_blender_digest(studio_dir)
    if not hmac.compare_digest(actual, expected):
        raise RuntimeError(
            f"cat_code_sha256 mismatch: live studio digest {actual} != {record_path} {expected}"
        )
    return actual


def render_provenance(
    sculpt_sha256: str,
    tones_sha256: str,
    repo_root: Path = REPO_ROOT,
    sources_file: Path | None = None,
    studio_dir: Path | None = None,
) -> dict[str, str]:
    """Build the provenance fields recorded in ``render.json``, ``build.json``, and clip records.

    Refuses when ``art/blender``, ``art/src/fairy_art/cat_digest.py``, or ``assets`` has
    uncommitted or untracked changes so records never name a commit that did not make the picture.
    """
    dirty = git_dirty_paths(repo_root)
    if dirty:
        joined = ", ".join(dirty)
        raise RuntimeError(
            f"refusing render provenance on dirty tree in {repo_root}: "
            f"uncommitted or untracked path(s) under art/blender, cat_digest.py, or assets: "
            f"{joined}"
        )
    manifest_path = (
        repo_root / "assets" / "room-sources" / "sources.sha256"
        if sources_file is None
        else sources_file
    )
    blender_dir = repo_root / "art" / "blender" if studio_dir is None else studio_dir
    return {
        "commit": git_commit_sha(repo_root),
        "sculpt_sha256": _require_hex_digest(sculpt_sha256, 64, "sculpt_sha256"),
        "tones_sha256": _require_hex_digest(tones_sha256, 64, "tones_sha256"),
        "sources_sha256": sources_manifest_sha256(manifest_path),
        "cat_code_sha256": cat_blender_digest(blender_dir),
    }


__all__ = [
    "CLEAN_PROVENANCE_PATHS",
    "DEFAULT_BUILD_RECORD",
    "DEFAULT_SOURCES_FILE",
    "DEFAULT_STUDIO_DIR",
    "FLEET_EXPORT_AUTHOR_EMAIL",
    "FLEET_EXPORT_AUTHOR_NAME",
    "FLEET_EXPORT_SUBJECT_PREFIX",
    "REPO_ROOT",
    "cat_blender_digest",
    "cat_blender_files",
    "git_commit_sha",
    "git_dirty_paths",
    "parse_sources_manifest",
    "read_build_record_digest",
    "render_provenance",
    "require_matching_cat_digest",
    "sources_manifest_sha256",
    "verify_room_source",
]
