"""The committed assets: every record holds, and home_c's plate is exactly its master's."""

from __future__ import annotations

from pathlib import Path

import pytest
from mcp_shared_py.gemini_image import AspectRatio, ImageSize

from fairy_art.frame import derive_plate
from fairy_art.pipeline import read_checked, sha256_hex, verify_asset

ASSETS = Path(__file__).resolve().parents[2] / "assets"
RECORDS = sorted(ASSETS.glob("*/*/asset.json"))


def test_the_assets_are_the_ones_committed() -> None:
    """A record left out of the glob would go unverified."""
    assert [path.parent.name for path in RECORDS] == ["home_b", "home_c"]


@pytest.mark.parametrize("record", RECORDS, ids=[path.parent.name for path in RECORDS])
def test_every_committed_asset_verifies(record: Path) -> None:
    """Every named file is the bytes recorded, and every plate its master's."""
    verified = verify_asset(record.parent)
    assert verified["name"] == record.parent.name
    assert (verified["aspect_ratio"], verified["image_size"]) == (
        AspectRatio.LANDSCAPE_21_9,
        ImageSize.FOUR_K,
    )


def test_home_cs_plate_is_rederived_from_its_master_byte_for_byte() -> None:
    """Board task 5211b20a, A1: the committed PNG, re-derived from the master, identical."""
    home_c = ASSETS / "plates" / "home_c"
    record = verify_asset(home_c)
    assert record["master"] is not None
    assert record["plate"] is not None
    master = read_checked(home_c, record["master"])
    assert sha256_hex(master) == "e53c972463b6d772072e2efefd5a1063fd024d4c9330847ab23dfa1632462f27"
    assert derive_plate(master) == (home_c / record["plate"]["file"]).read_bytes()


def test_home_cs_input_is_the_file_that_was_sent() -> None:
    """The PNG the scratch script sent, by the SHA-256 read on demure where it was made."""
    home_c = ASSETS / "plates" / "home_c"
    record = verify_asset(home_c)
    assert [ref["sha256"] for ref in record["inputs"]] == [
        "8742e3b93b969ea5cbc8ef25084f400033e720e963ffa81c4deb8b16928947be"
    ]
