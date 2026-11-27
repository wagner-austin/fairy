"""Animation manifests verified against real repositories on disk, and the committed ones."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from mcp_shared_py.validation_containers import require_mapping

from fairy_art.animation import (
    ANIMATION_NAME,
    AnimationManifest,
    Licence,
    Route,
    Status,
    Step,
    encode_animation,
)
from fairy_art.animation_verify import verify_animation
from fairy_art.cli import UsageError, run
from fairy_art.errors import (
    AnimationFileMissingError,
    AnimationPathOutsideError,
    AssetFileChangedError,
    AssetNameMismatchError,
)
from fairy_art.record import FileRef

from ._assets import make_asset

ART = Path(__file__).resolve().parents[1]
REPOSITORY = ART.parent
COMMITTED = sorted(REPOSITORY.glob("animations/*/animation.json"))


def _write(root: Path, path: str, data: bytes) -> FileRef:
    """Write ``data`` at ``path`` under the root and name it by its SHA-256."""
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return FileRef(file=path, sha256=hashlib.sha256(data).hexdigest())


def _repository(root: Path, *, sources: tuple[str, ...] = ("assets/plates/home",)) -> Path:
    """A repository holding one painted asset and one animation made from it.

    Returns:
        The animation's directory, ``animations/walk``.
    """
    make_asset(root / "assets" / "plates", "home", master=None)
    key = _write(root, "animations/walk/key.png", b"key pose")
    clip = _write(root, "animations/walk/clip.webm", b"clip")
    manifest = AnimationManifest(
        name="walk",
        note="made by the test",
        route=Route.HYBRID,
        status=Status.EXPERIMENT,
        sources=sources,
        licences=(Licence(subject="motion", licence="CC0", evidence="the test"),),
        steps=(
            Step(
                tool="propagate",
                version="1",
                model=None,
                seed=3,
                settings={"keyframes": "1"},
                command="propagate key.png",
                inputs=(key,),
                outputs=(clip,),
            ),
        ),
        outputs=(clip,),
    )
    animation = root / "animations" / "walk"
    (animation / ANIMATION_NAME).write_text(encode_animation(manifest), encoding="utf-8")
    return animation


def test_a_manifest_naming_present_unchanged_files_verifies(tmp_path: Path) -> None:
    """Its files are read against their digests and its source asset by its record."""
    animation = _repository(tmp_path)
    verified = verify_animation(tmp_path, animation)
    assert (verified["name"], verified["sources"]) == ("walk", ("assets/plates/home",))


@pytest.mark.parametrize("file", ["key.png", "clip.webm"])
def test_a_missing_file_is_refused_by_name(tmp_path: Path, file: str) -> None:
    """A step's input or an output not fetched yet is FAIRY_ANIMATION_FILE_MISSING."""
    animation = _repository(tmp_path)
    (animation / file).unlink()
    missing = re.escape(f"animations/walk/{file} is not present")
    with pytest.raises(AnimationFileMissingError, match=missing) as refused:
        verify_animation(tmp_path, animation)
    assert refused.value.code == "FAIRY_ANIMATION_FILE_MISSING"


@pytest.mark.parametrize("file", ["key.png", "clip.webm"])
def test_a_changed_file_is_refused(tmp_path: Path, file: str) -> None:
    """One byte more is another file."""
    animation = _repository(tmp_path)
    (animation / file).write_bytes((animation / file).read_bytes() + b"\0")
    changed = re.escape(f"animations/walk/{file} is ")
    with pytest.raises(AssetFileChangedError, match=changed) as refused:
        verify_animation(tmp_path, animation)
    assert refused.value.code == "FAIRY_ASSET_FILE_CHANGED"


def test_a_source_asset_that_does_not_verify_is_refused(tmp_path: Path) -> None:
    """The source is held to its own record."""
    animation = _repository(tmp_path)
    (tmp_path / "assets" / "plates" / "home" / "prompt.txt").write_bytes(b"another room")
    with pytest.raises(AssetFileChangedError, match=r"prompt\.txt is "):
        verify_animation(tmp_path, animation)


def test_a_source_with_no_record_is_refused_by_name(tmp_path: Path) -> None:
    """A source directory that is absent, or holds no asset.json, is missing."""
    animation = _repository(tmp_path, sources=("assets/plates/home", "assets/plates/gone"))
    with pytest.raises(
        AnimationFileMissingError, match=r"source assets/plates/gone holds no asset\.json"
    ):
        verify_animation(tmp_path, animation)


def test_a_path_that_resolves_outside_the_repository_is_refused(tmp_path: Path) -> None:
    """A symbolic link inside the repository cannot carry a file from outside it."""
    root = tmp_path / "repository"
    animation = _repository(root)
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"key pose")
    (animation / "key.png").unlink()
    (animation / "key.png").symlink_to(outside)
    escaped = re.escape(f"resolves to {outside}, outside")
    with pytest.raises(AnimationPathOutsideError, match=escaped) as refused:
        verify_animation(root, animation)
    assert refused.value.code == "FAIRY_ANIMATION_PATH_OUTSIDE"


def test_a_source_that_resolves_outside_the_repository_is_refused(tmp_path: Path) -> None:
    """A linked source directory is refused before its record is read."""
    root = tmp_path / "repository"
    make_asset(tmp_path, "elsewhere", master=None)
    (root / "assets").mkdir(parents=True)
    (root / "assets" / "linked").symlink_to(tmp_path / "elsewhere")
    animation = _repository(root, sources=("assets/linked",))
    with pytest.raises(AnimationPathOutsideError, match="assets/linked resolves to"):
        verify_animation(root, animation)


def test_a_manifest_named_for_another_directory_is_refused(tmp_path: Path) -> None:
    """The manifest says which animation it is, and it must be the directory's."""
    animation = _repository(tmp_path)
    moved = animation.rename(tmp_path / "animations" / "run")
    with pytest.raises(AssetNameMismatchError, match="named 'walk', not its directory's"):
        verify_animation(tmp_path, moved)


def test_the_command_validates_and_says_how_much_it_examined(tmp_path: Path) -> None:
    """Two files and one source asset, by the real command's run."""
    animation = _repository(tmp_path)
    lines = run(
        ["validate-animation", "--root", str(tmp_path), str(animation)],
        http_post_factory=lambda seconds: pytest.fail(f"no transport is made, asked {seconds}"),
    )
    assert lines == [f"validated {animation}: 2 files and 1 source assets"]


def test_the_command_validates_every_animation_named(tmp_path: Path) -> None:
    """Two animations after one root: one line each, in the order named.

    The second is the first's manifest under another name, naming the same files.
    """
    first = _repository(tmp_path)
    copied = tmp_path / "animations" / "walk-again"
    copied.mkdir()
    text = (first / ANIMATION_NAME).read_text(encoding="utf-8")
    (copied / ANIMATION_NAME).write_text(
        text.replace('"name": "walk"', '"name": "walk-again"'), encoding="utf-8"
    )
    lines = run(
        ["validate-animation", "--root", str(tmp_path), str(first), str(copied)],
        http_post_factory=lambda seconds: pytest.fail(f"no transport is made, asked {seconds}"),
    )
    assert lines == [
        f"validated {first}: 2 files and 1 source assets",
        f"validated {copied}: 2 files and 1 source assets",
    ]


@pytest.mark.parametrize(
    "argv",
    [
        ["validate-animation"],
        ["validate-animation", "--root", "r"],
        ["validate-animation", "--rootz", "r", "a"],
        ["validate-animation", "r", "a", "b"],
    ],
)
def test_validate_animation_without_a_root_and_an_animation_is_refused(argv: list[str]) -> None:
    """The root is named by flag and at least one animation follows it."""
    with pytest.raises(UsageError, match="validate-animation takes --root <repository>"):
        run(argv, http_post_factory=lambda seconds: pytest.fail(f"asked {seconds}"))


def test_the_animations_are_the_ones_committed() -> None:
    """A manifest left out of the glob would go unverified."""
    assert [path.parent.name for path in COMMITTED] == ["seated-yawn", "storybook-environment"]


def test_the_committed_environment_film_verifies_and_matches_its_provenance() -> None:
    """Its film is the bytes the storybook's own provenance.json names, an independent record."""
    manifest = verify_animation(REPOSITORY, REPOSITORY / "animations" / "storybook-environment")
    parsed: object = json.loads(
        (REPOSITORY / "app" / "static" / "storybook" / "provenance.json").read_text("utf-8")
    )
    environment = require_mapping(require_mapping(parsed, "provenance")["environment"], "env")
    assert [ref["sha256"] for ref in manifest["outputs"]] == [environment["sha256"]]
    assert manifest["steps"][0]["inputs"][0]["sha256"] == environment["weatherSha256"]
    assert manifest["steps"][0]["version"] == f"reels@{str(environment['source']).split()[0][6:]}"


def test_the_command_runs_as_python_minus_m_on_the_committed_animation() -> None:
    """The step make check runs, as a real process from the art directory."""
    done = subprocess.run(
        [
            sys.executable,
            "-m",
            "fairy_art",
            "validate-animation",
            "--root",
            "..",
            "../animations/storybook-environment",
        ],
        cwd=ART,
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout == (
        "validated ../animations/storybook-environment: 2 files and 0 source assets\n"
    )
