"""The imported record: its codec over generated records, every refusal, and its verification."""

from __future__ import annotations

import hashlib
import json
import random
import re
from pathlib import Path

import pytest
from mcp_shared_py.validation import JSONTypeError

from fairy_art.assets import verify_any, verify_imported
from fairy_art.errors import AssetFileChangedError, AssetImageSizeError, AssetNameMismatchError
from fairy_art.imported import (
    IMPORTED_FIELDS,
    ImageRef,
    ImportedRecord,
    Reference,
    Size,
    decode_imported,
    encode_imported,
    holds_imported_fields,
)
from fairy_art.record import RECORD_FIELDS, RECORD_NAME, FileRef, RecordMalformedError

from ._assets import make_asset, picture

CASES = 200
_DIGEST = "0" * 63 + "f"


def _text(rng: random.Random) -> str:
    """Up to 10 characters, quotes, a newline and non-ASCII included."""
    return "".join(rng.choice('ab "\\\né\U0001f9da/.') for _ in range(rng.randrange(11)))


def _image(rng: random.Random) -> ImageRef:
    """A picture with a random name, digest and positive size."""
    return ImageRef(
        file=_text(rng),
        sha256=rng.randbytes(32).hex(),
        width=rng.randrange(1, 9000),
        height=rng.randrange(1, 9000),
    )


def _reference(rng: random.Random) -> Reference:
    """A reference here or in another repository, with or without a purpose."""
    return Reference(
        repository=rng.choice([None, _text(rng)]),
        file=_text(rng),
        sha256=rng.randbytes(32).hex(),
        purpose=rng.choice([None, _text(rng)]),
    )


def _record(rng: random.Random) -> ImportedRecord:
    """A generated imported record."""
    return ImportedRecord(
        name=_text(rng),
        note=_text(rng),
        generator=_text(rng),
        model=rng.choice([None, _text(rng)]),
        created=f"{rng.randrange(10000):04d}-{rng.randrange(100):02d}-{rng.randrange(100):02d}",
        prompt=FileRef(file=_text(rng), sha256=rng.randbytes(32).hex()),
        references=tuple(_reference(rng) for _ in range(rng.randrange(4))),
        requested_size=rng.choice(
            [None, Size(width=rng.randrange(1, 9000), height=rng.randrange(1, 9000))]
        ),
        master=_image(rng),
        plate=rng.choice([None, _image(rng)]),
        derivation=_text(rng),
    )


@pytest.mark.parametrize("seed", range(CASES))
def test_an_imported_record_survives_its_file(seed: int) -> None:
    """decode(encode(record)) is the record, and the encoder writes the imported field list."""
    record = _record(random.Random(seed))
    text = encode_imported(record)
    assert decode_imported(text, "t") == record
    assert holds_imported_fields(text, "t")


def test_the_file_is_written_as_the_assets_are() -> None:
    """Two-space JSON, fields and nested keys in order, UTF-8 kept, a final newline."""
    record = ImportedRecord(
        name="rose",
        note="café",
        generator="g",
        model=None,
        created="2026-11-23",
        prompt=FileRef(file="prompt.txt", sha256=_DIGEST),
        references=(Reference(repository=None, file="r.png", sha256=_DIGEST, purpose=None),),
        requested_size=Size(width=2, height=1),
        master=ImageRef(file="m.png", sha256=_DIGEST, width=4, height=3),
        plate=None,
        derivation="d",
    )
    assert encode_imported(record) == (
        "{\n"
        '  "name": "rose",\n'
        '  "note": "café",\n'
        '  "generator": "g",\n'
        '  "model": null,\n'
        '  "created": "2026-11-23",\n'
        '  "prompt": {\n'
        '    "file": "prompt.txt",\n'
        f'    "sha256": "{_DIGEST}"\n'
        "  },\n"
        '  "references": [\n'
        "    {\n"
        '      "repository": null,\n'
        '      "file": "r.png",\n'
        f'      "sha256": "{_DIGEST}",\n'
        '      "purpose": null\n'
        "    }\n"
        "  ],\n"
        '  "requested_size": {\n'
        '    "width": 2,\n'
        '    "height": 1\n'
        "  },\n"
        '  "master": {\n'
        '    "file": "m.png",\n'
        f'    "sha256": "{_DIGEST}",\n'
        '    "width": 4,\n'
        '    "height": 3\n'
        "  },\n"
        '  "plate": null,\n'
        '  "derivation": "d"\n'
        "}\n"
    )


def _document(**fields: object) -> str:
    """A well-formed imported record's JSON with ``fields`` replaced."""
    image: dict[str, object] = {"file": "m", "sha256": _DIGEST, "width": 2, "height": 1}
    document: dict[str, object] = {
        "name": "n",
        "note": "",
        "generator": "g",
        "model": "m",
        "created": "2026-11-23",
        "prompt": {"file": "p", "sha256": _DIGEST},
        "references": [{"repository": "r", "file": "f", "sha256": _DIGEST, "purpose": "p"}],
        "requested_size": {"width": 2, "height": 1},
        "master": image,
        "plate": image,
        "derivation": "d",
    }
    document.update(fields)
    return json.dumps(document)


def test_the_well_formed_document_decodes() -> None:
    """The base every refusal below changes one thing in."""
    decoded = decode_imported(_document(), "t")
    assert (decoded["model"], decoded["plate"]) == (
        "m",
        ImageRef(file="m", sha256=_DIGEST, width=2, height=1),
    )


def _keys_only(fields: tuple[str, ...]) -> str:
    """A JSON object holding ``fields`` in the order given, each ``null``.

    Built by a loop because ``dict.fromkeys`` is typed with ``Any``.
    """
    document: dict[str, None] = {}
    for field in fields:
        document[field] = None
    return json.dumps(document)


_REF = {"repository": None, "file": "f", "sha256": _DIGEST, "purpose": None}
_IMAGE = {"file": "m", "sha256": _DIGEST, "width": 2, "height": 1}


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (_document()[:-1] + ', "x": 1}', r"holds .* not \['name'"),
        (_keys_only(tuple(reversed(IMPORTED_FIELDS))), r"holds \['derivation'"),
        (_keys_only(RECORD_FIELDS), r"holds \['name', 'note', 'model'"),
        (_document(created="2026-1-23"), "created '2026-1-23' is not a YYYY-MM-DD day"),
        (_document(created="2026-11-23 "), "is not a YYYY-MM-DD day"),
        (_document(created=" 2026-11-23"), "is not a YYYY-MM-DD day"),
        (_document(references=[{**_REF, "x": 1}]), r"references\[0\] holds .* not repository"),
        (_document(references=[{**_REF, "sha256": "F" * 64}]), "is not a lowercase SHA-256"),
        (_document(requested_size={"width": 2}), "requested_size holds .*not width and height"),
        (_document(requested_size={"width": 0, "height": 1}), "width is 0, not a positive"),
        (_document(requested_size={"width": 1, "height": -1}), "height is -1, not a positive"),
        (_document(master={"file": "m", "sha256": _DIGEST}), "master holds .* not file and sha256"),
        (_document(master={**_IMAGE, "sha256": _DIGEST[1:]}), "is not a lowercase SHA-256"),
        (_document(master={**_IMAGE, "width": 0}), r"master.width is 0, not a positive"),
        (_document(plate={**_IMAGE, "height": 0}), r"plate.height is 0, not a positive"),
    ],
)
def test_a_record_the_encoder_never_writes_is_refused(text: str, reason: str) -> None:
    """Fields missing, extra or out of order, a bad day, nested keys, digests or sizes."""
    with pytest.raises(RecordMalformedError, match=reason) as refused:
        decode_imported(text, "t")
    assert str(refused.value).startswith("FAIRY_RECORD_MALFORMED: t ")


@pytest.mark.parametrize(
    ("text", "field"),
    [
        (_document(name=1), "name"),
        (_document(generator=None), "generator"),
        (_document(model=1), "model"),
        (_document(created=20261123), "created"),
        (_document(references={}), "references"),
        (_document(references=[{**_REF, "repository": 1}]), r"references\[0\].repository"),
        (_document(references=[{**_REF, "purpose": 1}]), r"references\[0\].purpose"),
        (_document(requested_size={"width": True, "height": 1}), "requested_size.width"),
        (_document(master={**_IMAGE, "width": 1.5}), "master.width"),
        (_document(derivation=None), "derivation"),
    ],
)
def test_a_field_of_the_wrong_type_is_refused_by_name(text: str, field: str) -> None:
    """The validators name the field; a JSON true is not a pixel count."""
    with pytest.raises(JSONTypeError, match=field):
        decode_imported(text, "t")


def test_only_the_imported_field_list_reads_as_imported() -> None:
    """The pipeline's record, and an imported one out of order, are not imported records."""
    assert not holds_imported_fields(_keys_only(RECORD_FIELDS), "t")
    assert not holds_imported_fields(_keys_only(tuple(reversed(IMPORTED_FIELDS))), "t")
    with pytest.raises(JSONTypeError, match="t"):
        holds_imported_fields("[]", "t")


def _ref_to(path: Path, data: bytes) -> tuple[str, str]:
    """Write ``data`` at ``path`` and name it by its SHA-256."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path.name, hashlib.sha256(data).hexdigest()


def _imported_asset(root: Path, name: str, *, reference_repository: str | None) -> Path:
    """An imported asset holding a prompt, a 4x3 master, a 2x1 plate and one reference.

    The reference is a sibling directory's file, ``../shared/ref.png``, which
    is written only when it is in this repository.
    """
    asset_dir = root / name
    asset_dir.mkdir(parents=True)
    prompt = _ref_to(asset_dir / "prompt.txt", b"a fairy")
    master = _ref_to(asset_dir / "master.png", picture((4, 3), "lavender", "PNG"))
    plate = _ref_to(asset_dir / "plate.png", picture((2, 1), "lavender", "PNG"))
    reference_bytes = picture((1, 1), "white", "PNG")
    if reference_repository is None:
        _ref_to(root / "shared" / "ref.png", reference_bytes)
    record = ImportedRecord(
        name=name,
        note="made by the test",
        generator="a hosted tool",
        model=None,
        created="2026-11-27",
        prompt=FileRef(file=prompt[0], sha256=prompt[1]),
        references=(
            Reference(
                repository=reference_repository,
                file="../shared/ref.png",
                sha256=hashlib.sha256(reference_bytes).hexdigest(),
                purpose=None,
            ),
        ),
        requested_size=None,
        master=ImageRef(file=master[0], sha256=master[1], width=4, height=3),
        plate=ImageRef(file=plate[0], sha256=plate[1], width=2, height=1),
        derivation="by hand",
    )
    (asset_dir / RECORD_NAME).write_text(encode_imported(record), encoding="utf-8")
    return asset_dir


def test_an_imported_asset_verifies_and_reads_its_local_reference(tmp_path: Path) -> None:
    """Every local file is the bytes named; the reference beside it is read too."""
    asset = _imported_asset(tmp_path, "rose", reference_repository=None)
    plate_digest = hashlib.sha256((asset / "plate.png").read_bytes()).hexdigest()
    assert verify_imported(asset)["plate"] == ImageRef(
        file="plate.png", sha256=plate_digest, width=2, height=1
    )
    (tmp_path / "shared" / "ref.png").write_bytes(b"changed")
    with pytest.raises(AssetFileChangedError, match=r"ref\.png is "):
        verify_imported(asset)


def test_a_reference_in_another_repository_is_not_read(tmp_path: Path) -> None:
    """Its file is absent here, and the asset still verifies."""
    asset = _imported_asset(tmp_path, "rose", reference_repository="https://example.invalid/r")
    assert not (tmp_path / "shared").exists()
    assert verify_imported(asset)["name"] == "rose"


@pytest.mark.parametrize("file", ["prompt.txt", "master.png", "plate.png"])
def test_a_changed_byte_is_refused(tmp_path: Path, file: str) -> None:
    """The prompt, the master and the plate are each read against their digest."""
    asset = _imported_asset(tmp_path, "rose", reference_repository=None)
    (asset / file).write_bytes((asset / file).read_bytes() + b"\0")
    with pytest.raises(AssetFileChangedError, match=f"{re.escape(file)} is ") as refused:
        verify_imported(asset)
    assert refused.value.code == "FAIRY_ASSET_FILE_CHANGED"


def _rewrite(asset: Path, master: ImageRef, plate: ImageRef | None) -> None:
    """Rewrite the asset's record with another master and plate."""
    record = decode_imported((asset / RECORD_NAME).read_text(encoding="utf-8"), "t")
    rewritten = ImportedRecord(
        name=record["name"],
        note=record["note"],
        generator=record["generator"],
        model=record["model"],
        created=record["created"],
        prompt=record["prompt"],
        references=record["references"],
        requested_size=record["requested_size"],
        master=master,
        plate=plate,
        derivation=record["derivation"],
    )
    (asset / RECORD_NAME).write_text(encode_imported(rewritten), encoding="utf-8")


def _resized(image: ImageRef, width: int, height: int) -> ImageRef:
    """The same file and digest, named at another size."""
    return ImageRef(file=image["file"], sha256=image["sha256"], width=width, height=height)


@pytest.mark.parametrize(("width", "height"), [(3, 3), (5, 3), (4, 2), (4, 4)])
def test_a_master_of_another_size_is_refused(tmp_path: Path, width: int, height: int) -> None:
    """The 4x3 master named one pixel off in either dimension is refused."""
    asset = _imported_asset(tmp_path, "rose", reference_repository=None)
    record = verify_imported(asset)
    _rewrite(asset, _resized(record["master"], width, height), record["plate"])
    with pytest.raises(AssetImageSizeError, match=f"is 4x3, not the {width}x{height}") as refused:
        verify_imported(asset)
    assert refused.value.code == "FAIRY_ASSET_IMAGE_SIZE"


def test_a_plate_of_another_size_is_refused(tmp_path: Path) -> None:
    """The plate is held to its size as the master is."""
    asset = _imported_asset(tmp_path, "rose", reference_repository=None)
    record = verify_imported(asset)
    assert record["plate"] is not None
    _rewrite(asset, record["master"], _resized(record["plate"], 1, 2))
    with pytest.raises(AssetImageSizeError, match=r"plate\.png is 2x1, not the 1x2"):
        verify_imported(asset)


def test_an_asset_without_a_plate_checks_its_master_alone(tmp_path: Path) -> None:
    """A master used as it is, like the rose atlas, needs no plate."""
    asset = _imported_asset(tmp_path, "rose", reference_repository=None)
    record = verify_imported(asset)
    (asset / "plate.png").unlink()
    _rewrite(asset, record["master"], None)
    assert verify_imported(asset)["plate"] is None


def test_a_record_named_for_another_directory_is_refused(tmp_path: Path) -> None:
    """The record says which asset it is, and it must be the directory's."""
    asset = _imported_asset(tmp_path, "rose", reference_repository=None)
    moved = asset.rename(tmp_path / "lily")
    with pytest.raises(AssetNameMismatchError, match="named 'rose', not its directory's"):
        verify_imported(moved)


def test_verify_any_reads_each_kind_by_its_fields(tmp_path: Path) -> None:
    """An imported record is verified as one, and the pipeline's record by the pipeline."""
    imported = _imported_asset(tmp_path, "rose", reference_repository=None)
    painted = make_asset(tmp_path, "home", master=None)
    assert verify_any(imported)["note"] == "made by the test"
    assert verify_any(painted)["note"] == "made by the test"
    assert "generator" in verify_any(imported)
    assert "generator" not in verify_any(painted)
