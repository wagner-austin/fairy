"""Command line for bear sprite and Blender studio verification."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Final

from .bear_manifest import expected_sprite_files, verify_bear_directory, verify_blender_studio

#: How the command is run, for a refusal of its arguments.
USAGE: Final[str] = (
    "python -m fairy_art verify-bear --studio <studio directory> <bear directory>..."
)


class UsageError(ValueError):
    """Arguments the command does not take. Error code ``FAIRY_ART_USAGE``."""

    code: str = "FAIRY_ART_USAGE"

    def __init__(self, reason: str) -> None:
        """Build the refusal.

        Args:
            reason: What about the arguments rules them out.
        """
        super().__init__(f"{self.code}: {reason}; usage: {USAGE}")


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


def run(argv: Sequence[str]) -> list[str]:
    """Run the requested verification step.

    Args:
        argv: The arguments after the program's name.

    Returns:
        One line per verified bear directory.

    Raises:
        UsageError: When the arguments name an unknown step or omit required flags.
    """
    if not argv:
        raise UsageError("give a step and at least one bear directory")
    step, *rest = argv
    if step in ("verify-bear",):
        return _verify_bear(rest)
    raise UsageError(f"unknown step {step!r}")


__all__ = ["USAGE", "UsageError", "run"]
