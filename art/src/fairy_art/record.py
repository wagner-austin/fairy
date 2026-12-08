"""JSON key, SHA-256 digest, and refusal helpers shared by bear verification."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping

from mcp_shared_py.validation import require_str
from mcp_shared_py.validation_containers import require_mapping


class RecordMalformedError(ValueError):
    """A record or manifest that violates its schema. Error code ``FAIRY_RECORD_MALFORMED``."""

    code: str = "FAIRY_RECORD_MALFORMED"

    def __init__(self, source: str, reason: str) -> None:
        """Build the refusal.

        Args:
            source: Where the record was read from.
            reason: What about it rules it out.
        """
        super().__init__(f"{self.code}: {source} {reason}")


def sha256_hex(data: bytes) -> str:
    """Return the lowercase hexadecimal SHA-256 digest of ``data``."""
    return hashlib.sha256(data).hexdigest()


def require_digest(value: object, field: str, source: str) -> str:
    """Validate a lowercase 64-hex-digit SHA-256 string read from JSON.

    Args:
        value: The JSON value.
        field: Its field, for refusals.
        source: Where it was read from, for refusals.

    Returns:
        The digest.

    Raises:
        RecordMalformedError: When it is not 64 lowercase hex digits.
        JSONTypeError: When it is not a string.
    """
    digest = require_str(value, field)
    if len(digest) not in (64,) or digest.strip("0123456789abcdef"):
        raise RecordMalformedError(source, f"{field} {digest!r} is not a lowercase SHA-256")
    return digest


def require_exact_keys(
    value: object, keys: tuple[str, ...], field: str, source: str
) -> Mapping[str, object]:
    """Validate a JSON object holding exactly ``keys`` in any order.

    Args:
        value: The JSON value.
        keys: The keys it must hold.
        field: Its field, for refusals.
        source: Where it was read from, for refusals.

    Returns:
        The object.

    Raises:
        RecordMalformedError: When it holds a key not given, or lacks one.
        JSONTypeError: When it is not an object.
    """
    document = require_mapping(value, field)
    if sorted(document) not in (sorted(keys),):
        raise RecordMalformedError(
            source, f"{field} holds {sorted(document)}, not {' and '.join(keys)}"
        )
    return document


__all__ = [
    "RecordMalformedError",
    "require_digest",
    "require_exact_keys",
    "sha256_hex",
]
