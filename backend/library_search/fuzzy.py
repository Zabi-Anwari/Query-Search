"""Query correction: prefix expansion and the Levenshtein typo fallback.

For every content word of the query (stopwords are skipped):
  1. exact     – the word is in the library vocabulary: keep it;
  2. prefix    – ≥ ``min_prefix`` letters and the start of library words:
                 expand to them (``photo`` → ``photosynthesis``);
  3. real_word – a correctly spelled English word (in the dictionary) that the
                 library simply doesn't contain: never "correct" it
                 (``bug`` stays ``bug`` instead of becoming ``but``);
  4. typo      – a library word within the allowed edit distance that starts
                 with the same letter: replace it (``photosynthsis`` → ``photosynthesis``);
  5. unknown   – nothing close: keep it (it simply matches nothing in BM25).

Allowed distance: 0 edits for words of 1–2 letters, 1 for 3–4 letters, 2 for longer
words. Candidates must keep the first letter (like ``prefix_length=1`` in
Elasticsearch's fuzzy query): without that rule "chocolate cake recipe" became
"chocolate make precise" and matched the CRISPR document ("precise cut").

Typo candidates are ranked by edit distance, then document frequency, then the
length of the shared prefix (people rarely mistype the first letters):
``pres`` → ``press`` rather than ``prey``.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .tokenizer import STOPWORDS, TOKEN_RE, compose, fold


def levenshtein(a: str, b: str) -> int:
    """Minimum number of single-character insertions, deletions and substitutions."""
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        current = [i]
        for j, cb in enumerate(b, start=1):
            current.append(min(
                previous[j] + 1,               # delete ca
                current[j - 1] + 1,            # insert cb
                previous[j - 1] + (ca != cb),  # substitute
            ))
        previous = current
    return previous[-1]


def max_distance(word: str) -> int:
    """0 edits for 1–2 letters, 1 edit for 3–4 letters, 2 edits for longer words."""
    if len(word) <= 2:
        return 0
    return 1 if len(word) <= 4 else 2


def common_prefix(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


@dataclass(frozen=True)
class WordFix:
    original: str
    kind: str                       # "exact" | "prefix" | "real_word" | "typo" | "unknown" | "stopword"
    replacements: tuple[str, ...]   # words actually searched
    distance: int | None = None     # edit distance for typos


@dataclass(frozen=True)
class QueryCorrection:
    original: str
    words: tuple[WordFix, ...]
    search_terms: tuple[str, ...]          # what BM25 searches for
    corrected_text: str                    # original text with typos replaced
    suggestion: str | None = None          # "Did you mean …?" (only when a typo was fixed)
    expansions: dict[str, tuple[str, ...]] = field(default_factory=dict)

    @property
    def typo_fixes(self) -> dict[str, str]:
        return {w.original: w.replacements[0] for w in self.words if w.kind == "typo"}

    @property
    def changed(self) -> bool:
        return any(w.kind in ("typo", "prefix") for w in self.words)


class QueryCorrector:
    def __init__(self, df: Counter, min_prefix: int = 5, max_expansions: int = 3,
                 typo_prefix_length: int = 1, dictionary: frozenset[str] | None = None) -> None:
        self.df = df
        self.vocab = set(df)
        self.min_prefix = min_prefix
        self.max_expansions = max_expansions
        self.typo_prefix_length = typo_prefix_length   # letters a typo fix must keep
        self.dictionary = dictionary or frozenset()    # correctly spelled words: never corrected
        self._sorted_vocab = sorted(self.vocab)

    # ---------------------------------------------------------------- per word
    def expand_prefix(self, word: str) -> tuple[str, ...]:
        if len(word) < self.min_prefix:
            return ()
        matches = [v for v in self._sorted_vocab if v.startswith(word) and v != word]
        matches.sort(key=lambda v: (-self.df[v], len(v), v))
        return tuple(matches[: self.max_expansions])

    def closest_word(self, word: str) -> tuple[str, int] | None:
        limit = max_distance(word)
        if limit == 0:
            return None
        keep = word[: self.typo_prefix_length]
        best: tuple[tuple, str, int] | None = None
        for v in self.vocab:
            if abs(len(v) - len(word)) > limit or not v.startswith(keep):
                continue
            d = levenshtein(word, v)
            if d > limit:
                continue
            key = (d, -self.df[v], -common_prefix(word, v), v)
            if best is None or key < best[0]:
                best = (key, v, d)
        return (best[1], best[2]) if best else None

    def fix_word(self, word: str) -> WordFix:
        if word in STOPWORDS:
            return WordFix(word, "stopword", ())
        if word in self.vocab:
            return WordFix(word, "exact", (word,))
        expansions = self.expand_prefix(word)
        if expansions:
            return WordFix(word, "prefix", expansions)
        if word in self.dictionary:
            return WordFix(word, "real_word", (word,))
        closest = self.closest_word(word)
        if closest:
            return WordFix(word, "typo", (closest[0],), closest[1])
        return WordFix(word, "unknown", (word,))

    # --------------------------------------------------------------- per query
    def correct(self, text: str) -> QueryCorrection:
        fixes: list[WordFix] = []
        pieces: list[str] = []
        last = 0
        text = compose(text)
        # fold() keeps the length, so a match in the folded text has the same position in the text as typed
        for match in TOKEN_RE.finditer(fold(text)):
            word = match.group()
            fix = self.fix_word(word)
            fixes.append(fix)
            pieces.append(text[last:match.start()])
            pieces.append(fix.replacements[0] if fix.kind == "typo" else text[match.start():match.end()])
            last = match.end()
        pieces.append(text[last:])
        corrected_text = "".join(pieces)

        search_terms: list[str] = []
        for fix in fixes:
            for term in fix.replacements:
                if term not in search_terms:
                    search_terms.append(term)

        has_typo = any(f.kind == "typo" for f in fixes)
        return QueryCorrection(
            original=text,
            words=tuple(fixes),
            search_terms=tuple(search_terms),
            corrected_text=corrected_text,
            suggestion=corrected_text if has_typo else None,
            expansions={f.original: f.replacements for f in fixes if f.kind == "prefix"},
        )
