"""Benchmark B2 token counts.

``tiktoken``'s ``o200k_base`` is an *approximation* of what a Claude, Codex or
Gemini model would count; it is used because it is public and reproducible.
Its vocabulary is downloaded once by tiktoken and cached (benchmark-only).
"""

from __future__ import annotations

from functools import cache

ENCODING = "o200k_base"


@cache
def _encoder():
    import tiktoken

    return tiktoken.get_encoding(ENCODING)


def count_tokens(text: str) -> int:
    return len(_encoder().encode(text, disallowed_special=()))
