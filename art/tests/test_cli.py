"""The command line: each step, each refusal, the key file, and the real ``python -m`` run."""

from __future__ import annotations

import runpy
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from mcp_shared_py.event_poster import HttpPostFn, make_stdlib_http_post
from mcp_shared_py.gemini_image import (
    GeminiImage,
    GeminiImageUsage,
    ImageMime,
    encode_gemini_image_response,
)
from mcp_shared_py.testing_http import serving

from fairy_art.__main__ import main, production_transport
from fairy_art.cli import KEY_PREFIX, PAINT_TIMEOUT_SECONDS, USAGE, UsageError, read_key, run

from ._assets import make_asset, picture

ART = Path(__file__).resolve().parents[1]
HOME_C = ART.parent / "assets" / "plates" / "home_c"
_MASTER = picture((3200, 1440), "lavender", "JPEG")


def _real_transport(asked: list[int]) -> Callable[[int], HttpPostFn]:
    """The production transport, recording the timeout the command asked for.

    The transport itself is given five seconds, since its server is local.
    """

    def factory(seconds: int) -> HttpPostFn:
        asked.append(seconds)
        return make_stdlib_http_post(timeout_seconds=5, user_agent="t/1")

    return factory


def _answer() -> bytes:
    """Gemini's answer carrying :data:`_MASTER`."""
    image = GeminiImage(
        mime=ImageMime.JPEG,
        data=_MASTER,
        texts=(),
        model_version="m",
        response_id="r",
        usage=GeminiImageUsage(
            prompt_tokens=1, candidates_tokens=1, total_tokens=2, thoughts_tokens=None
        ),
    )
    return encode_gemini_image_response(image).encode("utf-8")


def test_the_constants_are_the_documented_ones() -> None:
    """The key line, ten minutes for a 4K picture, and the usage the refusals print."""
    assert KEY_PREFIX == "GEMINI_API_KEY="
    assert PAINT_TIMEOUT_SECONDS == 600
    assert USAGE == (
        "python -m fairy_art verify|derive <asset directory>... | "
        "python -m fairy_art paint --key-file <file> <asset directory>... | "
        "python -m fairy_art validate-animation --root <repository> <animation directory>... | "
        "python -m fairy_art verify-bear --studio <studio directory> <bear directory>..."
    )


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("A=1\nGEMINI_API_KEY=abc\nB=2\n", "abc"),
        ('GEMINI_API_KEY="abc"\n', "abc"),
        ("GEMINI_API_KEY='abc' \n", "abc"),
    ],
)
def test_the_key_is_read_from_its_line_without_quotes(tmp_path: Path, text: str, key: str) -> None:
    """The .env forms the reels' gem.py read: bare, double- or single-quoted."""
    path = tmp_path / ".env"
    path.write_text(text, encoding="utf-8")
    assert read_key(path) == key


@pytest.mark.parametrize(
    ("text", "count"), [("A=1\n", 0), ("GEMINI_API_KEY=a\nGEMINI_API_KEY=b\n", 2)]
)
def test_a_file_without_exactly_one_key_line_is_refused(
    tmp_path: Path, text: str, count: int
) -> None:
    """No key, or two that disagree, is a usage error naming the count."""
    path = tmp_path / ".env"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(UsageError, match=f"holds {count} GEMINI_API_KEY= lines, not 1") as refused:
        read_key(path)
    assert refused.value.code == "FAIRY_ART_USAGE"
    assert str(refused.value).endswith(f"; usage: {USAGE}")


def test_derive_then_verify_through_the_command(tmp_path: Path) -> None:
    """Each step reports each asset it was given."""
    first = make_asset(tmp_path, "one", master=_MASTER)
    second = make_asset(tmp_path, "two", master=_MASTER)
    factory = _real_transport([])
    derived = run(["derive", str(first), str(second)], http_post_factory=factory)
    assert [line.split(":")[0] for line in derived] == [f"derived {first}", f"derived {second}"]
    verified = run(["verify", str(first)], http_post_factory=factory)
    assert verified == [derived[0].replace("derived", "verified", 1)]


@pytest.mark.parametrize("count", [1, 2])
def test_paint_reads_the_key_and_paints_each_asset(tmp_path: Path, count: int) -> None:
    """The key goes in its header, the transport is asked for ten minutes, each master is kept.

    One asset is the fewest paint takes, and two show it paints each.
    """
    key_file = tmp_path / ".env"
    key_file.write_text("GEMINI_API_KEY=k-9\n", encoding="utf-8")
    assets = [make_asset(tmp_path, f"a{index}", master=None) for index in range(count)]
    asked: list[int] = []
    with serving(200, _answer()) as (root, captured):
        painted = run(
            ["paint", "--key-file", str(key_file), *map(str, assets)],
            http_post_factory=_real_transport(asked),
            models_url=root,
        )
    assert asked == [600]
    assert [request.headers["x-goog-api-key"] for request in captured] == ["k-9"] * count
    assert [line.split(":")[0] for line in painted] == [f"painted {asset}" for asset in assets]
    assert [(asset / "master.jpg").read_bytes() for asset in assets] == [_MASTER] * count


@pytest.mark.parametrize(
    ("argv", "reason"),
    [
        ([], "no step given"),
        (["verify"], "verify takes at least one asset"),
        (["derive"], "derive takes at least one asset"),
        (["paint", "--key-file", "f"], "paint takes --key-file <file> and at least one asset"),
        (["paint", "--key", "f", "a"], "paint takes --key-file <file> and at least one asset"),
        (
            ["paint", "--key-filez", "f", "a"],
            "paint takes --key-file <file> and at least one asset",
        ),
        (
            ["verify-bear", "--studio", "s"],
            "verify-bear takes --studio <studio directory> and at least one bear directory",
        ),
        (
            ["verify-bear", "--root", "s", "b"],
            "verify-bear takes --studio <studio directory> and at least one bear directory",
        ),
        (["show", "a"], "'show' is not a step"),
        (["zzz", "a"], "'zzz' is not a step"),
        (["aaa", "a"], "'aaa' is not a step"),
    ],
)
def test_arguments_the_command_does_not_take_are_refused(argv: list[str], reason: str) -> None:
    """Each refusal names what is wrong, before any asset is touched."""
    with pytest.raises(UsageError, match=reason):
        run(argv, http_post_factory=_real_transport([]))


def test_the_command_runs_as_python_minus_m_on_the_committed_asset() -> None:
    """The real invocation the Makefile makes, as a child process."""
    done = subprocess.run(
        [sys.executable, "-m", "fairy_art", "verify", str(HOME_C)],
        cwd=ART,
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    assert done.stdout.startswith(f"verified {HOME_C}: ")
    assert "plate.png" in done.stdout


def test_main_prints_each_line_of_a_real_verify(capsys: pytest.CaptureFixture[str]) -> None:
    """In this process, so coverage measures the loop the child process runs.

    Its arguments are ``sys.argv``'s for ``python -m fairy_art verify
    <asset>``: the module's path, then the step and the asset, so main reads
    exactly the two after the path.
    """
    assert main([str(ART / "src" / "fairy_art"), "verify", str(HOME_C)]) == 0
    assert capsys.readouterr().out.startswith(f"verified {HOME_C}: ")


def test_the_production_transport_reaches_a_real_server() -> None:
    """The factory's transport posts, and answers with the server's status and body."""
    with serving(202, b"{}") as (root, captured):
        response = production_transport(7)(f"{root}/p", {"X-A": "b"}, "body")
    assert (response.status, response.body_text) == (202, "{}")
    assert captured[0].headers["User-Agent"] == "fairy-art/1"


def test_the_main_guard_runs_in_process() -> None:
    """The ``__main__`` block, run in this process so coverage measures it.

    Its arguments here are the test runner's (none at all after the
    program's name in an xdist worker), which name no step, so it refuses
    them; the child-process case above is the one that proves a real run.
    """
    sys.modules.pop("fairy_art.__main__", None)
    with pytest.raises(UsageError, match=r"^FAIRY_ART_USAGE: .*; usage: python -m fairy_art"):
        runpy.run_module("fairy_art", run_name="__main__")
