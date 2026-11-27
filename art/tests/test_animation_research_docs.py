"""Board task fa076f1f, A2: the animation research documents name only what exists.

Each document in ``docs/animation-research`` cites fairy paths and refusal
codes as inline code. A path whose first segment is a top-level directory of
this repository is read from the repository root, and one whose first segment
is a directory beside the document from that directory; a path in another
repository (Reels, Rabbit, Zamanda) or written as a pattern (``<name>``, ``*``)
is not this repository's to check. A ``FAIRY_`` code must be the code of a
refusal ``fairy_art`` raises.
"""

from __future__ import annotations

import re
from pathlib import Path

from fairy_art.errors import AssetError
from fairy_art.record import RecordMalformedError

REPOSITORY = Path(__file__).resolve().parents[2]
RESEARCH = REPOSITORY / "docs" / "animation-research"
DOCUMENTS = sorted(RESEARCH.glob("*.md"))

#: A path written as inline code: segments of path characters with at least one slash.
PATH = re.compile(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*/?")
CODE = re.compile(r"FAIRY_[A-Z_]+")


def _spans(document: Path) -> list[str]:
    """The inline code spans of ``document``, in order: every text between a pair of backticks."""
    return document.read_text(encoding="utf-8").split("`")[1::2]


def named_codes(document: Path) -> set[str]:
    """The refusal codes ``document`` writes as inline code."""
    return {span for span in _spans(document) if CODE.fullmatch(span)}


def _subclasses(base: type[AssetError]) -> list[type[AssetError]]:
    """Every class beneath ``base``, depth first."""
    found: list[type[AssetError]] = []
    for child in base.__subclasses__():
        found.extend([child, *_subclasses(child)])
    return found


def _codes() -> frozenset[str]:
    """Every refusal code fairy_art raises."""
    return frozenset(
        [AssetError.code, RecordMalformedError.code, *(cls.code for cls in _subclasses(AssetError))]
    )


def cited_paths(document: Path, root: Path) -> list[Path]:
    """The paths ``document`` cites in this repository, resolved, in order of citation."""
    tops = {path.name for path in root.iterdir() if path.is_dir()}
    beside = {path.name for path in document.parent.iterdir() if path.is_dir()}
    paths: list[Path] = []
    for token in (span for span in _spans(document) if PATH.fullmatch(span)):
        first = token.split("/")[0]
        if "/" not in token.rstrip("/"):
            continue
        if first in tops:
            paths.append(root / token)
        elif first in beside:
            paths.append(document.parent / token)
    return paths


def missing_paths(document: Path, root: Path) -> list[str]:
    """The paths ``document`` cites that do not exist, relative to ``root``."""
    return [
        path.relative_to(root).as_posix()
        for path in cited_paths(document, root)
        if not path.exists()
    ]


def test_the_research_documents_are_the_six_written() -> None:
    """A document left out of the glob would go unchecked."""
    assert [path.name for path in DOCUMENTS] == [
        "README.md",
        "asset-contract.md",
        "experiments.md",
        "inventory.md",
        "reproducibility.md",
        "route-c.md",
        "routes.md",
        "runtime.md",
    ]


def test_every_cited_fairy_path_exists() -> None:
    """The inventory, contract, runtime and reproducibility paths are all on disk."""
    assert {document.name: missing_paths(document, REPOSITORY) for document in DOCUMENTS} == {
        document.name: [] for document in DOCUMENTS
    }


def test_the_inventory_cites_the_scenes_it_compares() -> None:
    """Both historical scenes and the storybook's own sequence are among the inventory's paths."""
    cited = {
        path.relative_to(REPOSITORY).as_posix()
        for path in cited_paths(RESEARCH / "inventory.md", REPOSITORY)
    }
    assert {
        "app/src/character",
        "app/src/storybook/sequence.ts",
        "app/static/storybook.html",
        "assets/character/rose3d",
    } <= cited


def test_a_missing_path_is_seen_and_other_repositories_are_not(tmp_path: Path) -> None:
    """A path of this repository that is gone is named; Reels paths and patterns are passed by."""
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "here.ts").write_text("", encoding="utf-8")
    docs = tmp_path / "docs"
    (docs / "bench").mkdir(parents=True)
    document = docs / "notes.md"
    document.write_text(
        "`app/here.ts` `app/gone.ts` `bench/run.mjs` `reels/mushroom-fairy/fairy.py`"
        " `assets/<name>.json` `app/` `README.md`",
        encoding="utf-8",
    )
    assert missing_paths(document, tmp_path) == ["app/gone.ts", "docs/bench/run.mjs"]


def test_every_named_refusal_code_is_one_fairy_art_raises() -> None:
    """The reproducibility design's codes, each a real refusal's, and none invented."""
    named = {document.name: sorted(named_codes(document) - _codes()) for document in DOCUMENTS}
    assert named == {document.name: [] for document in DOCUMENTS}
    assert named_codes(RESEARCH / "reproducibility.md") == {
        "FAIRY_ANIMATION_FILE_MISSING",
        "FAIRY_ANIMATION_PATH_OUTSIDE",
        "FAIRY_ASSET_FILE_CHANGED",
        "FAIRY_ASSET_NAME_MISMATCH",
        "FAIRY_RECORD_MALFORMED",
    }


def test_an_invented_code_would_be_seen() -> None:
    """A code no refusal carries is outside the set the documents are held to."""
    assert "FAIRY_ANIMATION_INVENTED" not in _codes()
    assert {"FAIRY_ASSET", "FAIRY_RECORD_MALFORMED", "FAIRY_ANIMATION_FILE_MISSING"} <= _codes()
