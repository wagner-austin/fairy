"""``python -m fairy_art``: the one module that reads the process's arguments."""

from __future__ import annotations

import sys
from collections.abc import Sequence

from mcp_shared_py.event_poster import HttpPostFn, make_stdlib_http_post

from .cli import run


def production_transport(timeout_seconds: int) -> HttpPostFn:
    """The stdlib transport, for a request that may take ``timeout_seconds``."""
    return make_stdlib_http_post(timeout_seconds=timeout_seconds, user_agent="fairy-art/1")


def main(argv: Sequence[str]) -> int:
    """Run the step the arguments name and print what it did.

    Args:
        argv: The arguments after the program's name.

    Returns:
        0; every refusal propagates as its named error.
    """
    for line in run(argv, http_post_factory=production_transport):
        print(line)
    return 0


if __name__ in ("__main__",):
    sys.exit(main(sys.argv[1:]))
