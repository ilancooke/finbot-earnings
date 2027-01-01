"""Prepare verified release bytes without invoking the fiscal worker."""

from hashlib import sha256

from .limits import MAX_BYTES, PreparationError
from .reader import Reader
from .view import reference, render, resolve

PROFILE = "release-html-v1"
VERSION = "1.0"
SOURCE_KEYS = ("source_id", "accession", "release", "cik", "exhibit", "accepted_utc",
               "sha256", "downloaded_bytes")


def prepare(source: dict, raw_bytes: bytes, config: str) -> dict:
    """The caller validates source identity, chronology and the complete request."""
    if config != PROFILE:
        raise PreparationError("unsupported preparation profile")
    if not isinstance(raw_bytes, bytes) or not 0 < len(raw_bytes) <= MAX_BYTES:
        raise PreparationError("invalid or excessive exhibit size")
    if (any(k not in source for k in SOURCE_KEYS) or
            source["downloaded_bytes"] != len(raw_bytes) or
            source["sha256"] != sha256(raw_bytes).hexdigest()):
        raise PreparationError("source descriptor or integrity mismatch")
    return dict(version=VERSION, profile=config, source={k: source[k] for k in SOURCE_KEYS},
                **Reader().read(raw_bytes))
