"""Limits apply per exhibit under the release-html-v1 profile."""

MAX_BYTES = 2 * 1024 * 1024
MAX_SLOTS = 200_000
MAX_NODES = 60_000
MAX_DEPTH = 96


class PreparationError(ValueError):
    """Safe diagnostic with no document content."""
