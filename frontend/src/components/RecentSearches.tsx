interface RecentSearchesProps {
  recent: string[];
  onPick: (query: string) => void;
  onForget: (query: string) => void;
  onClear: () => void;
}

export function RecentSearches({ recent, onPick, onForget, onClear }: RecentSearchesProps) {
  if (recent.length === 0) return null;
  return (
    <section aria-labelledby="recent-title" className="mb-12">
      <div className="flex items-baseline gap-4">
        <h2 id="recent-title" className="text-lg">
          Recent searches
        </h2>
        <button type="button" onClick={onClear} className="text-sm text-graphite underline underline-offset-4 hover:text-ink">
          Clear all
        </button>
      </div>
      <ul className="mt-2 flex flex-wrap gap-2">
        {recent.map((query) => (
          <li key={query} className="flex items-center rounded-full border border-rule bg-leaf">
            <button type="button" onClick={() => onPick(query)} className="rounded-l-full py-1 pr-1 pl-3.5 font-serif hover:text-words">
              {query}
            </button>
            <button
              type="button"
              onClick={() => onForget(query)}
              className="inline-flex size-7 items-center justify-center rounded-full text-graphite hover:bg-rule/60 hover:text-ink"
            >
              <svg viewBox="0 0 20 20" className="size-3" aria-hidden="true">
                <path d="M5 5l10 10M15 5L5 15" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
              </svg>
              <span className="sr-only">Remove “{query}” from recent searches</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
