import type { Facets } from "../api/types";
import { capitalize } from "../lib/format";

export interface FilterValues {
  category: string | null;
  yearFrom: number | null;
  yearTo: number | null;
}

interface FilterPanelProps extends FilterValues {
  facets: Facets | undefined;
  onChange: (values: FilterValues) => void;
  /** keeps radio groups and ids unique when the panel is rendered twice (desktop and mobile) */
  idPrefix: string;
}

export function FilterPanel({ facets, category, yearFrom, yearTo, onChange, idPrefix }: FilterPanelProps) {
  const years: number[] = [];
  if (facets) for (let y = facets.year_min; y <= facets.year_max; y++) years.push(y);
  // A shared link can hold a year or shelf the library doesn't have: list it, so the panel shows the filter in use.
  for (const y of [yearFrom, yearTo]) if (y !== null && !years.includes(y)) years.push(y);
  years.sort((a, b) => a - b);
  const shelves = [...(facets?.categories ?? [])];
  if (facets && category !== null && !shelves.some((c) => c.name === category)) shelves.push({ name: category, count: 0 });
  const active = category !== null || yearFrom !== null || yearTo !== null;
  const values = { category, yearFrom, yearTo };

  return (
    <div className="space-y-7">
      <fieldset>
        <legend className="mb-2 font-serif text-lg font-semibold">Shelf</legend>
        <ul className="space-y-1">
          {[{ name: null as string | null, count: facets?.documents }, ...shelves].map((c) => (
            <li key={c.name ?? "all"}>
              <label className="flex cursor-pointer items-baseline gap-2.5 py-0.5">
                <input
                  type="radio"
                  name={`${idPrefix}-category`}
                  checked={category === c.name}
                  onChange={() => onChange({ ...values, category: c.name })}
                  className="translate-y-[1px]"
                />
                <span className={category === c.name ? "text-ink" : "text-graphite"}>
                  {c.name ? capitalize(c.name) : "All shelves"}
                </span>
                {c.count !== undefined && <span className="figures ml-auto text-sm text-graphite">{c.count}</span>}
              </label>
            </li>
          ))}
        </ul>
      </fieldset>

      <fieldset>
        <legend className="mb-2 font-serif text-lg font-semibold">Year added</legend>
        <div className="flex items-center gap-2">
          <label htmlFor={`${idPrefix}-from`} className="sr-only">
            From year
          </label>
          <select
            id={`${idPrefix}-from`}
            value={yearFrom ?? ""}
            onChange={(e) => onChange({ ...values, yearFrom: e.target.value ? Number(e.target.value) : null })}
            className="figures w-full rounded border border-graphite/70 bg-leaf px-2 py-1.5"
          >
            <option value="">Any</option>
            {years.map((y) => (
              <option key={y} value={y} disabled={yearTo !== null && y > yearTo}>
                {y}
              </option>
            ))}
          </select>
          <span aria-hidden="true" className="text-graphite">
            to
          </span>
          <label htmlFor={`${idPrefix}-to`} className="sr-only">
            To year
          </label>
          <select
            id={`${idPrefix}-to`}
            value={yearTo ?? ""}
            onChange={(e) => onChange({ ...values, yearTo: e.target.value ? Number(e.target.value) : null })}
            className="figures w-full rounded border border-graphite/70 bg-leaf px-2 py-1.5"
          >
            <option value="">Any</option>
            {years.map((y) => (
              <option key={y} value={y} disabled={yearFrom !== null && y < yearFrom}>
                {y}
              </option>
            ))}
          </select>
        </div>
        <p className="mt-2 text-sm text-graphite">When the entry was written for the library.</p>
      </fieldset>

      {active && (
        <button
          type="button"
          onClick={() => onChange({ category: null, yearFrom: null, yearTo: null })}
          className="text-sm text-words underline underline-offset-4 hover:no-underline"
        >
          Clear filters
        </button>
      )}
    </div>
  );
}
