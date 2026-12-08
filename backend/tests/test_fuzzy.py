from collections import Counter

import pytest

from library_search.fuzzy import QueryCorrector, levenshtein, max_distance
from library_search.tokenizer import tokenize


@pytest.fixture(scope="module")
def df(documents):
    counts = Counter()
    for d in documents:
        counts.update(set(tokenize(d.title + " " + d.text)))
    return counts


@pytest.fixture(scope="module")
def corrector(df):
    """Pure Levenshtein behaviour: no dictionary of real English words."""
    return QueryCorrector(df, min_prefix=5, max_expansions=3)


@pytest.mark.parametrize("a, b, d", [
    ("kitten", "sitting", 3), ("fish", "fsh", 1), ("king", "ring", 1), ("hello", "world", 4),
    ("", "abc", 3), ("abc", "abc", 0), ("frankenstien", "frankenstein", 2),
])
def test_levenshtein_lecture_examples(a, b, d):
    assert levenshtein(a, b) == d
    assert levenshtein(b, a) == d


def test_max_distance_depends_on_length():
    assert max_distance("ab") == 0
    assert max_distance("pres") == 1
    assert max_distance("lending") == 2


def test_planned_typos_are_fixed(corrector, queries):
    for qid in ("C1", "C2", "C3"):
        for typo in queries[qid].typos:
            fix = corrector.fix_word(typo["typed"])
            assert fix.kind == "typo", qid
            assert fix.replacements == (typo["meant"],), qid
            assert fix.distance == typo["edits"], qid


def test_three_edits_is_beyond_the_fallback(corrector):
    assert corrector.fix_word("fotosinthesis").kind == "unknown"


def test_word_in_the_library_is_never_corrected(corrector):
    # C6: "rice" exists in the climate document, so it is never corrected to "race"
    assert corrector.fix_word("rice").kind == "exact"


def test_tie_broken_by_shared_prefix(corrector):
    # "press" and "prey" are both 1 edit away and both in one document
    assert corrector.fix_word("pres").replacements == ("press",)


def test_typo_fix_keeps_the_first_letter(corrector):
    # Found by the real-model tests: "chocolate cake recipe" became "chocolate make precise"
    assert corrector.fix_word("recipe").kind == "unknown"          # "precise" starts with p
    assert corrector.fix_word("cake").replacements == ("cakes",)   # not "make"


def test_real_english_words_are_never_corrected(df):
    # Without a dictionary, "bug" -> "but", "wakes" -> "waves", "lending" -> "landing", "cake" -> "cakes"
    corrector = QueryCorrector(df, dictionary=frozenset({"bug", "wakes", "lending", "cake", "recipe"}))
    assert corrector.correct("a man who wakes up as a bug").typo_fixes == {}
    assert corrector.fix_word("bug").kind == "real_word"
    assert corrector.correct("chocolate cake recipe").typo_fixes == {}
    assert corrector.fix_word("lending").kind == "real_word"         # C5 is a real-word error
    assert corrector.fix_word("photosynthsis").kind == "typo"        # not a dictionary word


def test_prefix_expansion_beats_a_wrong_typo_fix(corrector):
    fix = corrector.fix_word("photo")
    assert fix.kind == "prefix"
    assert "photosynthesis" in fix.replacements
    assert "plot" not in fix.replacements


def test_prefix_expansion_also_applies_to_dictionary_words(df):
    corrector = QueryCorrector(df, dictionary=frozenset({"photo"}))
    assert corrector.fix_word("photo").kind == "prefix"


def test_short_words_are_not_expanded_as_prefixes(corrector):
    assert corrector.expand_prefix("pres") == ()


def test_suggestion_keeps_untouched_words(corrector):
    result = corrector.correct("Gutenburg printing pres")
    assert result.suggestion == "gutenberg printing press"
    assert result.typo_fixes == {"gutenburg": "gutenberg", "pres": "press"}
    assert result.search_terms == ("gutenberg", "printing", "press")


def test_no_suggestion_without_typos(corrector):
    result = corrector.correct("Black holes")
    assert result.suggestion is None
    assert not result.changed


def test_stopwords_are_not_searched(corrector):
    result = corrector.correct("the and of")
    assert result.search_terms == ()
    assert {w.kind for w in result.words} == {"stopword"}
