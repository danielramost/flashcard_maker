"""Text normalization for exact-duplicate pre-filtering.

This is the cheap first filter; semantic (frame based) matching comes later.
"""

from __future__ import annotations

import re
import unicodedata

_HTML = re.compile(r"<[^>]+>")
_SOUND = re.compile(r"\[sound:[^\]]*\]")
_NBSP = re.compile(r"&nbsp;|\xa0")
_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)
_SPACES = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Lowercase, strip HTML/audio tags/punctuation, collapse whitespace.

    Umlauts are preserved (`schon` and `schön` are different words); `ß` folds to `ss`.
    """
    text = _SOUND.sub(" ", text)
    text = _HTML.sub(" ", text)
    text = _NBSP.sub(" ", text)
    text = unicodedata.normalize("NFC", text).casefold()
    text = _PUNCT.sub(" ", text)
    return _SPACES.sub(" ", text).strip()
