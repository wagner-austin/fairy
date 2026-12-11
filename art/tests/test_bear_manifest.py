"""Bear sprite manifest, provenance, Blender studio, and CLI verification tests."""

from __future__ import annotations

import json
import random
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from mcp_shared_py.validation import JSONTypeError
from mcp_shared_py.validation_containers import require_mapping

from fairy_art.bear_manifest import (
    CARRY_CLIP_NAMES,
    CARRY_CLIPS,
    CLIP_NAMES,
    GRIP_EVENT_FIELDS,
    MANIFEST_FIELDS,
    PROVENANCE_NAME,
    PROVENANCE_SPRITE_FIELDS,
    SPRITES_MANIFEST_NAME,
    STUDIO_ENTRYPOINTS,
    STUDIO_MODULES,
    BearClipName,
    BearGripEvents,
    BearProvenanceSprites,
    BearSpriteManifest,
    compute_frames_digest,
    decode_bear_manifest,
    decode_provenance_sprites,
    encode_bear_manifest,
    expected_sprite_files,
    verify_bear_directory,
    verify_blender_studio,
)
from fairy_art.cli import run
from fairy_art.errors import AnimationFileMissingError, AssetFileChangedError
from fairy_art.record import RecordMalformedError, sha256_hex

ART = Path(__file__).resolve().parents[1]
REPO = ART.parent
REAL_BEAR = REPO / "app" / "static" / "bear"
REAL_STUDIO = ART / "blender"


def _sample_clips() -> dict[BearClipName, int]:
    return {
        BearClipName.IDLE: 2,
        BearClipName.LOOK: 1,
        BearClipName.WAVE: 2,
        BearClipName.TURN_R: 1,
        BearClipName.TURN_L: 1,
        BearClipName.STOP_R: 1,
        BearClipName.STOP_L: 1,
        BearClipName.WALK_R: 2,
        BearClipName.WALK_L: 2,
        BearClipName.SIT_DOWN: 2,
        BearClipName.STAND_UP: 2,
        BearClipName.SIT_IDLE: 2,
        BearClipName.SIT_LOOK_L: 1,
        BearClipName.SIT_LOOK_R: 1,
        BearClipName.SIT_FEET: 1,
        BearClipName.SIT_PAT: 1,
        BearClipName.SIT_WAVE: 1,
        BearClipName.GRAB_R: 2,
        BearClipName.GRAB_L: 2,
        BearClipName.CARRY_WALK_R: 2,
        BearClipName.CARRY_WALK_L: 2,
        BearClipName.CARRY_TURN_R: 1,
        BearClipName.CARRY_TURN_L: 1,
        BearClipName.CARRY_STOP_R: 1,
        BearClipName.CARRY_STOP_L: 1,
        BearClipName.CARRY_IDLE: 2,
        BearClipName.CARRY_RELEASE: 2,
    }


def _sample_manifest() -> BearSpriteManifest:
    clips = _sample_clips()
    return BearSpriteManifest(
        fps=12,
        frame_heights_per_bear=1.15,
        frame_aspect=1.25,
        ground_in_frame=0.92,
        walk_advance=(0.0, 0.05),
        turn_advance=(0.02,),
        stop_advance=(0.01,),
        clips=clips,
        paw_anchors={clip: tuple((0.5, 0.4) for _ in range(clips[clip])) for clip in CARRY_CLIPS},
        grip_events=BearGripEvents(grab_contact_frame=1, release_frame=0),
    )


def _sample_doc() -> dict[str, object]:
    manifest = _sample_manifest()
    return {
        "fps": manifest["fps"],
        "frame_heights_per_bear": manifest["frame_heights_per_bear"],
        "frame_aspect": manifest["frame_aspect"],
        "ground_in_frame": manifest["ground_in_frame"],
        "walk_advance": list(manifest["walk_advance"]),
        "turn_advance": list(manifest["turn_advance"]),
        "stop_advance": list(manifest["stop_advance"]),
        "clips": {clip.value: count for clip, count in manifest["clips"].items()},
        "paw_anchors": {
            clip.value: [[u, v] for u, v in manifest["paw_anchors"][clip]] for clip in CARRY_CLIPS
        },
        "grip_events": {
            "grab_contact_frame": manifest["grip_events"]["grab_contact_frame"],
            "release_frame": manifest["grip_events"]["release_frame"],
        },
    }


def _provenance_doc(frames: int, manifest_sha: str, frames_sha: str) -> dict[str, object]:
    return {
        "sprites": {
            "file": SPRITES_MANIFEST_NAME,
            "frames": frames,
            "manifestSha256": manifest_sha,
            "framesSha256": frames_sha,
        }
    }


def _make_bear_dir(root: Path, name: str = "bear") -> tuple[Path, BearSpriteManifest, str, str]:
    bear_dir = root / name
    bear_dir.mkdir(parents=True)
    manifest = _sample_manifest()
    manifest_bytes = encode_bear_manifest(manifest).encode("utf-8")
    (bear_dir / SPRITES_MANIFEST_NAME).write_bytes(manifest_bytes)
    names = expected_sprite_files(manifest)
    for index, filename in enumerate(names):
        (bear_dir / filename).write_bytes(f"webp-frame-{index}-{filename}".encode())
    manifest_sha = sha256_hex(manifest_bytes)
    frames_sha = compute_frames_digest(bear_dir, names)
    prov = _provenance_doc(len(names), manifest_sha, frames_sha)
    (bear_dir / PROVENANCE_NAME).write_text(json.dumps(prov, indent=2), encoding="utf-8")
    return bear_dir, manifest, manifest_sha, frames_sha


def _make_studio_dir(root: Path) -> Path:
    studio = root / "blender"
    studio.mkdir(parents=True)
    for name in STUDIO_MODULES:
        body = (
            "def main() -> None:\n    pass\n\ndef render_sprites() -> None:\n    pass\n"
            if name in ("bear_studio.py",)
            else "X = 1\n"
        )
        (studio / name).write_text(body, encoding="utf-8")
    return studio


def _set_top(key: str, value: object) -> Callable[[dict[str, object]], None]:
    def mutate(doc: dict[str, object]) -> None:
        doc[key] = value

    return mutate


def _set_clip(key: str, value: object) -> Callable[[dict[str, object]], None]:
    def mutate(doc: dict[str, object]) -> None:
        clips = doc["clips"]
        assert isinstance(clips, dict)
        clips[key] = value

    return mutate


def _drop_clip(key: str) -> Callable[[dict[str, object]], None]:
    def mutate(doc: dict[str, object]) -> None:
        clips = doc["clips"]
        assert isinstance(clips, dict)
        del clips[key]

    return mutate


def _set_anchor(key: str, value: object) -> Callable[[dict[str, object]], None]:
    def mutate(doc: dict[str, object]) -> None:
        anchors = doc["paw_anchors"]
        assert isinstance(anchors, dict)
        anchors[key] = value

    return mutate


def _set_grip(key: str, value: object) -> Callable[[dict[str, object]], None]:
    def mutate(doc: dict[str, object]) -> None:
        events = doc["grip_events"]
        assert isinstance(events, dict)
        events[key] = value

    return mutate


def test_documented_constants() -> None:
    """Every contract constant matches the committed studio and bear layout."""
    assert SPRITES_MANIFEST_NAME == "sprites.json"
    assert PROVENANCE_NAME == "provenance.json"
    assert MANIFEST_FIELDS == (
        "fps",
        "frame_heights_per_bear",
        "frame_aspect",
        "ground_in_frame",
        "walk_advance",
        "turn_advance",
        "stop_advance",
        "clips",
        "paw_anchors",
        "grip_events",
    )
    assert GRIP_EVENT_FIELDS == ("grab_contact_frame", "release_frame")
    assert PROVENANCE_SPRITE_FIELDS == ("file", "frames", "manifestSha256", "framesSha256")
    assert STUDIO_MODULES == ("bear_mesh.py", "bear_groom.py", "bear_poses.py", "bear_studio.py")
    assert STUDIO_ENTRYPOINTS == ("main", "render_sprites")
    assert CLIP_NAMES == tuple(clip.value for clip in BearClipName)
    assert CARRY_CLIP_NAMES == (
        "grabR",
        "grabL",
        "carryWalkR",
        "carryWalkL",
        "carryTurnR",
        "carryTurnL",
        "carryStopR",
        "carryStopL",
        "carryIdle",
        "carryRelease",
    )


def test_encode_decode_manifest_round_trip_property() -> None:
    """Forty generated manifests survive encode -> decode losslessly with exact key order."""
    rng = random.Random(20261206)
    for _ in range(40):
        walk_len = rng.randint(1, 16)
        turn_len = rng.randint(1, 12)
        stop_len = rng.randint(1, 12)
        grab_len = rng.randint(2, 10)
        rel_len = rng.randint(2, 10)
        advances = tuple(
            0.0 if index == 0 else round(rng.uniform(0.001, 0.25), 5) for index in range(walk_len)
        )
        turn_advances = tuple(round(rng.uniform(0.0, 0.15), 5) for _ in range(turn_len))
        stop_advances = tuple(round(rng.uniform(0.0, 0.15), 5) for _ in range(stop_len))
        clips: dict[BearClipName, int] = {
            BearClipName.IDLE: rng.randint(1, 24),
            BearClipName.LOOK: rng.randint(1, 24),
            BearClipName.WAVE: rng.randint(1, 30),
            BearClipName.TURN_R: turn_len,
            BearClipName.TURN_L: turn_len,
            BearClipName.STOP_R: stop_len,
            BearClipName.STOP_L: stop_len,
            BearClipName.WALK_R: walk_len,
            BearClipName.WALK_L: walk_len,
            BearClipName.SIT_DOWN: rng.randint(1, 12),
            BearClipName.STAND_UP: rng.randint(1, 14),
            BearClipName.SIT_IDLE: rng.randint(1, 24),
            BearClipName.SIT_LOOK_L: rng.randint(1, 20),
            BearClipName.SIT_LOOK_R: rng.randint(1, 20),
            BearClipName.SIT_FEET: rng.randint(1, 20),
            BearClipName.SIT_PAT: rng.randint(1, 24),
            BearClipName.SIT_WAVE: rng.randint(1, 24),
            BearClipName.GRAB_R: grab_len,
            BearClipName.GRAB_L: grab_len,
            BearClipName.CARRY_WALK_R: walk_len,
            BearClipName.CARRY_WALK_L: walk_len,
            BearClipName.CARRY_TURN_R: turn_len,
            BearClipName.CARRY_TURN_L: turn_len,
            BearClipName.CARRY_STOP_R: stop_len,
            BearClipName.CARRY_STOP_L: stop_len,
            BearClipName.CARRY_IDLE: rng.randint(1, 16),
            BearClipName.CARRY_RELEASE: rel_len,
        }
        paw_anchors = {
            clip: tuple(
                (round(rng.uniform(0.05, 0.95), 5), round(rng.uniform(0.05, 0.95), 5))
                for _ in range(clips[clip])
            )
            for clip in CARRY_CLIPS
        }
        manifest = BearSpriteManifest(
            fps=rng.randint(1, 60),
            frame_heights_per_bear=round(rng.uniform(0.5, 3.0), 6),
            frame_aspect=round(rng.uniform(0.5, 2.5), 6),
            ground_in_frame=round(rng.uniform(0.05, 0.99), 6),
            walk_advance=advances,
            turn_advance=turn_advances,
            stop_advance=stop_advances,
            clips=clips,
            paw_anchors=paw_anchors,
            grip_events=BearGripEvents(
                grab_contact_frame=rng.randint(0, grab_len - 1),
                release_frame=rng.randint(0, rel_len - 1),
            ),
        )
        encoded = encode_bear_manifest(manifest)
        assert encoded.endswith("\n")
        assert '\n  "fps": ' in encoded
        raw_parsed: object = json.loads(encoded)
        parsed = require_mapping(raw_parsed, "generated.json")
        assert tuple(parsed) == MANIFEST_FIELDS
        assert decode_bear_manifest(encoded, "generated.json") == manifest


def test_decode_manifest_refuses_wrong_field_order() -> None:
    """Top-level keys must match MANIFEST_FIELDS in exact order."""
    raw = _sample_doc()
    reordered = {"clips": raw["clips"], **{k: raw[k] for k in MANIFEST_FIELDS if k != "clips"}}
    with pytest.raises(RecordMalformedError, match=r"holds \['clips'.*not \['fps'"):
        decode_bear_manifest(json.dumps(reordered), "sprites.json")


@pytest.mark.parametrize(
    ("mutator", "pattern"),
    [
        (_set_top("fps", 0), "fps must be positive, got 0"),
        (_set_top("fps", -3), "fps must be positive, got -3"),
        (_set_top("frame_heights_per_bear", 0.0), "frame_heights_per_bear must be positive, got 0"),
        (_set_top("frame_heights_per_bear", -0.5), "frame_heights_per_bear must be positive"),
        (_set_top("frame_heights_per_bear", float("nan")), "frame_heights_per_bear must be finite"),
        (_set_top("frame_aspect", 0.0), "frame_aspect must be positive, got 0"),
        (_set_top("frame_aspect", -1.0), "frame_aspect must be positive"),
        (_set_top("frame_aspect", float("inf")), "frame_aspect must be finite"),
        (_set_top("ground_in_frame", 0.0), r"ground_in_frame must lie in \(0, 1\), got 0\.0"),
        (_set_top("ground_in_frame", -0.1), r"ground_in_frame must lie in \(0, 1\), got -0\.1"),
        (_set_top("ground_in_frame", 1.0), r"ground_in_frame must lie in \(0, 1\), got 1\.0"),
        (_set_top("ground_in_frame", 1.2), r"ground_in_frame must lie in \(0, 1\), got 1\.2"),
        (_set_top("walk_advance", [0.0, -0.01]), r"walk_advance\[1\] must be non-negative"),
        (_set_top("walk_advance", [float("nan"), 0.05]), r"walk_advance\[0\] must be finite"),
        (_set_clip("idle", 0), r"clips\.idle must be positive, got 0"),
        (_drop_clip("look"), r"clips holds .* not "),
        (_set_clip("walkR", 3), r"walk_advance has 2 entries, not walkR's 3"),
        (_set_clip("walkL", 3), r"walk_advance has 2 entries, not walkL's 3"),
        (_set_clip("carryWalkR", 3), r"walk_advance has 2 entries, not carryWalkR's 3"),
        (_set_clip("turnR", 3), r"turn_advance has 1 entries, not turnR's 3"),
        (_set_clip("carryTurnL", 3), r"turn_advance has 1 entries, not carryTurnL's 3"),
        (_set_top("turn_advance", [0.01, 0.02]), r"turn_advance has 2 entries, not turnR's 1"),
        (_set_clip("stopL", 3), r"stop_advance has 1 entries, not stopL's 3"),
        (_set_clip("carryStopR", 3), r"stop_advance has 1 entries, not carryStopR's 3"),
        (_set_anchor("grabR", [[0.5, 0.4]]), r"paw_anchors\.grabR has 1 entries, not 2"),
        (
            _set_anchor("grabR", [[0.5], [0.5, 0.4]]),
            r"paw_anchors\.grabR\[0\] must have 2 coordinates, got 1",
        ),
        (
            _set_anchor("grabR", [[0.0, 0.4], [0.5, 0.4]]),
            r"paw_anchors\.grabR\[0\]\[0\] must lie in \(0, 1\)",
        ),
        (
            _set_anchor("grabR", [[0.5, 1.0], [0.5, 0.4]]),
            r"paw_anchors\.grabR\[0\]\[1\] must lie in \(0, 1\)",
        ),
        (_set_clip("grabL", 3), r"paw_anchors\.grabL has 2 entries, not 3"),
        (_set_grip("grab_contact_frame", -1), r"grab_contact_frame must lie in \[0, 2\), got -1"),
        (_set_grip("grab_contact_frame", 2), r"grab_contact_frame must lie in \[0, 2\), got 2"),
        (_set_grip("release_frame", -1), r"release_frame must lie in \[0, 2\), got -1"),
        (_set_grip("release_frame", 2), r"release_frame must lie in \[0, 2\), got 2"),
    ],
)
def test_decode_manifest_refuses_invalid_bounds_and_counts(
    mutator: Callable[[dict[str, object]], None],
    pattern: str,
) -> None:
    """Every numeric boundary, finiteness rule, paw anchor, and clip count invariant is enforced."""
    doc = _sample_doc()
    mutator(doc)
    with pytest.raises(RecordMalformedError, match=pattern):
        decode_bear_manifest(json.dumps(doc, allow_nan=True), "sprites.json")


def test_decode_manifest_refuses_mismatched_grab_lengths() -> None:
    """grabR and grabL must hold the same number of frames."""
    doc = _sample_doc()
    clips = doc["clips"]
    anchors = doc["paw_anchors"]
    assert isinstance(clips, dict) and isinstance(anchors, dict)
    clips["grabL"] = 3
    anchors["grabL"] = [[0.5, 0.4], [0.5, 0.4], [0.5, 0.4]]
    with pytest.raises(RecordMalformedError, match=r"grabR \(2\) and grabL \(3\) differ"):
        decode_bear_manifest(json.dumps(doc), "sprites.json")


def test_decode_manifest_refuses_wrong_json_types() -> None:
    """Booleans and wrong JSON types fail with JSONTypeError."""
    doc = _sample_doc()
    doc["fps"] = True
    with pytest.raises(JSONTypeError):
        decode_bear_manifest(json.dumps(doc), "sprites.json")


def test_decode_provenance_sprites_checks_required_fields() -> None:
    """Valid provenance decodes cleanly; missing keys, wrong file, or bad hash fail."""
    digest_a = "a" * 64
    digest_b = "b" * 64
    sprites_entry: dict[str, object] = {
        "file": "sprites.json",
        "frames": 84,
        "manifestSha256": digest_a,
        "framesSha256": digest_b,
        "method": "Cycles",
    }
    payload: dict[str, object] = {"sprites": sprites_entry}
    expected_prov: BearProvenanceSprites = {
        "file": "sprites.json",
        "frames": 84,
        "manifest_sha256": digest_a,
        "frames_sha256": digest_b,
    }
    assert decode_provenance_sprites(json.dumps(payload), "provenance.json") == expected_prov
    with pytest.raises(RecordMalformedError, match="is missing 'sprites'"):
        decode_provenance_sprites("{}", "provenance.json")
    for missing_key in PROVENANCE_SPRITE_FIELDS:
        broken = {"sprites": {k: v for k, v in sprites_entry.items() if k != missing_key}}
        with pytest.raises(RecordMalformedError, match=f"sprites is missing '{missing_key}'"):
            decode_provenance_sprites(json.dumps(broken), "provenance.json")
    wrong_file = {"sprites": {**sprites_entry, "file": "other.json"}}
    with pytest.raises(
        RecordMalformedError, match=r"sprites\.file is 'other\.json', not 'sprites\.json'"
    ):
        decode_provenance_sprites(json.dumps(wrong_file), "provenance.json")
    for bad in ("not-a-sha", "a" * 63, "a" * 65, "A" * 64, "g" * 64):
        bad_hash = {"sprites": {**sprites_entry, "framesSha256": bad}}
        with pytest.raises(RecordMalformedError, match="not a lowercase SHA-256"):
            decode_provenance_sprites(json.dumps(bad_hash), "provenance.json")


def test_expected_sprite_files_and_digest_format(tmp_path: Path) -> None:
    """Expected filenames are sorted with zero-padded indices and match sha256sum format."""
    manifest = _sample_manifest()
    names = expected_sprite_files(manifest)
    expected_total = sum(manifest["clips"].values())
    assert len(names) == expected_total
    assert names == tuple(sorted(names))
    assert "spr_grabR_00.webp" in names
    assert "spr_carryWalkR_01.webp" in names
    assert "spr_carryRelease_01.webp" in names
    bear_dir, _, _, _ = _make_bear_dir(tmp_path)
    expected_lines = "".join(
        f"{sha256_hex((bear_dir / name).read_bytes())}  {name}\n" for name in names
    )
    assert compute_frames_digest(bear_dir, names) == sha256_hex(expected_lines.encode("utf-8"))


def test_verify_bear_directory_accepts_valid_and_refuses_every_drift(tmp_path: Path) -> None:
    """Every missing file, count mismatch, hash drift, or stray sprite frame is refused."""
    bear_dir, manifest, _, _ = _make_bear_dir(tmp_path, "good")
    assert verify_bear_directory(bear_dir) == manifest
    total = len(expected_sprite_files(manifest))

    no_manifest, _, _, _ = _make_bear_dir(tmp_path, "no-manifest")
    (no_manifest / SPRITES_MANIFEST_NAME).unlink()
    with pytest.raises(AnimationFileMissingError, match=r"sprites\.json is not present"):
        verify_bear_directory(no_manifest)

    no_prov, _, _, _ = _make_bear_dir(tmp_path, "no-prov")
    (no_prov / PROVENANCE_NAME).unlink()
    with pytest.raises(AnimationFileMissingError, match=r"provenance\.json is not present"):
        verify_bear_directory(no_prov)

    bad_count, _, manifest_sha, frames_sha = _make_bear_dir(tmp_path, "bad-count")
    prov = _provenance_doc(99, manifest_sha, frames_sha)
    (bad_count / PROVENANCE_NAME).write_text(json.dumps(prov), encoding="utf-8")
    with pytest.raises(
        RecordMalformedError, match=rf"sprites\.frames is 99, not manifest total {total}"
    ):
        verify_bear_directory(bad_count)

    changed_manifest, _, _, _ = _make_bear_dir(tmp_path, "changed-manifest")
    (changed_manifest / SPRITES_MANIFEST_NAME).write_text(
        encode_bear_manifest(manifest) + "\n", encoding="utf-8"
    )
    with pytest.raises(AssetFileChangedError, match=r"sprites\.json is "):
        verify_bear_directory(changed_manifest)

    extra_frame, _, _, _ = _make_bear_dir(tmp_path, "extra-frame")
    (extra_frame / "spr_bonus_00.webp").write_bytes(b"extra")
    with pytest.raises(RecordMalformedError, match=r"unexpected sprite frames: \['spr_bonus_00"):
        verify_bear_directory(extra_frame)

    missing_frame, _, _, _ = _make_bear_dir(tmp_path, "missing-frame")
    (missing_frame / "spr_idle_00.webp").unlink()
    with pytest.raises(AnimationFileMissingError, match=r"spr_idle_00\.webp is not present"):
        verify_bear_directory(missing_frame)

    changed_frame, _, _, _ = _make_bear_dir(tmp_path, "changed-frame")
    (changed_frame / "spr_wave_01.webp").write_bytes(b"tampered")
    with pytest.raises(AssetFileChangedError, match="sprite frames digest is "):
        verify_bear_directory(changed_frame)


def test_verify_blender_studio_checks_modules_syntax_and_entrypoints(tmp_path: Path) -> None:
    """Missing modules, syntax errors, and omitted studio entry points are all refused."""
    studio = _make_studio_dir(tmp_path / "good")
    assert verify_blender_studio(studio) == tuple(studio / name for name in STUDIO_MODULES)

    missing = _make_studio_dir(tmp_path / "missing")
    (missing / "bear_groom.py").unlink()
    with pytest.raises(AnimationFileMissingError, match=r"bear_groom\.py is not present"):
        verify_blender_studio(missing)

    bad_syntax = _make_studio_dir(tmp_path / "syntax")
    (bad_syntax / "bear_poses.py").write_text("def broken(:\n", encoding="utf-8")
    with pytest.raises(SyntaxError):
        verify_blender_studio(bad_syntax)

    no_entry = _make_studio_dir(tmp_path / "no-entry")
    (no_entry / "bear_studio.py").write_text("def main() -> None:\n    pass\n", encoding="utf-8")
    with pytest.raises(
        RecordMalformedError, match=r"missing studio entry points: \['render_sprites'\]"
    ):
        verify_blender_studio(no_entry)


def test_real_repository_bear_sprites_and_blender_studio_verify() -> None:
    """The committed bear sprites, paw anchors, provenance, and 4 studio modules verify cleanly."""
    modules = verify_blender_studio(REAL_STUDIO)
    assert [path.name for path in modules] == list(STUDIO_MODULES)
    manifest = verify_bear_directory(REAL_BEAR)
    assert manifest["fps"] == 12
    assert manifest["frame_aspect"] == 1.25
    assert len(manifest["walk_advance"]) == manifest["clips"][BearClipName.WALK_R]
    assert len(manifest["turn_advance"]) == manifest["clips"][BearClipName.TURN_R]
    assert len(manifest["stop_advance"]) == manifest["clips"][BearClipName.STOP_R]
    for clip in CARRY_CLIPS:
        assert len(manifest["paw_anchors"][clip]) == manifest["clips"][clip]
    assert manifest["grip_events"]["grab_contact_frame"] == 5
    assert manifest["grip_events"]["release_frame"] == 2
    assert len(expected_sprite_files(manifest)) == sum(manifest["clips"].values())


@pytest.mark.parametrize("count", [1, 2])
def test_cli_verify_bear_reports_each_directory(tmp_path: Path, count: int) -> None:
    """``verify-bear`` accepts one or more bear directories and reports frame and module counts."""
    studio = _make_studio_dir(tmp_path / "s")
    bears = [_make_bear_dir(tmp_path, f"b{index}")[0] for index in range(count)]
    total = sum(_sample_clips().values())
    lines = run(["verify-bear", "--studio", str(studio), *map(str, bears)])
    assert lines == [f"verified bear {bear}: {total} frames and 4 studio modules" for bear in bears]


def test_cli_verify_bear_runs_as_python_minus_m_on_committed_bear() -> None:
    """The real invocation the Makefile makes, as a child process."""
    manifest = verify_bear_directory(REAL_BEAR)
    total = len(expected_sprite_files(manifest))
    done = subprocess.run(
        [sys.executable, "-m", "fairy_art", "verify-bear", "--studio", "blender", str(REAL_BEAR)],
        cwd=ART,
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    assert done.stdout.strip() == f"verified bear {REAL_BEAR}: {total} frames and 4 studio modules"
