"""Cat Blender studio, room-source manifest, and build-record verification.

Verifies the cat modules under :file:`art/blender/` without importing Blender:
every ``cat_*.py`` file in the studio directory parses cleanly, both declared
entrypoints (``cat_preview.py`` and ``cat_cloth.py``) define ``main``, every
``cat_*.py`` file is reachable by local imports from those entrypoints, and both
private-input SHA-256 pins (``cat_sculpt.SHA256`` and ``cat_markings.TONES``)
are well-formed lowercase 64-hex digests. Also verifies every file listed in
``assets/room-sources/sources.sha256`` and the committed AM5 build record.
"""

from __future__ import annotations

import ast
import hmac
import json
import math
from collections import deque
from collections.abc import Mapping
from pathlib import Path
from typing import Final, TypedDict

from mcp_shared_py.file_io import read_file
from mcp_shared_py.validation import require_bool, require_float, require_int, require_str
from mcp_shared_py.validation_containers import require_list, require_mapping

from .cat_digest import (
    BEAR_ONLY_MODULES,
    CAT_ENTRYPOINTS,
    cat_blender_digest,
    cat_blender_files,
    module_imports,
)
from .errors import AnimationFileMissingError, AssetFileChangedError
from .record import RecordMalformedError, require_digest, require_exact_keys, sha256_hex

#: Private-input SHA-256 pin constants verified by AST extraction.
CAT_PINS: Final[tuple[tuple[str, str], ...]] = (
    ("cat_sculpt.py", "SHA256"),
    ("cat_markings.py", "TONES"),
)

#: Poses required in the committed AM5 build record.
REQUIRED_BUILD_POSES: Final[tuple[str, ...]] = ("facing", "curled")

#: Top-level files in ``assets/room-sources/`` that are metadata, not hashed inputs.
ROOM_SOURCES_NON_ASSET_FILES: Final[frozenset[str]] = frozenset({"README.md", "sources.sha256"})

#: Exact top-level keys of ``assets/cat-sources/build-record.json``.
BUILD_RECORD_FIELDS: Final[tuple[str, ...]] = (
    "commit",
    "blender",
    "hairs",
    "seed",
    "sculpt_sha256",
    "tones_sha256",
    "sources_sha256",
    "cat_code_sha256",
    "two_builds_agree",
    "poses",
)

#: Exact keys of each pose entry inside ``build-record.json``.
BUILD_POSE_FIELDS: Final[tuple[str, ...]] = (
    "stance",
    "object_names",
    "skin_points_count",
    "skin_polygons_count",
    "skin_points_sha256",
    "skin_points_mean",
    "hair_count",
    "hair_points_per_strand",
    "hair_points_count",
    "root_array_sha256",
    "root_array_mean",
    "hair_points_sha256",
    "hair_points_mean",
    "builds_agree",
    "build_agreement",
)

#: Exact keys of ``build_agreement`` inside each pose entry.
BUILD_AGREEMENT_FIELDS: Final[tuple[str, ...]] = (
    "object_names",
    "counts",
    "skin_points_sha256",
    "root_array_sha256",
    "hair_points_sha256",
)


class CatStudioReport(TypedDict):
    """Summary of verified cat Blender modules, import digest, and private-input pins."""

    modules: tuple[Path, ...]
    imported_modules: tuple[Path, ...]
    digest: str
    entrypoints: tuple[str, ...]
    pins: dict[str, str]


class CatBuildPoseRecord(TypedDict):
    """Verified build-only record for one cat pose."""

    stance: str
    object_names: tuple[str, ...]
    skin_points_count: int
    skin_polygons_count: int
    skin_points_sha256: str
    skin_points_mean: tuple[float, float, float]
    hair_count: int
    hair_points_per_strand: int
    hair_points_count: int
    root_array_sha256: str
    root_array_mean: tuple[float, float, float]
    hair_points_sha256: str
    hair_points_mean: tuple[float, float, float]
    builds_agree: bool
    build_agreement: dict[str, bool]


class CatBuildRecord(TypedDict):
    """Verified contents of ``assets/cat-sources/build-record.json``."""

    commit: str
    blender: str
    hairs: int
    seed: int
    sculpt_sha256: str
    tones_sha256: str
    sources_sha256: str
    cat_code_sha256: str
    two_builds_agree: bool
    poses: dict[str, CatBuildPoseRecord]


def _require_positive_int(value: object, field: str, source: str) -> int:
    number = require_int(value, field)
    if number <= 0:
        raise RecordMalformedError(source, f"{field} must be positive, got {number}")
    return number


def _require_commit_sha(value: object, field: str, source: str) -> str:
    commit = require_str(value, field)
    if len(commit) not in (40,) or commit.strip("0123456789abcdef"):
        raise RecordMalformedError(source, f"{field} {commit!r} is not a lowercase 40-hex commit")
    return commit


def _require_xyz(value: object, field: str, source: str) -> tuple[float, float, float]:
    raw = require_list(value, field)
    if len(raw) not in (3,):
        raise RecordMalformedError(source, f"{field} must have 3 coordinates, got {len(raw)}")
    coords: list[float] = []
    for index, item in enumerate(raw):
        number = require_float(item, f"{field}[{index}]")
        if not math.isfinite(number):
            raise RecordMalformedError(source, f"{field}[{index}] must be finite, got {number}")
        coords.append(number)
    coords_x, coords_y, coords_z = coords
    return (coords_x, coords_y, coords_z)


def _cat_imports(tree: ast.Module) -> set[str]:
    """Return every ``cat_*`` module stem imported anywhere in ``tree``."""
    return {stem for stem in module_imports(tree) if stem.startswith("cat_")}


def _extract_module_pin(tree: ast.Module, name: str, module_path: Path) -> str:
    """Extract a top-level string constant named ``name`` and validate it as SHA-256."""
    found: object | None = None
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in (name,):
                    found = node.value
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id in (name,)
        ):
            found = node.value
    if not isinstance(found, ast.Constant) or not isinstance(found.value, str):
        raise RecordMalformedError(str(module_path), f"missing string pin constant {name!r}")
    return require_digest(found.value, name, str(module_path))


def _check_cat_entrypoints(studio_dir: Path, trees: Mapping[str, ast.Module]) -> None:
    for entry in CAT_ENTRYPOINTS:
        entry_stem = Path(entry).stem
        if entry_stem not in trees:
            raise AnimationFileMissingError(str(studio_dir), f"{entry} is not present")
        defined = {
            node.name for node in trees[entry_stem].body if isinstance(node, ast.FunctionDef)
        }
        if "main" not in defined:
            raise RecordMalformedError(
                str(studio_dir / entry), "missing required cat entrypoint 'main'"
            )


def _check_cat_reachability(studio_dir: Path, trees: Mapping[str, ast.Module]) -> None:
    reached: set[str] = {Path(entry).stem for entry in CAT_ENTRYPOINTS}
    queue: deque[str] = deque(sorted(reached))
    while queue:
        current = queue.popleft()
        for target in sorted(_cat_imports(trees[current])):
            if target not in trees:
                raise AnimationFileMissingError(
                    str(studio_dir), f"imported module {target}.py is not present"
                )
            if target not in reached:
                reached.add(target)
                queue.append(target)
    unreachable = sorted(name for name in trees if name not in reached)
    if unreachable:
        raise RecordMalformedError(str(studio_dir), f"unreachable cat modules: {unreachable}")


def _check_cat_pins(studio_dir: Path, trees: Mapping[str, ast.Module]) -> dict[str, str]:
    pins: dict[str, str] = {}
    for filename, var_name in CAT_PINS:
        stem = Path(filename).stem
        if stem not in trees:
            raise AnimationFileMissingError(str(studio_dir), f"{filename} is not present")
        pins[var_name] = _extract_module_pin(trees[stem], var_name, studio_dir / filename)
    return pins


def verify_cat_studio(studio_dir: Path) -> CatStudioReport:
    """Verify every ``cat_*.py`` file parses, entrypoints define ``main``, imports reach all files,
    and both private-input SHA-256 pins are well formed.
    """
    cat_files = sorted(studio_dir.glob("cat_*.py"))
    if not cat_files:
        raise AnimationFileMissingError(str(studio_dir), "no cat_*.py modules are present")
    trees: dict[str, ast.Module] = {}
    for path in cat_files:
        source = read_file(str(path)).decode("utf-8")
        trees[path.stem] = ast.parse(source, filename=str(path))
    _check_cat_entrypoints(studio_dir, trees)
    _check_cat_reachability(studio_dir, trees)
    pins = _check_cat_pins(studio_dir, trees)
    imported_modules = cat_blender_files(studio_dir)
    digest = cat_blender_digest(studio_dir)
    return CatStudioReport(
        modules=tuple(cat_files),
        imported_modules=imported_modules,
        digest=digest,
        entrypoints=CAT_ENTRYPOINTS,
        pins=pins,
    )


def _parse_room_source_line(
    line: str,
    line_no: int,
    sources_file: Path,
    seen: set[str],
) -> tuple[str, str]:
    digest, sep, relpath = line.partition("  ")
    if sep not in ("  ",) or not relpath:
        raise RecordMalformedError(str(sources_file), f"line {line_no} is not '<sha256>  <path>'")
    valid_digest = require_digest(digest, f"line {line_no}", str(sources_file))
    candidate = Path(relpath)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise RecordMalformedError(
            str(sources_file), f"line {line_no} has illegal path {relpath!r}"
        )
    normalized = candidate.as_posix()
    if normalized in seen:
        raise RecordMalformedError(
            str(sources_file), f"line {line_no} duplicates path {normalized!r}"
        )
    seen.add(normalized)
    return normalized, valid_digest


def _check_no_unlisted_room_sources(
    sources_file: Path,
    repo_root: Path,
    seen: set[str],
) -> None:
    room_dir = sources_file.resolve().parent
    extra: list[str] = []
    for path in sorted(room_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.relative_to(room_dir).as_posix() in ROOM_SOURCES_NON_ASSET_FILES:
            continue
        rel = path.relative_to(repo_root).as_posix()
        if rel not in seen:
            extra.append(rel)
    if extra:
        raise RecordMalformedError(str(sources_file), f"unlisted room source files: {extra}")


def verify_room_sources(sources_file: Path) -> tuple[tuple[str, str], ...]:
    """Verify every file in ``assets/room-sources/sources.sha256`` and reject unlisted files."""
    if not sources_file.is_file():
        raise AnimationFileMissingError(
            str(sources_file.parent), f"{sources_file.name} is not present"
        )
    lines = read_file(str(sources_file)).decode("utf-8").splitlines()
    if not lines:
        raise RecordMalformedError(str(sources_file), "contains no entries")
    repo_root = sources_file.resolve().parents[2]
    entries: list[tuple[str, str]] = []
    seen: set[str] = set()
    for line_no, line in enumerate(lines, start=1):
        normalized, valid_digest = _parse_room_source_line(line, line_no, sources_file, seen)
        target = (repo_root / normalized).resolve()
        if not target.is_relative_to(repo_root) or not target.is_file():
            raise AnimationFileMissingError(
                str(sources_file.parent), f"{normalized} is not present"
            )
        actual = sha256_hex(read_file(str(target)))
        if not hmac.compare_digest(actual, valid_digest):
            raise AssetFileChangedError(
                str(sources_file.parent), f"{normalized} is {actual}, not {valid_digest}"
            )
        entries.append((normalized, valid_digest))
    _check_no_unlisted_room_sources(sources_file, repo_root, seen)
    return tuple(entries)


def _decode_build_pose(raw: object, expected_stance: str, source: str) -> CatBuildPoseRecord:
    doc = require_exact_keys(raw, BUILD_POSE_FIELDS, f"poses.{expected_stance}", source)
    stance = require_str(doc["stance"], f"poses.{expected_stance}.stance")
    if stance not in (expected_stance,):
        raise RecordMalformedError(
            source, f"poses.{expected_stance}.stance is {stance!r}, not {expected_stance!r}"
        )
    names_raw = require_list(doc["object_names"], f"poses.{expected_stance}.object_names")
    object_names = tuple(
        require_str(item, f"poses.{expected_stance}.object_names[{index}]")
        for index, item in enumerate(names_raw)
    )
    if "Cat skin" not in object_names or "Cat coat" not in object_names:
        raise RecordMalformedError(
            source, f"poses.{expected_stance}.object_names must include 'Cat skin' and 'Cat coat'"
        )
    hair_count = _require_positive_int(
        doc["hair_count"], f"poses.{expected_stance}.hair_count", source
    )
    points_per_strand = _require_positive_int(
        doc["hair_points_per_strand"], f"poses.{expected_stance}.hair_points_per_strand", source
    )
    hair_points_count = _require_positive_int(
        doc["hair_points_count"], f"poses.{expected_stance}.hair_points_count", source
    )
    if hair_points_count not in (hair_count * points_per_strand,):
        raise RecordMalformedError(
            source,
            f"poses.{expected_stance}.hair_points_count {hair_points_count} "
            f"!= {hair_count} * {points_per_strand}",
        )
    agreement_raw = require_exact_keys(
        doc["build_agreement"],
        BUILD_AGREEMENT_FIELDS,
        f"poses.{expected_stance}.build_agreement",
        source,
    )
    agreement = {
        key: require_bool(agreement_raw[key], f"poses.{expected_stance}.build_agreement.{key}")
        for key in BUILD_AGREEMENT_FIELDS
    }
    builds_agree = require_bool(doc["builds_agree"], f"poses.{expected_stance}.builds_agree")
    if builds_agree not in (all(agreement.values()),):
        raise RecordMalformedError(
            source,
            f"poses.{expected_stance}.builds_agree ({builds_agree}) disagrees with build_agreement",
        )
    return CatBuildPoseRecord(
        stance=stance,
        object_names=object_names,
        skin_points_count=_require_positive_int(
            doc["skin_points_count"], f"poses.{expected_stance}.skin_points_count", source
        ),
        skin_polygons_count=_require_positive_int(
            doc["skin_polygons_count"], f"poses.{expected_stance}.skin_polygons_count", source
        ),
        skin_points_sha256=require_digest(
            doc["skin_points_sha256"], f"poses.{expected_stance}.skin_points_sha256", source
        ),
        skin_points_mean=_require_xyz(
            doc["skin_points_mean"], f"poses.{expected_stance}.skin_points_mean", source
        ),
        hair_count=hair_count,
        hair_points_per_strand=points_per_strand,
        hair_points_count=hair_points_count,
        root_array_sha256=require_digest(
            doc["root_array_sha256"], f"poses.{expected_stance}.root_array_sha256", source
        ),
        root_array_mean=_require_xyz(
            doc["root_array_mean"], f"poses.{expected_stance}.root_array_mean", source
        ),
        hair_points_sha256=require_digest(
            doc["hair_points_sha256"], f"poses.{expected_stance}.hair_points_sha256", source
        ),
        hair_points_mean=_require_xyz(
            doc["hair_points_mean"], f"poses.{expected_stance}.hair_points_mean", source
        ),
        builds_agree=builds_agree,
        build_agreement=agreement,
    )


def verify_cat_build_record(
    record_path: Path,
    pins: Mapping[str, str],
    sources_file: Path,
    expected_code_digest: str,
) -> CatBuildRecord:
    """Decode and cross-check ``assets/cat-sources/build-record.json`` against pins, sources,
    and the live cat Blender code digest.
    """
    if not record_path.is_file():
        raise AnimationFileMissingError(
            str(record_path.parent), f"{record_path.name} is not present"
        )
    source = str(record_path)
    parsed: object = json.loads(read_file(source).decode("utf-8"))
    doc = require_exact_keys(require_mapping(parsed, source), BUILD_RECORD_FIELDS, source, source)
    blender = require_str(doc["blender"], "blender")
    if not blender.strip():
        raise RecordMalformedError(source, "blender version must be non-empty")
    sculpt_sha = require_digest(doc["sculpt_sha256"], "sculpt_sha256", source)
    if not hmac.compare_digest(sculpt_sha, pins["SHA256"]):
        raise AssetFileChangedError(
            source, f"sculpt_sha256 {sculpt_sha} does not match cat_sculpt.SHA256 {pins['SHA256']}"
        )
    tones_sha = require_digest(doc["tones_sha256"], "tones_sha256", source)
    if not hmac.compare_digest(tones_sha, pins["TONES"]):
        raise AssetFileChangedError(
            source, f"tones_sha256 {tones_sha} does not match cat_markings.TONES {pins['TONES']}"
        )
    sources_sha = require_digest(doc["sources_sha256"], "sources_sha256", source)
    actual_sources_sha = sha256_hex(read_file(str(sources_file)))
    if not hmac.compare_digest(sources_sha, actual_sources_sha):
        raise AssetFileChangedError(
            source,
            f"sources_sha256 {sources_sha} does not match {sources_file} {actual_sources_sha}",
        )
    code_sha = require_digest(doc["cat_code_sha256"], "cat_code_sha256", source)
    if not hmac.compare_digest(code_sha, expected_code_digest):
        raise AssetFileChangedError(
            source,
            f"cat_code_sha256 {code_sha} does not match live cat studio digest "
            f"{expected_code_digest}",
        )
    poses_raw = require_exact_keys(doc["poses"], REQUIRED_BUILD_POSES, "poses", source)
    poses = {
        stance: _decode_build_pose(poses_raw[stance], stance, source)
        for stance in REQUIRED_BUILD_POSES
    }
    two_builds_agree = require_bool(doc["two_builds_agree"], "two_builds_agree")
    if two_builds_agree not in (all(pose["builds_agree"] for pose in poses.values()),):
        raise RecordMalformedError(
            source, f"two_builds_agree ({two_builds_agree}) disagrees with per-pose builds_agree"
        )
    return CatBuildRecord(
        commit=_require_commit_sha(doc["commit"], "commit", source),
        blender=blender,
        hairs=_require_positive_int(doc["hairs"], "hairs", source),
        seed=require_int(doc["seed"], "seed"),
        sculpt_sha256=sculpt_sha,
        tones_sha256=tones_sha,
        sources_sha256=sources_sha,
        cat_code_sha256=code_sha,
        two_builds_agree=two_builds_agree,
        poses=poses,
    )


__all__ = [
    "BEAR_ONLY_MODULES",
    "BUILD_AGREEMENT_FIELDS",
    "BUILD_POSE_FIELDS",
    "BUILD_RECORD_FIELDS",
    "CAT_ENTRYPOINTS",
    "CAT_PINS",
    "REQUIRED_BUILD_POSES",
    "ROOM_SOURCES_NON_ASSET_FILES",
    "CatBuildPoseRecord",
    "CatBuildRecord",
    "CatStudioReport",
    "cat_blender_digest",
    "cat_blender_files",
    "verify_cat_build_record",
    "verify_cat_studio",
    "verify_room_sources",
]
