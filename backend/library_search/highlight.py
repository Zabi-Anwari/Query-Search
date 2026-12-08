"""Substring search (Knuth–Morris–Pratt) and highlighting.

Substring search answers "where does this string appear?". The naive method
re-checks the pattern at every start position (O(n·m) in the worst case). KMP
pre-computes, for every prefix of the pattern, the length of its longest proper
prefix that is also a suffix. After a mismatch it uses that table to continue
without moving backwards in the text, so the whole search is O(n + m).

Matching ignores case and accents (as the tokenizer does) and finds a pattern at
the start of longer words too ("photo" inside "photosynthesis"), which BM25's
whole-word index cannot do.
For highlighting, a match must begin where a word begins: otherwise a short
query word lights up inside unrelated words ("man" in "command", "salesman").
``find_spans(..., word_start=False)`` gives the raw substring matches.
"""

from __future__ import annotations

from dataclasses import dataclass

from .tokenizer import fold


# --------------------------------------------------------------------------- KMP
def kmp_prefix_table(pattern: str) -> list[int]:
    """table[i] = length of the longest proper prefix of pattern[:i+1] that is also its suffix."""
    table = [0] * len(pattern)
    length = 0
    for i in range(1, len(pattern)):
        while length and pattern[i] != pattern[length]:
            length = table[length - 1]
        if pattern[i] == pattern[length]:
            length += 1
        table[i] = length
    return table


def kmp_find_all(text: str, pattern: str) -> list[int]:
    """Start index of every (possibly overlapping) occurrence of pattern in text."""
    if not pattern:
        return []
    table = kmp_prefix_table(pattern)
    positions = []
    matched = 0
    for i, ch in enumerate(text):
        while matched and ch != pattern[matched]:
            matched = table[matched - 1]
        if ch == pattern[matched]:
            matched += 1
            if matched == len(pattern):
                positions.append(i - matched + 1)
                matched = table[matched - 1]
    return positions


# ------------------------------------------------------------------ spans/snippets
@dataclass(frozen=True)
class Span:
    start: int
    end: int  # exclusive


@dataclass(frozen=True)
class Snippet:
    text: str
    spans: tuple[Span, ...]   # relative to snippet.text
    starts_mid: bool          # text was cut on the left  -> show "…"
    ends_mid: bool            # text was cut on the right -> show "…"


@dataclass(frozen=True)
class Highlight:
    title_spans: tuple[Span, ...]
    text_spans: tuple[Span, ...]
    snippets: tuple[Snippet, ...]
    matched_terms: tuple[str, ...]

    @property
    def literal_match(self) -> bool:
        return bool(self.title_spans or self.text_spans)


def merge_spans(spans: list[Span]) -> list[Span]:
    """Sort and merge overlapping or touching spans."""
    merged: list[Span] = []
    for span in sorted(spans, key=lambda s: (s.start, s.end)):
        if merged and span.start <= merged[-1].end:
            merged[-1] = Span(merged[-1].start, max(merged[-1].end, span.end))
        else:
            merged.append(span)
    return merged


def starts_word(text: str, pos: int) -> bool:
    """True if position pos is the first character of a word."""
    return pos == 0 or not text[pos - 1].isalnum()


def find_spans(text: str, patterns: list[str], word_start: bool = True) -> tuple[list[Span], list[str]]:
    """Merged spans of all occurrences (ignoring case and accents), plus the patterns that matched.

    With word_start=True (the default) only matches that begin a word count.
    fold() keeps the length, so positions in the folded text are positions in ``text``.
    """
    folded = fold(text)
    spans: list[Span] = []
    matched: list[str] = []
    for pattern in patterns:
        p = fold(pattern)
        positions = kmp_find_all(folded, p)
        if word_start:
            positions = [pos for pos in positions if starts_word(folded, pos)]
        if positions:
            matched.append(pattern)
            spans.extend(Span(pos, pos + len(p)) for pos in positions)
    return merge_spans(spans), matched


def make_snippets(text: str, spans: list[Span], context: int = 60, max_snippets: int = 3) -> list[Snippet]:
    """Short excerpts around the matches, cut at word boundaries."""
    if not spans:
        end = min(len(text), 2 * context)
        if end < len(text):
            end = max(text.rfind(" ", 0, end), 1)
        return [Snippet(text[:end], (), False, end < len(text))]

    windows: list[list[int]] = []
    for span in spans:
        start = max(0, span.start - context)
        end = min(len(text), span.end + context)
        if start > 0:                         # do not cut a word on the left
            space = text.find(" ", start, span.start)
            start = space + 1 if space != -1 else start
        if end < len(text):                   # nor on the right
            space = text.rfind(" ", span.end, end)
            end = space if space != -1 else end
        if windows and start <= windows[-1][1]:
            windows[-1][1] = max(windows[-1][1], end)
        else:
            windows.append([start, end])

    snippets = []
    for start, end in windows[:max_snippets]:
        inside = tuple(Span(s.start - start, s.end - start) for s in spans if s.start >= start and s.end <= end)
        snippets.append(Snippet(text[start:end], inside, start > 0, end < len(text)))
    return snippets


def highlight_document(title: str, text: str, patterns: list[str], context: int = 60) -> Highlight:
    title_spans, title_terms = find_spans(title, patterns)
    text_spans, text_terms = find_spans(text, patterns)
    matched = tuple(dict.fromkeys(title_terms + text_terms))
    return Highlight(tuple(title_spans), tuple(text_spans), tuple(make_snippets(text, text_spans, context)), matched)


def mark(text: str, spans: tuple[Span, ...] | list[Span], left: str = "[", right: str = "]") -> str:
    """Plain-text rendering: wrap every span in markers (used by the notebook and CLI)."""
    out, last = [], 0
    for span in spans:
        out.append(text[last:span.start])
        out.append(left + text[span.start:span.end] + right)
        last = span.end
    out.append(text[last:])
    return "".join(out)
