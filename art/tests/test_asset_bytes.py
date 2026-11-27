"""Board task 96ffbaba, A2: no file under assets/ changed except the three rewritten records.

The expected digests are those of every file in ``assets/`` at fairy
``10d8d03``, the commit before the imported records were rewritten, each read
with ``git show 10d8d03:<path> | sha256sum``. Only ``rose``,
``home_furnished`` and ``home_twilight``'s ``asset.json`` were meant to
change, so they alone are left out; a file added or removed fails too.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[2] / "assets"

#: The three records the imported record kind rewrote, relative to assets/.
REWRITTEN = frozenset(
    {
        "character/rose/asset.json",
        "plates/home_furnished/asset.json",
        "plates/home_twilight/asset.json",
    }
)

#: Every other file under assets/ at 10d8d03, by its SHA-256 there.
AT_BASE = {
    "character/rose/atlas.png": "ac5699dfcbd0ce7129fc3c1cdf1d5540886298fcb9f21ef1466df3e32f076f97",
    "character/rose/prompt.txt": "e07fe6fe1d5e3b7096448d4dfaad8d07c349e946a8439784e4c6a03f698c5213",
    "character/rose3d/README.md": (
        "7f01e2480c81f7a0ba75b873585fdee259c2aa43568079facec3b1d259e1f738"
    ),
    "character/rose3d/base-license.txt": (
        "0f4beaf0fe360a7732e58bbe3dbf60a2422367fbea60cb9ea4add968f383268e"
    ),
    "character/rose3d/foliage.png": (
        "dab13fa1923543c61a75ca540ff43b20cb031603184f711285a97ffc0ece3112"
    ),
    "character/rose3d/garden.glb": (
        "e565835dc6a3d5c9c6613d89f613bc4aca53abec1002f3760c27283e50054eaa"
    ),
    "character/rose3d/hair.glb": "6d4b7a86356854458489249c01a35b50e20d5a957d1b42b74e4c2488a45944fe",
    "character/rose3d/head.glb": "062d2640cb711d211c1527415c4bf7b851e0263a16e81bff120dffd39267ead5",
    "character/rose3d/home-fabric.png": (
        "153b62f585a4e5981075126993981e001b9753647859333e229dd4a58a25da7a"
    ),
    "character/rose3d/home.glb": "d3126ef84dddbb5ad055b53f43a96c4fbce9c0005b99d2699049184029d575ad",
    "character/rose3d/motion-license.txt": (
        "6d01f55c6e4c49a2c9963e147e561945ae2c83958c8ca667d90a6bffdbfac061"
    ),
    "character/rose3d/motions.glb": (
        "69591853d817488edaa8fd9bf8fc1d821eaeaf789f8627b3cd23b41c4ed67997"
    ),
    "character/rose3d/outfits-license.txt": (
        "2202cc2f608c4210790b112e5f121bc2e7f8dced7b5b1c7f4be6203461bdebbb"
    ),
    "character/rose3d/prompts.md": (
        "9d6eb3ced35abe165d725017c1af4217c6222d68b416f3605dcd766d54ba6795"
    ),
    "plates/home_b/asset.json": "3587d0fd3e5eda60ffe74c8f52b3bb12fc649c8459107ef9b1dbc31e85c9f4ca",
    "plates/home_b/master.jpg": "75b7ed66edd65e605afb7446b0d9212e7d7f0938940a770b9f5ccb4febc8b4e2",
    "plates/home_b/prompt.txt": "0cb95fa0e8066d16d6dafbb6e25aef272b088d0788123170883ff3411168428e",
    "plates/home_c/asset.json": "b27457f7ada8bae4fe6ed280fd8f75ef56400140689a5cfe83f6dfcad4e2b0bd",
    "plates/home_c/inputs/home_b.png": (
        "8742e3b93b969ea5cbc8ef25084f400033e720e963ffa81c4deb8b16928947be"
    ),
    "plates/home_c/master.jpg": "e53c972463b6d772072e2efefd5a1063fd024d4c9330847ab23dfa1632462f27",
    "plates/home_c/plate.png": "008a6d4853d31c090ccd254852bdca3aca794ea8c00ffdf9b705fdb3a20db5f2",
    "plates/home_c/prompt.txt": "798b5910511e96b2445fd5982ef6a35fa0d499c196bc01673ab9cc5cbffecc74",
    "plates/home_furnished/master.png": (
        "6bd1d6ecbb8a7c4c7d9dd6bbef3aed20d198e9584b9c97fe00139e0178f65b87"
    ),
    "plates/home_furnished/plate.png": (
        "4445ed540038c04e0d2726c28430b585c8eac306caac7afeb027848fc7d90e7c"
    ),
    "plates/home_furnished/prompt.txt": (
        "4bca89057698bae11410e246065140e815069868de6455812fe7186d813a37c7"
    ),
    "plates/home_twilight/master.png": (
        "70d841fc2a27d1aaeb561ac5db510f72075e8a5574fc43bb4619f1f766417555"
    ),
    "plates/home_twilight/plate.png": (
        "1e7f88a9c90e49ae9be4ad5ef68c07ae647cf5758764e9f359b3b5229b22f15d"
    ),
    "plates/home_twilight/prompt.txt": (
        "ae6b676b6d535e8ca98c6ffd724c862e092e0785d1c6049afae1a89d749ff5a4"
    ),
}


def _digests(root: Path) -> dict[str, str]:
    """Every file under ``root`` except the rewritten records, by its SHA-256."""
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file() and path.relative_to(root).as_posix() not in REWRITTEN
    }


def test_every_other_asset_file_is_the_one_at_the_base() -> None:
    """28 files, each the bytes it was at 10d8d03, and no file added or removed."""
    assert len(AT_BASE) == 28
    assert _digests(ASSETS) == AT_BASE


def test_a_changed_byte_or_an_added_file_is_seen(tmp_path: Path) -> None:
    """The comparison above fails on one changed byte in a GLB, and on one new file."""
    copy = tmp_path / "assets"
    shutil.copytree(ASSETS, copy)
    glb = copy / "character" / "rose3d" / "head.glb"
    data = bytearray(glb.read_bytes())
    data[100] ^= 1
    glb.write_bytes(bytes(data))
    (copy / "plates" / "home_b" / "extra.png").write_bytes(b"new")
    changed = _digests(copy)
    assert changed != AT_BASE
    assert {path for path in changed if changed[path] != AT_BASE.get(path)} == {
        "character/rose3d/head.glb",
        "plates/home_b/extra.png",
    }
