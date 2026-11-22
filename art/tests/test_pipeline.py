"""Paint, derive and verify, on real asset directories and over a real socket."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from mcp_shared_py.event_poster import make_stdlib_http_post
from mcp_shared_py.gemini_image import (
    GEMINI_MODELS_URL,
    AspectRatio,
    GeminiImage,
    GeminiImageRefusedError,
    GeminiImageRequest,
    GeminiImageUsage,
    ImageMime,
    ImageSize,
    decode_gemini_image_request,
    encode_gemini_image_response,
)
from mcp_shared_py.testing_http import serving

from fairy_art.errors import (
    AssetAlreadyPaintedError,
    AssetFileChangedError,
    AssetNameMismatchError,
    AssetPlateStaleError,
    AssetUnpaintedError,
)
from fairy_art.frame import derive_plate
from fairy_art.pipeline import (
    MASTER_NAMES,
    PLATE_NAME,
    derive_asset,
    load_record,
    paint_asset,
    sha256_hex,
    verify_asset,
)
from fairy_art.record import RECORD_NAME, AssetRecord, FileRef, encode_record

from ._assets import make_asset, picture

_MASTER = picture((3200, 1440), "pink", "JPEG")


def test_a_master_derives_its_plate_and_the_record_names_it(tmp_path: Path) -> None:
    """The plate written is the master's derivation, named by its SHA-256."""
    asset = make_asset(tmp_path, "room", master=_MASTER)
    record = derive_asset(asset)
    plate = (asset / "plate.png").read_bytes()
    assert PLATE_NAME == "plate.png"
    assert plate == derive_plate(_MASTER)
    assert record["plate"] == FileRef(file="plate.png", sha256=hashlib.sha256(plate).hexdigest())
    assert load_record(asset) == record
    assert verify_asset(asset) == record


def test_an_unpainted_asset_verifies_its_prompt_and_has_no_plate(tmp_path: Path) -> None:
    """Before a master there is nothing to derive, and verify reads what there is."""
    asset = make_asset(tmp_path, "room", master=None)
    assert verify_asset(asset)["plate"] is None
    with pytest.raises(AssetUnpaintedError, match="no master to make a plate from") as refused:
        derive_asset(asset)
    assert refused.value.code == "FAIRY_ASSET_UNPAINTED"
    assert refused.value.asset == str(asset)


@pytest.mark.parametrize("changed", ["prompt.txt", "inputs/0.png", "master.jpg", "plate.png"])
def test_a_named_file_whose_bytes_changed_is_refused(tmp_path: Path, changed: str) -> None:
    """One byte appended to any file the record names stops verify."""
    asset = make_asset(tmp_path, "room", master=_MASTER, inputs=(picture((8, 8), "red", "PNG"),))
    derive_asset(asset)
    path = asset / changed
    path.write_bytes(path.read_bytes() + b"\x00")
    with pytest.raises(
        AssetFileChangedError, match=f"{changed} is [0-9a-f]{{64}}, not the"
    ) as refused:
        verify_asset(asset)
    assert refused.value.code == "FAIRY_ASSET_FILE_CHANGED"


def test_a_plate_its_master_no_longer_derives_to_is_refused(tmp_path: Path) -> None:
    """A plate recorded faithfully but made from another master is stale."""
    asset = make_asset(tmp_path, "room", master=_MASTER)
    record = derive_asset(asset)
    other = derive_plate(picture((3200, 1440), "teal", "PNG"))
    (asset / PLATE_NAME).write_bytes(other)
    restated = AssetRecord(
        name=record["name"],
        note=record["note"],
        model=record["model"],
        aspect_ratio=record["aspect_ratio"],
        image_size=record["image_size"],
        prompt=record["prompt"],
        inputs=record["inputs"],
        master=record["master"],
        plate=FileRef(file=PLATE_NAME, sha256=sha256_hex(other)),
    )
    (asset / RECORD_NAME).write_text(encode_record(restated), encoding="utf-8")
    with pytest.raises(AssetPlateStaleError, match="its master derives to") as refused:
        verify_asset(asset)
    assert refused.value.code == "FAIRY_ASSET_PLATE_STALE"
    assert record["plate"] is not None
    assert str(refused.value).endswith(
        f"derives to {record['plate']['sha256']}, not {sha256_hex(other)}"
    )


def test_a_record_naming_another_directory_is_refused(tmp_path: Path) -> None:
    """A record copied into another asset's directory names the wrong asset."""
    asset = make_asset(tmp_path, "room", master=None)
    moved = asset.rename(tmp_path / "hall")
    with pytest.raises(AssetNameMismatchError, match="its record is named 'room'") as refused:
        load_record(moved)
    assert refused.value.code == "FAIRY_ASSET_NAME_MISMATCH"


def _answer(data: bytes) -> bytes:
    """Gemini's answer carrying ``data`` as its one JPEG."""
    image = GeminiImage(
        mime=ImageMime.JPEG,
        data=data,
        texts=(),
        model_version="gemini-3-pro-image-preview",
        response_id="r",
        usage=GeminiImageUsage(
            prompt_tokens=1, candidates_tokens=2, total_tokens=3, thoughts_tokens=None
        ),
    )
    return encode_gemini_image_response(image).encode("utf-8")


def test_painting_sends_the_records_request_and_keeps_the_master(tmp_path: Path) -> None:
    """The prompt and inputs go to the record's model; the answer is kept byte for byte, once."""
    source = picture((8, 8), "red", "PNG")
    asset = make_asset(tmp_path, "room", master=None, inputs=(source,))
    with serving(200, _answer(_MASTER)) as (root, captured):
        record = paint_asset(
            asset,
            api_key="k",
            models_url=root,
            http_post=make_stdlib_http_post(timeout_seconds=5, user_agent="t/1"),
        )
    assert (asset / "master.jpg").read_bytes() == _MASTER
    assert record["master"] == FileRef(file="master.jpg", sha256=sha256_hex(_MASTER))
    assert record["plate"] is None
    assert load_record(asset) == record
    assert [request.path for request in captured] == ["/gemini-3-pro-image:generateContent"]
    assert decode_gemini_image_request(
        "gemini-3-pro-image", captured[0].body.decode("utf-8")
    ) == GeminiImageRequest(
        model="gemini-3-pro-image",
        aspect_ratio=AspectRatio.LANDSCAPE_21_9,
        image_size=ImageSize.FOUR_K,
        prompt="a soft watercolor room",
        inputs=(source,),
    )
    with pytest.raises(AssetAlreadyPaintedError, match="never painted over") as refused:
        paint_asset(
            asset,
            api_key="k",
            models_url=root,
            http_post=make_stdlib_http_post(timeout_seconds=5, user_agent="t/1"),
        )
    assert refused.value.code == "FAIRY_ASSET_ALREADY_PAINTED"


def test_each_type_gemini_returns_has_its_master_name() -> None:
    """The master keeps the type Gemini sent, so its name says it."""
    assert MASTER_NAMES == {
        ImageMime.JPEG: "master.jpg",
        ImageMime.PNG: "master.png",
        ImageMime.WEBP: "master.webp",
    }


def test_a_changed_input_is_refused_before_anything_is_sent(tmp_path: Path) -> None:
    """Nothing reaches Gemini from an asset whose input is not the one recorded."""
    asset = make_asset(tmp_path, "room", master=None, inputs=(picture((8, 8), "red", "PNG"),))
    (asset / "inputs" / "0.png").write_bytes(picture((8, 8), "blue", "PNG"))
    with serving(200, _answer(_MASTER)) as (root, captured), pytest.raises(AssetFileChangedError):
        paint_asset(
            asset,
            api_key="k",
            models_url=root,
            http_post=make_stdlib_http_post(timeout_seconds=5, user_agent="t/1"),
        )
    assert captured == []


def test_a_real_refusal_from_gemini_keeps_no_master(tmp_path: Path) -> None:
    """The real API, with a key it does not know: refused, and the asset is as it was."""
    asset = make_asset(tmp_path, "room", master=None)
    before = (asset / RECORD_NAME).read_bytes()
    with pytest.raises(GeminiImageRefusedError) as refused:
        paint_asset(
            asset,
            api_key="not-a-key",
            models_url=GEMINI_MODELS_URL,
            http_post=make_stdlib_http_post(timeout_seconds=60, user_agent="fairy-art-tests/1"),
        )
    assert refused.value.status == 400
    assert "API_KEY_INVALID" in refused.value.excerpt
    assert sorted(path.name for path in asset.iterdir()) == ["asset.json", "prompt.txt"]
    assert (asset / RECORD_NAME).read_bytes() == before
