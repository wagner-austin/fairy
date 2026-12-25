"""Command line for bear sprite and Blender studio verification."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Final

from .balloon_manifest import verify_balloon_directory, verify_birthday_isolation
from .bear_manifest import expected_sprite_files, verify_bear_directory, verify_blender_studio
from .cat_lamp import verify_lamp_report
from .cat_manifest import verify_cat_build_record, verify_cat_studio, verify_room_sources
from .winter_manifest import verify_winter_directory

#: How the command is run, for a refusal of its arguments.
USAGE: Final[str] = (
    "python -m fairy_art verify-bear --studio <studio directory> <bear directory>... | "
    "verify-winter <winter directory>... | "
    "verify-balloons --studio <studio directory> <balloons directory>... | "
    "verify-cat --studio <studio directory> --room-sources <sources.sha256> "
    "--build-record <build-record.json> | "
    "verify-lamp <lamp-report.json>..."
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


def _verify_winter(rest: Sequence[str]) -> list[str]:
    """Verify each winter clearing directory's master, derived plates, and provenance."""
    if not rest:
        raise UsageError("verify-winter takes at least one winter directory")
    verified: list[str] = []
    for winter in rest:
        prov = verify_winter_directory(Path(winter))
        master = prov["master"]
        verified.append(
            f"verified winter {winter}: master {master['width']}x{master['height']} "
            "and 4 derived assets"
        )
    return verified


def _verify_balloons(rest: Sequence[str]) -> list[str]:
    """Verify the shipped Christmas balloon manifest and birthday-studio isolation."""
    if len(rest) < 3 or rest[0] not in ("--studio",):
        raise UsageError(
            "verify-balloons takes --studio <studio directory> and at least one balloons directory"
        )
    studio_dir = Path(rest[1])
    verified: list[str] = []
    for balloons in rest[2:]:
        balloons_dir = Path(balloons)
        manifest = verify_balloon_directory(balloons_dir)
        verify_birthday_isolation(studio_dir, balloons_dir)
        verified.append(
            f"verified balloons {balloons}: {len(manifest['slots'])} banner slots isolated"
        )
    return verified


def _verify_cat(rest: Sequence[str]) -> list[str]:
    """Verify cat Blender modules, room-source hashes, and the committed build record."""
    if (
        len(rest) not in (6,)
        or rest[0] not in ("--studio",)
        or rest[2] not in ("--room-sources",)
        or rest[4] not in ("--build-record",)
    ):
        raise UsageError(
            "verify-cat takes --studio <studio directory> --room-sources <sources.sha256> "
            "--build-record <build-record.json>"
        )
    studio_dir = Path(rest[1])
    sources_file = Path(rest[3])
    record_path = Path(rest[5])
    report = verify_cat_studio(studio_dir)
    sources = verify_room_sources(sources_file)
    record = verify_cat_build_record(record_path, report["pins"], sources_file, report["digest"])
    return [
        f"verified cat {studio_dir}: {len(report['modules'])} cat modules, "
        f"{len(sources)} room sources, build record at {record['commit'][:8]} "
        f"(two_builds_agree={record['two_builds_agree']})"
    ]


def _verify_lamp(rest: Sequence[str]) -> list[str]:
    """Verify one or more floor-lamp A1/A2 JSON reports against pre-committed limits."""
    if not rest:
        raise UsageError("verify-lamp takes at least one lamp report JSON")
    verified: list[str] = []
    for report_arg in rest:
        summary = verify_lamp_report(Path(report_arg))
        verified.append(
            f"verified lamp {report_arg}: {summary['width']}x{summary['height']} "
            f"parker_needed_twice={summary['parker_needed_twice']} "
            f"parker_max={summary['parker_max_patch_diff']} "
            f"lamp_delta={summary['lamp_half_max_patch_diff']}"
        )
    return verified


def run(argv: Sequence[str]) -> list[str]:
    """Run the requested verification step.

    Args:
        argv: The arguments after the program's name.

    Returns:
        One line per verified directory.

    Raises:
        UsageError: When the arguments name an unknown step or omit required flags.
    """
    if not argv:
        raise UsageError("give a step and at least one directory")
    step, *rest = argv
    if step in ("verify-bear",):
        return _verify_bear(rest)
    if step in ("verify-winter",):
        return _verify_winter(rest)
    if step in ("verify-balloons",):
        return _verify_balloons(rest)
    if step in ("verify-cat",):
        return _verify_cat(rest)
    if step in ("verify-lamp",):
        return _verify_lamp(rest)
    raise UsageError(f"unknown step {step!r}")


__all__ = ["USAGE", "UsageError", "run"]
