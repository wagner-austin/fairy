"""The frame's cut and its reduction, against figures worked by hand and an independent plate."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

import pytest
from PIL import Image

from fairy_art.frame import (
    FRAME_HEIGHT,
    FRAME_WIDTH,
    PNG_COMPRESS_LEVEL,
    MasterTooSmallError,
    derive_plate,
    frame_cut,
)

ASSETS = Path(__file__).resolve().parents[2] / "assets"

#: The SHA-256 of the raw RGB pixels of home_c_1600.png, the plate the scratch
#: script compose.py made from the same master on demure on 2026-11-22 with
#: Pillow 12.3.0 (its own crop, round(h * 20 / 9) columns from (w - cw) // 2,
#: and Lanczos), read there with that Pillow: an outside reference for the
#: pixels this module derives with another Pillow.
SCRATCH_PLATE_PIXELS = "ca73a573cea135b4b59fdf3dd4fc2d78bc5de8aae52ec49415497def12712479"


def test_the_frame_is_the_panels_1600_by_720() -> None:
    """Waveshare's 10.4HP-CAPQLED: 1600 x 720 (docs/ART_BIBLE.md, section 1)."""
    assert (FRAME_WIDTH, FRAME_HEIGHT) == (1600, 720)
    assert PNG_COMPRESS_LEVEL == 9


@pytest.mark.parametrize(
    ("size", "box"),
    [
        # Gemini's 21:9 at 4K: 2688 * 20 / 9 = 5973.3, so 5973 columns, and
        # (6336 - 5973) // 2 = 181 lost at the left, 182 at the right.
        ((6336, 2688), (181, 0, 6154, 2688)),
        # The frame itself is cut to itself.
        ((1600, 720), (0, 0, 1600, 720)),
        # One spare column goes to the right; three put one at the left.
        ((1601, 720), (0, 0, 1600, 720)),
        ((1603, 720), (1, 0, 1601, 720)),
        # A square loses rows: 2688 * 9 / 20 = 1209.6, so 1209 rows, and
        # (2688 - 1209) // 2 = 739 above.
        ((2688, 2688), (0, 739, 2688, 1948)),
        # A 16:9 4K picture: 3840 * 9 / 20 = 1728 rows, 216 above.
        ((3840, 2160), (0, 216, 3840, 1944)),
        # Over twice as wide as its cut: 720 * 20 / 9 = 1600 columns, and
        # (4000 - 1600) // 2 = 1200 lost at each side.
        ((4000, 720), (1200, 0, 2800, 720)),
    ],
)
def test_the_cut_is_the_largest_centred_20_by_9_box(
    size: tuple[int, int], box: tuple[int, int, int, int]
) -> None:
    """Each box worked by hand in the case's comment."""
    assert frame_cut(*size) == box


@pytest.mark.parametrize(
    ("size", "cut"),
    [((1599, 720), (1599, 719)), ((1600, 719), (1597, 719)), ((6336, 700), (1555, 700))],
)
def test_a_master_that_cannot_fill_the_frame_is_refused(
    size: tuple[int, int], cut: tuple[int, int]
) -> None:
    """A cut short by one pixel either way is refused, never enlarged."""
    with pytest.raises(MasterTooSmallError) as refused:
        frame_cut(*size)
    assert (refused.value.width, refused.value.height) == cut
    assert refused.value.code == "FAIRY_MASTER_TOO_SMALL"
    assert str(refused.value) == (
        f"FAIRY_MASTER_TOO_SMALL: the master's 20:9 cut is {cut[0]} x {cut[1]}, smaller than "
        "the 1600 x 720 frame, and a plate is never enlarged"
    )


def _striped_master(mode: str) -> bytes:
    """A 6336 x 2688 PNG: red in the 181 columns the cut drops at the left,
    blue in the 182 it drops at the right, and green between."""
    picture = Image.new(mode, (6336, 2688), "green")
    picture.paste("red", (0, 0, 181, 2688))
    picture.paste("blue", (6154, 0, 6336, 2688))
    written = io.BytesIO()
    picture.save(written, format="PNG")
    return written.getvalue()


@pytest.mark.parametrize("mode", ["RGB", "RGBA"])
def test_the_plate_holds_only_what_the_cut_keeps(mode: str) -> None:
    """Every plate pixel is the kept green: no red or blue from the dropped edges."""
    plate = derive_plate(_striped_master(mode))
    assert plate.startswith(b"\x89PNG\r\n\x1a\n")
    with Image.open(io.BytesIO(plate)) as picture:
        assert (picture.format, picture.mode, picture.size) == ("PNG", "RGB", (1600, 720))
        assert picture.getcolors() == [(1600 * 720, (0, 128, 0))]


def test_home_cs_plate_has_the_independent_scratch_plates_pixels() -> None:
    """Pixel for pixel the plate an independent script made from the same master."""
    master = (ASSETS / "plates" / "home_c" / "master.jpg").read_bytes()
    with Image.open(io.BytesIO(derive_plate(master))) as plate:
        assert hashlib.sha256(plate.tobytes()).hexdigest() == SCRATCH_PLATE_PIXELS
