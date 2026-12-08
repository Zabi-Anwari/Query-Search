# IWS 3: Hybrid Search Library: Project Plan

**Status:** finished on 2026-12-08. All phases (0–7) are done; §6 lists what each one built and checked.
**Changed after the review (2026-12-08):** the Evaluation page, its `/api/evaluation` endpoint and the page footer were removed. The evaluation itself stays in the notebook (Task 6) and `backend/scripts/evaluate.py`. The notebook was rewritten in the first person as the main submission: it shows the engine code next to each task and no longer describes the web app.
**Project folder:** `IWS 3` (this repository)
**Way of working:** we build it together. At each checkpoint (🛑) I stop and you review or decide before I go on.

---

## 1. Goal

A search engine for a small digital library that can:

- find documents by **exact keywords** (titles, names, codes),
- find documents by **meaning** when the words differ,
- **tolerate typos**,
- **filter** by category and year,
- **page** through results,
- **highlight** where the query appears in each result.

It is then wrapped in a **professional web app** and delivered as a real project, not a single notebook.

---

## 2. Architecture: one engine, several users

```
                 ┌─────────────────────────────┐
                 │  library_search  (Python)   │   ← the engine, written once
                 │  data · tokenizer · BM25    │
                 │  typo fallback · embeddings │
                 │  Qdrant store · hybrid RRF  │
                 │  filters · paging · KMP     │
                 └──────┬───────────┬──────────┘
          imported by   │           │   imported by
      ┌─────────────────▼──┐   ┌────▼──────────────────┐
      │ IWS notebook       │   │ FastAPI backend (REST)│
      │ (tasks 1–7 + eval) │   └────▲──────────────────┘
      └────────────────────┘        │ JSON
                                ┌───┴──────────────┐      ┌──────────────────────┐
            pytest tests ──►    │  Web frontend    │      │ Qdrant               │
                                └──────────────────┘      │ embedded (default)   │
                                                          │ or server / Cloud    │
                                                          │ via QDRANT_URL       │
                                                          └──────────────────────┘
```

**Qdrant without Docker.** By default the engine uses *embedded* Qdrant: `qdrant-client` runs the collection in memory inside the Python process and rebuilds it at startup (15 documents take a second or two). The same code talks to a real Qdrant server or Qdrant Cloud when `QDRANT_URL` (and `QDRANT_API_KEY`) are set. Docker Desktop is **not needed**, neither for development nor for deployment. Checked in `qdrant-client` 1.20: embedded mode supports sparse vectors, prefetch, `RrfQuery(k=…)`, filters, `score_threshold` and offset.

**Why this structure:** a web app cannot import code that lives in notebook cells. If the engine is a package, the notebook and the web app run exactly the same search, and the tests check that code once.

### Folder layout (as built; see README for details)

```
IWS 3/
├── PLAN.md                      ← this file
├── README.md
├── Dockerfile                   ← one image: web app + API + model
├── docker-compose.yml           ← optional (Qdrant server + Hikma)
├── scripts/                     ← setup / start / dev / test (PowerShell and bash)
├── deploy/huggingface/          ← Hugging Face Space header
├── docs/
│   ├── DEMO.md                  ← demo walk-through
│   └── screenshots/
├── backend/
│   ├── pyproject.toml
│   ├── library_search/          ← the engine package
│   ├── api/                     ← FastAPI app (+ dev.py, the dev runner)
│   ├── data/
│   │   ├── documents.json       ← the 15 documents
│   │   └── queries.json         ← the query test matrix
│   └── tests/                   ← pytest
├── frontend/                    ← React + TypeScript + Tailwind (Vite)
└── notebooks/
    └── IWS_hybrid_search.ipynb  ← grading notebook (tasks 1–7)
```

---

## 3. The library: draft of 15 documents

Categories: **science, literature, history, courses**. Each document is 80–180 words. That keeps it under MiniLM's 256-token limit, so whole documents are embedded with no chunking and no silent cut-off.

> **Note on `year`:** it is the year the library entry was written or published, not the year of the historical event. "Fall of Constantinople, 1453" can have year 2022.

| # | Title (draft) | Category | Year | Planted to test |
|---|---|---|---|---|
| 1 | Photosynthesis: How Leaves Capture Light | science | 2019 | paraphrase target; substring "photo" |
| 2 | CRISPR-Cas9 and Gene Editing | science | 2021 | acronym + hyphen (exact term) |
| 3 | Climate Change and the Greenhouse Effect | science | 2024 | synonym ("global warming") |
| 4 | The Reticulated Python | science | 2014 | ambiguity: python the snake |
| 5 | Black Holes and Hawking Radiation | science | 2023 | rare name, typo; year filter |
| 6 | Rumi and the Masnavi | literature | 2018 | rare names (Masnavi, Shams of Tabriz) |
| 7 | Frankenstein; or, The Modern Prometheus | literature | 2015 | 2-edit typo; phrase highlight |
| 8 | Alice's Adventures in Wonderland | literature | 2012 | "Caucus-Race", curly quotes (tokenizer) |
| 9 | Kafka's The Metamorphosis | literature | 2020 | paraphrase ("bug" vs "giant insect") |
| 10 | The Silk Road | history | 2017 | paraphrase ("merchants between China and Rome") |
| 11 | Gutenberg and the Printing Press | history | 2013 | typo in a name; mixed query |
| 12 | The Fall of Constantinople, 1453 | history | 2022 | a number as exact term |
| 13 | Apollo 11 and the First Moon Landing | history | 2019 | spans science/history; year filter |
| 14 | NLP-305: Natural Language Processing | courses | 2024 | course code (exact term) |
| 15 | CS-101: Introduction to Programming with Python | courses | 2025 | ambiguity: Python the language |

🛑 **Checkpoint 1:** you review and personalise the topics and texts before anything is indexed.

---

## 4. Query test matrix (designed before building)

For every query we write down the **expected document(s)** and **which method we predict will win** *before* running anything. The evaluation then checks the predictions, just as in your hybrid practice, where dense search unexpectedly lost on "a girl follows an animal down a hole".

When the documents are written, a small script will list the words each query shares with its target document. That way "no word overlap" queries really have none.

### A. Exact terms with little meaning ("no semantic"): BM25 predicted to win
| ID | Query | Expected | Why |
|---|---|---|---|
| A1 | `NLP-305` | #14 | a code means nothing to an embedding model |
| A2 | `1453` | #12 | a bare number |
| A3 | `CRISPR-Cas9` | #2 | acronym with a hyphen |
| A4 | `Shams of Tabriz` | #6 | rare proper name |

### B. Meaning without shared words: semantic predicted to win
| ID | Query | Expected | Why |
|---|---|---|---|
| B1 | `a man who wakes up as a bug` | #9 | the document says "giant insect" |
| B2 | `how green plants turn sunshine into sugar` | #1 | the document says "light energy", "glucose" |
| B3 | `global warming` | #3 | the document says "climate change", "rising temperatures" |
| B4 | `merchants travelling between China and Rome` | #10 | the document says "caravans", "traders" |

### C. Typos: BM25 + Levenshtein fallback predicted to win
| ID | Query | Expected | Edits | What it tests |
|---|---|---|---|---|
| C1 | `photosynthsis` | #1 | 1 | simple fix |
| C2 | `Frankenstien` | #7 | 2 | swapped letters cost 2 edits in Levenshtein |
| C3 | `Gutenburg printing pres` | #11 | 1 + 1 | two typos in one query |
| C4 | `fotosinthesis` | #1 | 3 | beyond the fallback: can semantic search rescue it? |
| C5 | `moon lending` | #13 | 1 | correction to "landing" |
| C6 | a typo that is itself a real word (e.g. "form" for "from") | n/a | 1 | **known limitation:** the out-of-vocabulary check can't see it |

### D. Mixed (one exact part + one meaning part): hybrid predicted to win
| ID | Query | Expected |
|---|---|---|
| D1 | `Gutenberg and how books spread across Europe` | #11 |
| D2 | `Hawking and what happens at the edge of a black hole` | #5 |

### E. Ambiguity: filters needed
| ID | Query | Filter | Expected |
|---|---|---|---|
| E1 | `python` | none | #4 and #15 mixed |
| E2 | `python` | category = science | #4 only |
| E3 | `python` | category = courses | #15 only |

### F. Filters
| ID | Query | Filter | Expected |
|---|---|---|---|
| F1 | `space` | year ≥ 2020 | #5, but not #13 (2019) |
| F2 | `programming` | category = literature | nothing relevant → tests the "no results" message |

### G. Pagination
| ID | Query | Check |
|---|---|---|
| G1 | `history of science`, 3 per page | pages 1–3 have no duplicates and no gaps; the total count stays the same; hybrid page 2 is correct |

### H. Out of the library (negative)
| ID | Query | Expected |
|---|---|---|
| H1 | `chocolate cake recipe` | BM25 scores 0, but dense **always** returns something, so we need a relevance threshold and a "no good match" message |

### I. Edge cases
| ID | Query | Expected |
|---|---|---|
| I1 | *(empty)* | a clear validation message, not a crash |
| I2 | `the and of` | stopwords only (IDF ≈ 0), handled gracefully |
| I3 | `crispr` vs `CRISPR` | identical results |
| I4 | `Caucus–Race` (en dash, curly quotes) | tokenizer still matches |

### J. Partial words and phrases (substring highlighting)
| ID | Query | Expected |
|---|---|---|
| J1 | `photo` | not a BM25 token, and the fallback might wrongly "correct" it; highlighting still marks "photo" inside "photosynthesis" |
| J2 | `Modern Prometheus` | highlighted as one phrase, not two separate words |

**For the IWS report (task 6):** about 10 representative queries (A1, A3, B1, B2, C1, C2, C4, D1, E1, H1). For each we show the top 3 from BM25, semantic and hybrid, plus **hit@3** (is the expected document in the top 3?) and **MRR** (how high it ranks). All other queries become automated tests.

---

## 5. Engine design (proposed)

| Part | Decision |
|---|---|
| Tokenizer | Unicode-aware regex, lowercase, split on any non-letter or non-digit: `NLP-305` → `nlp`, `305`. Fixes the curly-quote bug from your practice. |
| BM25 | Own implementation (k1 = 1.5, b = 0.75, the lecture's always-positive IDF). It powers both BM25-only search and Qdrant's sparse vectors, so all scores are consistent. Tests check its rankings against `rank_bm25`. Title words counted twice (simple title boost). |
| Query words | Stopwords are dropped from the BM25 query (they are still indexed, so statistics stay complete). A query of only stopwords has no BM25 match. |
| Prefix expansion | A query word of ≥ 5 letters that is not in the vocabulary but starts real words is expanded to them (up to 3, most common first): `photo` → `photosynthesis`. This runs before the typo fallback, which would have turned `photo` into `plot`. |
| Typo fallback | Applies only to words not in the vocabulary. Max distance 0 for words of 1–2 letters, 1 for 3–4 letters, 2 for longer ones. **A fix must keep the first letter** (like Elasticsearch's `prefix_length=1`): the real-model tests showed that without it "chocolate cake recipe" became "chocolate make precise" and matched the CRISPR document. Candidates ranked by (1) edit distance, (2) document frequency, (3) longest shared prefix (needed for `pres` → `press` rather than `prey`, found by the Phase 1 data check). **Real English words are never corrected:** the dictionary is the 22,501 whole English words in the MiniLM tokenizer's vocabulary (the rest of its 30,522 entries are word pieces). Without it, ordinary words missing from our 1,112-word library were "fixed": `bug` → `but`, `wakes` → `waves`, `china` → `chain`. Consequence: `lending` (C5) is a real word, so "moon lending" became a real-word-typo example like C6. Returns a "Did you mean …?" query only for genuine typos. |
| Semantic | `all-MiniLM-L6-v2` on `title + text`, cosine distance, normalised embeddings. |
| Search modes | **bm25** = BM25 with prefix expansion and typo fallback. **semantic** = the raw query embedded as typed (a pure baseline). **hybrid** = BM25 on the corrected words + dense search on the corrected text, fused with RRF. |
| Qdrant | One collection with named vectors `dense` + `sparse`. Payload: title, text, category, year. Payload indexes on `category` (keyword) and `year` (integer) when a server is used (embedded mode doesn't need them). |
| Hybrid | Qdrant prefetch (dense + sparse, **both with the same filter**, limit ≥ offset + page size), fused with `RrfQuery(k=60)`. Qdrant counts ranks from 0: score = Σ 1/(k + rank₀), so a first place is worth exactly 1/k. A small hand-written RRF re-computes the scores to prove the formula. |
| Pagination | offset/limit, returning total count and "has next page". |
| Highlighting | Hand-written **KMP** substring search, case-insensitive. Patterns: the full phrase, each query word, and each typo-corrected or prefix-expanded word. **A match must begin a word** (added in Phase 3: raw substring matches lit up "man" inside "command" and "salesman"; `photo` still marks the start of "Photosynthesis"). Overlapping matches are merged; snippets show about 60 characters around each match, cut at word boundaries. Results with no literal match are labelled "found by meaning". |
| No results | BM25 returns only documents that share a word with the query. Dense results must reach a minimum cosine score of **0.23** (`score_threshold`). A document counts if it passes either test; if none does → "no good match". *Tuned with `scripts/dense_scores.py`: the no-match queries score at most 0.157, the hardest paraphrase target 0.306; 0.23 is the midpoint.* |

---

## 6. Phases

### Phase 0: decisions *(done, see §8)*

### Phase 1: setup + data + queries 🛑 *(done 2026-12-06: 0 errors, 0 warnings)*
Set up the project: `git init`, a Python virtual environment, the folder layout from §2, `.gitignore`. Then write the 15 documents (JSON) and the query suite (JSON with expected documents and predicted winners). Check word overlap for the B queries.
**Checkpoint:** you review topics and texts.

### Phase 2: engine package (with unit tests) *(done 2026-12-06: `backend/library_search`, 114 tests passing)*
1. tokenizer
2. BM25 + inverted index (checked against `rank_bm25`)
3. Levenshtein typo fallback + "did you mean"
4. embeddings + Qdrant collection (dense + sparse + payload indexes)
5. search functions: `bm25()`, `semantic()`, `hybrid()` with filters and pagination
6. KMP substring search + highlight spans + snippets
7. relevance threshold / no-results handling

### Phase 3: evaluation + IWS notebook 🛑 *(done 2026-12-06; checkpoint passed 2026-12-07)*
Run the query suite and build the top-3 tables, hit@3 and MRR. Compare with the predictions and write the observations. The notebook imports the engine and walks through tasks 1–7.
**Checkpoint:** we read the results together and tune documents or parameters.

**Delivered:**
- `notebooks/IWS_hybrid_search.ipynb`, executed and saved with outputs;
- `backend/scripts/evaluate.py` (`--all` for every query);
- `backend/scripts/dense_scores.py`.

**Results (real model, threshold 0.23, 24 queries with an expected document):**

| method | hit@3 | MRR |
|---|---|---|
| BM25 | 0.79 | 0.722 |
| semantic | 0.75 | 0.722 |
| hybrid | **1.00** | **0.889** |

- **Predictions:** 21 of 24 made before building were right. The wrong ones:
  - C6 "space rice": semantic search did not rescue it;
  - F1 "space" and J1 "photo": one-word queries fall below the semantic threshold.
- **Behaviour checks:** all 7 pass (filters, paging, no-match, empty query, case).
- **Hybrid fell below a single method on only three queries**, B1, B2 and B4, with the target 2nd each time:
  - B1 and B4 are exact RRF ties (1/60 each), and Qdrant gives a tie to the first list (BM25);
  - in B2 the trap document is in both lists.
- **Typo complement:** BM25 + Levenshtein handles 1–2 edits; semantic search rescues the 3-edit typo (C4, 0.39).
- **Rare names** ("Shams of Tabriz", "Frankenstien", "Caucus–Race") are found by BM25 only.

**Checkpoint decision (2026-12-07): keep plain RRF (k = 60, equal weights).**
- **Option considered:** a slightly higher weight for the semantic list (`Rrf(weights=[1.0, 1.2])`).
  - Simulated with semantic weights of 1.05–1.5, it would have moved only B1 and B4 to rank 1 (MRR about 0.93), and no query got worse.
  - B2 stays 2nd under any weight.
- **Reason to keep plain RRF:** the tie weakness stays in the report as a finding, and hybrid keeps the standard, explainable formula from the lecture.

### Phase 4: REST API (FastAPI) *(done 2026-12-07: `backend/api`, 32 API tests, 146 tests in total)*
Run from `backend`: `..\.venv\Scripts\python -m uvicorn api.main:app --reload`. Interactive docs are at http://127.0.0.1:8000/api/docs.

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | `starting` / `ready` / `error` plus a message; model, Qdrant mode, k1, b, RRF k, threshold |
| `GET /api/search?q=&mode=hybrid\|bm25\|semantic&category=&year_from=&year_to=&page=&page_size=` | main search. Returns hits with highlight spans and snippets, a per-method explanation (ranks and scores), the correction ("did you mean", prefix expansions, a kind for each word), total, pages, has_next/has_previous, message and took_ms |
| `GET /api/compare?q=…&limit=` | the three modes side by side |
| `GET /api/documents` | all documents (id, title, category, year, words) |
| `GET /api/documents/{id}?q=` | full text, with title/text spans for the query |
| `GET /api/facets` | categories with counts, year range |
| `GET /api/evaluation` | the query suite: hit@3/MRR (all and report-only), per-query top-3 tables, predictions, behaviour checks. Cached after the first call (about 1.5 s) |

- **Startup:** the engine is built in a background thread (about 20 s; the model and tokenizer load from the local Hugging Face cache first, and most of the time is library imports). Until it is ready, `/api/health` says `starting`, and the other endpoints answer **503** with "The search index is still loading…" and `Retry-After: 5`.
- **Build failure:** if the build fails, health says `error` with a fix. For example, with `QDRANT_URL` set and the server down: "Could not reach the Qdrant server at … Start the server, fix QDRANT_URL, or unset it to use embedded Qdrant."
- **One error shape** everywhere: `{"detail": "message for the user"}`.
  - 422 for bad input: empty or too-long query, unknown mode or category, `year_from` > `year_to`, page or page size out of range.
  - 404 for an unknown document.
  - "No good match" and "page past the end" are normal 200 responses with a `message`.
- **Concurrency:** searches run one at a time under a lock (embedded Qdrant and the model are not documented as thread-safe; a search takes about 20 ms).
- **CORS** allows the Vite dev server (`localhost:5173`) by default; set `CORS_ORIGINS` (comma-separated) to change it.
- **Logging:** the engine's progress bars are turned off so the server log shows only requests and "Search engine ready in … s".

### Phase 5: web app 🛑 *(done 2026-12-07: `frontend/`, "Hikma"; 26 frontend tests, 146 backend tests)*
**Checkpoint first:** you choose the app's name, look (colours, light/dark) and any extra features. *(passed 2026-12-07: see §8)*

Run it in two terminals:
- **API**, from `backend`: `..\.venv\Scripts\python -m uvicorn api.main:app`. It is ready after about 20 s; most of that is importing PyTorch and sentence-transformers.
- **Web app**, from `frontend`: `npm install` the first time, then `npm run dev`. Open http://localhost:5173. Vite forwards `/api` to `127.0.0.1:8000`; set `API_PROXY_TARGET` to change that.
- **Checks:** `npm test` (vitest), `npm run build` (type check and production build), and `pytest` in `backend`.

| Page | Contents |
|---|---|
| Search (`/`) | ruled search line (search as you type after 300 ms; Enter searches now and saves it to recent searches); Hybrid / Keyword / Semantic radios; a shelf and year filter (sidebar on desktop, a "Filters" disclosure on mobile); "Showing results for …" (BM25/hybrid typo fixes) or "Did you mean …?" (semantic); "photo also matched photosynthesis"; result entries with highlighter marks, shelf, year and a "Why this result" explainer; pagination. Before you type: recent searches and the four shelves |
| Compare (`/compare`) | the three methods in columns for one query. Hovering a text lights it up in every column. Example queries are built in |
| Document (`/documents/:id?q=`) | full text with every match marked, plus the matched terms |
| Evaluation (`/evaluation`) | hit@3 and MRR per method (all queries, or report queries only); a table of each query's top 3 per method, grouped A–J, with the right text marked and the guessed winner; the behaviour checks with their purpose, filter and result |
| How it works (`/how-it-works`) | six numbered steps (reading the query, BM25, embeddings, RRF with a worked example, filters and pages, highlighting), using live numbers from `/api/health` |

- **State in the URL:** `?q=&mode=&category=&from=&to=&page=&size=`, so every result page can be shared and Back/Forward work. Defaults are left out of the URL. Pages hold 5 results by default (15 texts make three pages); people can choose 10 or 20.
- **Light and dark:** follows the system. The header toggle stores only an override, and switching back to the system's choice forgets it. A small script in `index.html` applies the stored choice before the first paint, and tabs stay in sync.
- **Look:**
  - paper-cream page (`#fbf6ea`, dark `#141c19`) and ink text;
  - green for keyword (BM25) and blue for meaning (semantic), used for the dots, explainer bars and columns;
  - yellow highlighter marks that sweep in one after another (not when the system asks for reduced motion; Windows high contrast uses the system Mark colours);
  - type: Alegreya for headings and text, Alegreya Sans for interface text, Amiri for the حكمة wordmark.
- **While the engine loads:** a banner says the library is opening. Requests wait until `/api/health` says ready (see Phase 7), and searches typed meanwhile show their results as soon as it is.
- **Accessibility:**
  - native form controls (search form, radios, selects, `details`);
  - a skip link; `/` focuses the search box and Escape clears it;
  - results are announced in a polite live region, and focus moves to the results heading when the page changes;
  - visible focus everywhere; table headers use `scope`.
- **Checked in the browser:** desktop and mobile (375 px), light and dark, typo and no-match messages, the semantic "Did you mean" button, compare hover, the evaluation tables, and the `/` shortcut.

### Phase 6: packaging and deployment *(done 2026-12-07: README, scripts, Dockerfile; 155 backend tests, 26 frontend tests)*
- **One process, one port:** when `frontend/dist` exists, the API also serves the web app (`backend/api/web.py`).
  - Hashed assets are cached for a year; `index.html` is always revalidated.
  - App routes such as `/compare` get `index.html`; a missing file gets a JSON 404, never HTML.
  - Paths cannot leave `dist`, and `/api` stays the API's.
  - `WEB_DIST` chooses the folder; empty means API only.
- **Scripts** (`scripts/`, for PowerShell and bash):
  - `setup` creates `.venv`, installs everything, downloads the model and builds the web app, and is safe to run again;
  - `start` rebuilds the web app if its sources changed, then serves everything on http://localhost:8000;
  - `dev` runs the API, restarted whenever a Python file changes (`backend/api/dev.py`, see Phase 7), and Vite together, and Ctrl+C stops both;
  - `test` runs pytest, vitest, then the type check and build, and prints a summary (`-Fast` / `--fast` skips the model tests).
- **README** with screenshots (`docs/screenshots`, taken with headless Edge at 1280 px), quick start, configuration, API, deployment and layout.
- **Dockerfile** (built by the host, not on this computer):
  - stage 1 builds the web app with Node 24;
  - stage 2 is Python 3.12 slim with CPU-only PyTorch;
  - the model is downloaded at build time, so the server starts offline;
  - it runs as user 1000 (required by Hugging Face Spaces) and listens on `$PORT`, default 7860.
- **`deploy/huggingface/README.md`:** the Space header (`sdk: docker`, `app_port: 7860`).
- **`docker-compose.yml`** (optional): Hikma with a Qdrant server. A Qdrant server now gets six tries, 5 s apart, before the API reports an error, because it may still be starting.
- **Memory:** about 0.5–0.7 GB while running (measured: 480–660 MB working set on Windows). Plans with 512 MB are too small, so the recommended host is a free Hugging Face Space (CPU basic). `fastembed` was not needed.
- **Checked:**
  - all four scripts in both shells;
  - the production server on a spare port: pages, app routes, assets, missing files, the API;
  - the engine starting with `HF_HUB_OFFLINE=1`;
  - the backend parsing with Python 3.11 and 3.12 grammar.
- **Not checked here:** the Docker image build and docker-compose (Docker Desktop is not used in this project), and a real deployment, which needs your account on the host.

### Phase 7: final review and demo 🛑 *(done 2026-12-08: bug hunt, accessibility and layout checks, `docs/DEMO.md`; 162 backend tests, 37 frontend tests)*
- **Bugs found and fixed:**
  - **503s at every start** (found by running `start`): the web app asked for the shelves, filters and results before the engine was ready. The server answered 503 and the app retried every 2 s, so each start logged 503s and the browser console showed failed requests.
    - TanStack Query now counts the API as offline until `/api/health` says the engine is ready (or failed, so pages can show why). Queries, and their retries, wait instead of asking (`frontend/src/api/hooks.ts`).
    - If a request still meets a 503 (the server restarted under an open page), the app checks `/api/health` again, shows the banner, and holds that request until the engine is ready: one 503 instead of one every 2 s.
    - Health polling also runs in a background tab, so a page opened behind others is ready when you look.
    - Checked in headless Edge with the server log: opening a page while the engine loads, a restart under an open page, the server stopped, and the server back.
  - **"Can't reach the server" banner never appeared:** the health check retries forever, so its error was never set. The banner now uses the failure count, and shows while the server cannot be reached.
  - **Accents:** a keyword search for "Rūmī" found nothing. Text is now composed (NFC), then case and accents are folded one character at a time (`fold()` in `tokenizer.py`). Positions stay the same, so the typo fixer and the highlighter use it too: "Rūmī" finds Rumi, and "café" is marked in the text.
  - **No-match messages say why:**
    - filters are on;
    - the query has only very common words, or no words at all;
    - otherwise, by mode: none of the words appear (keyword), nothing is close enough in meaning (semantic), or neither (hybrid).
  - **Addresses typed by hand:**
    - years given the wrong way round are swapped;
    - years and shelves the library does not have still show in the filters (an unknown shelf with 0 texts);
    - on a page past the end, Previous goes to the last page, and "Showing x–y" appears only when there is more than one page;
    - `/documents/<id>` checks the id before calling the API and says "No text has the number N" or "“x” is not a text number".
  - **Compare:**
    - moving the mouse away no longer clears the linked highlight of the result that has keyboard focus;
    - tabbing out of the grid clears it;
    - a note explains that keyword and hybrid search read a corrected query, while semantic search uses the words as typed.
  - **Evaluation table** made the whole page scroll sideways at 320 px; it now scrolls inside its own box.
  - **Dev mode on Windows:** `uvicorn --reload` restarts its worker with a console Ctrl+C event. That hung the restart and could stop the whole `dev` script.
    - `backend/api/dev.py` now restarts the server with `watchfiles`, which needs no console signal.
    - `dev.ps1` gives the API 3 s to stop after Ctrl+C before ending what is left.
  - **Stale text:** "ten to a page"; the app shows 5, 10 or 20.
- **Accessibility:**
  - axe-core 4.14 in headless Edge on 16 pages and states, in light and dark: 32 of 32 with no violations. The 16 cover results, a typo, stopwords only, a filter with no match, a page past the end, compare, evaluation, how it works, documents, a missing document and the 404 page.
  - Fixed along the way: contrast of the inactive pagination labels and the year dropdown borders, and a duplicate region name on the evaluation page.
  - Keyboard: tabbed through six pages; every stop shows a visible focus ring.
- **Layout:** every page from 320 to 1280 px wide. No page scrolls sideways.
- **Edge cases checked:**
  - queries with emoji, Arabic or HTML, a query that is too long, and a blank one;
  - an unknown shelf, years reversed or out of range, bad document ids, the 404 page.
- **Notebook:** re-run from the top (15 cells, 21 s, no errors).
- **Demo:** [`docs/DEMO.md`](docs/DEMO.md), a ten-minute walk-through of the demo queries with the numbers to expect, checked against the running app.

---

## 7. Environment (checked 2026-12-06)

- Node 24.12, npm 11.6, git 2.54. Docker 29.9 is installed but **not used** (embedded Qdrant).
- Project virtual environment: `IWS 3/.venv`, Python 3.14.2.
- Free space: C: 76 GB, D: 106 GB.
- In `lectures/.venv`: qdrant-client 1.20 (supports `Rrf(k=60)`), sentence-transformers 6.3, rank_bm25 0.2.2. The project will get its own virtual environment.

---

## 8. Decisions

| Decision | Choice |
|---|---|
| Library content | ✅ mixed set (science / literature / history / courses) |
| Web stack | ✅ FastAPI (Python REST API) + React + TypeScript + Tailwind (Vite) |
| Submission format | ✅ notebook + project: the notebook imports the engine and covers tasks 1–7 |
| Project location | ✅ a folder of its own, `IWS 3` (this repository) |
| Pace of collaboration | ✅ stop at each 🛑 checkpoint |
| Qdrant mode | ✅ embedded by default, no Docker; `QDRANT_URL` switches to a server or Qdrant Cloud |
| Partial words | ✅ prefix expansion before the typo fallback (`photo` → `photosynthesis`) |
| Phase 1 documents | ✅ accepted as written |
| RRF weighting | ✅ plain RRF, k = 60, equal weights (checkpoint 2); the B1/B4 ties are reported as a finding |
| App name | ✅ **Hikma** (Arabic/Persian for "wisdom", a nod to the House of Wisdom libraries) |
| Look | ✅ warm library: paper-cream background, deep green and ink accents, serif headings, yellow highlighter marks |
| Light/dark | ✅ both: follows the system setting, with a header toggle that is remembered |
| Extra features | ✅ result explainer (BM25 rank, semantic score, RRF calculation per result), search as you type (debounced), recent searches (kept in the browser); plus shareable URLs and `/` to focus the search box |
