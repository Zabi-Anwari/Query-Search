import { Link } from "react-router";

import type { Hit, Mode } from "../api/types";
import { capitalize } from "../lib/format";
import { Explainer } from "./Explainer";
import { Marked } from "./Marked";

interface ResultItemProps {
  hit: Hit;
  mode: Mode;
  query: string;
  rrfK: number;
  threshold: number;
  onOpen: () => void;
}

export function ResultItem({ hit, mode, query, rrfK, threshold, onOpen }: ResultItemProps) {
  const { highlight } = hit;
  let markIndex = highlight.title_spans.length;

  return (
    <li className="grid grid-cols-[2.25rem_minmax(0,1fr)] gap-x-3 border-b border-rule py-6 first:pt-2 sm:grid-cols-[3rem_minmax(0,1fr)]">
      <span className="oldstyle pt-0.5 text-right font-serif text-2xl leading-none text-graphite" aria-hidden="true">
        {hit.rank}
      </span>
      <article aria-labelledby={`hit-${hit.id}`}>
        <h3 id={`hit-${hit.id}`} className="text-[1.35rem] leading-snug">
          <Link
            to={`/documents/${hit.id}${query ? `?q=${encodeURIComponent(query)}` : ""}`}
            onClick={onOpen}
            className="no-underline decoration-words decoration-2 underline-offset-4 hover:underline"
          >
            <span className="sr-only">Result {hit.rank}: </span>
            <Marked text={hit.title} spans={highlight.title_spans} />
          </Link>
        </h3>
        <p className="mt-0.5 text-[0.95rem] text-graphite">
          {capitalize(hit.category)}, <span className="figures">{hit.year}</span>
        </p>

        {!highlight.literal_match && (
          <p className="mt-2 text-[0.95rem] text-meaning italic">
            Found by meaning: none of your words appear in this text.
          </p>
        )}

        <p className="oldstyle mt-2 max-w-[68ch] font-serif text-[1.08rem] leading-relaxed">
          {highlight.snippets.map((snippet, i) => {
            const from = markIndex;
            markIndex += snippet.spans.length;
            // one ellipsis between two excerpts, not "… …"
            const lead = i === 0 ? (snippet.starts_mid ? "…" : "") : " … ";
            const last = i === highlight.snippets.length - 1;
            return (
              <span key={i}>
                {lead}
                <Marked text={snippet.text} spans={snippet.spans} delayFrom={from} />
                {last && snippet.ends_mid && "…"}
              </span>
            );
          })}
        </p>

        <Explainer hit={hit} mode={mode} rrfK={rrfK} threshold={threshold} />
      </article>
    </li>
  );
}
