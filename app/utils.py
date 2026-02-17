"""Shared text-processing and authentication utility functions."""

from __future__ import annotations

import hashlib
import re
from typing import Iterable


_TOKEN_SPLIT = re.compile(r"[^a-zA-Z0-9_]+")
_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "to",
    "with",
}


def parse_bearer_token(header_value: str | None) -> str | None:
    """Extract the token from an ``Authorization`` header value.

    Accepts bare tokens, ``Bearer <token>`` strings, and other schemes.  Returns
    ``None`` when the header is empty or contains only whitespace.

    Args:
        header_value: Raw ``Authorization`` header string, or ``None``.

    Returns:
        The extracted token string, or ``None`` if not present.
    """
    if not header_value:
        return None
    value = header_value.strip()
    if not value:
        return None
    if " " not in value:
        return value
    scheme, token = value.split(" ", 1)
    if scheme.lower() != "bearer":
        return value
    token = token.strip()
    return token or None


def sha256_text(value: str) -> str:
    """Return the hex-encoded SHA-256 digest of a UTF-8-encoded string.

    Args:
        value: The input string to hash.

    Returns:
        A 64-character lowercase hexadecimal digest.
    """
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def auth_fingerprint(token: str | None) -> str:
    """Produce a short, non-reversible fingerprint for a token.

    Used as a cache-key component so that cached results are scoped per
    authentication context without storing the raw token.

    Args:
        token: A GitHub API token, or ``None`` for unauthenticated requests.

    Returns:
        ``"anon"`` when *token* is falsy, otherwise the first 12 hex characters
        of the token's SHA-256 digest.
    """
    if not token:
        return "anon"
    return sha256_text(token)[:12]


def tokenize(text: str) -> list[str]:
    """Split *text* into lowercase tokens, filtering stopwords and short tokens.

    Args:
        text: The input string to tokenize.

    Returns:
        A list of tokens (length >= 2) with common English stopwords removed.
    """
    tokens = []
    for token in _TOKEN_SPLIT.split(text.lower()):
        if len(token) < 2:
            continue
        if token in _STOPWORDS:
            continue
        tokens.append(token)
    return tokens


def compact_text(text: str, max_chars: int) -> str:
    """Normalize whitespace and truncate *text* to *max_chars*.

    Collapses runs of whitespace into single spaces.  If the result exceeds
    *max_chars*, it is trimmed and an ellipsis (``...``) is appended.

    Args:
        text: The raw input text.
        max_chars: Maximum allowed length of the returned string.

    Returns:
        The compacted (and possibly truncated) string.
    """
    normalized = " ".join(text.split())
    if len(normalized) <= max_chars:
        return normalized
    return normalized[: max_chars - 3].rstrip() + "..."


def first_non_empty(items: Iterable[str]) -> str:
    """Return the first non-empty, non-whitespace string from *items*.

    Args:
        items: An iterable of strings to inspect.

    Returns:
        The first stripped string that is truthy, or ``""`` if none found.
    """
    for item in items:
        if item and item.strip():
            return item.strip()
    return ""


def extract_snippet(text: str, token: str, radius: int = 80) -> str:
    """Extract a context window around the first occurrence of *token* in *text*.

    If *token* is not found, returns a compacted prefix of *text* instead.

    Args:
        text: The source text to search within.
        token: The substring to locate (case-insensitive).
        radius: Number of characters to include before and after the match.

    Returns:
        A whitespace-normalized snippet with leading/trailing ``...`` markers
        when the window does not cover the full text.
    """
    if not text:
        return ""
    lowered = text.lower()
    index = lowered.find(token.lower())
    if index < 0:
        return compact_text(text, min(2 * radius, 180))
    start = max(0, index - radius)
    end = min(len(text), index + len(token) + radius)
    snippet = text[start:end].strip()
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."
    return " ".join(snippet.split())
