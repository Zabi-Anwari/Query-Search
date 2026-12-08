import { useState } from "react";
import { Link } from "react-router";

import { useDocuments, useEvaluation } from "../api/hooks";
import type { Evaluation, Metric, Mode, QueryEval } from "../api/types";
import { InkDot } from "../components/Ink";
import { filterText, MODE_INFO, percent } from "../lib/format";
import { useDocumentTitle } from "../lib/hooks";
import { searchHref } from "../lib/searchState";

const ORDER: Mode[] = ["bm25", "semantic", "hybrid"];

const GROUPS: Record<string, string> = {
  A: "Exact terms with little meaning",
  B: "Meaning without shared words",
  C: "Typos",
  D: "One exact part, one meaning part",
  E: "Ambiguous words, settled by filters",
  F: "Filters",
  G: "Pages",
  H: "Not in the library",
  I: "Edge cases",
  J: "Partial words and phrases",
};

function winnerLabel(q: QueryEval): string {
  if (q.winners.length === 0) return "none";
  if (q.winners.length === 3) return "all three";
  return q.winners.map((m) => MODE_INFO[m].label).join(", ");
}

function predictedLabel(value: string): string {
  if (value === "all") return "all three";
  return MODE_INFO[value as Mode]?.label ?? value;
}

export function EvaluationPage() {
  useDocumentTitle("Evaluation");
  const evaluation = useEvaluation();
  const documents = useDocuments();
  const [scope, setScope] = useState<"all" | "report">("all");
  const titles = new Map(documents.data?.map((d) => [d.id, d.title]));

  return (
    <div>
      <h1 className="max-w-[22ch] text-[2.2rem] leading-tight sm:text-display">How well each method finds the right text</h1>
      <p className="mt-4 max-w-prose text-graphite">
        Before the engine was built, we wrote test queries with the text each one should find and guessed which method
        would win. Here every query runs through all three methods.
        <strong className="font-medium text-ink"> Hit@3</strong> is the share of queries whose right text is in the
        top 3. <strong className="font-medium text-ink">MRR</strong> averages 1 / the rank of the right text, so 1 means
        it was always first.
      </p>

      {evaluation.error && !evaluation.data && (
        <p role="alert" className="mt-8 text-danger">
          {evaluation.error.message}
        </p>
      )}
      {evaluation.isPending && !evaluation.error && (
        <p className="mt-8 text-graphite" role="status">
          Running the test queries through all three methods…
        </p>
      )}

      {evaluation.data && (
        <>
          <Summary data={evaluation.data} scope={scope} onScope={setScope} />
          <QueryTable data={evaluation.data} titles={titles} reportOnly={scope === "report"} />
          <Checks data={evaluation.data} />
          <p className="mt-10 text-sm text-graphite">
            Model {evaluation.data.model.split("/").pop()}, similarity threshold {evaluation.data.semantic_threshold},
            RRF k = {evaluation.data.rrf_k}. The suite ran in {(evaluation.data.took_ms / 1000).toFixed(1)} s.
          </p>
        </>
      )}
    </div>
  );
}

function Bar({ value, mode }: { value: number; mode: Mode }) {
  const fill =
    mode === "bm25"
      ? "bg-words"
      : mode === "semantic"
        ? "bg-meaning"
        : "bg-[linear-gradient(90deg,var(--color-words),var(--color-meaning))]";
  return (
    <span aria-hidden="true" className="block h-2 w-full max-w-48 rounded-full bg-rule">
      <span className={`block h-full rounded-full ${fill}`} style={{ width: `${value * 100}%` }} />
    </span>
  );
}

function Summary({ data, scope, onScope }: { data: Evaluation; scope: "all" | "report"; onScope: (s: "all" | "report") => void }) {
  const summary: Record<Mode, Metric> = scope === "all" ? data.summary_all : data.summary_report;
  const n = summary.hybrid.queries;
  const best = Math.max(...ORDER.map((m) => summary[m].mrr));

  return (
    <section aria-labelledby="summary-title" className="mt-12">
      <div className="flex max-w-3xl flex-wrap items-baseline justify-between gap-4">
        <h2 id="summary-title" className="text-2xl">
          Results
        </h2>
        <fieldset className="flex gap-5 text-[0.95rem]">
          <legend className="sr-only">Which queries</legend>
          {(["all", "report"] as const).map((value) => (
            <label key={value} className="flex cursor-pointer items-center gap-2">
              <input type="radio" name="scope" checked={scope === value} onChange={() => onScope(value)} />
              {value === "all" ? `All ${data.summary_all.hybrid.queries} queries` : `The ${data.summary_report.hybrid.queries} report queries`}
            </label>
          ))}
        </fieldset>
      </div>

      <table className="mt-5 w-full max-w-3xl border-collapse text-left">
        <caption className="sr-only">Hit@3 and MRR for each method over {n} queries</caption>
        <thead>
          <tr className="border-b border-ink/70 text-[0.95rem] text-graphite">
            <th scope="col" className="py-2 pr-4 font-medium">Method</th>
            <th scope="col" className="py-2 pr-4 font-medium">Hit@3</th>
            <th scope="col" className="py-2 font-medium">MRR</th>
          </tr>
        </thead>
        <tbody>
          {ORDER.map((mode) => (
            <tr key={mode} className="border-b border-rule">
              <th scope="row" className="py-3 pr-4 font-normal">
                <span className="flex items-center gap-2">
                  <InkDot mode={mode} />
                  <span className={summary[mode].mrr === best ? "font-semibold" : ""}>{MODE_INFO[mode].label}</span>
                </span>
              </th>
              <td className="py-3 pr-4">
                <span className="figures">{percent(summary[mode].hit_at_3)}</span>
                <Bar value={summary[mode].hit_at_3} mode={mode} />
              </td>
              <td className="py-3">
                <span className="figures">{summary[mode].mrr.toFixed(3)}</span>
                <Bar value={summary[mode].mrr} mode={mode} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <p className="mt-5 max-w-prose">
        Our guesses made before building were right for{" "}
        <strong className="font-semibold">
          {data.predictions_correct} of {data.predictions_total}
        </strong>{" "}
        queries. Hybrid found the right text in the top 3 for {Math.round(summary.hybrid.hit_at_3 * n)} of {n}; keyword
        search for {Math.round(summary.bm25.hit_at_3 * n)}, semantic search for{" "}
        {Math.round(summary.semantic.hit_at_3 * n)}. The two single methods fail on different queries, which is why
        combining them works.
      </p>
    </section>
  );
}

function TopThree({ q, mode, titles }: { q: QueryEval; mode: Mode; titles: Map<number, string> }) {
  const result = q.methods[mode];
  if (result.top.length === 0) return <span className="text-graphite">nothing</span>;
  return (
    <span className="figures flex gap-1.5">
      {result.top.map((id) => {
        const right = q.expected.includes(id);
        return (
          <span
            key={id}
            title={titles.get(id)}
            className={right ? "rounded bg-marker px-1 font-semibold text-marked-ink" : "px-1 text-graphite"}
          >
            {id}
            {right && <span className="sr-only"> (right text)</span>}
          </span>
        );
      })}
    </span>
  );
}

function QueryTable({ data, titles, reportOnly }: { data: Evaluation; titles: Map<number, string>; reportOnly: boolean }) {
  const rows = data.queries.filter((q) => !reportOnly || q.in_report);
  const groups = [...new Set(rows.map((q) => q.group))];

  return (
    <section aria-labelledby="queries-title" className="mt-14">
      <h2 id="queries-title" className="text-2xl">
        Query by query
      </h2>
      <p className="mt-2 max-w-prose text-graphite">
        The top 3 text numbers for each method. The right text is marked; hover a number to see its title.
      </p>
      <div
        // relative: the cells' screen-reader text is absolutely positioned and must scroll (and clip) with the table
        className="table-scroll relative mt-5 overflow-x-auto"
        tabIndex={0}
        role="region"
        aria-label="Query by query table"
      >
        <table className="w-full min-w-[56rem] border-collapse text-left text-[0.95rem]">
          <thead>
            <tr className="border-b border-ink/70 text-graphite">
              <th scope="col" className="py-2 pr-4 font-medium">Query</th>
              <th scope="col" className="py-2 pr-4 font-medium">Right text</th>
              {ORDER.map((m) => (
                <th key={m} scope="col" className="py-2 pr-4 font-medium">
                  <span className="flex items-center gap-1.5">
                    <InkDot mode={m} />
                    {MODE_INFO[m].label}
                  </span>
                </th>
              ))}
              <th scope="col" className="py-2 pr-4 font-medium">Best</th>
              <th scope="col" className="py-2 font-medium">Guess</th>
            </tr>
          </thead>
          {groups.map((group) => (
            <tbody key={group}>
              <tr>
                <th scope="rowgroup" colSpan={7} className="pt-6 pb-1 font-serif text-lg font-semibold">
                  {GROUPS[group] ?? group}
                </th>
              </tr>
              {rows
                .filter((q) => q.group === group)
                .map((q) => (
                  <tr key={q.id} className="border-b border-rule align-top">
                    <th scope="row" className="py-2.5 pr-4 font-normal">
                      <Link
                        to={searchHref({
                          q: q.query,
                          category: q.filters.category,
                          yearFrom: q.filters.year_from,
                          yearTo: q.filters.year_to,
                        })}
                        className="font-serif text-[1.02rem] no-underline decoration-words underline-offset-4 hover:underline"
                      >
                        {q.query}
                      </Link>
                      {filterText(q.filters) && <span className="text-graphite"> {filterText(q.filters)}</span>}
                      <span className="block text-xs text-graphite">{q.id}</span>
                    </th>
                    <td className="py-2.5 pr-4">
                      {q.expected.map((id) => (
                        <span key={id} className="block">
                          <span className="figures">{id}</span> <span className="text-graphite">{titles.get(id)}</span>
                        </span>
                      ))}
                    </td>
                    {ORDER.map((m) => (
                      <td key={m} className="py-2.5 pr-4">
                        <TopThree q={q} mode={m} titles={titles} />
                      </td>
                    ))}
                    <td className="py-2.5 pr-4">{winnerLabel(q)}</td>
                    <td className="py-2.5">
                      {q.prediction_ok === null ? (
                        "–"
                      ) : (
                        <span className={q.prediction_ok ? "text-words" : "text-danger"}>
                          {q.prediction_ok ? "Right" : "Wrong"}
                          <span className="block text-xs text-graphite">guessed {predictedLabel(q.predicted_winner)}</span>
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
            </tbody>
          ))}
        </table>
      </div>
    </section>
  );
}

function Checks({ data }: { data: Evaluation }) {
  const passed = data.checks.filter((c) => c.passed).length;
  return (
    <section aria-labelledby="checks-title" className="mt-14">
      <h2 id="checks-title" className="text-2xl">
        Behaviour checks
      </h2>
      <p className="mt-2 max-w-prose text-graphite">
        Queries that test what the engine does rather than what it ranks: {passed} of {data.checks.length} pass.
      </p>
      <ul className="mt-4 max-w-4xl divide-y divide-rule border-y border-rule">
        {data.checks.map((check) => (
          <li key={check.id} className="grid gap-x-4 py-3 sm:grid-cols-[4rem_16rem_minmax(0,1fr)]">
            <span className={check.passed ? "font-medium text-words" : "font-medium text-danger"}>
              {check.passed ? "Pass" : "Fail"}
            </span>
            <span className="font-serif">
              {check.query ? `“${check.query}”` : "(empty query)"}
              {filterText(check.filters) && <span className="font-sans text-graphite"> {filterText(check.filters)}</span>}
            </span>
            <span className="text-[0.95rem]">
              {check.purpose}
              {check.note && check.note !== check.purpose && (
                <span className="block text-graphite">Result: {check.note}</span>
              )}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
