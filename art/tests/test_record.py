"""asset.json's codec: round trips over generated records, and each malformed record refused."""

from __future__ import annotations

import json
import random

import pytest
from mcp_shared_py.gemini_image import AspectRatio, ImageSize
from mcp_shared_py.validation import JSONTypeError
from mcp_shared_py.validation_containers import require_mapping

from fairy_art.record import (
    RECORD_FIELDS,
    RECORD_NAME,
    AssetRecord,
    FileRef,
    RecordMalformedError,
    decode_record,
    encode_record,
)

CASES = 200
_DIGEST = "0" * 63 + "f"


def _text(rng: random.Random) -> str:
    """Up to 10 characters, quotes, a newline and non-ASCII included."""
    return "".join(rng.choice('ab "\\\né\U0001f9da/.') for _ in range(rng.randrange(11)))


def _ref(rng: random.Random) -> FileRef:
    """A file reference with a random name and digest."""
    return FileRef(file=_text(rng), sha256=rng.randbytes(32).hex())


def _record(rng: random.Random) -> AssetRecord:
    """A generated record; a plate only beside a master, as the decoder requires."""
    master = rng.choice([None, _ref(rng)])
    return AssetRecord(
        name=_text(rng),
        note=_text(rng),
        model=_text(rng),
        aspect_ratio=rng.choice(list(AspectRatio)),
        image_size=rng.choice(list(ImageSize)),
        prompt=_ref(rng),
        inputs=tuple(_ref(rng) for _ in range(rng.randrange(4))),
        master=master,
        plate=None if master is None else rng.choice([None, _ref(rng)]),
    )


@pytest.mark.parametrize("seed", range(CASES))
def test_a_record_survives_its_file(seed: int) -> None:
    """decode(encode(record)) is the record."""
    record = _record(random.Random(seed))
    assert decode_record(encode_record(record), "t") == record


def test_the_file_is_written_as_the_assets_are() -> None:
    """Two-space JSON, the fields in order, UTF-8 kept, a final newline."""
    record = AssetRecord(
        name="home",
        note="café",
        model="gemini-3-pro-image",
        aspect_ratio=AspectRatio.LANDSCAPE_21_9,
        image_size=ImageSize.FOUR_K,
        prompt=FileRef(file="prompt.txt", sha256=_DIGEST),
        inputs=(),
        master=None,
        plate=None,
    )
    assert RECORD_NAME == "asset.json"
    assert encode_record(record) == (
        "{\n"
        '  "name": "home",\n'
        '  "note": "café",\n'
        '  "model": "gemini-3-pro-image",\n'
        '  "aspect_ratio": "21:9",\n'
        '  "image_size": "4K",\n'
        '  "prompt": {\n'
        '    "file": "prompt.txt",\n'
        f'    "sha256": "{_DIGEST}"\n'
        "  },\n"
        '  "inputs": [],\n'
        '  "master": null,\n'
        '  "plate": null\n'
        "}\n"
    )


def _document(**fields: object) -> str:
    """A well-formed record's JSON with ``fields`` replaced."""
    ref: dict[str, object] = {"file": "f", "sha256": _DIGEST}
    document: dict[str, object] = {
        "name": "n",
        "note": "",
        "model": "m",
        "aspect_ratio": "1:1",
        "image_size": "1K",
        "prompt": ref,
        "inputs": [],
        "master": ref,
        "plate": ref,
    }
    document.update(fields)
    return json.dumps(document)


def _reversed_document() -> str:
    """The well-formed record with its fields in reverse order."""
    parsed: object = json.loads(_document())
    fields = list(require_mapping(parsed, "document").items())
    reordered: dict[str, object] = dict(reversed(fields))
    return json.dumps(reordered)


_NAME_ONLY: dict[str, object] = {"name": "n"}


def test_the_well_formed_document_decodes() -> None:
    """The base every refusal below changes one thing in."""
    assert decode_record(_document(), "t")["plate"] == FileRef(file="f", sha256=_DIGEST)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (_document(plate=None, master=None)[:-1] + ', "x": 1}', "holds .* not "),
        (json.dumps(_NAME_ONLY), "holds .* not "),
        (_reversed_document(), r"holds \['plate', 'master'"),
        (_document(master=None), "names a plate but no master to make it from"),
        (_document(prompt={"file": "f"}), r"prompt holds \['file'\], not file and sha256"),
        (
            _document(prompt={"file": "f", "sha256": _DIGEST, "x": 1}),
            "prompt holds .* not file and sha256",
        ),
        (_document(prompt={"file": "f", "sha256": _DIGEST[1:]}), "is not a lowercase SHA-256"),
        (_document(prompt={"file": "f", "sha256": _DIGEST + "0"}), "is not a lowercase SHA-256"),
        (_document(prompt={"file": "f", "sha256": _DIGEST.upper()}), "is not a lowercase SHA-256"),
        (_document(prompt={"file": "f", "sha256": "g" * 64}), "is not a lowercase SHA-256"),
    ],
)
def test_a_record_the_encoder_never_writes_is_refused(text: str, reason: str) -> None:
    """Fields missing, extra or out of order, a ref of other keys or a bad digest, a plate alone."""
    with pytest.raises(RecordMalformedError, match=reason) as refused:
        decode_record(text, "t")
    assert refused.value.code == "FAIRY_RECORD_MALFORMED"
    assert str(refused.value).startswith("FAIRY_RECORD_MALFORMED: t ")


@pytest.mark.parametrize(
    ("text", "field"),
    [
        (_document(name=1), "name"),
        (_document(aspect_ratio="20:9"), "aspect_ratio"),
        (_document(image_size="8K"), "image_size"),
        (_document(inputs={}), "inputs"),
        (_document(inputs=[{"file": 1, "sha256": _DIGEST}]), r"inputs\[0\].file"),
    ],
)
def test_a_field_of_the_wrong_type_is_refused_by_name(text: str, field: str) -> None:
    """The validators name the field; 20:9 is the frame, not an aspect Gemini paints."""
    with pytest.raises(JSONTypeError, match=field):
        decode_record(text, "t")


def test_the_fields_are_the_art_bibles_record() -> None:
    """docs/ART_BIBLE.md section 8: prompt, model, aspect, size, inputs, master, derivation."""
    assert RECORD_FIELDS == (
        "name",
        "note",
        "model",
        "aspect_ratio",
        "image_size",
        "prompt",
        "inputs",
        "master",
        "plate",
    )
