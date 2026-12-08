"""This repository's own guard rules, beside mcp-shared-py's workspace ones.

Two rules hold our image-quality invariants in code rather than in prose:

- ``no-jpeg-write``: nothing writes JPEG. A master is kept as Gemini sent it
  and everything derived is PNG, so no picture is JPEG-compressed twice. A
  ``save`` call given JPEG, as its format (``"JPEG"`` or ``"JPG"`` in any
  case) or as a file name Pillow would infer it from (``.jpg``, ``.jpeg``),
  is refused.
- ``one-reduction``: a picture is resized in :mod:`fairy_art.frame` alone, so
  every plate is reduced the one way, and never enlarged.

Tests may write JPEG, to make masters like Gemini's, so ``no-jpeg-write``
reads the package alone.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Final

#: The one module allowed to call ``resize``.
FRAME_MODULE: Final[str] = "frame.py"

#: JPEG's format names, as Pillow's ``save`` takes them, lowercased.
_JPEG_FORMATS: Final[frozenset[str]] = frozenset({"jpeg", "jpg"})

#: The file name endings Pillow's ``save`` infers JPEG from, lowercased.
_JPEG_SUFFIXES: Final[tuple[str, ...]] = (".jpg", ".jpeg")


def _source_files(roots: tuple[Path, ...]) -> list[Path]:
    """Every Python file under the roots, sorted."""
    return sorted(path for root in roots for path in root.rglob("*.py"))


def _method_calls(tree: ast.Module, name: str) -> list[ast.Call]:
    """Every call of an attribute named ``name``, in walk order."""
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in (name,)
    ]


def _names_jpeg(value: str) -> bool:
    """Whether a save argument asks for JPEG, as a format or by a file name's ending."""
    lowered = value.lower()
    return lowered in _JPEG_FORMATS or lowered.endswith(_JPEG_SUFFIXES)


def jpeg_writes(path: Path, tree: ast.Module) -> list[str]:
    """The ``no-jpeg-write`` violations in one module.

    Args:
        path: The module's file.
        tree: Its parsed source.

    Returns:
        One line per string a ``save`` call is given that asks for JPEG.
    """
    return [
        f"{path}:{call.lineno}: no-jpeg-write: save({argument.value!r}) writes JPEG; "
        "derived pictures are PNG"
        for call in _method_calls(tree, "save")
        for argument in [*call.args, *(keyword.value for keyword in call.keywords)]
        if isinstance(argument, ast.Constant)
        and isinstance(argument.value, str)
        and _names_jpeg(argument.value)
    ]


def resizes(path: Path, tree: ast.Module) -> list[str]:
    """The ``one-reduction`` violations in one module.

    Args:
        path: The module's file.
        tree: Its parsed source.

    Returns:
        One line per call of an attribute named ``resize``.
    """
    return [
        f"{path}:{call.lineno}: one-reduction: resize outside {FRAME_MODULE}"
        for call in _method_calls(tree, "resize")
    ]


def run(package_root: Path, *extra_roots: Path) -> list[str]:
    """Run both rules.

    ``no-jpeg-write`` reads the package's source; ``one-reduction`` reads the
    package, the tests and the scripts, except the frame module.

    Args:
        package_root: ``src/fairy_art``.
        extra_roots: ``tests`` and ``scripts``.

    Returns:
        Every violation, one line each, in file order.
    """
    violations: list[str] = []
    for path in _source_files((package_root, *extra_roots)):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        in_package = path.is_relative_to(package_root)
        if in_package:
            violations.extend(jpeg_writes(path, tree))
        if not (in_package and path.name in (FRAME_MODULE,)):
            violations.extend(resizes(path, tree))
    return violations


__all__ = ["FRAME_MODULE", "jpeg_writes", "resizes", "run"]
