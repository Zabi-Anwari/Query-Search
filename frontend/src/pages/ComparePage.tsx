import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { useCompare, useHealth } from "../api/hooks";
import type { Mode, SearchResponse } from "../api/types";
import { FusionBar, InkDot } from "../components/Ink";
import { SearchBox } from "../components/SearchBox";
import { MODE_INFO, rrfPart, score } from "../lib/format";
import { useDebouncedValue, useDocumentTitle, useSlashToFocus } from "../lib/hooks";

const LIMIT = 5;
const ORDER: Mode[] = ["bm25", "semantic", "hybrid"];
const EXAMPLES = ["a man who wakes up as a bug", "Frankenstien", "Gutenberg and how books spread across Europe", "fotosinthesis"];

export function ComparePage() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const [draft, setDraft] = useState(q);
  const written = useRef(q);
  const inputRef = useRef<HTMLInputElement>(null);
  useSlashToFocus(inputRef);
  useDocumentTitle(q ? `Compare “${q}”` : "Compare");

  useEffect(() => {
    if (q !== written.current) {
      written.current = q;
      setDraft(q);
    }
  }, [q]);

  const setQuery = (value: string, replace: boolean) => {
    const next = value.trim();
    written.current = next;
    setParams(next ? { q: next } : {}, { replace });
  };

  const debounced = useDebouncedValue(draft, 350);
  useEffect(() => {
    if (debounced.trim() !== q.trim()) setQuery(debounced, true);
    // only the typed text triggers this
  }, [debounced]);

  const compare = useCompare(q, LIMIT);
  const health = useHealth();
  const rrfK = health.data?.engine.rrf_k ?? 60;
  const [focusId, setFocusId] = useState<number | null>(null);
  const gridRef = useRef<HTMLDivElement>(null);
  const data = compare.data;
  const correction = q && data ? data.bm25.correction : null;
  const expansions = correction ? Object.entries(correction.expansions) : [];

  // The text whose link has keyboard focus, so the highlight follows focus when the mouse leaves.
  const focusedHit = () => {
    const item = document.activeElement?.closest<HTMLElement>("[data-hit]");
    return item && gridRef.current?.contains(item) ? Number(item.dataset.hit) : null;
  };

  return (
    <div>
      <h1 className="text-[2.2rem] leading-tight sm:text-display">Compare the three methods</h1>
      <p className="mt-3 max-w-prose text-graphite">
        One query, three rankings side by side. Point at a result to find the same text in the other lists.
      </p>

      <div className="mt-8 max-w-3xl">
        <SearchBox
          value={draft}
          onChange={setDraft}
          onSubmit={(value) => {
            setDraft(value.trim());
            setQuery(value, false);
          }}
          inputRef={inputRef}
          label="Query to compare"
          placeholder="Type a query to compare"
          size="compact"
          autoFocus={!q}
        />
        {!q && (
          <p className="mt-4 text-graphite">
            Try{" "}
            {EXAMPLES.map((example, i) => (
              <span key={example}>
                {i > 0 && (i === EXAMPLES.length - 1 ? " or " : ", ")}
                <button
                  type="button"
                  onClick={() => {
                    setDraft(example);
                    setQuery(example, false);
                  }}
                  className="font-serif text-ink underline decoration-rule decoration-2 underline-offset-4 hover:decoration-words"
                >
                  {example}
                </button>
              </span>
            ))}
            .
          </p>
        )}
        {correction?.suggestion && (
          <p className="mt-4">
            Keyword and hybrid search read this as{" "}
            <strong className="font-serif font-semibold">“{correction.suggestion}”</strong>, the closest words in the
            library. Search by meaning uses the words as typed.
          </p>
        )}
        {expansions.length > 0 && (
          <p className="mt-2 text-[0.95rem] text-graphite">
            {expansions.map(([word, found], i) => (
              <span key={word}>
                {i > 0 && " "}In keyword search, “{word}” also matched {found.join(", ")}.
              </span>
            ))}
          </p>
        )}
      </div>

      {compare.error && !data && (
        <p role="alert" className="mt-8 text-danger">
          {compare.error.message}
        </p>
      )}

      {q && data && (
        <div
          ref={gridRef}
          className={`mt-10 grid gap-10 transition-opacity md:grid-cols-3 md:gap-8 ${compare.isPlaceholderData ? "opacity-55" : ""}`}
          onMouseLeave={() => setFocusId(focusedHit())}
          onBlur={(event) => {
            if (!event.currentTarget.contains(event.relatedTarget)) setFocusId(null);
          }}
        >
          {ORDER.map((mode) => (
            <Column
              key={mode}
              mode={mode}
              result={data[mode]}
              rrfK={rrfK}
              focusId={focusId}
              onFocusId={setFocusId}
            />
          ))}
        </div>
      )}
    </div>
  );
}

interface ColumnProps {
  mode: Mode;
  result: SearchResponse;
  rrfK: number;
  focusId: number | null;
  onFocusId: (id: number | null) => void;
}

function Column({ mode, result, rrfK, focusId, onFocusId }: ColumnProps) {
  const rule = mode === "bm25" ? "border-words" : mode === "semantic" ? "border-meaning" : "border-words";
  return (
    <section aria-labelledby={`col-${mode}`}>
      <div className={`border-t-[3px] pt-3 ${rule} ${mode === "hybrid" ? "[border-image:linear-gradient(90deg,var(--color-words)_50%,var(--color-meaning)_50%)_1]" : ""}`}>
        <h2 id={`col-${mode}`} className="flex items-center gap-2 text-xl">
          <InkDot mode={mode} />
          {MODE_INFO[mode].label}
        </h2>
        <p className="text-sm text-graphite">
          {MODE_INFO[mode].hint}, {result.total} {result.total === 1 ? "text" : "texts"} found
        </p>
      </div>

      {result.hits.length === 0 ? (
        <p className="mt-4 text-graphite">{result.message ?? "Nothing found."}</p>
      ) : (
        <ol className="mt-3 space-y-1">
          {result.hits.map((hit) => {
            const focused = focusId === hit.id;
            const words = hit.explain.bm25_rank ? rrfPart(hit.explain.bm25_rank, rrfK) : 0;
            const meaning = hit.explain.semantic_rank ? rrfPart(hit.explain.semantic_rank, rrfK) : 0;
            return (
              <li
                key={hit.id}
                data-hit={hit.id}
                onMouseEnter={() => onFocusId(hit.id)}
                onFocus={() => onFocusId(hit.id)}
                className={`grid grid-cols-[1.5rem_minmax(0,1fr)_auto] items-baseline gap-x-2 rounded px-2 py-2 ${
                  focused ? "bg-marker/45" : ""
                }`}
              >
                <span className="oldstyle font-serif text-lg text-graphite">{hit.rank}</span>
                <Link
                  to={`/documents/${hit.id}?q=${encodeURIComponent(result.query)}`}
                  className="font-serif text-[1.05rem] leading-snug no-underline decoration-words underline-offset-4 hover:underline"
                >
                  {hit.title}
                </Link>
                <span className="figures text-sm text-graphite">{score(hit.score, mode === "hybrid" ? 4 : 2)}</span>
                {mode === "hybrid" && (
                  <span className="col-start-2 col-end-4 mt-1.5">
                    <FusionBar words={words} meaning={meaning} max={2 / rrfK} />
                  </span>
                )}
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
