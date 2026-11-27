"""Board task b80db936: route C's seated yawn starts from the approved storybook master.

The rest key is not a new painting. The yawn-peak key's input ``rest.png`` must
be exactly the master, the top-left 512 by 512 cell of the storybook's
``expressions.png``, laid on opaque white. The expected pixels are made here
from ``expressions.png`` itself, an independent source, rather than copied from
what any route C step wrote.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from fairy_art.animation_verify import verify_animation
from fairy_art.pipeline import load_record

REPOSITORY = Path(__file__).resolve().parents[2]
YAWN = REPOSITORY / "animations" / "seated-yawn"
PEAK = YAWN / "keys" / "yawn-peak"
EXPRESSIONS = REPOSITORY / "app" / "static" / "storybook" / "expressions.png"

#: The master cell of expressions.png: its 3 by 2 grid of 512-pixel cells, top left.
MASTER_CELL = (0, 0, 512, 512)


def _master_on_white() -> Image.Image:
    """The storybook master laid on opaque white, as RGB."""
    with Image.open(EXPRESSIONS) as sheet:
        cell = sheet.convert("RGBA").crop(MASTER_CELL)
    paper = Image.new("RGBA", cell.size, (255, 255, 255, 255))
    paper.alpha_composite(cell)
    return paper.convert("RGB")


def test_the_peak_key_was_painted_from_the_master_on_white() -> None:
    """rest.png holds the master's pixels exactly, so the peak was asked of the approved art."""
    with Image.open(PEAK / "rest.png") as rest:
        assert rest.mode == "RGB"
        assert rest.size == (512, 512)
        assert rest.tobytes() == _master_on_white().tobytes()


def test_a_changed_cell_is_not_the_master() -> None:
    """The comparison sees one changed pixel, so it is not passing on any picture."""
    changed = _master_on_white()
    red, green, blue = changed.getpixel((256, 256))
    changed.putpixel((256, 256), (255 - red, green, blue))
    with Image.open(PEAK / "rest.png") as rest:
        assert rest.tobytes() != changed.tobytes()


def test_the_manifest_verifies_and_names_the_peak_as_its_one_source() -> None:
    """Every file the manifest names is its bytes, and the peak's record is a painted key."""
    manifest = verify_animation(REPOSITORY, YAWN)
    assert manifest["sources"] == ("animations/seated-yawn/keys/yawn-peak",)
    record = load_record(PEAK)
    master = record["master"]
    assert master is not None
    assert [ref["file"] for ref in record["inputs"]] == ["rest.png"]
    assert [ref["file"] for ref in manifest["outputs"]] == [
        f"animations/seated-yawn/keys/yawn-peak/{master['file']}"
    ]
