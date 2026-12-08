# Demo walk-through

A ten-minute tour of Hikma that shows each part of the task once. Every result below was checked against the running app on 2026-12-08.

## Before you start

1. Start the app: `powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -Open` (macOS and Linux: `bash scripts/start.sh`).
2. Wait until the banner "Opening the library…" goes away, about 20 seconds after the start. Searches typed earlier show their results by themselves.
3. On a projector, switch to the light theme with the button at the top right. The choice is remembered.

## 1. Exact words: keyword search

- **Do:** on Search, choose **Keyword** and type `NLP-305`.
- **See:** one result, *NLP-305: Natural Language Processing*, with "NLP-305" marked.
- **Point:** the tokenizer splits the code into "nlp" and "305", and only the course contains them. Exact codes and names are where keyword search is strongest; a language model blurs them.

## 2. Typos

- **Do:** choose **Hybrid** and type `Frankenstien`.
- **See:** "Showing results for “frankenstein”, the closest words in the library to what you typed", with *Frankenstein* first.
- **Point:** a misspelling is fixed when a library word is one or two edits away and starts with the same letter. A correctly spelled English word is never "corrected". `Gutenburg printing pres` becomes "gutenberg printing press" the same way.

## 3. The start of a word

- **Do:** type `photo`.
- **See:** "“photo” also matched photosynthesis", and *Photosynthesis* is marked in the title.
- **Point:** short words are completed to longer library words. The highlighter (Knuth–Morris–Pratt) marks a match only where a word begins, so "man" never lights up inside "command".

## 4. Meaning: semantic search

- **Do:** choose **Semantic** and type `a man who wakes up as a bug`. Open the result.
- **See:** *Kafka's The Metamorphosis*. The text page says "None of the words in “a man who wakes up as a bug” appear here. This text was found by its meaning."
- **Point:** all-MiniLM-L6-v2 turns the query and each text into 384 numbers. A text counts as found when its cosine similarity reaches 0.23.

## 5. Both at once: hybrid search with RRF

- **Do:** choose **Hybrid**, type `Gutenberg and how books spread across Europe`, and open **Why this result** under the first result.
- **See:** *Gutenberg and the Printing Press* first (0.0331), *The Silk Road* second (0.0167). The explainer shows place 2 in the keyword list and place 1 in the meaning list.
- **Point:** RRF adds 1/(60 + place − 1) for each list a text appears in, so the Gutenberg article gets 1/61 + 1/60 = 0.0331. Being near the top of both lists beats topping only one.

## 6. Compare the three methods

- **Do:** open **Compare** and type `a man who wakes up as a bug`. Point at a result.
- **See:** Keyword finds *Apollo 11* (through the word "man"), Semantic finds *Kafka's The Metamorphosis*, and Hybrid shows both at 0.0167 with Apollo first. The text you point at lights up in every column.
- **Point:** RRF sees only places, not how strong a match is. When the two lists disagree completely it ties them, and the keyword list's text is shown first. The evaluation reports this as a finding. (`Frankenstien` here shows how keyword and hybrid search read a typo while semantic search uses the words as typed.)

## 7. Filters and pages

- **Do:** on Search, type `first`. Go to page 2, then choose 10 per page. Pick the **Science** shelf, then set **Year added** from 2020, then **Clear filters**.
- **See:** 6 results on two pages of 5. Science leaves one, *Black Holes and Hawking Radiation*. From 2020 leaves 4.
- **Point:** filters run inside both searches before they are merged, so the merged list holds only texts you asked for. Every view has its own address: copy it, open it in a new tab, and the same results come back.

## 8. Saying "no good match"

- **Do:** type `chocolate cake recipe`, then `the and of`, then `programming` with the **Literature** shelf.
- **See:** no results, each with its reason: no text has the words and none is close enough in meaning; the query has only very common words; nothing matches with these filters, with a **Clear filters** button.
- **Point:** the 0.23 similarity threshold keeps unrelated texts out instead of always showing something.

## 9. Evaluation

- **Do:** in a terminal in the project folder, run `.venv\Scripts\python backend\scripts\evaluate.py --all` (it prints the scores over the 9 report queries and over all 24; `--all` lists every query in the table, not just the report ones). The notebook's Task 6 shows the same tables.
- **See:** over 24 queries written before the engine: Hybrid hit@3 100% and MRR 0.89, Keyword 79% and 0.72, Semantic 75% and 0.72. Over the 9 report queries: Hybrid 100% and 0.83, Semantic 89% and 0.81, Keyword 67% and 0.56. The guessed winner was right for 21 of 24 queries. The output also has the top 3 of each query per method and the behaviour checks.
- **Point:** each method fails on different queries, and fusing them finds the right text in the top 3 every time.

## 10. How it works

- **Do:** open **How it works**.
- **See:** the six steps from query to results, with live numbers and the worked RRF example. Each example is a link that runs the search.

## Small things worth a mention

- Press `/` anywhere on a search page to jump to the search box; Escape clears it.
- The start page lists recent searches; each can be removed.
- **Back** from a text returns to the same results page.
- An accented spelling finds the plain one: `Rūmī` finds *Rumi and the Masnavi*.

## If something goes wrong

- **The banner stays longer than a minute:** read the server window for an error. The first start after setup can take longer while the model loads from disk.
- **Port 8000 is taken:** start with `-Port 8080` (bash: `PORT=8080`) and open that port instead.
