"""The pipeline's command line: ``python -m fairy_art <step> <asset directory>...``.

``verify`` reads every asset given, whichever kind of record it holds
(:mod:`.assets`), and fails on the first that does not hold; ``derive``
makes each asset's plate; ``paint --key-file <file>`` asks Gemini for each
asset's master, reading the key from the ``GEMINI_API_KEY=`` line of the
file named (the operator's ``~/PROJECTS/MCPs/.env``), so the key is never on
a command line or in the repository. ``validate-animation --root <repository>``
verifies each animation directory's manifest (:mod:`.animation_verify`) and
says how many files and source assets it examined.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Final

from mcp_shared_py.event_poster import HttpPostFn
from mcp_shared_py.file_io import read_file
from mcp_shared_py.gemini_image import GEMINI_MODELS_URL

from .animation import manifest_files
from .animation_verify import verify_animation
from .assets import verify_any
from .bear_manifest import expected_sprite_files, verify_bear_directory, verify_blender_studio
from .pipeline import derive_asset, paint_asset

#: How the command is run, for a refusal of its arguments.
USAGE: Final[str] = (
    "python -m fairy_art verify|derive <asset directory>... | "
    "python -m fairy_art paint --key-file <file> <asset directory>... | "
    "python -m fairy_art validate-animation --root <repository> <animation directory>... | "
    "python -m fairy_art verify-bear --studio <studio directory> <bear directory>..."
)

#: The line of the key file that holds the key.
KEY_PREFIX: Final[str] = "GEMINI_API_KEY="

#: Seconds a 4K picture may take; Gemini has taken over two minutes for one.
PAINT_TIMEOUT_SECONDS: Final[int] = 600


class UsageError(ValueError):
    """Arguments the command does not take. Error code ``FAIRY_ART_USAGE``."""

    code: str = "FAIRY_ART_USAGE"

    def __init__(self, reason: str) -> None:
        """Build the refusal.

        Args:
            reason: What about the arguments rules them out.
        """
        super().__init__(f"{self.code}: {reason}; usage: {USAGE}")


def read_key(path: Path) -> str:
    """The Gemini key from a file's ``GEMINI_API_KEY=`` line.

    Args:
        path: The file.

    Returns:
        The key, without surrounding quotes or space.

    Raises:
        UsageError: When the file holds no such line, or more than one.
    """
    lines = read_file(str(path)).decode("utf-8").splitlines()
    keys = [
        line.removeprefix(KEY_PREFIX).strip().strip("\"'")
        for line in lines
        if line.startswith(KEY_PREFIX)
    ]
    if len(keys) != 1:
        raise UsageError(f"{path} holds {len(keys)} {KEY_PREFIX} lines, not 1")
    (key,) = keys
    return key


def _validate_animations(rest: Sequence[str]) -> list[str]:
    """Validate each animation named after ``--root <repository>``.

    Args:
        rest: The arguments after ``validate-animation``.

    Returns:
        One line per animation, saying how many files and source assets it holds.

    Raises:
        UsageError: When the root is not named by its flag, or no animation follows.
    """
    if len(rest) < 3 or rest[0] not in ("--root",):
        raise UsageError("validate-animation takes --root <repository> and at least one animation")
    root = Path(rest[1])
    validated = []
    for animation in rest[2:]:
        manifest = verify_animation(root, Path(animation))
        validated.append(
            f"validated {animation}: {len(manifest_files(manifest))} files and "
            f"{len(manifest['sources'])} source assets"
        )
    return validated


def _paint_assets(
    rest: Sequence[str],
    *,
    http_post_factory: Callable[[int], HttpPostFn],
    models_url: str,
) -> list[str]:
    """Paint each asset named after ``--key-file <file>``."""
    if len(rest) < 3 or rest[0] not in ("--key-file",):
        raise UsageError("paint takes --key-file <file> and at least one asset")
    key = read_key(Path(rest[1]))
    http_post = http_post_factory(PAINT_TIMEOUT_SECONDS)
    done = []
    for asset in rest[2:]:
        record = paint_asset(Path(asset), api_key=key, models_url=models_url, http_post=http_post)
        done.append(f"painted {asset}: {record['master']}")
    return done


def _verify_bear(rest: Sequence[str]) -> list[str]:
    """Verify the Blender studio and each bear sprite directory after ``--studio <dir>``."""
    if len(rest) < 3 or rest[0] not in ("--studio",):
        raise UsageError(
            "verify-bear takes --studio <studio directory> and at least one bear directory"
        )
    modules = verify_blender_studio(Path(rest[1]))
    verified = []
    for bear in rest[2:]:
        manifest = verify_bear_directory(Path(bear))
        frames = len(expected_sprite_files(manifest))
        verified.append(f"verified bear {bear}: {frames} frames and {len(modules)} studio modules")
    return verified


def run(
    argv: Sequence[str],
    *,
    http_post_factory: Callable[[int], HttpPostFn],
    models_url: str = GEMINI_MODELS_URL,
) -> list[str]:
    """Run one step over the assets named.

    Args:
        argv: The arguments after the program's name.
        http_post_factory: Makes the transport for a timeout in seconds;
            production passes :func:`make_stdlib_http_post`'s.
        models_url: Gemini's models root.

    Returns:
        One line per asset, saying what was done.

    Raises:
        UsageError: When the arguments name no step, no asset or no animation.
    """
    if not argv:
        raise UsageError("no step given")
    step, *rest = argv
    if step == "paint":
        return _paint_assets(rest, http_post_factory=http_post_factory, models_url=models_url)
    if step == "validate-animation":
        return _validate_animations(rest)
    if step in ("verify-bear",):
        return _verify_bear(rest)
    if not rest:
        raise UsageError(f"{step} takes at least one asset")
    if step == "verify":
        return [f"verified {asset}: {verify_any(Path(asset))['plate']}" for asset in rest]
    if step == "derive":
        return [f"derived {asset}: {derive_asset(Path(asset))['plate']}" for asset in rest]
    raise UsageError(f"{step!r} is not a step")


__all__ = ["KEY_PREFIX", "PAINT_TIMEOUT_SECONDS", "USAGE", "UsageError", "read_key", "run"]
