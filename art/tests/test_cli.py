"""The command line: ``verify-bear``, ``verify-winter``, refusals, and ``python -m fairy_art``."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

import pytest

from fairy_art.__main__ import main
from fairy_art.bear_manifest import expected_sprite_files, verify_bear_directory
from fairy_art.cli import USAGE, UsageError, run
from fairy_art.winter_manifest import verify_winter_directory

ART = Path(__file__).resolve().parents[1]
REAL_BEAR = ART.parent / "app" / "static" / "bear"
REAL_WINTER = ART.parent / "app" / "static" / "winter"
REAL_STUDIO = ART / "blender"


def test_usage_constant_matches_cli_commands() -> None:
    """USAGE documents both verify-bear and verify-winter invocations printed in refusals."""
    assert USAGE == (
        "python -m fairy_art verify-bear --studio <studio directory> <bear directory>... | "
        "verify-winter <winter directory>..."
    )


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        ([], "give a step and at least one directory"),
        (["unknown"], "unknown step 'unknown'"),
        (["verify-bear"], "verify-bear takes --studio"),
        (["verify-bear", "--studio"], "verify-bear takes --studio"),
        (["verify-bear", "--studio", "blender"], "verify-bear takes --studio"),
        (["verify-bear", "--wrong", "blender", "bear"], "verify-bear takes --studio"),
        (["verify-winter"], "verify-winter takes at least one winter directory"),
    ],
)
def test_bad_arguments_raise_usage_error(argv: list[str], message: str) -> None:
    """Missing step, unknown step, or bad flags fail with FAIRY_ART_USAGE."""
    with pytest.raises(UsageError, match=message) as refused:
        run(argv)
    assert refused.value.code == "FAIRY_ART_USAGE"
    assert str(refused.value).endswith(f"; usage: {USAGE}")


def test_main_prints_each_verified_line_and_returns_zero(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``main`` forwards argv[1:] to ``run``, prints each line, and returns 0."""
    total = len(expected_sprite_files(verify_bear_directory(REAL_BEAR)))
    code = main(["fairy_art", "verify-bear", "--studio", str(REAL_STUDIO), str(REAL_BEAR)])
    assert code == 0
    assert capsys.readouterr().out == (
        f"verified bear {REAL_BEAR}: {total} frames and 4 studio modules\n"
    )

    prov = verify_winter_directory(REAL_WINTER)
    master = prov["master"]
    winter_code = main(["fairy_art", "verify-winter", str(REAL_WINTER)])
    assert winter_code == 0
    assert capsys.readouterr().out == (
        f"verified winter {REAL_WINTER}: master {master['width']}x{master['height']} "
        "and 4 derived assets\n"
    )


def test_module_entrypoint_executes_under_main_guard() -> None:
    """Running ``fairy_art`` as ``__main__`` with test-runner argv raises UsageError."""
    sys.modules.pop("fairy_art.__main__", None)
    with pytest.raises(UsageError, match=r"^FAIRY_ART_USAGE: .*; usage: python -m fairy_art"):
        runpy.run_module("fairy_art", run_name="__main__")
