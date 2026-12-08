import { useCallback, useEffect, useState } from "react";

const KEY = "hikma:recent-searches";
const MAX = 6;

function read(): string[] {
  try {
    const value = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(value) ? value.filter((v): v is string => typeof v === "string").slice(0, MAX) : [];
  } catch {
    return [];
  }
}

function write(list: string[]): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(list));
  } catch {
    // storage may be blocked: recent searches simply are not kept
  }
}

/**
 * Add a query to the front of the list. A query that extends an earlier one
 * ("photo" → "photosynthesis", typed while searching as you type) replaces it,
 * so the list holds what people searched for, not every keystroke.
 */
export function addRecent(list: string[], query: string): string[] {
  const q = query.trim().replace(/\s+/g, " ");
  if (q.length < 2) return list;
  const lower = q.toLowerCase();
  const rest = list.filter((item) => {
    const other = item.toLowerCase();
    return other !== lower && !lower.startsWith(other) && !other.startsWith(lower);
  });
  return [q, ...rest].slice(0, MAX);
}

export function useRecentSearches() {
  const [recent, setRecent] = useState<string[]>(read);

  // keep tabs in sync
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === KEY || event.key === null) setRecent(read());
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const remember = useCallback((query: string) => {
    setRecent((list) => {
      const next = addRecent(list, query);
      if (next !== list) write(next);
      return next;
    });
  }, []);

  const forget = useCallback((query: string) => {
    setRecent((list) => {
      const next = list.filter((item) => item !== query);
      write(next);
      return next;
    });
  }, []);

  const clear = useCallback(() => {
    write([]);
    setRecent([]);
  }, []);

  return { recent, remember, forget, clear };
}
