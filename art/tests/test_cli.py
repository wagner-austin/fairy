"""The command line: ``verify-bear``, ``verify-winter``, ``verify-balloons``, and ``__main__``."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

import pytest

from fairy_art.__main__ import main
from fairy_art.bear_manifest import expected_sprite_files, verify_bear_directory
from fairy_art.cli import USAGE, UsageError, run
from fairy_art.errors import AnimationFileMissingError
from fairy_art.winter_manifest import verify_winter_directory

ART = Path(__file__).resolve().parents[1]
REAL_BEAR = ART.parent / "app" / "static" / "bear"
REAL_WINTER = ART.parent / "app" / "static" / "winter"
REAL_BALLOONS = ART.parent / "assets" / "balloons"
REAL_ROOM_SOURCES = ART.parent / "assets" / "room-sources" / "sources.sha256"
REAL_BUILD_RECORD = ART.parent / "assets" / "cat-sources" / "build-record.json"
REAL_STUDIO = ART / "blender"


def test_usage_constant_matches_cli_commands() -> None:
    """USAGE documents all five fairy_art CLI verification invocations."""
    assert USAGE == (
        "python -m fairy_art verify-bear --studio <studio directory> <bear directory>... | "
        "verify-winter <winter directory>... | "
        "verify-balloons --studio <studio directory> <balloons directory>... | "
        "verify-cat --studio <studio directory> --room-sources <sources.sha256> "
        "--build-record <build-record.json> | "
        "verify-lamp <lamp-report.json>..."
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
        (["verify-balloons"], "verify-balloons takes --studio"),
        (["verify-balloons", "--studio"], "verify-balloons takes --studio"),
        (["verify-balloons", "--studio", "blender"], "verify-balloons takes --studio"),
        (["verify-balloons", "--wrong", "blender", "balloons"], "verify-balloons takes --studio"),
        (["verify-cat"], "verify-cat takes --studio"),
        (["verify-cat", "--studio", "blender"], "verify-cat takes --studio"),
        (
            ["verify-cat", "--wrong", "blender", "--room-sources", "s", "--build-record", "r"],
            "verify-cat takes --studio",
        ),
        (
            ["verify-cat", "--studio", "blender", "--wrong", "s", "--build-record", "r"],
            "verify-cat takes --studio",
        ),
        (
            ["verify-cat", "--studio", "blender", "--room-sources", "s", "--wrong", "r"],
            "verify-cat takes --studio",
        ),
        (["verify-lamp"], "verify-lamp takes at least one lamp report JSON"),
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
    tmp_path: Path,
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

    balloons_code = main(
        ["fairy_art", "verify-balloons", "--studio", str(REAL_STUDIO), str(REAL_BALLOONS)]
    )
    assert balloons_code == 0
    assert capsys.readouterr().out == (
        f"verified balloons {REAL_BALLOONS}: 15 banner slots isolated\n"
    )
    assert run(
        [
            "verify-balloons",
            "--studio",
            str(REAL_STUDIO),
            str(REAL_BALLOONS),
            str(REAL_BALLOONS),
        ]
    ) == [
        f"verified balloons {REAL_BALLOONS}: 15 banner slots isolated",
        f"verified balloons {REAL_BALLOONS}: 15 banner slots isolated",
    ]

    cat_code = main(
        [
            "fairy_art",
            "verify-cat",
            "--studio",
            str(REAL_STUDIO),
            "--room-sources",
            str(REAL_ROOM_SOURCES),
            "--build-record",
            str(REAL_BUILD_RECORD),
        ]
    )
    assert cat_code == 0
    assert capsys.readouterr().out.startswith(f"verified cat {REAL_STUDIO}: ")

    with pytest.raises(AnimationFileMissingError, match=r"balloon_sprites\.py is not present"):
        run(["verify-balloons", "--studio", str(tmp_path), str(REAL_BALLOONS)])

    lamp_report = tmp_path / "lamp-report.json"
    lamp_report.write_text(
        (
            '{"exr_sha256":"'
            + "a" * 64
            + '","lamp_on_sha256":"'
            + "b" * 64
            + '","lamp_off_sha256":"'
            + "c" * 64
            + '","width":1920,"height":1080,"linear_conservation_mean_abs":0.0001,'
            '"linear_conservation_max_abs":0.001,"linear_conservation_rel_max":0.001,'
            '"a1":{"patch_size":20,"threshold":2.0,"parker_box":[1160,440,1710,740],'
            '"parker_max_patch_diff":1.0,"parker_mean_patch_diff":0.2,'
            '"per_clip_max_patch_diff":{"lids":1.0},"parker_needed_twice":false},'
            '"check_c":{"patch_size":20,"lamp_half_max_patch_diff":45.0},'
            '"check_a":null,"check_b":null}\n'
        ),
        encoding="utf-8",
    )
    lamp_code = main(["fairy_art", "verify-lamp", str(lamp_report)])
    assert lamp_code == 0
    assert capsys.readouterr().out == (
        f"verified lamp {lamp_report}: 1920x1080 parker_needed_twice=False "
        "parker_max=1.0 lamp_delta=45.0\n"
    )


def test_module_entrypoint_executes_under_main_guard() -> None:
    """Running ``fairy_art`` as ``__main__`` with test-runner argv raises UsageError."""
    sys.modules.pop("fairy_art.__main__", None)
    with pytest.raises(UsageError, match=r"^FAIRY_ART_USAGE: .*; usage: python -m fairy_art"):
        runpy.run_module("fairy_art", run_name="__main__")
