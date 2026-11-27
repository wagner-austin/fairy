"""An animation's manifest: what it was made from, by which steps, and what it produced.

Each animation is a directory ``animations/<name>/`` holding ``animation.json``
(docs/animation-research/reproducibility.md). It extends the asset record
(:mod:`fairy_art.record`) rather than replacing it: files are named by
:class:`fairy_art.record.FileRef`, by path and SHA-256, and the assets it was
made from are named by their directories, each of which holds an asset record.
Paths are relative to the repository's root, because an animation's inputs
and outputs live across ``assets/``, ``app/static/`` and its own directory.

Every step records the tool and its version, the model and seed where there
are any, every setting that changes output, the command (or the recorded
procedure where no single command was kept), and the files it read and wrote.
A manifest's outputs must each be an output of one of its steps, so nothing is
claimed that no step made. A failed experiment keeps its manifest with status
``failed``, so the failure is recorded rather than deleted.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from enum import StrEnum
from typing import Final, TypedDict

from mcp_shared_py.validation import require_int, require_member, require_str
from mcp_shared_py.validation_containers import require_list, require_mapping

from .record import FileRef, RecordMalformedError, decode_ref, encode_ref, require_keys

#: The manifest's file name inside an animation's directory.
ANIMATION_NAME: Final[str] = "animation.json"

#: The fields a manifest holds, in the order it is written.
ANIMATION_FIELDS: Final[tuple[str, ...]] = (
    "name",
    "note",
    "route",
    "status",
    "sources",
    "licences",
    "steps",
    "outputs",
)

#: The keys of a licence and of a step, in the order each is written.
LICENCE_KEYS: Final[tuple[str, ...]] = ("subject", "licence", "evidence")
STEP_KEYS: Final[tuple[str, ...]] = (
    "tool",
    "version",
    "model",
    "seed",
    "settings",
    "command",
    "inputs",
    "outputs",
)


class Route(StrEnum):
    """How an animation is made (docs/animation-research/routes.md)."""

    RIG = "rig"
    POSE_VIDEO = "pose-video"
    HYBRID = "hybrid"
    FILM = "film"


class Status(StrEnum):
    """Where an animation stands: still being tried, accepted, or recorded as failed."""

    EXPERIMENT = "experiment"
    APPROVED = "approved"
    FAILED = "failed"


class Licence(TypedDict):
    """A licence that bears on an animation.

    Attributes:
        subject: What it covers: a reference, a motion clip, a model, a tool.
        licence: The licence.
        evidence: Where the licence is stated.
    """

    subject: str
    licence: str
    evidence: str


class Step(TypedDict):
    """One step that made files for an animation.

    Attributes:
        tool: The tool run.
        version: Its version, or its commit.
        model: The exact model id or checkpoint hash, or ``None`` for no model.
        seed: The seed, or ``None`` where the tool takes none.
        settings: Every setting that changes its output, as text.
        command: The command run, or the recorded procedure.
        inputs: The files it read that the repository keeps.
        outputs: The files it wrote that the repository keeps.
    """

    tool: str
    version: str
    model: str | None
    seed: int | None
    settings: Mapping[str, str]
    command: str
    inputs: tuple[FileRef, ...]
    outputs: tuple[FileRef, ...]


class AnimationManifest(TypedDict):
    """One animation's manifest.

    Attributes:
        name: The animation's name, its directory's name.
        note: How it came to be, for the next reader.
        route: How it is made.
        status: Where it stands.
        sources: The asset directories it was made from, from the repository root.
        licences: Every licence that bears on it.
        steps: The steps that made it, in order.
        outputs: What it delivers; each an output of one of the steps.
    """

    name: str
    note: str
    route: Route
    status: Status
    sources: tuple[str, ...]
    licences: tuple[Licence, ...]
    steps: tuple[Step, ...]
    outputs: tuple[FileRef, ...]


def _encode_step(step: Step) -> dict[str, object]:
    """A step as JSON."""
    return {
        "tool": step["tool"],
        "version": step["version"],
        "model": step["model"],
        "seed": step["seed"],
        "settings": dict(step["settings"]),
        "command": step["command"],
        "inputs": [encode_ref(ref) for ref in step["inputs"]],
        "outputs": [encode_ref(ref) for ref in step["outputs"]],
    }


def encode_animation(manifest: AnimationManifest) -> str:
    """Write a manifest as ``animation.json`` holds it.

    Args:
        manifest: The manifest.

    Returns:
        Its JSON, two-space indented and ending in a newline, fields in
        :data:`ANIMATION_FIELDS` order.
    """
    document: dict[str, object] = {
        "name": manifest["name"],
        "note": manifest["note"],
        "route": manifest["route"].value,
        "status": manifest["status"].value,
        "sources": list(manifest["sources"]),
        "licences": [
            {
                "subject": licence["subject"],
                "licence": licence["licence"],
                "evidence": licence["evidence"],
            }
            for licence in manifest["licences"]
        ],
        "steps": [_encode_step(step) for step in manifest["steps"]],
        "outputs": [encode_ref(ref) for ref in manifest["outputs"]],
    }
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def require_repository_path(value: object, field: str, source: str) -> str:
    """A path from the repository's root that cannot climb out of it.

    Args:
        value: The JSON value.
        field: Its field, for refusals.
        source: Where it was read from, for refusals.

    Returns:
        The path.

    Raises:
        RecordMalformedError: When it is empty, absolute, holds a backslash,
            or has an empty, ``.`` or ``..`` segment.
        JSONTypeError: When it is not a string.
    """
    path = require_str(value, field)
    if "\\" in path or any(segment in ("", ".", "..") for segment in path.split("/")):
        raise RecordMalformedError(
            source, f"{field} {path!r} is not a relative path inside the repository"
        )
    return path


def _decode_file(value: object, field: str, source: str) -> FileRef:
    """A file reference whose path stays inside the repository."""
    ref = decode_ref(value, field, source)
    require_repository_path(ref["file"], f"{field}.file", source)
    return ref


def _decode_files(value: object, field: str, source: str) -> tuple[FileRef, ...]:
    """A list of file references."""
    return tuple(
        _decode_file(raw, f"{field}[{index}]", source)
        for index, raw in enumerate(require_list(value, field))
    )


def _optional_str(value: object, field: str) -> str | None:
    """A string, or ``null``."""
    if value is None:
        return None
    return require_str(value, field)


def _decode_settings(value: object, field: str) -> Mapping[str, str]:
    """Settings: an object of text values, its order kept."""
    settings: dict[str, str] = {}
    for key, raw in require_mapping(value, field).items():
        settings[key] = require_str(raw, f"{field}.{key}")
    return settings


def _decode_step(value: object, field: str, source: str) -> Step:
    """One step."""
    step = require_keys(value, STEP_KEYS, field, source)
    seed = step["seed"]
    return Step(
        tool=require_str(step["tool"], f"{field}.tool"),
        version=require_str(step["version"], f"{field}.version"),
        model=_optional_str(step["model"], f"{field}.model"),
        seed=None if seed is None else require_int(seed, f"{field}.seed"),
        settings=_decode_settings(step["settings"], f"{field}.settings"),
        command=require_str(step["command"], f"{field}.command"),
        inputs=_decode_files(step["inputs"], f"{field}.inputs", source),
        outputs=_decode_files(step["outputs"], f"{field}.outputs", source),
    )


def _decode_licence(value: object, field: str, source: str) -> Licence:
    """One licence."""
    licence = require_keys(value, LICENCE_KEYS, field, source)
    return Licence(
        subject=require_str(licence["subject"], f"{field}.subject"),
        licence=require_str(licence["licence"], f"{field}.licence"),
        evidence=require_str(licence["evidence"], f"{field}.evidence"),
    )


def decode_animation(text: str, source: str) -> AnimationManifest:
    """Read a manifest from ``animation.json``.

    Args:
        text: The file's text.
        source: Its path, for refusals.

    Returns:
        The manifest.

    Raises:
        RecordMalformedError: When its fields are not :data:`ANIMATION_FIELDS`,
            a nested object holds other keys, a digest is not a lowercase
            SHA-256, a path could climb out of the repository, it has no step
            or no output, or an output is not an output of any step.
        JSONTypeError: When a field is of the wrong type.
    """
    parsed: object = json.loads(text)
    document = require_mapping(parsed, source)
    if tuple(document) != ANIMATION_FIELDS:
        raise RecordMalformedError(source, f"holds {list(document)}, not {list(ANIMATION_FIELDS)}")
    steps = tuple(
        _decode_step(raw, f"steps[{index}]", source)
        for index, raw in enumerate(require_list(document["steps"], "steps"))
    )
    outputs = _decode_files(document["outputs"], "outputs", source)
    if not steps or not outputs:
        raise RecordMalformedError(source, "names no step or no output")
    made = [ref for step in steps for ref in step["outputs"]]
    for index, ref in enumerate(outputs):
        if ref not in made:
            raise RecordMalformedError(
                source, f"outputs[{index}] {ref['file']} at {ref['sha256']} is no step's output"
            )
    return AnimationManifest(
        name=require_str(document["name"], "name"),
        note=require_str(document["note"], "note"),
        route=require_member(document["route"], "route", Route),
        status=require_member(document["status"], "status", Status),
        sources=tuple(
            require_repository_path(raw, f"sources[{index}]", source)
            for index, raw in enumerate(require_list(document["sources"], "sources"))
        ),
        licences=tuple(
            _decode_licence(raw, f"licences[{index}]", source)
            for index, raw in enumerate(require_list(document["licences"], "licences"))
        ),
        steps=steps,
        outputs=outputs,
    )


def manifest_files(manifest: AnimationManifest) -> tuple[FileRef, ...]:
    """Every file a manifest names, each once, in the order first named.

    Args:
        manifest: The manifest.

    Returns:
        The steps' inputs and outputs, then the manifest's outputs, without
        repeats.
    """
    named: list[FileRef] = []
    for ref in (
        *(ref for step in manifest["steps"] for ref in (*step["inputs"], *step["outputs"])),
        *manifest["outputs"],
    ):
        if ref not in named:
            named.append(ref)
    return tuple(named)


__all__ = [
    "ANIMATION_FIELDS",
    "ANIMATION_NAME",
    "LICENCE_KEYS",
    "STEP_KEYS",
    "AnimationManifest",
    "Licence",
    "Route",
    "Status",
    "Step",
    "decode_animation",
    "encode_animation",
    "manifest_files",
    "require_repository_path",
]
