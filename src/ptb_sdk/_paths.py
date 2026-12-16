"""Validation of path parameters that may contain "/" (e.g. the journal path ``theses/<id>``)."""

from __future__ import annotations

import re

_SEGMENT = re.compile(r"[A-Za-z0-9_.\-]+")


def _wildcard_path(value: str) -> str:
    """Return ``value`` unchanged ("/" is not escaped) after checking it is safe.

    Each segment may only use letters, digits, ``_``, ``-`` and ``.``; empty, ``.`` and ``..``
    segments are rejected, so the request can never leave its endpoint.
    """
    if not isinstance(value, str) or not 1 <= len(value) <= 256:
        raise ValueError(f"invalid path {value!r}: must be a string of 1-256 characters")
    for seg in value.split("/"):
        if seg in ("", ".", "..") or not _SEGMENT.fullmatch(seg):
            raise ValueError(f"invalid path {value!r}: use segments of letters, digits, '_', '-', '.' separated by '/'")
    return value
