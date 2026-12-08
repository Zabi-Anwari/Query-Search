import type { ReactNode } from "react";

import type { Hit, Mode } from "../api/types";
import { rrfFraction, rrfPart, score } from "../lib/format";
import { FusionBar, InkDot } from "./Ink";

interface ExplainerProps {
  hit: Hit;
  mode: Mode;
  rrfK: number;
  threshold: number;
}

function Row({ ink, name, children }: { ink: Mode; name: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-[1rem_8.5rem_1fr] items-baseline gap-x-2 max-sm:grid-cols-[1rem_1fr]">
      <InkDot mode={ink} />
      <dt className="font-medium">{name}</dt>
      <dd className="text-graphite max-sm:col-start-2">{children}</dd>
    </div>
  );
}

/** "Why this result?": the numbers behind a result's position, in plain words. */
export function Explainer({ hit, mode, rrfK, threshold }: ExplainerProps) {
  const e = hit.explain;
  let body: ReactNode;

  if (mode === "hybrid") {
    const words = e.bm25_rank ? rrfPart(e.bm25_rank, rrfK) : 0;
    const meaning = e.semantic_rank ? rrfPart(e.semantic_rank, rrfK) : 0;
    const parts = [e.bm25_rank && rrfFraction(e.bm25_rank, rrfK), e.semantic_rank && rrfFraction(e.semantic_rank, rrfK)]
      .filter(Boolean)
      .join(" + ");
    body = (
      <>
        <dl className="space-y-1.5">
          <Row ink="bm25" name="Keyword list">
            {e.bm25_rank ? (
              <>
                place {e.bm25_rank}, BM25 score <span className="figures">{score(e.bm25_score)}</span>
              </>
            ) : (
              "not listed: none of the query's words appear in this text"
            )}
          </Row>
          <Row ink="semantic" name="Meaning list">
            {e.semantic_rank ? (
              <>
                place {e.semantic_rank}, similarity <span className="figures">{score(e.semantic_score)}</span>
              </>
            ) : (
              <>
                not listed: similarity below <span className="figures">{threshold}</span>
              </>
            )}
          </Row>
          <Row ink="hybrid" name="Fused score">
            <span className="figures">
              {parts} = {score(hit.score, 4)}
            </span>
          </Row>
        </dl>
        <div className="mt-3 max-w-sm">
          <FusionBar words={words} meaning={meaning} max={2 / rrfK} />
        </div>
        <p className="mt-3 text-sm text-graphite">
          Reciprocal Rank Fusion adds 1/(k + place − 1) from each list, with k = {rrfK}. A text near the top of both
          lists beats one that tops only a single list.
        </p>
      </>
    );
  } else if (mode === "bm25") {
    body = (
      <>
        <dl>
          <Row ink="bm25" name="BM25 score">
            <span className="figures">{score(hit.score)}</span>
          </Row>
        </dl>
        <p className="mt-2 text-sm text-graphite">
          The score grows when the query's words are rare in the library but frequent in this text. Repeats count
          less and less, and long texts are scored down a little.
        </p>
      </>
    );
  } else {
    const share = Math.max(0, Math.min(1, hit.score));
    body = (
      <>
        <dl>
          <Row ink="semantic" name="Similarity">
            <span className="figures">{score(hit.score)}</span> of a possible 1
          </Row>
        </dl>
        <div className="relative mt-3 h-1.5 max-w-sm rounded-full bg-rule" aria-hidden="true">
          <span className="absolute inset-y-0 left-0 rounded-full bg-meaning" style={{ width: `${share * 100}%` }} />
          <span className="absolute -inset-y-1 w-px bg-ink" style={{ left: `${threshold * 100}%` }} />
        </div>
        <p className="mt-3 text-sm text-graphite">
          How close the meaning of your query is to the meaning of this text. Texts need at least {threshold} to be
          shown (the thin line).
        </p>
      </>
    );
  }

  return (
    <details className="disclosure mt-2 text-[0.95rem]">
      <summary className="text-graphite hover:text-ink">Why this result</summary>
      <div className="mt-2 border-l-2 border-rule pl-4">{body}</div>
    </details>
  );
}
