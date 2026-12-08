import type { ReactNode } from "react";
import { Link } from "react-router";

import { useHealth } from "../api/hooks";
import { InkDot } from "../components/Ink";
import { useDocumentTitle } from "../lib/hooks";
import { searchHref } from "../lib/searchState";

function Example({ q, mode, children }: { q: string; mode?: "bm25" | "semantic" | "hybrid"; children?: ReactNode }) {
  return (
    <Link
      to={searchHref({ q, mode: mode ?? "hybrid" })}
      className="font-serif text-ink underline decoration-rule decoration-2 underline-offset-4 hover:decoration-words"
    >
      {children ?? q}
    </Link>
  );
}

function Step({ title, ink, children }: { title: string; ink?: "bm25" | "semantic" | "hybrid"; children: ReactNode }) {
  return (
    <li className="grid grid-cols-[2.5rem_minmax(0,1fr)] gap-x-3 border-t border-rule py-8 [counter-increment:step] before:pt-1 before:text-right before:font-serif before:text-2xl before:text-graphite before:content-[counter(step)] sm:grid-cols-[3rem_minmax(0,1fr)]">
      <div>
        <h2 className="flex items-center gap-2.5 text-[1.6rem]">
          {ink && <InkDot mode={ink} className="size-3" />}
          {title}
        </h2>
        <div className="mt-3 max-w-[65ch] space-y-3 text-[1.05rem]">{children}</div>
      </div>
    </li>
  );
}

function Formula({ children }: { children: ReactNode }) {
  return <p className="rounded border border-rule bg-leaf px-4 py-3 font-serif text-[1.1rem] italic">{children}</p>;
}

export function HowItWorksPage() {
  useDocumentTitle("How it works");
  const engine = useHealth().data?.engine;
  const k1 = engine?.bm25_k1 ?? 1.5;
  const b = engine?.bm25_b ?? 0.75;
  const k = engine?.rrf_k ?? 60;
  const threshold = engine?.semantic_threshold ?? 0.23;

  return (
    <div>
      <h1 className="max-w-[20ch] text-[2.2rem] leading-tight sm:text-display">How Hikma finds a text</h1>
      <p className="mt-4 max-w-prose text-[1.1rem] text-graphite">
        Every search runs two searches at once, one by words and one by meaning, and merges them. These are the steps
        between your query and the list of results.
      </p>

      <ol className="mt-10 [counter-reset:step]">
        <Step title="Reading your query">
          <p>
            The query is split into words, lowercased, and stripped of punctuation, so “NLP-305” becomes “nlp” and
            “305”. Small words like “the” and “of” are skipped. Each remaining word is then checked against the 1,112
            words of the library:
          </p>
          <ul className="list-disc space-y-1 pl-5">
            <li>a library word is used as it is;</li>
            <li>
              the start of longer library words is completed: <Example q="photo" /> also searches “photosynthesis”;
            </li>
            <li>a correctly spelled English word the library doesn't use is left alone, never “corrected”;</li>
            <li>
              a misspelling is fixed if a library word is one or two letter edits away and starts with the same letter:{" "}
              <Example q="Gutenburg printing pres" /> searches “gutenberg printing press”.
            </li>
          </ul>
        </Step>

        <Step title="Searching by words" ink="bm25">
          <p>
            Keyword search uses BM25. A text scores higher when it contains the query's words, especially words that are
            rare in the library. Repeating a word helps less and less, and long texts are scored down a little. Words in
            the title count twice.
          </p>
          <Formula>
            score = Σ IDF(word) × f·(k₁+1) / (f + k₁·(1 − b + b·length/average length)), with k₁ = {k1} and b = {b}
          </Formula>
          <p>
            It is exact and fast, and the only way to find codes and names such as <Example q="NLP-305" mode="bm25" /> or{" "}
            <Example q="Shams of Tabriz" mode="bm25" />. But it cannot see that “bug” and “insect” mean the same thing.
          </p>
        </Step>

        <Step title="Searching by meaning" ink="semantic">
          <p>
            Semantic search turns every text, and your query, into 384 numbers with the all-MiniLM-L6-v2 language model.
            Texts about similar things get similar numbers, so the closest texts are found even when no word is shared:{" "}
            <Example q="a man who wakes up as a bug" mode="semantic" /> finds Kafka's <i>Metamorphosis</i>.
          </p>
          <p>
            A text only counts as found when its similarity reaches {threshold}. Below that, the model is guessing, and
            Hikma says “no good match” instead of showing unrelated texts, as for{" "}
            <Example q="chocolate cake recipe" />.
          </p>
        </Step>

        <Step title="Merging the two lists" ink="hybrid">
          <p>
            Hybrid search takes both ranked lists and adds up, for every text, one fraction per list it appears in:
          </p>
          <Formula>fused score = Σ 1 / (k + place − 1), with k = {k}</Formula>
          <p>
            For <Example q="Gutenberg and how books spread across Europe" />, the Gutenberg article is 2nd by words and
            1st by meaning: 1/61 + 1/60 = 0.0331. The Silk Road article is 1st by words only: 1/60 = 0.0167. Being
            near the top of both lists wins.
          </p>
          <p>
            The method only sees places, not how strong a match is. When the two lists disagree completely, two texts can
            tie at 1/60, and the keyword list's text is shown first. The evaluation reports this as a finding.
          </p>
          <p>
            Both lists live in one Qdrant collection: BM25 as sparse vectors, the model's numbers as dense vectors.
            Qdrant runs both searches and merges them in one request.
          </p>
        </Step>

        <Step title="Filters and pages">
          <p>
            Shelf and year filters are applied inside both searches before merging, so the merged list only ever
            contains texts you asked for. Results come five to a page, or 10 or 20 if you choose, and every page has its
            own address you can share.
          </p>
        </Step>

        <Step title="Highlighting">
          <p>
            Finally, Hikma looks for your words in each result with the Knuth–Morris–Pratt substring search, which
            reads the text once without stepping back. Matches can be the start of longer words, so “photo” marks{" "}
            <mark className="hl">Photo</mark>synthesis, but must begin a word, so “man” doesn't light up inside
            “command”. When none of your words appear, the result says it was found by meaning.
          </p>
        </Step>
      </ol>
    </div>
  );
}
