"""An English dictionary for the typo fallback, taken from the embedding model.

Our library has only ~1,100 distinct words, so many ordinary English words are
"out of vocabulary" and the Levenshtein fallback used to "correct" them onto
library words: "bug" -> "but", "wakes" -> "waves", "china" -> "chain".
A real spell-checker never corrects a word it finds in its dictionary.

all-MiniLM-L6-v2 uses BERT's WordPiece vocabulary (30,522 entries, learned from
Wikipedia and books). Its whole-word entries are a good list of common English
words: every real word in our test queries is in it, and none of the typos are.
Only the tokenizer files are loaded here (no PyTorch).
"""

from __future__ import annotations

import os
from functools import lru_cache

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


@lru_cache(maxsize=4)
def model_dictionary(model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> frozenset[str]:
    """Whole-word, alphabetic entries of the model's tokenizer vocabulary."""
    from transformers import AutoTokenizer

    try:  # the cached copy first (no network), as for the model itself
        tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
    except Exception:
        tokenizer = AutoTokenizer.from_pretrained(model_name)
    vocab = tokenizer.get_vocab()
    return frozenset(token for token in vocab if token.isalpha())
