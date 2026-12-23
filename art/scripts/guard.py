#!/usr/bin/env python
"""Run this repository's guard rules over src, tests and scripts.

The rules live in :mod:`fairy_art.guard`, importable and tested; this file is
only the runner, invoked by ``make lint`` after the shared guard of MCPs.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Final

from fairy_art.guard import run

PROJECT_DIR: Final[Path] = Path(__file__).resolve().parent.parent
PACKAGE_ROOT: Final[Path] = PROJECT_DIR / "src" / "fairy_art"
EXTRA_ROOTS: Final[tuple[Path, ...]] = (PROJECT_DIR / "tests", PROJECT_DIR / "scripts")


def main(package_root: Path = PACKAGE_ROOT, extra_roots: tuple[Path, ...] = EXTRA_ROOTS) -> int:
    """Run every rule and print what it found.

    Args:
        package_root: The ``src/fairy_art`` directory.
        extra_roots: ``tests`` and ``scripts``.

    Returns:
        1 if any rule was broken, else 0.
    """
    violations = run(package_root, *extra_roots)
    for violation in violations:
        print(f"GUARD  {violation}")
    if violations:
        print(f"\n{len(violations)} guard violation(s)")
        return 1
    print("guard: both rules pass")
    return 0


if __name__ in ("__main__",):
    sys.exit(main())
