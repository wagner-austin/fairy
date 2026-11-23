"""The screen's frame, and the one way a painted master becomes a plate for it.

moonstone's Waveshare 10.4HP-CAPQLED shows 1600 x 720 pixels, a 20:9 frame
(docs/ART_BIBLE.md, section 1). Gemini paints larger and in its own aspect
ratios (21:9 at 4K is 6336 x 2688), so a master is cut to the frame's shape
about its centre and then only ever reduced, with Lanczos, to the frame's
size (section 2). A master too small to fill the frame is refused rather than
enlarged. The plate is written as PNG, so nothing is JPEG-compressed twice.
"""

from __future__ import annotations

import io
from typing import Final

from PIL import Image

#: The screen's width in pixels.
FRAME_WIDTH: Final[int] = 1600

#: The screen's height in pixels.
FRAME_HEIGHT: Final[int] = 720

#: zlib's strongest level, fixed so a plate's bytes depend on its pixels alone.
PNG_COMPRESS_LEVEL: Final[int] = 9


class MasterTooSmallError(ValueError):
    """A master whose 20:9 cut is smaller than the frame. Error code ``FAIRY_MASTER_TOO_SMALL``.

    Attributes:
        width: The cut's width.
        height: The cut's height.
    """

    code: str = "FAIRY_MASTER_TOO_SMALL"

    def __init__(self, width: int, height: int) -> None:
        """Build the refusal.

        Args:
            width: The cut's width.
            height: The cut's height.
        """
        self.width = width
        self.height = height
        super().__init__(
            f"{self.code}: the master's 20:9 cut is {width} x {height}, smaller than the "
            f"{FRAME_WIDTH} x {FRAME_HEIGHT} frame, and a plate is never enlarged"
        )


def frame_cut(width: int, height: int) -> tuple[int, int, int, int]:
    """The largest 20:9 box about the centre of a ``width`` x ``height`` picture.

    A wider picture loses columns at both sides, a taller one rows at top and
    bottom; an odd pixel left over goes to the right or the bottom.

    Args:
        width: The picture's width.
        height: The picture's height.

    Returns:
        The box as ``(left, top, right, bottom)``, in Pillow's crop order.

    Raises:
        MasterTooSmallError: When the box is smaller than the frame.
    """
    cut_width = min(width, height * FRAME_WIDTH // FRAME_HEIGHT)
    cut_height = min(height, width * FRAME_HEIGHT // FRAME_WIDTH)
    # ONE TEST, BECAUSE THE CUT IS SHORT IN BOTH DIRECTIONS OR IN NEITHER.
    # cut_height < 720 means height < 720, so cut_width <= 719 * 20 // 9 =
    # 1597, or width * 9 // 20 < 720, so width < 1600 and cut_width < 1600;
    # and cut_width < 1600 means width < 1600, so cut_height <= 1599 * 9 //
    # 20 = 719, or height * 20 // 9 < 1600, so height < 720. A test of the
    # width beside it would be one no master could tell apart from this one.
    if cut_height < FRAME_HEIGHT:
        raise MasterTooSmallError(cut_width, cut_height)
    left = (width - cut_width) // 2
    top = (height - cut_height) // 2
    return left, top, left + cut_width, top + cut_height


def derive_plate(master: bytes) -> bytes:
    """Make the frame's plate from a painted master.

    Args:
        master: The master's bytes, as Gemini returned them.

    Returns:
        The plate: the master's centred 20:9 cut, reduced with Lanczos to
        1600 x 720 and written as an RGB PNG.

    Raises:
        MasterTooSmallError: When the master cannot fill the frame.
    """
    with Image.open(io.BytesIO(master)) as picture:
        cut = picture.convert("RGB").crop(frame_cut(picture.width, picture.height))
    plate = cut.resize((FRAME_WIDTH, FRAME_HEIGHT), Image.Resampling.LANCZOS)
    written = io.BytesIO()
    plate.save(written, format="PNG", compress_level=PNG_COMPRESS_LEVEL)
    return written.getvalue()


__all__ = [
    "FRAME_HEIGHT",
    "FRAME_WIDTH",
    "PNG_COMPRESS_LEVEL",
    "MasterTooSmallError",
    "derive_plate",
    "frame_cut",
]
