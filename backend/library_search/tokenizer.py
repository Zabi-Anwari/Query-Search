"""Tokenization shared by indexing, querying and the data checks.

A token is a run of Unicode letters or digits, lowercased and without accents.
Everything else splits:
    "NLP-305"        -> ["nlp", "305"]
    "“Caucus-race”"  -> ["caucus", "race"]      (curly quotes and hyphen)
    "Caucus–Race"    -> ["caucus", "race"]      (en dash)
    "Chang’an"       -> ["chang", "an"]         (curly apostrophe)
    "Rūmī"           -> ["rumi"]                (accents dropped)

The class tokenizer removed only ASCII punctuation, so curly quotes stayed glued
to words ("caucusrace”") and exact matches failed; this one has no such gap.
"""

from __future__ import annotations

import functools
import re
import unicodedata

TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)

# Used to decide which query words carry meaning. Documents are indexed with all
# tokens; only the BM25 *query* drops stopwords.
STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "but", "of", "in", "on", "at", "to", "for",
    "from", "by", "with", "as", "is", "are", "was", "were", "be", "been", "it",
    "its", "this", "that", "these", "those", "into", "onto", "up", "down", "out",
    "over", "who", "whom", "what", "which", "when", "where", "why", "how", "s",
})


def fold(text: str) -> str:
    """Lowercase and drop accents one character at a time: "Rūmī" -> "rumi", "Café" -> "cafe".

    The result has the same length as ``text``, so a position in one is the same
    position in the other (the highlighter and the query corrector rely on this).
    A character that would not stay a single character, such as "ﬁ", is kept.
    """
    return "".join(map(_fold_char, text))


@functools.lru_cache(maxsize=4096)
def _fold_char(char: str) -> str:
    if char.isascii():
        return char.lower()
    base = "".join(c for c in unicodedata.normalize("NFKD", char) if not unicodedata.combining(c))
    if len(base) != 1:
        base = char
    lowered = base.lower()
    return lowered if len(lowered) == 1 else base


def compose(text: str) -> str:
    """Join accents typed as separate marks to their letters ("u" + "̄" -> "ū"), so fold() can drop them."""
    return unicodedata.normalize("NFC", text)


def tokenize(text: str) -> list[str]:
    """All tokens of ``text``, lowercased and without accents, in order."""
    return TOKEN_RE.findall(fold(compose(text)))


def content_tokens(text: str) -> list[str]:
    """Tokens without stopwords, in order (duplicates kept)."""
    return [t for t in tokenize(text) if t not in STOPWORDS]
