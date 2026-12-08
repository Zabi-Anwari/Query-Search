import random

from library_search.highlight import (
    Span,
    find_spans,
    highlight_document,
    kmp_find_all,
    kmp_prefix_table,
    make_snippets,
    mark,
    merge_spans,
)


def naive_find_all(text: str, pattern: str) -> list[int]:
    return [i for i in range(len(text) - len(pattern) + 1) if text[i:i + len(pattern)] == pattern]


def test_prefix_table_classic_example():
    assert kmp_prefix_table("ababaca") == [0, 0, 1, 2, 3, 0, 1]
    assert kmp_prefix_table("aaaa") == [0, 1, 2, 3]


def test_overlapping_matches():
    assert kmp_find_all("aaaa", "aa") == [0, 1, 2]
    assert kmp_find_all("abababa", "aba") == [0, 2, 4]


def test_kmp_agrees_with_naive_search_on_random_strings():
    rng = random.Random(7)
    for _ in range(500):
        text = "".join(rng.choice("ab") for _ in range(rng.randint(0, 30)))
        pattern = "".join(rng.choice("ab") for _ in range(rng.randint(1, 5)))
        assert kmp_find_all(text, pattern) == naive_find_all(text, pattern)


def test_empty_pattern_finds_nothing():
    assert kmp_find_all("abc", "") == []


def test_case_insensitive_and_at_the_start_of_longer_words():
    spans, matched = find_spans("Photosynthesis is a PHOTO-chemical process", ["photo"])
    assert spans == [Span(0, 5), Span(20, 25)]
    assert matched == ["photo"]


def test_matches_must_begin_a_word():
    text = "the command, a salesman, mankind and man"
    spans, _ = find_spans(text, ["man"])
    assert [s.start for s in spans] == [text.index("mankind"), len(text) - 3]
    raw, _ = find_spans(text, ["man"], word_start=False)
    assert len(raw) == 4   # pure substring search also finds com-man-d and sales-man


def test_no_word_start_match_means_no_literal_match():
    result = highlight_document("Kafka", "Gregor, a travelling salesman, awakens.", ["man", "bug"])
    assert not result.literal_match


def test_folding_keeps_positions():
    text = "İstanbul and photo"   # "İ".lower() is two characters
    spans, _ = find_spans(text, ["photo"])
    assert text[spans[0].start:spans[0].end] == "photo"


def test_accents_are_ignored_when_marking():
    text = "Rūmī met Shams in a café."
    spans, matched = find_spans(text, ["rumi", "cafe"])
    assert [text[s.start:s.end] for s in spans] == ["Rūmī", "café"]
    assert matched == ["rumi", "cafe"]


def test_merge_overlapping_and_touching_spans():
    assert merge_spans([Span(5, 9), Span(0, 3), Span(2, 4), Span(9, 12)]) == [Span(0, 4), Span(5, 12)]


def test_phrase_becomes_one_span():
    title = "Frankenstein; or, The Modern Prometheus"
    spans, _ = find_spans(title, ["Modern Prometheus", "modern", "prometheus"])
    assert spans == [Span(22, 39)]
    assert mark(title, spans) == "Frankenstein; or, The [Modern Prometheus]"


def test_snippets_are_cut_at_words_and_point_at_the_match():
    text = " ".join(f"word{i}" for i in range(40)) + " target " + " ".join(f"tail{i}" for i in range(40))
    spans, _ = find_spans(text, ["target"])
    (snippet,) = make_snippets(text, spans, context=30)
    assert snippet.starts_mid and snippet.ends_mid
    assert not snippet.text.startswith(" ") and not snippet.text.endswith(" ")
    (inner,) = snippet.spans
    assert snippet.text[inner.start:inner.end] == "target"


def test_no_match_gives_opening_snippet_and_no_literal_match():
    result = highlight_document("Title", "Some text about something else entirely.", ["zebra"])
    assert not result.literal_match
    assert result.snippets[0].text.startswith("Some text")
