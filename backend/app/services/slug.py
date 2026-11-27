"""Slug helpers - ASCII transliteration plus CJK fallback."""

from __future__ import annotations

import hashlib
import re
import unicodedata

_SLUG_RE = re.compile(r"[^a-z0-9\u4e00-\u9fff]+")


def slugify(text: str, fallback: str = "post") -> str:
    """Turn a title into a URL slug.

    Latin text is normalised (NFKD) and hyphenated; CJK survives untouched so
    中文标题 keeps a readable slug instead of collapsing to ``post-1``.
    """
    normalised = unicodedata.normalize("NFKD", text or "")
    ascii_only = normalised.encode("ascii", "ignore").decode("ascii").lower()
    candidate = ascii_only if ascii_only.strip() else (text or "").lower()
    candidate = _SLUG_RE.sub("-", candidate).strip("-")
    candidate = re.sub(r"-{2,}", "-", candidate)
    if len(candidate) > 180:
        candidate = candidate[:180].rstrip("-")
    return candidate or fallback


def short_hash(text: str, length: int = 6) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:length]


def unique_slug(base: str, exists: "callable[[str], bool]") -> str:
    """``exists`` is a sync predicate; the caller pre-loads existing slugs."""
    candidate = base
    n = 2
    while exists(candidate):
        candidate = f"{base}-{n}"
        n += 1
    return candidate
