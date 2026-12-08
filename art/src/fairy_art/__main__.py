"""``python -m fairy_art``: the one module that reads the process's arguments."""

from __future__ import annotations

import sys
from collections.abc import Sequence

from .cli import run


def main(argv: Sequence[str]) -> int:
    """Run the step the arguments name and print what it did.

    Args:
        argv: The process's arguments as ``sys.argv`` holds them, the
            program's name first; the step and its arguments follow it.

    Returns:
        0; every refusal propagates as its named error.
    """
    for line in run(argv[1:]):
        print(line)
    return 0


if __name__ in ("__main__",):
    sys.exit(main(sys.argv))
