import { useCallback, useEffect, useMemo, useRef, useState, type RefObject } from "react";
import { Link, useSearchParams } from "react-router";

import { useFacets, useHealth, useSearch } from "../api/hooks";
import type { SearchResponse } from "../api/types";
import { FilterPanel, type FilterValues } from "../components/FilterPanel";
import { ModeSwitch } from "../components/ModeSwitch";
import { PageSizes, Pagination } from "../components/Pagination";
import { RecentSearches } from "../components/RecentSearches";
import { ResultItem } from "../components/ResultItem";
import { SearchBox } from "../components/SearchBox";
import { Shelves } from "../components/Shelves";
import { MODE_INFO, plural } from "../lib/format";
import { useDebouncedValue, useDocumentTitle, useSlashToFocus } from "../lib/hooks";
import { useRecentSearches } from "../lib/recent";
import { hasFilters, PAGE_SIZES, readSearchState, searchHref, writeSearchState, type SearchState } from "../lib/searchState";

const TYPING_DELAY_MS = 300;
const REMEMBER_AFTER_MS = 2500;

export function SearchPage() {
  const [params, setParams] = useSearchParams();
  const state = useMemo(() => readSearchState(params), [params]);
  const inputRef = useRef<HTMLInputElement>(null);
  useSlashToFocus(inputRef);
  useDocumentTitle(state.q ? `“${state.q}”` : "");

  const { recent, remember, forget, clear } = useRecentSearches();
  const health = useHealth();
  const facets = useFacets();
  const search = useSearch(state);
  const rrfK = health.data?.engine.rrf_k ?? 60;
  const threshold = health.data?.engine.semantic_threshold ?? 0.23;

  // ---- the query box and the URL stay in step -----------------------------
  const [draft, setDraft] = useState(state.q);
  const written = useRef(state.q); // last q this page put in the URL

  const go = useCallback(
    (next: Partial<SearchState>, replace = false) => {
      const merged = { ...state, page: 1, ...next };
      written.current = merged.q;
      setParams(writeSearchState(merged), { replace });
    },
    [state, setParams],
  );

  // URL → box: back/forward buttons, links, recent searches
  useEffect(() => {
    if (state.q !== written.current) {
      written.current = state.q;
      setDraft(state.q);
    }
  }, [state.q]);

  // box → URL while typing (search as you type), without filling the history
  const debounced = useDebouncedValue(draft, TYPING_DELAY_MS);
  useEffect(() => {
    const q = debounced.trim();
    if (q !== state.q.trim()) go({ q }, true);
    // only the typed text triggers this; state and go are read fresh from this render
  }, [debounced]);

  const runQuery = useCallback(
    (query: string) => {
      const q = query.trim();
      setDraft(q);
      go({ q });
      if (q) remember(q);
    },
    [go, remember],
  );

  // a search that stays on screen for a moment counts as a recent search
  useEffect(() => {
    if (!search.data || search.isPlaceholderData || search.data.total === 0) return;
    const q = search.data.query;
    const timer = window.setTimeout(() => remember(q), REMEMBER_AFTER_MS);
    return () => window.clearTimeout(timer);
  }, [search.data, search.isPlaceholderData, remember]);

  // ---- move to the top of the results when only the page changes -----------
  // A new query, mode or filter also sets page 1; that must not pull the focus
  // out of the search box while someone is typing.
  const headingRef = useRef<HTMLHeadingElement>(null);
  const searchIdentity = [state.q, state.mode, state.category, state.yearFrom, state.yearTo, state.pageSize].join("|");
  const lastView = useRef({ page: state.page, searchIdentity });
  useEffect(() => {
    const previous = lastView.current;
    lastView.current = { page: state.page, searchIdentity };
    if (previous.page === state.page || previous.searchIdentity !== searchIdentity) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    headingRef.current?.focus({ preventScroll: true }); // focus first, so nothing interrupts the scroll
    headingRef.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  }, [state.page, searchIdentity]);

  const filters: FilterValues = { category: state.category, yearFrom: state.yearFrom, yearTo: state.yearTo };
  const onFilters = (values: FilterValues) => go(values);
  const activeFilters = [state.category, state.yearFrom, state.yearTo].filter((v) => v !== null).length;
  const showResults = state.q.trim().length > 0;
  const data = search.data;

  return (
    <div>
      <section aria-labelledby="search-title" className="max-w-3xl">
        <h1
          id="search-title"
          className={showResults ? "sr-only" : "max-w-[18ch] text-[2.2rem] leading-tight sm:text-display"}
        >
          {showResults ? "Search results" : "Find a text by its words, its meaning, or both."}
        </h1>
        <div className={showResults ? "" : "mt-8"}>
          <SearchBox
            value={draft}
            onChange={setDraft}
            onSubmit={runQuery}
            inputRef={inputRef}
            label="Search the library"
            autoFocus={!showResults}
          />
        </div>
        <div className="mt-4">
          <ModeSwitch value={state.mode} onChange={(mode) => go({ mode })} />
        </div>
      </section>

      {showResults ? (
        <div className="mt-10 grid gap-10 lg:grid-cols-[13rem_minmax(0,1fr)] lg:gap-14">
          <aside aria-label="Filters" className="hidden lg:block">
            <FilterPanel facets={facets.data} {...filters} onChange={onFilters} idPrefix="side" />
          </aside>

          <div className="min-w-0">
            <details className="disclosure mb-6 lg:hidden">
              <summary className="text-graphite hover:text-ink">
                Filters{activeFilters > 0 && ` (${activeFilters} on)`}
              </summary>
              <div className="mt-4 rounded border border-rule bg-leaf p-4">
                <FilterPanel facets={facets.data} {...filters} onChange={onFilters} idPrefix="top" />
              </div>
            </details>

            <ResultsHeader
              state={state}
              data={data}
              error={search.error}
              loading={search.isPending}
              headingRef={headingRef}
              onQuery={runQuery}
              onSemantic={() => go({ mode: "semantic" })}
              onClearFilters={() => go({ category: null, yearFrom: null, yearTo: null })}
            />

            {data && data.hits.length > 0 && (
              <ol
                key={resultKey(data)}
                className={`swipe transition-opacity ${search.isPlaceholderData ? "opacity-55" : ""}`}
                aria-busy={search.isPlaceholderData}
              >
                {data.hits.map((hit) => (
                  <ResultItem
                    key={hit.id}
                    hit={hit}
                    mode={data.mode}
                    query={data.query}
                    rrfK={rrfK}
                    threshold={threshold}
                    onOpen={() => remember(data.query)}
                  />
                ))}
              </ol>
            )}

            {data && data.total > PAGE_SIZES[0] && (
              <div className="mt-8 flex flex-wrap items-center justify-between gap-x-8 gap-y-4">
                <Pagination page={data.page} pages={data.pages} href={(page) => searchHref({ ...state, page })} />
                <PageSizes value={state.pageSize} href={(pageSize) => searchHref({ ...state, page: 1, pageSize })} />
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="mt-16">
          <RecentSearches recent={recent} onPick={runQuery} onForget={forget} onClear={clear} />
          <Shelves />
        </div>
      )}
    </div>
  );
}

function resultKey(data: SearchResponse): string {
  return [data.query, data.mode, data.page, data.filters.category, data.filters.year_from, data.filters.year_to].join("|");
}

interface ResultsHeaderProps {
  state: SearchState;
  data: SearchResponse | undefined;
  error: Error | null;
  loading: boolean;
  headingRef: RefObject<HTMLHeadingElement | null>;
  onQuery: (query: string) => void;
  onSemantic: () => void;
  onClearFilters: () => void;
}

function ResultsHeader({ state, data, error, loading, headingRef, onQuery, onSemantic, onClearFilters }: ResultsHeaderProps) {
  let heading = "";
  if (data) heading = data.total > 0 ? `${plural(data.total, "result")} for “${data.query}”` : "No good match";
  else if (loading) heading = "Searching…";

  const from = data ? (data.page - 1) * data.page_size + 1 : 0;
  const to = data ? from + data.hits.length - 1 : 0;
  const correction = data?.correction;
  const usesCorrection = data && data.mode !== "semantic";
  const expansions = correction ? Object.entries(correction.expansions) : [];

  return (
    <div className="mb-4 space-y-2">
      <div aria-live="polite" aria-atomic="true">
        {heading && (
          <h2 ref={headingRef} tabIndex={-1} className="scroll-mt-6 text-2xl outline-none">
            {heading}
          </h2>
        )}
      </div>

      {data && data.total > 0 && (
        <p className="text-[0.95rem] text-graphite">
          {data.pages > 1 && data.hits.length > 0 && (
            <>
              Showing <span className="figures">{from}–{to}</span> of <span className="figures">{data.total}</span>.{" "}
            </>
          )}
          {MODE_INFO[data.mode].long}, <span className="figures">{Math.round(data.took_ms)}</span> ms.
        </p>
      )}

      {correction?.suggestion &&
        (usesCorrection ? (
          <p>
            Showing results for <strong className="font-serif font-semibold">“{correction.suggestion}”</strong>, the
            closest words in the library to what you typed.
          </p>
        ) : (
          <p>
            Did you mean{" "}
            <button
              type="button"
              onClick={() => onQuery(correction.suggestion!)}
              className="font-serif font-semibold text-words underline underline-offset-4 hover:no-underline"
            >
              {correction.suggestion}
            </button>
            ?
          </p>
        ))}

      {usesCorrection && expansions.length > 0 && (
        <p className="text-[0.95rem] text-graphite">
          {expansions.map(([word, found], i) => (
            <span key={word}>
              {i > 0 && " "}“{word}” also matched {found.join(", ")}.
            </span>
          ))}
        </p>
      )}

      {data && data.total === 0 && (
        <div className="max-w-prose space-y-3 pt-1">
          <p>{data.message}</p>
          <div className="flex flex-wrap gap-3">
            {data.mode === "bm25" && (
              <button type="button" onClick={onSemantic} className="rounded border border-meaning px-3 py-1.5 text-meaning hover:bg-meaning/10">
                Search by meaning instead
              </button>
            )}
            {hasFilters(state) && (
              <button type="button" onClick={onClearFilters} className="rounded border border-rule px-3 py-1.5 hover:bg-rule/50">
                Clear filters
              </button>
            )}
          </div>
        </div>
      )}

      {data && data.total > 0 && data.hits.length === 0 && (
        <p>
          {data.message}{" "}
          <Link to={searchHref({ ...state, page: 1 })} className="text-words underline underline-offset-4">
            Go to the first page
          </Link>
          .
        </p>
      )}

      {error && !data && (
        <p role="alert" className="text-danger">
          {error.message}
        </p>
      )}
    </div>
  );
}
