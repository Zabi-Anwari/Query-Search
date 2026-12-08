# Hikma: hybrid search for a small digital library

Hikma searches a library of 15 texts in two ways at once: by the **words** you type
(BM25 keyword search that tolerates typos) and by what you **mean** (sentence
embeddings in Qdrant). It merges the two rankings with Reciprocal Rank Fusion and
marks where your query appears in each result.

Initially it was built for a university IWS hybrid search task (Dataset and NLP, class 10). It comes
in three forms that all run the same engine package:

- a **web app** with search, a three-way comparison, the evaluation and an explanation of each step;
- a **REST API** (FastAPI);
- a **notebook** that walks through tasks 1–7.

![Hybrid search for ](docs/screenshots/search.png)

## What it does

| Part              | How                                                                                                                                                                                                                                                                                                   |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Exact words       | BM25 written from the lecture formula (k1 = 1.5, b = 0.75, title words count twice), stored in Qdrant as sparse vectors                                                                                                                                                                               |
| Typos             | each query word is checked in turn: a library word is used as it is; the start of a longer word is completed (`photo` → `photosynthesis`); a real English word is left alone; otherwise a Levenshtein fix of one or two edits that keeps the first letter (`Frankenstien` → `frankenstein`) |
| Meaning           | all-MiniLM-L6-v2 (384 numbers per text) and cosine similarity. Below 0.23 a text does not count as found, so "chocolate cake recipe" gets "no good match" instead of random texts                                                                                                                     |
| Hybrid            | Qdrant prefetches both lists and fuses them with RRF (k = 60) in one query                                                                                                                                                                                                                            |
| Filters and pages | shelf (category) and year range; pages of any size with a stable total (the web app shows 5, 10 or 20)                                                                                                                                                                                                |
| Highlighting      | Knuth–Morris–Pratt substring search; a match must start a word                                                                                                                                                                                                                                      |
| Evaluation        | 24 test queries written *before* the engine, each with the text it should find and a guess of which method wins; hit@3 and MRR; 7 behaviour checks                                                                                                                                                  |

The web app adds:

- search as you type;
- recent searches;
- shareable URLs;
- light and dark themes;
- "Why this result" with the ranks and the RRF arithmetic for each result.

## Results

| Method                 | hit@3, all 24 queries | MRR, all 24     | hit@3, 9 report queries | MRR, 9 report   |
| ---------------------- | --------------------- | --------------- | ----------------------- | --------------- |
| Keyword (BM25)         | 79%                   | 0.722           | 67%                     | 0.556           |
| Semantic               | 75%                   | 0.722           | 89%                     | 0.815           |
| **Hybrid (RRF)** | **100%**        | **0.889** | **100%**          | **0.833** |

- Keyword search and semantic search fail on different queries, so the hybrid finds the right text in the top 3 every time.
- 21 of the 24 guesses made before building were right, and all 7 behaviour checks pass.
- Plain RRF ties when each list has a different first place. Qdrant then puts the keyword result first, so for "a man who wakes up as a bug" Kafka's *Metamorphosis* is second, not first. We kept plain RRF (k = 60, equal weights) and report this; the evaluation page and the notebook show the details.

![The evaluation page: hit@3 and MRR per method](docs/screenshots/evaluation.png)

## Quick start

You need **Python 3.11 or newer** and **Node.js 22.12 or newer**. The first setup downloads the Python packages, the npm packages and the model (about 90 MB).

**Windows (PowerShell).** Set up once:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

Then start Hikma:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

**macOS and Linux:** run `bash scripts/setup.sh` once, then `bash scripts/start.sh`.

Open **http://localhost:8000**. The library opens about 20 seconds after the start, and the page says so until then.

`start` builds the web app when its sources have changed, then runs one server for both the site and the API. Its options:

- `-Port 8080` (bash: `PORT=8080`);
- `-BindHost 0.0.0.0` (bash: `HOST=0.0.0.0`) to let other devices on your network open it;
- `-Open` to open the browser.

The setup scripts are safe to run again. `-ExecutionPolicy Bypass` only applies to that one command, so you don't need to change your system's script policy.

## Development

| Task                                                       | Windows                    | macOS / Linux                   |
| ---------------------------------------------------------- | -------------------------- | ------------------------------- |
| Hot reload: API on :8000 and Vite on http://localhost:5173 | `scripts\dev.ps1`        | `bash scripts/dev.sh`         |
| Full check: backend tests, web tests, type check, build    | `scripts\test.ps1`       | `bash scripts/test.sh`        |
| The same check without the tests that load the real model  | `scripts\test.ps1 -Fast` | `bash scripts/test.sh --fast` |

Run the PowerShell scripts with `powershell -ExecutionPolicy Bypass -File …` as above.

The pieces can also be run by hand:

- API: `..\.venv\Scripts\python -m api.dev`, from `backend`; it restarts the server when a Python file changes. Interactive docs are at http://127.0.0.1:8000/api/docs.
- Web app: `npm run dev` in `frontend`.
- Tests: `pytest` in `backend`, and `npm test` in `frontend`.

There are 162 backend tests (engine, API, web serving, dev runner; 33 of them load the real model) and 37 web app tests.

## Configuration

Everything works without settings. These environment variables change the defaults:

| Variable                           | Default                                         | Effect                                                                                                                                                                           |
| ---------------------------------- | ----------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `QDRANT_URL`, `QDRANT_API_KEY` | not set                                         | use a Qdrant server or Qdrant Cloud instead of embedded Qdrant                                                                                                                   |
| `QDRANT_PATH`                    | not set                                         | embedded Qdrant saved in a folder instead of memory                                                                                                                              |
| `QDRANT_COLLECTION`              | `library`                                     | collection name; it is deleted and rebuilt at every start                                                                                                                        |
| `BM25_K1`, `BM25_B`            | `1.5`, `0.75`                               | BM25 parameters                                                                                                                                                                  |
| `RRF_K`                          | `60`                                          | RRF constant                                                                                                                                                                     |
| `SEMANTIC_THRESHOLD`             | `0.23`                                        | lowest cosine similarity that counts as found. It was measured for all-MiniLM-L6-v2, so measure it again (`backend/scripts/dense_scores.py`) if you change `EMBEDDING_MODEL` |
| `EMBEDDING_MODEL`                | `sentence-transformers/all-MiniLM-L6-v2`      | sentence-transformers model                                                                                                                                                      |
| `LIBRARY_DATA_DIR`               | `backend/data`                                | folder with `documents.json` and `queries.json`                                                                                                                              |
| `WEB_DIST`                       | `frontend/dist`                               | built web app served at `/`; empty means API only                                                                                                                              |
| `CORS_ORIGINS`                   | `http://localhost:5173,http://127.0.0.1:5173` | origins allowed to call the API from another site                                                                                                                                |
| `PORT`                           | `7860`                                        | port of the Docker image                                                                                                                                                         |
| `API_PROXY_TARGET`               | `http://127.0.0.1:8000`                       | where the Vite dev server sends `/api`                                                                                                                                         |
| `VITE_API_URL`                   | empty (same site)                               | API address built into the web app, for a separately hosted frontend                                                                                                             |

Docker Desktop is not needed. By default Qdrant runs inside the Python process and the index is rebuilt in memory at each start, which takes a second or two for 15 texts.

## REST API

All endpoints use `GET`, under `/api`. Errors always look like `{"detail": "message"}`: 422 for bad input, 404 for an unknown document, and 503 while the index is loading.

| Endpoint                                                                                    | Returns                                                                                                |
| ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| `/api/health`                                                                             | `starting`, `ready` or `error`, with the model, the Qdrant mode and the parameters               |
| `/api/search?q=&mode=hybrid\|bm25\|semantic&category=&year_from=&year_to=&page=&page_size=` | hits with highlights and snippets, the explanation per method, the query correction, paging and timing |
| `/api/compare?q=&limit=`                                                                  | the three methods side by side                                                                         |
| `/api/documents`, `/api/documents/{id}?q=`                                              | the catalogue; one full text with its matches                                                          |
| `/api/facets`                                                                             | shelves with counts, year range                                                                        |
| `/api/evaluation`                                                                         | hit@3 and MRR, per-query top 3, predictions, behaviour checks                                          |

![Compare: one query ranked by keyword, semantic and hybrid search](docs/screenshots/compare.png)

![The document page in the dark theme](docs/screenshots/dark-mode.png)
