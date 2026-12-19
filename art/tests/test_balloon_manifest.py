"""Christmas balloon manifest and birthday-studio isolation tests."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from mcp_shared_py.validation_containers import require_list, require_mapping

from fairy_art.balloon_manifest import (
    BALLOON_MANIFEST_NAME,
    BALLOON_SPRITES_DIR,
    BIRTHDAY_OVERWRITE_CODE,
    BIRTHDAY_SPRITES_SCRIPT,
    EXPECTED_BANNER_SLOTS,
    PNG_SIGNATURE,
    decode_balloon_manifest,
    verify_balloon_directory,
    verify_birthday_isolation,
)
from fairy_art.errors import AnimationFileMissingError, AssetFileChangedError
from fairy_art.record import RecordMalformedError, sha256_hex

ART = Path(__file__).resolve().parents[1]
REAL_BALLOONS = ART.parent / "assets" / "balloons"
REAL_STUDIO = ART / "blender"

BIRTHDAY_SLOTS: tuple[str, ...] = (
    "01_H",
    "02_A",
    "03_P",
    "04_P",
    "05_Y",
    "06_B",
    "07_I",
    "08_R",
    "09_T",
    "10_H",
    "11_D",
    "12_A",
    "13_Y",
)


def _make_valid_manifest_doc() -> dict[str, object]:
    letters: list[dict[str, object]] = []
    for index, (slot_id, role, row) in enumerate(EXPECTED_BANNER_SLOTS):
        letters.append(
            {
                "id": slot_id,
                "image": f"{BALLOON_SPRITES_DIR}/{slot_id}.png",
                "role": role,
                "row": row,
                "x": 100 + index * 10,
                "y": 200,
                "width": 120,
                "height": 160,
                "colliders": [{"x": 4, "y": 4, "width": 112, "height": 8}],
            }
        )
    return {
        "version": 1,
        "stageWidth": 1800,
        "stageHeight": 1800,
        "pixelRatio": 2,
        "letters": letters,
    }


def _build_fixture_balloons(target: Path) -> dict[str, object]:
    sprites_dir = target / BALLOON_SPRITES_DIR
    sprites_dir.mkdir(parents=True, exist_ok=True)
    doc = _make_valid_manifest_doc()
    (target / BALLOON_MANIFEST_NAME).write_text(json.dumps(doc), encoding="utf-8")
    for slot_id, _role, _row in EXPECTED_BANNER_SLOTS:
        (sprites_dir / f"{slot_id}.png").write_bytes(PNG_SIGNATURE + slot_id.encode("ascii"))
    return doc


def _snapshot_tree(balloons_dir: Path) -> dict[str, str]:
    snapshot = {
        BALLOON_MANIFEST_NAME: sha256_hex((balloons_dir / BALLOON_MANIFEST_NAME).read_bytes())
    }
    for slot_id, _role, _row in EXPECTED_BANNER_SLOTS:
        rel = f"{BALLOON_SPRITES_DIR}/{slot_id}.png"
        snapshot[rel] = sha256_hex((balloons_dir / rel).read_bytes())
    return snapshot


def _write_birthday_stubs(stubs_dir: Path) -> None:
    stubs_dir.mkdir(parents=True, exist_ok=True)
    (stubs_dir / "numpy.py").write_text(
        "bool_ = bool\n"
        "float32 = float\n"
        "class _Arr:\n"
        "    def __init__(self, shape, data=None):\n"
        "        self.shape = shape\n"
        "        self._data = data\n"
        "    def reshape(self, *dims):\n"
        "        return self\n"
        "    def __getitem__(self, item):\n"
        "        return self\n"
        "    def mean(self, axis=None):\n"
        "        return self\n"
        "    def __gt__(self, other):\n"
        "        return self\n"
        "    def __and__(self, other):\n"
        "        return self\n"
        "    def __or__(self, other):\n"
        "        return self\n"
        "def pad(mask, padding):\n"
        "    return _Arr((mask.shape[0] + padding * 2, mask.shape[1] + padding * 2))\n"
        "def empty(size, dtype=None):\n"
        "    return _Arr((size,))\n"
        "def count_nonzero(arr):\n"
        "    return 100\n"
        "def max(arr):\n"
        "    return 0\n",
        encoding="utf-8",
    )
    (stubs_dir / "bpy.py").write_text(
        "from pathlib import Path\n"
        "class _Obj:\n"
        "    def __init__(self, name):\n"
        "        self.name = name\n"
        "        self.type = 'MESH'\n"
        "        self.visible_camera = True\n"
        "class _ImageSettings:\n"
        "    color_mode = 'RGBA'\n"
        "class _Render:\n"
        "    film_transparent = False\n"
        "    resolution_x = 0\n"
        "    resolution_y = 0\n"
        "    resolution_percentage = 0\n"
        "    use_border = False\n"
        "    use_crop_to_border = False\n"
        "    use_persistent_data = False\n"
        "    border_min_x = 0.0\n"
        "    border_max_x = 0.0\n"
        "    border_min_y = 0.0\n"
        "    border_max_y = 0.0\n"
        "    filepath = ''\n"
        "    image_settings = _ImageSettings()\n"
        "class _Scene:\n"
        "    render = _Render()\n"
        "    objects = []\n"
        "    def frame_set(self, n):\n"
        "        pass\n"
        "class _Context:\n"
        "    scene = _Scene()\n"
        "class _Pixels:\n"
        "    def foreach_get(self, buf):\n"
        "        pass\n"
        "class _Image:\n"
        "    def __init__(self, size):\n"
        "        self.size = size\n"
        "        self.pixels = _Pixels()\n"
        "class _Images:\n"
        "    def load(self, path, check_existing=False):\n"
        "        return _Image((44, 44))\n"
        "    def remove(self, image):\n"
        "        pass\n"
        "class _Objects(dict):\n"
        "    def __missing__(self, key):\n"
        "        obj = _Obj(key)\n"
        "        self[key] = obj\n"
        "        context.scene.objects.append(obj)\n"
        "        return obj\n"
        "class _Data:\n"
        "    images = _Images()\n"
        "    objects = _Objects()\n"
        "class _RenderOps:\n"
        "    def render(self, write_still=True):\n"
        "        Path(context.scene.render.filepath).write_bytes(\n"
        "            b'\\x89PNG\\r\\n\\x1a\\nBIRTHDAY'\n"
        "        )\n"
        "class _Ops:\n"
        "    render = _RenderOps()\n"
        "context = _Context()\n"
        "data = _Data()\n"
        "ops = _Ops()\n",
        encoding="utf-8",
    )
    (stubs_dir / "balloon_reference.py").write_text(
        "from dataclasses import dataclass\n"
        "import numpy as np\n"
        "@dataclass(frozen=True)\n"
        "class Letter:\n"
        "    name: str\n"
        "    bounds: tuple[int, int, int, int]\n"
        "@dataclass(frozen=True)\n"
        "class Rect:\n"
        "    x: int\n"
        "    y: int\n"
        "    width: int\n"
        "    height: int\n"
        f"LETTERS = [Letter(n, (10, 10, 20, 20)) for n in {list(BIRTHDAY_SLOTS)!r}]\n"
        "def trace(reference):\n"
        "    return [np.pad(np._Arr((10, 10)), 0) for _ in LETTERS]\n"
        "def collision_rectangles(mask):\n"
        "    return [Rect(0, 0, 10, 8)]\n",
        encoding="utf-8",
    )


def _run_birthday_script(
    out_dir: Path,
    reference: Path,
    stubs_dir: Path,
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(stubs_dir)
    return subprocess.run(
        [
            sys.executable,
            "-P",
            str(REAL_STUDIO / BIRTHDAY_SPRITES_SCRIPT),
            "--",
            "--reference",
            str(reference),
            "--out",
            str(out_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def test_real_shipped_balloon_directory_verifies() -> None:
    """The committed assets/balloons directory matches the 15-slot Christmas banner and guard."""
    manifest = verify_balloon_directory(REAL_BALLOONS)
    assert manifest["version"] == 1
    assert manifest["stage_width"] == 1800
    assert manifest["stage_height"] == 1800
    assert manifest["pixel_ratio"] == 2
    assert len(manifest["slots"]) == 15
    for slot, (expected_id, expected_role, expected_row) in zip(
        manifest["slots"], EXPECTED_BANNER_SLOTS, strict=True
    ):
        assert slot["id"] == expected_id
        assert slot["image"] == f"sprites/{expected_id}.png"
        assert slot["role"] == expected_role
        assert slot["row"] == expected_row
        assert slot["width"] >= 1
        assert slot["height"] >= 1
        assert slot["collider_count"] >= 1
    assert verify_birthday_isolation(REAL_STUDIO, REAL_BALLOONS) == (
        REAL_STUDIO / BIRTHDAY_SPRITES_SCRIPT
    )


def test_birthday_build_cannot_overwrite_shipped_banner_and_writes_to_birthday_dir(
    tmp_path: Path,
) -> None:
    """Running balloon_sprites.py refuses the banner dir and isolates outputs under birthday/."""
    balloons = tmp_path / "balloons"
    shutil.copytree(REAL_BALLOONS / BALLOON_SPRITES_DIR, balloons / BALLOON_SPRITES_DIR)
    shutil.copy2(REAL_BALLOONS / BALLOON_MANIFEST_NAME, balloons / BALLOON_MANIFEST_NAME)
    reference = tmp_path / "happy-birthday.png"
    reference.write_bytes(PNG_SIGNATURE)
    stubs_dir = tmp_path / "stubs"
    _write_birthday_stubs(stubs_dir)
    before = _snapshot_tree(balloons)

    # Broken invariant 1: pointing balloon_sprites.py directly at the shipped banner dir fails.
    refused = _run_birthday_script(balloons, reference, stubs_dir)
    assert refused.returncode != 0
    assert BIRTHDAY_OVERWRITE_CODE in refused.stderr
    assert _snapshot_tree(balloons) == before
    verify_balloon_directory(balloons)

    # Broken invariant 2: a directory holding merry-christmas.blend alone is also refused.
    blend_only = tmp_path / "blend_only"
    blend_only.mkdir()
    (blend_only / "merry-christmas.blend").write_bytes(b"BLENDER")
    refused_blend = _run_birthday_script(blend_only, reference, stubs_dir)
    assert refused_blend.returncode != 0
    assert BIRTHDAY_OVERWRITE_CODE in refused_blend.stderr

    # Documented invocation: --out <balloons>/birthday succeeds without touching parent banner.
    birthday_out = balloons / "birthday"
    built = _run_birthday_script(birthday_out, reference, stubs_dir)
    assert built.returncode == 0, built.stderr
    assert "BALLOON SPRITES: rendered 13 independent transparent letters at 2x" in built.stdout
    assert _snapshot_tree(balloons) == before
    verify_balloon_directory(balloons)

    birthday_raw: object = json.loads((birthday_out / "sprites.json").read_text(encoding="utf-8"))
    birthday_doc = require_mapping(birthday_raw, "birthday.sprites")
    assert birthday_doc["stageWidth"] == 1200
    birthday_letters = require_list(birthday_doc["letters"], "birthday.letters")
    birthday_ids: list[object] = [
        require_mapping(entry, "birthday.letter")["id"] for entry in birthday_letters
    ]
    assert birthday_ids == list(BIRTHDAY_SLOTS)
    assert (birthday_out / "sprites" / "05_Y.png").is_file()
    assert (birthday_out / "sprites" / "08_R.png").is_file()
    assert (birthday_out / "sprites-verification.json").is_file()

    # Re-running against the existing birthday directory remains idempotent.
    rebuilt = _run_birthday_script(birthday_out, reference, stubs_dir)
    assert rebuilt.returncode == 0, rebuilt.stderr
    assert _snapshot_tree(balloons) == before


def test_decode_balloon_manifest_rejects_wrong_metadata_and_birthday_layout() -> None:
    """Exact boundary dimensions pass; wrong metadata or 13-letter birthday count are refused."""
    min_doc = _make_valid_manifest_doc()
    min_letters = min_doc["letters"]
    assert isinstance(min_letters, list)
    min_first = min_letters[0]
    assert isinstance(min_first, dict)
    min_first["x"] = 0
    min_first["y"] = 0
    min_first["width"] = 1
    min_first["height"] = 1
    min_colliders: list[dict[str, int]] = [{"x": 0, "y": 0, "width": 1, "height": 1}]
    min_first["colliders"] = min_colliders
    parsed_min = decode_balloon_manifest(json.dumps(min_doc), "sprites.json")
    assert parsed_min["slots"][0] == {
        "id": "01_M",
        "image": "sprites/01_M.png",
        "role": "letter",
        "row": 0,
        "x": 0,
        "y": 0,
        "width": 1,
        "height": 1,
        "collider_count": 1,
    }

    for field, bad_value in (
        ("version", 2),
        ("stageWidth", 1200),
        ("stageHeight", 1200),
        ("pixelRatio", 1),
    ):
        doc = _make_valid_manifest_doc()
        doc[field] = bad_value
        with pytest.raises(RecordMalformedError, match=field):
            decode_balloon_manifest(json.dumps(doc), "sprites.json")

    birthday_doc = _make_valid_manifest_doc()
    raw_letters = birthday_doc["letters"]
    assert isinstance(raw_letters, list)
    birthday_doc["letters"] = raw_letters[:13]
    with pytest.raises(RecordMalformedError, match="letters has 13 entries, not 15"):
        decode_balloon_manifest(json.dumps(birthday_doc), "sprites.json")


def test_decode_balloon_manifest_rejects_bad_slot_fields_and_colliders() -> None:
    """Wrong id, image, role, row, non-positive size, or empty/invalid colliders are refused."""
    doc_id = _make_valid_manifest_doc()
    letters_id = doc_id["letters"]
    assert isinstance(letters_id, list)
    first_id = letters_id[0]
    assert isinstance(first_id, dict)
    first_id["id"] = "01_H"
    with pytest.raises(RecordMalformedError, match=r"letters\[0\]\.id"):
        decode_balloon_manifest(json.dumps(doc_id), "sprites.json")

    doc_img = _make_valid_manifest_doc()
    letters_img = doc_img["letters"]
    assert isinstance(letters_img, list)
    first_img = letters_img[0]
    assert isinstance(first_img, dict)
    first_img["image"] = "sprites/wrong.png"
    with pytest.raises(RecordMalformedError, match=r"letters\[0\]\.image"):
        decode_balloon_manifest(json.dumps(doc_img), "sprites.json")

    doc_role = _make_valid_manifest_doc()
    letters_role = doc_role["letters"]
    assert isinstance(letters_role, list)
    first_role = letters_role[0]
    assert isinstance(first_role, dict)
    first_role["role"] = "heart"
    with pytest.raises(RecordMalformedError, match=r"letters\[0\]\.role"):
        decode_balloon_manifest(json.dumps(doc_role), "sprites.json")

    doc_row = _make_valid_manifest_doc()
    letters_row = doc_row["letters"]
    assert isinstance(letters_row, list)
    first_row = letters_row[0]
    assert isinstance(first_row, dict)
    first_row["row"] = 1
    with pytest.raises(RecordMalformedError, match=r"letters\[0\]\.row"):
        decode_balloon_manifest(json.dumps(doc_row), "sprites.json")

    doc_heart_row = _make_valid_manifest_doc()
    letters_heart = doc_heart_row["letters"]
    assert isinstance(letters_heart, list)
    heart_entry = letters_heart[14]
    assert isinstance(heart_entry, dict)
    heart_entry["row"] = 0
    with pytest.raises(RecordMalformedError, match=r"letters\[14\]\.row must be null"):
        decode_balloon_manifest(json.dumps(doc_heart_row), "sprites.json")

    doc_dim = _make_valid_manifest_doc()
    letters_dim = doc_dim["letters"]
    assert isinstance(letters_dim, list)
    first_dim = letters_dim[0]
    assert isinstance(first_dim, dict)
    first_dim["width"] = 0
    with pytest.raises(RecordMalformedError, match=r"letters\[0\]\.width must be positive"):
        decode_balloon_manifest(json.dumps(doc_dim), "sprites.json")

    doc_empty_col = _make_valid_manifest_doc()
    letters_col = doc_empty_col["letters"]
    assert isinstance(letters_col, list)
    first_col = letters_col[0]
    assert isinstance(first_col, dict)
    empty_colliders: list[dict[str, int]] = []
    first_col["colliders"] = empty_colliders
    with pytest.raises(RecordMalformedError, match=r"letters\[0\]\.colliders must be non-empty"):
        decode_balloon_manifest(json.dumps(doc_empty_col), "sprites.json")

    doc_bad_col = _make_valid_manifest_doc()
    letters_bad_col = doc_bad_col["letters"]
    assert isinstance(letters_bad_col, list)
    first_bad_col = letters_bad_col[0]
    assert isinstance(first_bad_col, dict)
    bad_colliders: list[dict[str, int]] = [{"x": 0, "y": 0, "width": 10, "height": 0}]
    first_bad_col["colliders"] = bad_colliders
    with pytest.raises(
        RecordMalformedError, match=r"letters\[0\]\.colliders\[0\]\.height must be positive"
    ):
        decode_balloon_manifest(json.dumps(doc_bad_col), "sprites.json")


def test_verify_balloon_directory_missing_corrupt_and_stray_files(tmp_path: Path) -> None:
    """Missing manifest, missing sprites dir/PNG, non-PNG header, and stray PNGs fail loud."""
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(AnimationFileMissingError, match=r"sprites\.json is not present"):
        verify_balloon_directory(empty)

    no_dir = tmp_path / "no_dir"
    no_dir.mkdir()
    (no_dir / BALLOON_MANIFEST_NAME).write_text(
        json.dumps(_make_valid_manifest_doc()), encoding="utf-8"
    )
    with pytest.raises(AnimationFileMissingError, match="sprites directory is not present"):
        verify_balloon_directory(no_dir)

    missing_png = tmp_path / "missing_png"
    _build_fixture_balloons(missing_png)
    (missing_png / BALLOON_SPRITES_DIR / "15_HEART.png").unlink()
    with pytest.raises(AnimationFileMissingError, match=r"sprites/15_HEART\.png is not present"):
        verify_balloon_directory(missing_png)

    bad_png = tmp_path / "bad_png"
    _build_fixture_balloons(bad_png)
    (bad_png / BALLOON_SPRITES_DIR / "01_M.png").write_bytes(b"NOT_A_PNG")
    with pytest.raises(RecordMalformedError, match="does not start with a PNG signature"):
        verify_balloon_directory(bad_png)

    stray_png = tmp_path / "stray_png"
    _build_fixture_balloons(stray_png)
    (stray_png / BALLOON_SPRITES_DIR / "01_H.png").write_bytes(PNG_SIGNATURE)
    with pytest.raises(RecordMalformedError, match=r"unexpected sprite files: \['01_H\.png'\]"):
        verify_balloon_directory(stray_png)


def test_verify_birthday_isolation_catches_unprotected_or_mutating_script(tmp_path: Path) -> None:
    """Missing script, zero-exit script, wrong-code script, or mutating script all fail."""
    balloons = tmp_path / "balloons"
    _build_fixture_balloons(balloons)

    missing_studio = tmp_path / "missing_studio"
    missing_studio.mkdir()
    with pytest.raises(AnimationFileMissingError, match=r"balloon_sprites\.py is not present"):
        verify_birthday_isolation(missing_studio, balloons)

    zero_studio = tmp_path / "zero_studio"
    zero_studio.mkdir()
    (zero_studio / BIRTHDAY_SPRITES_SCRIPT).write_text(
        f"import sys\nsys.stderr.write('{BIRTHDAY_OVERWRITE_CODE}\\n')\nsys.exit(0)\n",
        encoding="utf-8",
    )
    with pytest.raises(RecordMalformedError, match=rf"with {BIRTHDAY_OVERWRITE_CODE} \(exit 0\)"):
        verify_birthday_isolation(zero_studio, balloons)

    wrong_err_studio = tmp_path / "wrong_err_studio"
    wrong_err_studio.mkdir()
    (wrong_err_studio / BIRTHDAY_SPRITES_SCRIPT).write_text(
        "import sys\nsys.stderr.write('boom\\n')\nsys.exit(1)\n", encoding="utf-8"
    )
    with pytest.raises(RecordMalformedError, match=rf"with {BIRTHDAY_OVERWRITE_CODE} \(exit 1\)"):
        verify_birthday_isolation(wrong_err_studio, balloons)

    mutating_manifest_studio = tmp_path / "mutating_manifest_studio"
    mutating_manifest_studio.mkdir()
    (mutating_manifest_studio / BIRTHDAY_SPRITES_SCRIPT).write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "out = Path(sys.argv[sys.argv.index('--out') + 1])\n"
        "(out / 'sprites.json').write_text('{}', encoding='utf-8')\n"
        f"sys.stderr.write('{BIRTHDAY_OVERWRITE_CODE}\\n')\n"
        "sys.exit(1)\n",
        encoding="utf-8",
    )
    with pytest.raises(AssetFileChangedError, match=r"sprites\.json changed from "):
        verify_birthday_isolation(mutating_manifest_studio, balloons)

    balloons_png = tmp_path / "balloons_png"
    _build_fixture_balloons(balloons_png)
    mutating_png_studio = tmp_path / "mutating_png_studio"
    mutating_png_studio.mkdir()
    (mutating_png_studio / BIRTHDAY_SPRITES_SCRIPT).write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "out = Path(sys.argv[sys.argv.index('--out') + 1])\n"
        "(out / 'sprites' / '05_Y.png').write_bytes(b'\\x89PNG\\r\\n\\x1a\\nMUTATED')\n"
        f"sys.stderr.write('{BIRTHDAY_OVERWRITE_CODE}\\n')\n"
        "sys.exit(1)\n",
        encoding="utf-8",
    )
    with pytest.raises(AssetFileChangedError, match=r"sprites/05_Y\.png changed from "):
        verify_birthday_isolation(mutating_png_studio, balloons_png)
