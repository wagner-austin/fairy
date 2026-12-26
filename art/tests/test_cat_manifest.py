"""Cat studio, room-source manifest, build-record, and load-time provenance tests."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import cat_sources
import pytest

from fairy_art.cat_digest import cat_blender_manifest
from fairy_art.cat_manifest import (
    BEAR_ONLY_MODULES,
    BUILD_AGREEMENT_FIELDS,
    BUILD_POSE_FIELDS,
    BUILD_RECORD_FIELDS,
    CAT_ENTRYPOINTS,
    CAT_PINS,
    REQUIRED_BUILD_POSES,
    ROOM_SOURCES_NON_ASSET_FILES,
    cat_blender_digest,
    cat_blender_files,
    verify_cat_build_record,
    verify_cat_studio,
    verify_room_sources,
)
from fairy_art.cli import run
from fairy_art.errors import AnimationFileMissingError, AssetFileChangedError
from fairy_art.record import RecordMalformedError, sha256_hex

ART = Path(__file__).resolve().parents[1]
REPO = ART.parent
REAL_STUDIO = ART / "blender"
REAL_ROOM_SOURCES = REPO / "assets" / "room-sources" / "sources.sha256"
REAL_BUILD_RECORD = REPO / "assets" / "cat-sources" / "build-record.json"

PIN_A = "a" * 64
PIN_B = "b" * 64
CODE_DIGEST = "d" * 64
COMMIT_HEX = "40d7a4a5bd30490bfda81c252ef9a86534a0b855"


def _make_cat_studio(root: Path) -> Path:
    studio = root / "blender"
    studio.mkdir(parents=True)
    (studio / "cat_preview.py").write_text(
        "import math\nfrom pathlib import Path\nimport cat_sculpt\n"
        "from cat_markings import TONES\n\n"
        "def main() -> None:\n    _ = (math, Path, cat_sculpt, TONES)\n",
        encoding="utf-8",
    )
    (studio / "cat_cloth.py").write_text(
        "from cat_helper import helper\n\ndef main() -> None:\n    _ = helper\n",
        encoding="utf-8",
    )
    (studio / "cat_clips.py").write_text(
        "from cat_helper import helper\n\ndef main() -> None:\n    _ = helper\n",
        encoding="utf-8",
    )
    (studio / "cat_sculpt.py").write_text(
        f'X, Y = 1, 2\nSHA256 = "{PIN_A}"\n',
        encoding="utf-8",
    )
    (studio / "cat_markings.py").write_text(
        f'OTHER_ANN: int = 1\nTONES: str = "{PIN_B}"\n',
        encoding="utf-8",
    )
    (studio / "cat_helper.py").write_text(
        "import cat_sculpt\nhelper = cat_sculpt.SHA256\n",
        encoding="utf-8",
    )
    return studio


def _make_room_sources(root: Path) -> tuple[Path, Path]:
    repo = root / "repo"
    room = repo / "assets" / "room-sources"
    sub = room / "plant"
    sub.mkdir(parents=True)
    (room / "README.md").write_text("# room sources\n", encoding="utf-8")
    tex = room / "wood.jpg"
    tex.write_bytes(b"fake-wood-jpeg-bytes")
    mesh = sub / "leaf.gltf"
    mesh.write_bytes(b'{"asset": {"version": "2.0"}}\n')
    lines = [
        f"{sha256_hex(tex.read_bytes())}  assets/room-sources/wood.jpg",
        f"{sha256_hex(mesh.read_bytes())}  assets/room-sources/plant/leaf.gltf",
    ]
    manifest = room / "sources.sha256"
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return repo, manifest


def _sample_pose(stance: str, *, agrees: bool = True) -> dict[str, object]:
    return {
        "stance": stance,
        "object_names": ["Cat coat", "Cat skin", "Nose leather"],
        "skin_points_count": 1000,
        "skin_polygons_count": 1900,
        "skin_points_sha256": "1" * 64,
        "skin_points_mean": [0.0, 0.01, 0.15],
        "hair_count": 200,
        "hair_points_per_strand": 8,
        "hair_points_count": 1600,
        "root_array_sha256": "2" * 64,
        "root_array_mean": [0.0, 0.01, 0.16],
        "hair_points_sha256": "3" * 64,
        "hair_points_mean": [0.0, 0.01, 0.165],
        "builds_agree": agrees,
        "build_agreement": {
            "object_names": True,
            "counts": True,
            "skin_points_sha256": True,
            "root_array_sha256": True,
            "hair_points_sha256": agrees,
        },
    }


def _sample_record(
    sources_file: Path, *, agrees: bool = True, code_digest: str = CODE_DIGEST
) -> dict[str, object]:
    return {
        "commit": COMMIT_HEX,
        "blender": "5.0.1",
        "hairs": 2_600_000,
        "seed": 7,
        "sculpt_sha256": PIN_A,
        "tones_sha256": PIN_B,
        "sources_sha256": sha256_hex(sources_file.read_bytes()),
        "cat_code_sha256": code_digest,
        "two_builds_agree": agrees,
        "poses": {
            "facing": _sample_pose("facing", agrees=True),
            "curled": _sample_pose("curled", agrees=agrees),
        },
    }


def test_documented_cat_manifest_constants() -> None:
    """Contract constants match the audited cat studio layout."""
    assert CAT_ENTRYPOINTS == ("cat_preview.py", "cat_cloth.py", "cat_clips.py")
    assert frozenset({"bear_poses"}) == BEAR_ONLY_MODULES
    assert CAT_PINS == (("cat_sculpt.py", "SHA256"), ("cat_markings.py", "TONES"))
    assert REQUIRED_BUILD_POSES == ("facing", "curled")
    assert frozenset({"README.md", "sources.sha256"}) == ROOM_SOURCES_NON_ASSET_FILES
    assert BUILD_RECORD_FIELDS == (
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
    assert len(BUILD_POSE_FIELDS) == 15
    assert len(BUILD_AGREEMENT_FIELDS) == 5


def test_verify_cat_studio_accepts_valid_and_refuses_broken_cases(tmp_path: Path) -> None:
    """Syntax errors, renamed entrypoints, broken/unreachable modules, and bad pins fail."""
    studio = _make_cat_studio(tmp_path / "good")
    report = verify_cat_studio(studio)
    assert [p.name for p in report["modules"]] == sorted(p.name for p in studio.glob("cat_*.py"))
    assert report["pins"] == {"SHA256": PIN_A, "TONES": PIN_B}

    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(AnimationFileMissingError, match=r"no cat_\*\.py modules are present"):
        verify_cat_studio(empty)

    bad_syntax = _make_cat_studio(tmp_path / "syntax")
    (bad_syntax / "cat_helper.py").write_text("def broken(:\n", encoding="utf-8")
    with pytest.raises(SyntaxError):
        verify_cat_studio(bad_syntax)

    missing_entry = _make_cat_studio(tmp_path / "missing-entry")
    (missing_entry / "cat_cloth.py").unlink()
    with pytest.raises(AnimationFileMissingError, match=r"cat_cloth\.py is not present"):
        verify_cat_studio(missing_entry)

    # Broken-invariant test (A2): renamed entrypoint in cat_preview.py and in cat_cloth.py.
    for entry_name in CAT_ENTRYPOINTS:
        renamed = _make_cat_studio(tmp_path / f"renamed-{entry_name}")
        entry_file = renamed / entry_name
        entry_file.write_text(
            entry_file.read_text(encoding="utf-8").replace("def main(", "def run("),
            encoding="utf-8",
        )
        with pytest.raises(RecordMalformedError, match=r"missing required cat entrypoint 'main'"):
            verify_cat_studio(renamed)

    broken_import = _make_cat_studio(tmp_path / "broken-import")
    (broken_import / "cat_helper.py").write_text("import cat_missing\n", encoding="utf-8")
    with pytest.raises(AnimationFileMissingError, match=r"imported module cat_missing\.py"):
        verify_cat_studio(broken_import)

    orphan = _make_cat_studio(tmp_path / "orphan")
    (orphan / "cat_orphan.py").write_text("X = 1\n", encoding="utf-8")
    with pytest.raises(RecordMalformedError, match=r"unreachable cat modules: \['cat_orphan'\]"):
        verify_cat_studio(orphan)

    no_pin_file = tmp_path / "no-pin-file" / "blender"
    no_pin_file.mkdir(parents=True)
    (no_pin_file / "cat_preview.py").write_text("def main() -> None:\n    pass\n", encoding="utf-8")
    (no_pin_file / "cat_cloth.py").write_text("def main() -> None:\n    pass\n", encoding="utf-8")
    (no_pin_file / "cat_clips.py").write_text("def main() -> None:\n    pass\n", encoding="utf-8")
    with pytest.raises(AnimationFileMissingError, match=r"cat_sculpt\.py is not present"):
        verify_cat_studio(no_pin_file)

    missing_pin = _make_cat_studio(tmp_path / "missing-pin")
    (missing_pin / "cat_sculpt.py").write_text("OTHER = 1\n", encoding="utf-8")
    with pytest.raises(RecordMalformedError, match=r"missing string pin constant 'SHA256'"):
        verify_cat_studio(missing_pin)

    int_pin = _make_cat_studio(tmp_path / "int-pin")
    (int_pin / "cat_sculpt.py").write_text("SHA256 = 123\n", encoding="utf-8")
    with pytest.raises(RecordMalformedError, match=r"missing string pin constant 'SHA256'"):
        verify_cat_studio(int_pin)

    bad_pin = _make_cat_studio(tmp_path / "bad-pin")
    (bad_pin / "cat_markings.py").write_text('TONES = "not-a-sha"\n', encoding="utf-8")
    with pytest.raises(RecordMalformedError, match=r"not a lowercase SHA-256"):
        verify_cat_studio(bad_pin)


def test_verify_room_sources_catches_one_changed_byte_and_manifest_errors(tmp_path: Path) -> None:
    """One flipped byte in any room source, missing file, bad line, or unlisted file fails."""
    _, manifest = _make_room_sources(tmp_path / "good")
    entries = verify_room_sources(manifest)
    assert len(entries) == 2

    # Broken-invariant test (A2): one changed byte of a room source.
    repo_tamper, manifest_tamper = _make_room_sources(tmp_path / "tamper")
    target = repo_tamper / "assets" / "room-sources" / "wood.jpg"
    raw = bytearray(target.read_bytes())
    raw[0] ^= 0x01
    target.write_bytes(bytes(raw))
    with pytest.raises(AssetFileChangedError, match=r"assets/room-sources/wood\.jpg is "):
        verify_room_sources(manifest_tamper)
    with pytest.raises(RuntimeError, match=r"has sha256"):
        cat_sources.verify_room_source(target, repo_root=repo_tamper, sources_file=manifest_tamper)

    with pytest.raises(AnimationFileMissingError, match=r"sources\.sha256 is not present"):
        verify_room_sources(tmp_path / "missing" / "sources.sha256")

    _, empty_manifest = _make_room_sources(tmp_path / "empty")
    empty_manifest.write_text("", encoding="utf-8")
    with pytest.raises(RecordMalformedError, match="contains no entries"):
        verify_room_sources(empty_manifest)

    _, bad_sep = _make_room_sources(tmp_path / "bad-sep")
    bad_sep.write_text(f"{PIN_A} assets/room-sources/wood.jpg\n", encoding="utf-8")
    with pytest.raises(RecordMalformedError, match=r"line 1 is not '<sha256>  <path>'"):
        verify_room_sources(bad_sep)

    _, empty_path = _make_room_sources(tmp_path / "empty-path")
    empty_path.write_text(f"{PIN_A}  \n", encoding="utf-8")
    with pytest.raises(RecordMalformedError, match=r"line 1 is not '<sha256>  <path>'"):
        verify_room_sources(empty_path)

    _, bad_path = _make_room_sources(tmp_path / "bad-path")
    bad_path.write_text(f"{PIN_A}  ../escape.jpg\n", encoding="utf-8")
    with pytest.raises(RecordMalformedError, match="illegal path"):
        verify_room_sources(bad_path)

    _, dup = _make_room_sources(tmp_path / "dup")
    first = dup.read_text(encoding="utf-8").splitlines()[0]
    dup.write_text(f"{first}\n{first}\n", encoding="utf-8")
    with pytest.raises(RecordMalformedError, match="duplicates path"):
        verify_room_sources(dup)

    repo_missing, manifest_missing = _make_room_sources(tmp_path / "missing-asset")
    (repo_missing / "assets" / "room-sources" / "wood.jpg").unlink()
    with pytest.raises(AnimationFileMissingError, match=r"wood\.jpg is not present"):
        verify_room_sources(manifest_missing)

    repo_sym, manifest_sym = _make_room_sources(tmp_path / "symlink-escape")
    outside_target = tmp_path / "secret.bin"
    outside_target.write_bytes(b"outside")
    escaped = repo_sym / "assets" / "room-sources" / "wood.jpg"
    escaped.unlink()
    escaped.symlink_to(outside_target)
    with pytest.raises(AnimationFileMissingError, match=r"wood\.jpg is not present"):
        verify_room_sources(manifest_sym)

    repo_extra, manifest_extra = _make_room_sources(tmp_path / "extra-asset")
    (repo_extra / "assets" / "room-sources" / "stray.jpg").write_bytes(b"stray")
    with pytest.raises(RecordMalformedError, match="unlisted room source files"):
        verify_room_sources(manifest_extra)

    repo_nested, manifest_nested = _make_room_sources(tmp_path / "nested-readme")
    (repo_nested / "assets" / "room-sources" / "plant" / "README.md").write_text(
        "unlisted\n", encoding="utf-8"
    )
    with pytest.raises(RecordMalformedError, match="unlisted room source files"):
        verify_room_sources(manifest_nested)


def _set_record(key: str, value: object) -> Callable[[dict[str, object]], None]:
    def mutate(doc: dict[str, object]) -> None:
        doc[key] = value

    return mutate


def _set_pose(key: str, value: object) -> Callable[[dict[str, object]], None]:
    def mutate(doc: dict[str, object]) -> None:
        poses = doc["poses"]
        assert isinstance(poses, dict)
        facing = poses["facing"]
        assert isinstance(facing, dict)
        facing[key] = value

    return mutate


def _set_disagree_but_true_pose(doc: dict[str, object]) -> None:
    poses = doc["poses"]
    assert isinstance(poses, dict)
    facing = poses["facing"]
    assert isinstance(facing, dict)
    agreement = facing["build_agreement"]
    assert isinstance(agreement, dict)
    agreement["hair_points_sha256"] = False
    facing["builds_agree"] = True


def _set_disagree_but_true_top(doc: dict[str, object]) -> None:
    poses = doc["poses"]
    assert isinstance(poses, dict)
    curled = poses["curled"]
    assert isinstance(curled, dict)
    agreement = curled["build_agreement"]
    assert isinstance(agreement, dict)
    agreement["hair_points_sha256"] = False
    curled["builds_agree"] = False
    doc["two_builds_agree"] = True


@pytest.mark.parametrize(
    ("mutator", "exc_type", "pattern"),
    [
        (_set_record("commit", "abc"), RecordMalformedError, "not a lowercase 40-hex commit"),
        (_set_record("commit", "Z" * 40), RecordMalformedError, "not a lowercase 40-hex commit"),
        (_set_record("blender", "   "), RecordMalformedError, "blender version must be non-empty"),
        (_set_record("hairs", 0), RecordMalformedError, "hairs must be positive"),
        (_set_record("hairs", -5), RecordMalformedError, "hairs must be positive"),
        (
            _set_record("sculpt_sha256", "c" * 64),
            AssetFileChangedError,
            "does not match cat_sculpt",
        ),
        (
            _set_record("tones_sha256", "c" * 64),
            AssetFileChangedError,
            "does not match cat_markings",
        ),
        (_set_record("sources_sha256", "c" * 64), AssetFileChangedError, "does not match"),
        (
            _set_record("cat_code_sha256", "c" * 64),
            AssetFileChangedError,
            "does not match live cat studio digest",
        ),
        (_set_record("two_builds_agree", False), RecordMalformedError, "disagrees with per-pose"),
        (_set_disagree_but_true_top, RecordMalformedError, "disagrees with per-pose"),
        (_set_pose("stance", "curled"), RecordMalformedError, "is 'curled', not 'facing'"),
        (_set_pose("object_names", ["Cat skin"]), RecordMalformedError, "must include 'Cat skin'"),
        (_set_pose("object_names", ["Cat coat"]), RecordMalformedError, "must include 'Cat skin'"),
        (_set_pose("hair_points_count", 999), RecordMalformedError, r"!= 200 \* 8"),
        (
            _set_pose("skin_points_mean", [0.0, 1.0]),
            RecordMalformedError,
            "must have 3 coordinates",
        ),
        (
            _set_pose("root_array_mean", [0.0, float("nan"), 0.0]),
            RecordMalformedError,
            "must be finite",
        ),
        (_set_pose("builds_agree", False), RecordMalformedError, "disagrees with build_agreement"),
        (_set_disagree_but_true_pose, RecordMalformedError, "disagrees with build_agreement"),
    ],
)
def test_verify_cat_build_record_refuses_malformed_and_drifted_records(
    tmp_path: Path,
    mutator: Callable[[dict[str, object]], None],
    exc_type: type[Exception],
    pattern: str,
) -> None:
    """Build record validation enforces pin matches, counts, finiteness, and agreement flags."""
    _, manifest = _make_room_sources(tmp_path)
    doc = _sample_record(manifest)
    mutator(doc)
    record_path = tmp_path / "build-record.json"
    record_path.write_text(json.dumps(doc, allow_nan=True), encoding="utf-8")
    with pytest.raises(exc_type, match=pattern):
        verify_cat_build_record(
            record_path, {"SHA256": PIN_A, "TONES": PIN_B}, manifest, CODE_DIGEST
        )


def test_verify_cat_build_record_accepts_agree_and_disagree_records(tmp_path: Path) -> None:
    """Valid records verify whether two_builds_agree is True or False, and missing files fail."""
    _, manifest = _make_room_sources(tmp_path)
    pins = {"SHA256": PIN_A, "TONES": PIN_B}
    with pytest.raises(AnimationFileMissingError, match=r"build-record\.json is not present"):
        verify_cat_build_record(tmp_path / "build-record.json", pins, manifest, CODE_DIGEST)

    for agrees in (True, False):
        record_path = tmp_path / f"build-record-{agrees}.json"
        doc = _sample_record(manifest, agrees=agrees)
        doc["hairs"] = 1
        payload = json.dumps(doc)
        record_path.write_text(payload, encoding="utf-8")
        decoded = verify_cat_build_record(record_path, pins, manifest, CODE_DIGEST)
        assert decoded["hairs"] == 1
        assert decoded["cat_code_sha256"] == CODE_DIGEST
        assert decoded["two_builds_agree"] is agrees
        assert decoded["poses"]["curled"]["builds_agree"] is agrees
        assert decoded["poses"]["facing"]["skin_points_mean"] == (0.0, 0.01, 0.15)
        assert decoded["poses"]["facing"]["root_array_mean"] == (0.0, 0.01, 0.16)
        assert decoded["poses"]["facing"]["hair_points_mean"] == (0.0, 0.01, 0.165)


def test_cat_digest_walks_transitive_imports_and_ignores_bear_only(tmp_path: Path) -> None:
    """Digest includes transitive local imports, skips bear_poses, and catches 1-byte edits."""
    studio = _make_cat_studio(tmp_path / "studio")
    (studio / "cat_preview.py").write_text(
        "import bear_studio\nimport cat_sculpt\nfrom cat_markings import TONES\n\n"
        "def main() -> None:\n    _ = (bear_studio, cat_sculpt, TONES)\n",
        encoding="utf-8",
    )
    (studio / "bear_studio.py").write_text(
        "import bear_groom\nimport bear_poses\nfrom . import ignored_relative\n"
        "STUDIO = (bear_groom, bear_poses, ignored_relative)\n",
        encoding="utf-8",
    )
    (studio / "bear_groom.py").write_text(
        "import bear_mesh\nimport math\nK = (bear_mesh, math)\n",
        encoding="utf-8",
    )
    (studio / "bear_mesh.py").write_text("H = 0.46\n", encoding="utf-8")
    (studio / "bear_poses.py").write_text("POSE = 'rest'\n", encoding="utf-8")
    (studio / "balloon_heart.py").write_text("HEART = 1\n", encoding="utf-8")

    files = cat_blender_files(studio)
    names = [p.name for p in files]
    assert "bear_studio.py" in names
    assert "bear_groom.py" in names
    assert "bear_mesh.py" in names
    assert "bear_poses.py" not in names
    assert "balloon_heart.py" not in names

    base_digest = cat_blender_digest(studio)
    assert len(base_digest) == 64
    assert len(cat_blender_manifest(studio)) == len(files)
    assert cat_sources.cat_blender_digest(studio) == base_digest
    assert cat_sources.cat_blender_files(studio) == files

    # Changing a Bear-only file or an unrelated balloon file changes nothing.
    (studio / "bear_poses.py").write_text("POSE = 'wave'\n", encoding="utf-8")
    (studio / "balloon_heart.py").write_text("HEART = 2\n", encoding="utf-8")
    assert cat_blender_digest(studio) == base_digest

    # Changing 1 byte in a transitively imported Bear helper changes the digest and refuses.
    _, manifest = _make_room_sources(tmp_path / "rec")
    record_path = tmp_path / "rec" / "build-record.json"
    record_path.write_text(
        json.dumps(_sample_record(manifest, code_digest=base_digest)), encoding="utf-8"
    )
    assert cat_sources.require_matching_cat_digest(studio, record_path) == base_digest
    verify_cat_build_record(record_path, {"SHA256": PIN_A, "TONES": PIN_B}, manifest, base_digest)

    (studio / "bear_mesh.py").write_text("H = 0.47\n", encoding="utf-8")
    drifted = cat_blender_digest(studio)
    assert drifted != base_digest
    with pytest.raises(AssetFileChangedError, match="does not match live cat studio digest"):
        verify_cat_build_record(record_path, {"SHA256": PIN_A, "TONES": PIN_B}, manifest, drifted)
    with pytest.raises(RuntimeError, match="cat_code_sha256 mismatch"):
        cat_sources.require_matching_cat_digest(studio, record_path)

    # Duplicate entrypoints still visit once; missing entrypoint or missing cat_* import fail.
    assert cat_blender_files(studio, entrypoints=("cat_preview.py", "cat_preview.py"))
    with pytest.raises(FileNotFoundError, match=r"cat_missing_entry\.py is not present"):
        cat_blender_files(studio, entrypoints=("cat_missing_entry.py",))
    (studio / "cat_helper.py").write_text("import cat_nope\n", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match=r"imported module cat_nope\.py is not present"):
        cat_blender_files(studio)

    # Malformed or missing build-record refuses in read_build_record_digest.
    with pytest.raises(RuntimeError, match="cat build record is missing"):
        cat_sources.read_build_record_digest(tmp_path / "missing-record.json")
    bad_json = tmp_path / "list-record.json"
    bad_json.write_text("[]", encoding="utf-8")
    with pytest.raises(RuntimeError, match="not a JSON object"):
        cat_sources.read_build_record_digest(bad_json)
    missing_field = tmp_path / "missing-field.json"
    missing_field.write_text("{}", encoding="utf-8")
    with pytest.raises(RuntimeError, match="missing string 'cat_code_sha256'"):
        cat_sources.read_build_record_digest(missing_field)


def test_cat_sources_load_time_and_render_provenance_helpers(tmp_path: Path) -> None:
    """``cat_sources`` verifies room files at load and builds strict ``render.json`` provenance."""
    repo, manifest = _make_room_sources(tmp_path)
    wood = repo / "assets" / "room-sources" / "wood.jpg"
    expected_sha = sha256_hex(wood.read_bytes())
    actual_sha = cat_sources.verify_room_source(wood, repo_root=repo, sources_file=manifest)
    assert actual_sha == expected_sha
    outside = tmp_path / "outside.jpg"
    outside.write_bytes(b"outside")
    with pytest.raises(RuntimeError, match="outside repository root"):
        cat_sources.verify_room_source(outside, repo_root=repo, sources_file=manifest)

    unlisted = repo / "assets" / "room-sources" / "unlisted.jpg"
    unlisted.write_bytes(b"nope")
    with pytest.raises(RuntimeError, match="is not pinned"):
        cat_sources.verify_room_source(unlisted, repo_root=repo, sources_file=manifest)

    wood.unlink()
    with pytest.raises(RuntimeError, match="is missing"):
        cat_sources.verify_room_source(wood, repo_root=repo, sources_file=manifest)

    with pytest.raises(RuntimeError, match="git show HEAD failed"):
        cat_sources.git_commit_sha(tmp_path)

    with pytest.raises(RuntimeError, match="room sources manifest is missing"):
        cat_sources.sources_manifest_sha256(tmp_path / "nope.sha256")

    prov = cat_sources.render_provenance(
        PIN_A, PIN_B, repo_root=REPO, sources_file=REAL_ROOM_SOURCES
    )
    assert len(prov["commit"]) == 40
    assert prov["sculpt_sha256"] == PIN_A
    assert prov["tones_sha256"] == PIN_B
    assert prov["sources_sha256"] == sha256_hex(REAL_ROOM_SOURCES.read_bytes())
    assert prov["cat_code_sha256"] == cat_blender_digest(REAL_STUDIO)

    with pytest.raises(RuntimeError, match="64-char lowercase hex digest"):
        cat_sources.render_provenance("bad", PIN_B, repo_root=REPO, sources_file=REAL_ROOM_SOURCES)


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    return done.stdout.strip()


def test_render_provenance_accepts_clean_repo_and_refuses_dirty_art_or_assets(
    tmp_path: Path,
) -> None:
    """``render_provenance`` succeeds on a clean repo and refuses dirty art/blender or assets."""
    repo, manifest = _make_room_sources(tmp_path)
    blender_dir = repo / "art" / "blender"
    blender_dir.mkdir(parents=True)
    tracked_cat = blender_dir / "cat_preview.py"
    tracked_cat.write_text("def main() -> None:\n    pass\n", encoding="utf-8")
    (blender_dir / "cat_cloth.py").write_text("def main() -> None:\n    pass\n", encoding="utf-8")
    (blender_dir / "cat_clips.py").write_text("def main() -> None:\n    pass\n", encoding="utf-8")
    digest_file = repo / "art" / "src" / "fairy_art" / "cat_digest.py"
    digest_file.parent.mkdir(parents=True)
    digest_file.write_text("# digest owner\n", encoding="utf-8")
    readme = repo / "README.md"
    readme.write_text("hello\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial")
    head = _git(repo, "rev-parse", "HEAD")

    clean_prov = cat_sources.render_provenance(PIN_A, PIN_B, repo_root=repo, sources_file=manifest)
    assert clean_prov == {
        "commit": head,
        "sculpt_sha256": PIN_A,
        "tones_sha256": PIN_B,
        "sources_sha256": sha256_hex(manifest.read_bytes()),
        "cat_code_sha256": cat_blender_digest(blender_dir),
    }

    # Unrelated changes outside art/blender, cat_digest.py, and assets do not taint provenance.
    readme.write_text("edited outside art and assets\n", encoding="utf-8")
    assert cat_sources.git_dirty_paths(repo) == ()
    assert cat_sources.render_provenance(PIN_A, PIN_B, repo_root=repo)["commit"] == head

    # Modifying a tracked file under art/blender refuses by name.
    tracked_cat.write_text("def main() -> None:\n    return None\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match=r"art/blender/cat_preview\.py"):
        cat_sources.render_provenance(PIN_A, PIN_B, repo_root=repo)
    tracked_cat.write_text("def main() -> None:\n    pass\n", encoding="utf-8")

    # Modifying cat_digest.py itself refuses by name.
    digest_file.write_text("# edited digest owner\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match=r"art/src/fairy_art/cat_digest\.py"):
        cat_sources.render_provenance(PIN_A, PIN_B, repo_root=repo)
    digest_file.write_text("# digest owner\n", encoding="utf-8")

    # An untracked file under assets/ also refuses by name.
    untracked = repo / "assets" / "room-sources" / "draft.tmp"
    untracked.write_bytes(b"draft")
    with pytest.raises(RuntimeError, match=r"assets/room-sources/draft\.tmp"):
        cat_sources.render_provenance(PIN_A, PIN_B, repo_root=repo)

    # A non-git directory refuses clearly.
    non_git = tmp_path / "not-a-repo"
    non_git.mkdir()
    with pytest.raises(RuntimeError, match="git status failed"):
        cat_sources.git_dirty_paths(non_git)


def test_git_commit_sha_unwraps_fleet_stage_commit_only_when_exact(tmp_path: Path) -> None:
    """Unwrap synthetic fleet export commits with matching parent trees; refuse orphan stages."""
    # 1. Plain commit: returns HEAD itself.
    repo_plain = tmp_path / "plain"
    repo_plain.mkdir()
    (repo_plain / "hello.txt").write_text("v1\n", encoding="utf-8")
    _git(repo_plain, "init", "-b", "main")
    _git(repo_plain, "config", "user.name", "Test User")
    _git(repo_plain, "config", "user.email", "test@example.com")
    _git(repo_plain, "add", ".")
    _git(repo_plain, "commit", "-m", "plain commit")
    pushed_sha = _git(repo_plain, "rev-parse", "HEAD")
    assert cat_sources.git_commit_sha(repo_plain) == pushed_sha

    # 2. Fleet stage commit on top of the pushed commit (same tree): unwraps to pushed_sha.
    _git(
        repo_plain,
        "-c",
        f"user.name={cat_sources.FLEET_EXPORT_AUTHOR_NAME}",
        "-c",
        f"user.email={cat_sources.FLEET_EXPORT_AUTHOR_EMAIL}",
        "commit",
        "--allow-empty",
        "-m",
        "fleet export fairy-art-diphtheria-1798213468",
    )
    stage_sha = _git(repo_plain, "rev-parse", "HEAD")
    assert stage_sha != pushed_sha
    assert cat_sources.git_commit_sha(repo_plain) == pushed_sha

    # 3. Same subject & fleet author but changes a file (tree differs): returns HEAD itself.
    (repo_plain / "hello.txt").write_text("v2\n", encoding="utf-8")
    _git(repo_plain, "add", "hello.txt")
    _git(
        repo_plain,
        "-c",
        f"user.name={cat_sources.FLEET_EXPORT_AUTHOR_NAME}",
        "-c",
        f"user.email={cat_sources.FLEET_EXPORT_AUTHOR_EMAIL}",
        "commit",
        "-m",
        "fleet export fairy-art-diphtheria-1798213469",
    )
    changed_sha = _git(repo_plain, "rev-parse", "HEAD")
    assert cat_sources.git_commit_sha(repo_plain) == changed_sha

    # 4. Same subject & empty tree but non-fleet author: returns HEAD itself.
    _git(
        repo_plain,
        "commit",
        "--allow-empty",
        "-m",
        "fleet export fairy-art-diphtheria-1798213470",
    )
    human_subject_sha = _git(repo_plain, "rev-parse", "HEAD")
    assert cat_sources.git_commit_sha(repo_plain) == human_subject_sha

    # 5. Fleet stage commit without a parent (root export): refused, never recorded.
    repo_orphan = tmp_path / "orphan-stage"
    repo_orphan.mkdir()
    (repo_orphan / "hello.txt").write_text("staged\n", encoding="utf-8")
    _git(repo_orphan, "init", "-b", "main")
    _git(repo_orphan, "add", ".")
    _git(
        repo_orphan,
        "-c",
        f"user.name={cat_sources.FLEET_EXPORT_AUTHOR_NAME}",
        "-c",
        f"user.email={cat_sources.FLEET_EXPORT_AUTHOR_EMAIL}",
        "commit",
        "-m",
        "fleet export fairy-art-diphtheria-1798213471",
    )
    orphan_sha = _git(repo_orphan, "rev-parse", "HEAD")
    orphan_match = rf"parentless synthetic fleet export commit {orphan_sha}"
    with pytest.raises(RuntimeError, match=orphan_match):
        cat_sources.git_commit_sha(repo_orphan)

    # 6. render_provenance consumer path records the pushed commit inside a staged repo.
    repo_staged, staged_manifest = _make_room_sources(tmp_path / "staged-prov")
    staged_blender = repo_staged / "art" / "blender"
    staged_blender.mkdir(parents=True)
    for name in ("cat_preview.py", "cat_cloth.py", "cat_clips.py"):
        (staged_blender / name).write_text("def main() -> None:\n    pass\n", encoding="utf-8")
    _git(repo_staged, "init", "-b", "main")
    _git(repo_staged, "config", "user.name", "Test User")
    _git(repo_staged, "config", "user.email", "test@example.com")
    _git(repo_staged, "add", ".")
    _git(repo_staged, "commit", "-m", "pushed commit")
    real_commit = _git(repo_staged, "rev-parse", "HEAD")
    _git(
        repo_staged,
        "-c",
        f"user.name={cat_sources.FLEET_EXPORT_AUTHOR_NAME}",
        "-c",
        f"user.email={cat_sources.FLEET_EXPORT_AUTHOR_EMAIL}",
        "commit",
        "--allow-empty",
        "-m",
        "fleet export fairy-art-diphtheria-1798213472",
    )
    staged_prov = cat_sources.render_provenance(
        PIN_A, PIN_B, repo_root=repo_staged, sources_file=staged_manifest
    )
    assert staged_prov["commit"] == real_commit


def test_blender_load_and_render_wiring_points_to_cat_sources() -> None:
    """``cat_materials``, ``cat_cloth``, and ``cat_preview`` wire ``cat_sources``."""
    checks = (
        ("cat_materials.py", "image", "verify_room_source"),
        ("cat_cloth.py", "cloth_mesh", "verify_room_source"),
        ("cat_preview.py", "main", "render_provenance"),
        ("cat_clips.py", "main", "require_matching_cat_digest"),
        ("cat_clips.py", "main", "render_provenance"),
        ("cat_clips.py", "main", "require_passing_comb_gate"),
        ("cat_clips.py", "_run_comb_only", "pose_hair_flow"),
        ("cat_clips.py", "_run_comb_only", "comb_step_metrics"),
        ("cat_clips.py", "_run_comb_only", "room_camera"),
        ("cat_clips.py", "_run_comb_only", "build_pressed_pad"),
        ("cat_room.py", "_camera", "room_camera"),
        ("cat_room.py", "room_seat", "room_camera"),
        ("cat_coat.py", "coat", "pose_hair_flow"),
        ("cat_coat.py", "coat", "fold_smooth_shade"),
    )
    for filename, func_name, callee in checks:
        tree = ast.parse((REAL_STUDIO / filename).read_text(encoding="utf-8"), filename=filename)
        fn = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == func_name
        )
        called = {
            node.func.id
            for node in ast.walk(fn)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        assert callee in called, f"{filename}:{func_name} must call {callee}"


def test_real_repository_cat_studio_room_sources_and_build_record_verify() -> None:
    """The committed cat modules, room sources, build record, and CLI verify cleanly."""
    expected_cat_files = sorted(REAL_STUDIO.glob("cat_*.py"))
    report = verify_cat_studio(REAL_STUDIO)
    assert list(report["modules"]) == expected_cat_files
    sources = verify_room_sources(REAL_ROOM_SOURCES)
    assert len(sources) == len(REAL_ROOM_SOURCES.read_text(encoding="utf-8").splitlines())
    record = verify_cat_build_record(
        REAL_BUILD_RECORD, report["pins"], REAL_ROOM_SOURCES, report["digest"]
    )
    declared_commit = record["commit"]
    assert record["two_builds_agree"] is True

    lines = run(
        [
            "verify-cat",
            "--studio",
            str(REAL_STUDIO),
            "--room-sources",
            str(REAL_ROOM_SOURCES),
            "--build-record",
            str(REAL_BUILD_RECORD),
        ]
    )
    assert lines == [
        f"verified cat {REAL_STUDIO}: {len(expected_cat_files)} cat modules, "
        f"{len(sources)} room sources, build record at {declared_commit[:8]} "
        f"(two_builds_agree={record['two_builds_agree']})"
    ]

    done = subprocess.run(
        [
            sys.executable,
            "-m",
            "fairy_art",
            "verify-cat",
            "--studio",
            "blender",
            "--room-sources",
            str(REAL_ROOM_SOURCES),
            "--build-record",
            str(REAL_BUILD_RECORD),
        ],
        cwd=ART,
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    assert done.stdout.strip() == (
        f"verified cat blender: {len(expected_cat_files)} cat modules, "
        f"{len(sources)} room sources, build record at {declared_commit[:8]} "
        f"(two_builds_agree={record['two_builds_agree']})"
    )
