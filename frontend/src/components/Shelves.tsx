import { Link } from "react-router";

import { useDocuments } from "../api/hooks";
import type { DocumentSummary } from "../api/types";
import { capitalize } from "../lib/format";

/** The whole library at a glance, shown before the first search. */
export function Shelves() {
  const { data } = useDocuments();
  if (!data) return null;

  const shelves = new Map<string, DocumentSummary[]>();
  for (const doc of data) shelves.set(doc.category, [...(shelves.get(doc.category) ?? []), doc]);

  return (
    <section aria-labelledby="shelves-title">
      <h2 id="shelves-title" className="text-2xl">
        On the shelves
      </h2>
      <p className="mt-1 max-w-prose text-graphite">
        {data.length} texts in {shelves.size} subjects. Open one to read it, or search across all of them.
      </p>
      <div className="mt-6 grid gap-x-10 gap-y-8 sm:grid-cols-2">
        {[...shelves].map(([category, docs]) => (
          <div key={category}>
            <h3 className="border-b border-rule pb-1 text-lg">{capitalize(category)}</h3>
            <ul className="mt-2 space-y-1.5">
              {docs.map((doc) => (
                <li key={doc.id} className="flex items-baseline gap-3">
                  <Link
                    to={`/documents/${doc.id}`}
                    className="font-serif text-[1.05rem] no-underline decoration-words underline-offset-4 hover:underline"
                  >
                    {doc.title}
                  </Link>
                  <span className="figures ml-auto shrink-0 text-sm text-graphite">{doc.year}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}
