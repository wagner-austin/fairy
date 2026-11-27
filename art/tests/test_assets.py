"""The committed assets: every record holds, and home_c's plate is exactly its master's."""

from __future__ import annotations

from pathlib import Path

import pytest
from mcp_shared_py.gemini_image import AspectRatio, ImageSize

from fairy_art.assets import verify_any, verify_imported
from fairy_art.frame import derive_plate
from fairy_art.pipeline import read_checked, sha256_hex, verify_asset

ASSETS = Path(__file__).resolve().parents[2] / "assets"
RECORDS = sorted(ASSETS.glob("*/*/asset.json"))
PAINTED = [ASSETS / "plates" / "home_b", ASSETS / "plates" / "home_c"]
IMPORTED = [
    ASSETS / "character" / "rose",
    ASSETS / "plates" / "home_furnished",
    ASSETS / "plates" / "home_twilight",
]


def test_the_assets_are_the_ones_committed() -> None:
    """A record left out of the glob would go unverified; each is one kind or the other."""
    assert [path.parent for path in RECORDS] == sorted([*PAINTED, *IMPORTED])


@pytest.mark.parametrize("record", RECORDS, ids=[path.parent.name for path in RECORDS])
def test_every_committed_asset_verifies(record: Path) -> None:
    """Every named file is the bytes recorded, whichever kind of record names it."""
    assert verify_any(record.parent)["name"] == record.parent.name


@pytest.mark.parametrize("asset", PAINTED, ids=[path.name for path in PAINTED])
def test_every_painted_asset_is_a_gemini_record(asset: Path) -> None:
    """The pipeline's own records: 21:9 at 4K, with every plate its master's."""
    verified = verify_asset(asset)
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


def test_the_imported_records_keep_what_their_first_records_said() -> None:
    """Board task 96ffbaba, A2: every digest, size and command of faf7facb's records, carried over.

    The expected values are those records' own, read from ``git show
    10d8d03:assets/<kind>/<name>/asset.json`` before they were rewritten.
    """
    rose, furnished, twilight = (verify_imported(asset) for asset in IMPORTED)
    assert {record["generator"] for record in (rose, furnished, twilight)} == {
        "Codex built-in image_gen"
    }
    assert {record["model"] for record in (rose, furnished, twilight)} == {None}
    assert {record["created"] for record in (rose, furnished, twilight)} == {"2026-11-23"}
    assert rose["master"] == {
        "file": "atlas.png",
        "sha256": "ac5699dfcbd0ce7129fc3c1cdf1d5540886298fcb9f21ef1466df3e32f076f97",
        "width": 1536,
        "height": 1024,
    }
    assert (rose["plate"], rose["references"], rose["requested_size"]) == (None, (), None)
    assert [(record["master"]["sha256"], record["plate"]) for record in (furnished, twilight)] == [
        (
            "6bd1d6ecbb8a7c4c7d9dd6bbef3aed20d198e9584b9c97fe00139e0178f65b87",
            {
                "file": "plate.png",
                "sha256": "4445ed540038c04e0d2726c28430b585c8eac306caac7afeb027848fc7d90e7c",
                "width": 1600,
                "height": 720,
            },
        ),
        (
            "70d841fc2a27d1aaeb561ac5db510f72075e8a5574fc43bb4619f1f766417555",
            {
                "file": "plate.png",
                "sha256": "1e7f88a9c90e49ae9be4ad5ef68c07ae647cf5758764e9f359b3b5229b22f15d",
                "width": 1600,
                "height": 720,
            },
        ),
    ]
    assert twilight["references"][0] == {
        "repository": "https://github.com/wagner-austin/reels",
        "file": "lantern-dock/assets/painted_b.png",
        "sha256": "f1925bce06261aab37db5f77e0c2b60d998185504cc822549598467ea2148aba",
        "purpose": "Actual painterly texture, shadow depth and luminous lighting reference",
    }
    assert [reference["file"] for reference in furnished["references"]] == ["../home_c/plate.png"]
    assert furnished["references"][0]["sha256"] == (
        "008a6d4853d31c090ccd254852bdca3aca794ea8c00ffdf9b705fdb3a20db5f2"
    )
    assert [record["derivation"] for record in (rose, furnished, twilight)] == [
        "Original bytes preserved; PixiJS selects cells at runtime and reduces each piece around"
        " its measured joint.",
        "ffmpeg -loglevel error -i assets/plates/home_furnished/master.png -vf"
        " 'crop=1868:841,scale=1600:720:flags=lanczos' -frames:v 1"
        " assets/plates/home_furnished/plate.png",
        "ffmpeg -loglevel error -i assets/plates/home_twilight/master.png -vf"
        " 'crop=1868:841,scale=1600:720:flags=lanczos' -frames:v 1"
        " assets/plates/home_twilight/plate.png",
    ]


def test_roses_atlas_layout_is_kept_in_its_note() -> None:
    """Its old record's format, cellSize and cells, which the imported kind keeps as prose.

    The old record held ``"format": "RGBA PNG"``, ``"cellSize": 512`` and the
    cells ``[["body", "open-face", "closed-face"], ["left-wings",
    "right-wings", "wave-arm"]]`` (``git show 10d8d03``); each row is written
    in order, its cells joined by commas and the rows by a semicolon.
    """
    note = verify_imported(IMPORTED[0])["note"]
    assert "RGBA PNG atlas of 512 px cells in two rows: " in note
    rows = [["body", "open-face", "closed-face"], ["left-wings", "right-wings", "wave-arm"]]
    assert "; ".join(", ".join(row) for row in rows) in note


def test_the_imported_prompts_are_the_bytes_first_committed() -> None:
    """Board task 96ffbaba, A2: no prompt changed when its digest was first written down.

    The old records named each prompt without a digest, so the expected values
    are the SHA-256 of each ``prompt.txt`` as committed at ``10d8d03``, read
    with ``git show 10d8d03:<asset>/prompt.txt | sha256sum``; verify then
    holds the file to it.
    """
    assert [verify_imported(asset)["prompt"]["sha256"] for asset in IMPORTED] == [
        "e07fe6fe1d5e3b7096448d4dfaad8d07c349e946a8439784e4c6a03f698c5213",
        "4bca89057698bae11410e246065140e815069868de6455812fe7186d813a37c7",
        "ae6b676b6d535e8ca98c6ffd724c862e092e0785d1c6049afae1a89d749ff5a4",
    ]
