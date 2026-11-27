"""animation.json's codec: round trips over generated manifests, and every malformed one refused."""

from __future__ import annotations

import json
import random

import pytest
from mcp_shared_py.validation import JSONTypeError

from fairy_art.animation import (
    ANIMATION_FIELDS,
    ANIMATION_NAME,
    LICENCE_KEYS,
    STEP_KEYS,
    AnimationManifest,
    Licence,
    Route,
    Status,
    Step,
    decode_animation,
    encode_animation,
    manifest_files,
)
from fairy_art.record import FileRef, RecordMalformedError

CASES = 200
_DIGEST = "0" * 63 + "f"
_OTHER = "0" * 63 + "e"


def _text(rng: random.Random) -> str:
    """Up to 10 characters, quotes, a newline and non-ASCII included."""
    return "".join(rng.choice('ab "\\\né\U0001f9da.') for _ in range(rng.randrange(11)))


def _path(rng: random.Random) -> str:
    """One to three path segments, none empty, ``.`` or ``..``."""
    return "/".join(
        rng.choice(["assets", "app", "a.png", "é", "x y", "..a", "b.."])
        for _ in range(rng.randrange(1, 4))
    )


def _ref(rng: random.Random) -> FileRef:
    """A file reference with a random path and digest."""
    return FileRef(file=_path(rng), sha256=rng.randbytes(32).hex())


def _step(rng: random.Random) -> Step:
    """A generated step, settings order random."""
    return Step(
        tool=_text(rng),
        version=_text(rng),
        model=rng.choice([None, _text(rng)]),
        seed=rng.choice([None, rng.randrange(-(2**40), 2**40)]),
        settings={_text(rng): _text(rng) for _ in range(rng.randrange(4))},
        command=_text(rng),
        inputs=tuple(_ref(rng) for _ in range(rng.randrange(3))),
        outputs=tuple(_ref(rng) for _ in range(rng.randrange(1, 3))),
    )


def _manifest(rng: random.Random) -> AnimationManifest:
    """A generated manifest whose outputs are drawn from its steps' outputs."""
    steps = tuple(_step(rng) for _ in range(rng.randrange(1, 4)))
    made = [ref for step in steps for ref in step["outputs"]]
    return AnimationManifest(
        name=_text(rng),
        note=_text(rng),
        route=rng.choice(list(Route)),
        status=rng.choice(list(Status)),
        sources=tuple(_path(rng) for _ in range(rng.randrange(3))),
        licences=tuple(
            Licence(subject=_text(rng), licence=_text(rng), evidence=_text(rng))
            for _ in range(rng.randrange(3))
        ),
        steps=steps,
        outputs=tuple(rng.sample(made, rng.randrange(1, len(made) + 1))),
    )


@pytest.mark.parametrize("seed", range(CASES))
def test_a_manifest_survives_its_file(seed: int) -> None:
    """decode(encode(manifest)) is the manifest, settings order included."""
    manifest = _manifest(random.Random(seed))
    decoded = decode_animation(encode_animation(manifest), "t")
    assert decoded == manifest
    assert [list(step["settings"]) for step in decoded["steps"]] == [
        list(step["settings"]) for step in manifest["steps"]
    ]


def test_the_names_and_vocabularies_are_the_documented_ones() -> None:
    """docs/animation-research/reproducibility.md: the file, fields, routes and statuses."""
    assert ANIMATION_NAME == "animation.json"
    assert ANIMATION_FIELDS == (
        "name",
        "note",
        "route",
        "status",
        "sources",
        "licences",
        "steps",
        "outputs",
    )
    assert [route.value for route in Route] == ["rig", "pose-video", "hybrid", "film"]
    assert [status.value for status in Status] == ["experiment", "approved", "failed"]
    assert LICENCE_KEYS == ("subject", "licence", "evidence")
    assert STEP_KEYS == (
        "tool",
        "version",
        "model",
        "seed",
        "settings",
        "command",
        "inputs",
        "outputs",
    )


def test_the_file_is_written_as_the_manifests_are() -> None:
    """Two-space JSON, fields and step keys in order, UTF-8 kept, a final newline."""
    out = FileRef(file="a/o.webm", sha256=_DIGEST)
    manifest = AnimationManifest(
        name="walk",
        note="café",
        route=Route.POSE_VIDEO,
        status=Status.FAILED,
        sources=("assets/character/rose",),
        licences=(Licence(subject="s", licence="l", evidence="e"),),
        steps=(
            Step(
                tool="t",
                version="v",
                model=None,
                seed=7,
                settings={"crf": "18"},
                command="c",
                inputs=(),
                outputs=(out,),
            ),
        ),
        outputs=(out,),
    )
    ref = f'{{\n          "file": "a/o.webm",\n          "sha256": "{_DIGEST}"\n        }}'
    assert encode_animation(manifest) == (
        "{\n"
        '  "name": "walk",\n'
        '  "note": "café",\n'
        '  "route": "pose-video",\n'
        '  "status": "failed",\n'
        '  "sources": [\n'
        '    "assets/character/rose"\n'
        "  ],\n"
        '  "licences": [\n'
        "    {\n"
        '      "subject": "s",\n'
        '      "licence": "l",\n'
        '      "evidence": "e"\n'
        "    }\n"
        "  ],\n"
        '  "steps": [\n'
        "    {\n"
        '      "tool": "t",\n'
        '      "version": "v",\n'
        '      "model": null,\n'
        '      "seed": 7,\n'
        '      "settings": {\n'
        '        "crf": "18"\n'
        "      },\n"
        '      "command": "c",\n'
        '      "inputs": [],\n'
        '      "outputs": [\n'
        f"        {ref}\n"
        "      ]\n"
        "    }\n"
        "  ],\n"
        '  "outputs": [\n'
        "    {\n"
        '      "file": "a/o.webm",\n'
        f'      "sha256": "{_DIGEST}"\n'
        "    }\n"
        "  ]\n"
        "}\n"
    )


_OUT: dict[str, object] = {"file": "o", "sha256": _DIGEST}
_NAME_ONLY: dict[str, object] = {"name": "n"}


def _step_document(**keys: object) -> dict[str, object]:
    """A well-formed step's JSON object with ``keys`` replaced."""
    step: dict[str, object] = {
        "tool": "t",
        "version": "v",
        "model": "m",
        "seed": 1,
        "settings": {"k": "v"},
        "command": "c",
        "inputs": [{"file": "i", "sha256": _DIGEST}],
        "outputs": [_OUT],
    }
    step.update(keys)
    return step


def _document(**fields: object) -> str:
    """A well-formed manifest's JSON with ``fields`` replaced."""
    document: dict[str, object] = {
        "name": "n",
        "note": "",
        "route": "rig",
        "status": "approved",
        "sources": ["assets/plates/home_c"],
        "licences": [{"subject": "s", "licence": "l", "evidence": "e"}],
        "steps": [_step_document()],
        "outputs": [_OUT],
    }
    document.update(fields)
    return json.dumps(document)


def test_the_well_formed_document_decodes() -> None:
    """The base every refusal below changes one thing in."""
    decoded = decode_animation(_document(), "t")
    assert (decoded["route"], decoded["steps"][0]["seed"], decoded["outputs"]) == (
        Route.RIG,
        1,
        (FileRef(file="o", sha256=_DIGEST),),
    )


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (_document()[:-1] + ', "x": 1}', r"holds .* not \['name'"),
        (json.dumps(_NAME_ONLY), r"holds \['name'\], not"),
        (_document(steps=[]), "names no step or no output"),
        (_document(outputs=[]), "names no step or no output"),
        (
            _document(outputs=[{"file": "o", "sha256": _OTHER}]),
            rf"outputs\[0\] o at {_OTHER} is no step's output",
        ),
        (
            _document(outputs=[_OUT, {"file": "p", "sha256": _DIGEST}]),
            r"outputs\[1\] p at .* is no step's output",
        ),
        (_document(steps=[{**_step_document(), "x": 1}]), r"steps\[0\] holds .* not tool"),
        (_document(licences=[{"subject": "s"}]), r"licences\[0\] holds .* not subject"),
        (_document(sources=["/etc"]), r"sources\[0\] '/etc' is not a relative path"),
        (_document(sources=["a/../.."]), r"sources\[0\] 'a/../..' is not a relative path"),
        (_document(sources=["a/./b"]), "is not a relative path"),
        (_document(sources=["a//b"]), "is not a relative path"),
        (_document(sources=["a/"]), "is not a relative path"),
        (_document(sources=[""]), "is not a relative path"),
        (_document(sources=["a\\b"]), "is not a relative path"),
        (_document(sources=[".."]), "is not a relative path"),
        (_document(sources=["."]), "is not a relative path"),
        (
            _document(steps=[_step_document(inputs=[{"file": "../x", "sha256": _DIGEST}])]),
            r"steps\[0\].inputs\[0\].file '../x' is not a relative path",
        ),
        (
            _document(outputs=[{"file": "/o", "sha256": _DIGEST}]),
            r"outputs\[0\].file '/o' is not a relative path",
        ),
        (
            _document(steps=[_step_document(outputs=[{"file": "o", "sha256": "F" * 64}])]),
            "is not a lowercase SHA-256",
        ),
    ],
)
def test_a_manifest_the_encoder_never_writes_is_refused(text: str, reason: str) -> None:
    """Fields wrong, no step or output, an unmade output, nested keys, paths that climb out."""
    with pytest.raises(RecordMalformedError, match=reason) as refused:
        decode_animation(text, "t")
    assert str(refused.value).startswith("FAIRY_RECORD_MALFORMED: t ")


@pytest.mark.parametrize(
    ("text", "field"),
    [
        (_document(name=1), "name"),
        (_document(note=None), "note"),
        (_document(route="video"), "route"),
        (_document(status="done"), "status"),
        (_document(sources="a"), "sources"),
        (_document(sources=[1]), r"sources\[0\]"),
        (_document(licences={}), "licences"),
        (_document(licences=[{"subject": 1, "licence": "l", "evidence": "e"}]), "subject"),
        (_document(licences=[{"subject": "s", "licence": 1, "evidence": "e"}]), r"\.licence"),
        (_document(licences=[{"subject": "s", "licence": "l", "evidence": 1}]), "evidence"),
        (_document(steps={}), "steps"),
        (_document(steps=[_step_document(tool=1)]), r"steps\[0\].tool"),
        (_document(steps=[_step_document(version=1)]), r"steps\[0\].version"),
        (_document(steps=[_step_document(model=1)]), r"steps\[0\].model"),
        (_document(steps=[_step_document(seed=True)]), r"steps\[0\].seed"),
        (_document(steps=[_step_document(seed="1")]), r"steps\[0\].seed"),
        (_document(steps=[_step_document(settings=[])]), r"steps\[0\].settings"),
        (_document(steps=[_step_document(settings={"k": 1})]), r"steps\[0\].settings.k"),
        (_document(steps=[_step_document(command=None)]), r"steps\[0\].command"),
        (_document(steps=[_step_document(inputs={})]), r"steps\[0\].inputs"),
        (_document(outputs={}), "outputs"),
    ],
)
def test_a_field_of_the_wrong_type_is_refused_by_name(text: str, field: str) -> None:
    """The validators name the field; a JSON true is not a seed."""
    with pytest.raises(JSONTypeError, match=field):
        decode_animation(text, "t")


def test_a_seed_and_model_may_each_be_absent() -> None:
    """Gemini takes no seed; FFmpeg has no model."""
    decoded = decode_animation(_document(steps=[_step_document(seed=None, model=None)]), "t")
    assert (decoded["steps"][0]["seed"], decoded["steps"][0]["model"]) == (None, None)


def _bare_step(inputs: tuple[FileRef, ...], outputs: tuple[FileRef, ...]) -> Step:
    """A step with nothing but its files."""
    return Step(
        tool="t",
        version="v",
        model=None,
        seed=None,
        settings={},
        command="c",
        inputs=inputs,
        outputs=outputs,
    )


def test_manifest_files_names_each_file_once_in_first_named_order() -> None:
    """Inputs then outputs of each step, then the manifest's outputs, repeats dropped."""
    a, b, c = (FileRef(file=name, sha256=_DIGEST) for name in ("a", "b", "c"))
    a_changed = FileRef(file="a", sha256=_OTHER)
    steps = (
        _bare_step(inputs=(b, a), outputs=(c,)),
        _bare_step(inputs=(c, a_changed), outputs=(b,)),
    )
    manifest = AnimationManifest(
        name="n",
        note="",
        route=Route.HYBRID,
        status=Status.EXPERIMENT,
        sources=(),
        licences=(),
        steps=steps,
        outputs=(c,),
    )
    assert manifest_files(manifest) == (b, a, c, a_changed)
