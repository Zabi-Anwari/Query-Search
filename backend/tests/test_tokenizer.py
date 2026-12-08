from library_search.tokenizer import content_tokens, fold, tokenize


def test_accents_are_dropped():
    assert tokenize("Rūmī and the Café") == ["rumi", "and", "the", "cafe"]
    assert tokenize("Rūmī") == ["rumi"]        # the same accents typed as separate marks
    assert tokenize("Ünïcödé ÉCOLE") == ["unicode", "ecole"]


def test_fold_keeps_the_length():
    for text in ["İstanbul", "Rūmī", "ﬁnd", "Straße", "°C", "Chang’an"]:
        assert len(fold(text)) == len(text), text
    assert fold("İstanbul Rūmī") == "istanbul rumi"


def test_codes_split_on_hyphen():
    assert tokenize("NLP-305") == ["nlp", "305"]
    assert tokenize("CRISPR-Cas9") == ["crispr", "cas9"]


def test_curly_quotes_and_en_dash_do_not_stick_to_words():
    # the bug found in the class practice: “Caucus-race” became "caucusrace”"
    assert tokenize("“Caucus-race”") == ["caucus", "race"]
    assert tokenize("Caucus–Race") == ["caucus", "race"]
    assert tokenize("Chang’an") == ["chang", "an"]


def test_lowercase_and_digits():
    assert tokenize("Apollo 11, 1969!") == ["apollo", "11", "1969"]
    assert tokenize("CRISPR") == tokenize("crispr")


def test_underscore_and_symbols_split():
    assert tokenize("snake_case 1.2 °C") == ["snake", "case", "1", "2", "c"]


def test_content_tokens_drop_stopwords_only():
    assert content_tokens("Shams of Tabriz") == ["shams", "tabriz"]
    assert content_tokens("the and of") == []
