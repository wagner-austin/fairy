"""This repository's guard: each rule seen firing on a fabricated tree, and its runner failing."""

from __future__ import annotations

import runpy
import subprocess
import sys
from pathlib import Path

import pytest

from fairy_art.guard import FRAME_MODULE, run
from guard import EXTRA_ROOTS, PACKAGE_ROOT, main

ART = Path(__file__).resolve().parents[1]


def _tree(tmp_path: Path, files: dict[str, str]) -> tuple[Path, Path]:
    """A package and a tests directory holding ``files``, by path under tmp_path."""
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    package = tmp_path / "src" / "fairy_art"
    tests = tmp_path / "tests"
    package.mkdir(parents=True, exist_ok=True)
    tests.mkdir(exist_ok=True)
    return package, tests


@pytest.mark.parametrize(
    "call",
    [
        'p.save("x", format="JPEG")',
        'p.save("x", format="jpeg")',
        'p.save("x", "JPG")',
        'p.save("x", "Jpg")',
        'p.save("out.jpg")',
        'p.save("out.JPEG")',
    ],
)
def test_a_save_asking_for_jpeg_in_the_package_is_refused(tmp_path: Path, call: str) -> None:
    """By format name in any case, positional or keyword, or by a file name's ending."""
    package, tests = _tree(tmp_path, {"src/fairy_art/write.py": f"def w(p):\n    {call}\n"})
    [violation] = run(package, tests)
    assert violation.startswith(f"{package / 'write.py'}:2: no-jpeg-write: save('")
    assert violation.endswith("') writes JPEG; derived pictures are PNG")


def test_jpeg_named_anywhere_but_a_save_or_in_the_tests_is_allowed(tmp_path: Path) -> None:
    """A master's name says what Gemini sent; tests make JPEG masters like Gemini's."""
    package, tests = _tree(
        tmp_path,
        {
            "src/fairy_art/names.py": (
                'NAME = "master.jpg"\nFORMATS = {"jpeg", "JPG"}\nlog("JPEG")\n'
                'p.save("plate.png", format="PNG")\np.save(1)\nsave("x.jpg")\n'
            ),
            "tests/test_x.py": 'p.save("x", format="JPEG")\n',
        },
    )
    assert run(package, tests) == []


def test_a_resize_outside_the_frame_module_is_refused_anywhere(tmp_path: Path) -> None:
    """In the package or the tests, a resize is the frame's alone."""
    package, tests = _tree(
        tmp_path,
        {
            f"src/fairy_art/{FRAME_MODULE}": "def r(p):\n    return p.resize((1, 1))\n",
            "src/fairy_art/other.py": "def r(p):\n    return p.resize((1, 1))\n",
            "tests/test_y.py": "def t(p):\n    p.resize((9, 9))\n",
            "tests/frame.py": "def t(p):\n    p.resize((9, 9))\n",
        },
    )
    assert run(package, tests) == [
        f"{package / 'other.py'}:2: one-reduction: resize outside frame.py",
        f"{tests / 'frame.py'}:2: one-reduction: resize outside frame.py",
        f"{tests / 'test_y.py'}:2: one-reduction: resize outside frame.py",
    ]


def test_a_resize_that_is_not_an_attribute_call_is_not_counted(tmp_path: Path) -> None:
    """A function of that name, or a mention of it, is not a picture resized."""
    package, tests = _tree(
        tmp_path,
        {"src/fairy_art/m.py": "def resize(x):\n    return x\nresize(1)\nNAME = 'resize'\n"},
    )
    assert run(package, tests) == []


def test_the_runner_fails_and_names_each_violation(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A runner only ever seen passing is a runner nobody has seen report anything."""
    package, tests = _tree(tmp_path, {"src/fairy_art/w.py": 'p.save("plate.jpg")\n'})
    assert main(package, (tests,)) == 1
    out = capsys.readouterr().out
    assert out.startswith(f"GUARD  {package / 'w.py'}:1: no-jpeg-write")
    assert out.endswith("\n1 guard violation(s)\n")


def test_the_runner_passes_the_repository_as_it_is(capsys: pytest.CaptureFixture[str]) -> None:
    """The committed tree breaks neither rule."""
    assert PACKAGE_ROOT == ART / "src" / "fairy_art"
    assert EXTRA_ROOTS == (ART / "tests", ART / "scripts")
    assert main() == 0
    assert capsys.readouterr().out == "guard: both rules pass\n"


def test_the_runner_is_executable_as_a_script() -> None:
    """The real child-process invocation ``make lint`` makes."""
    done = subprocess.run(
        [sys.executable, "scripts/guard.py"], cwd=ART, capture_output=True, text=True, timeout=60
    )
    assert (done.returncode, done.stdout) == (0, "guard: both rules pass\n")


def test_the_main_guard_executes_in_process() -> None:
    """The ``__main__`` block, run in this process so coverage measures it."""
    sys.modules.pop("guard", None)
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("guard", run_name="__main__")
    assert exit_info.value.code == 0
