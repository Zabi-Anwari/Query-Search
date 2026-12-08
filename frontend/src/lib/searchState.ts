import { MODES, type Mode } from "../api/types";

/** Everything that defines a search. It lives in the URL, so every result page can be shared. */
export interface SearchState {
  q: string;
  mode: Mode;
  category: string | null;
  yearFrom: number | null;
  yearTo: number | null;
  page: number;
  pageSize: number; // one of PAGE_SIZES
}

/** Results per page people can choose; the first is the default (15 texts make three pages). */
export const PAGE_SIZES = [5, 10, 20] as const;
export const PAGE_SIZE = PAGE_SIZES[0];

export const DEFAULT_STATE: SearchState = {
  q: "",
  mode: "hybrid",
  category: null,
  yearFrom: null,
  yearTo: null,
  page: 1,
  pageSize: PAGE_SIZE,
};

function toInt(value: string | null, min: number, max: number): number | null {
  if (value === null || value.trim() === "") return null;
  const n = Number(value);
  return Number.isInteger(n) && n >= min && n <= max ? n : null;
}

function readPageSize(value: string | null): number {
  const n = toInt(value, 1, 100);
  return n !== null && (PAGE_SIZES as readonly number[]).includes(n) ? n : PAGE_SIZE;
}

export function readSearchState(params: URLSearchParams): SearchState {
  const mode = params.get("mode");
  let yearFrom = toInt(params.get("from"), 0, 9999);
  let yearTo = toInt(params.get("to"), 0, 9999);
  // a hand-made link may give the years the wrong way round
  if (yearFrom !== null && yearTo !== null && yearFrom > yearTo) [yearFrom, yearTo] = [yearTo, yearFrom];
  return {
    q: params.get("q") ?? "",
    mode: MODES.includes(mode as Mode) ? (mode as Mode) : "hybrid",
    category: params.get("category")?.trim().toLowerCase() || null,
    yearFrom,
    yearTo,
    page: toInt(params.get("page"), 1, 10_000) ?? 1,
    pageSize: readPageSize(params.get("size")),
  };
}

/** URL parameters for a state; defaults are left out so links stay short. */
export function writeSearchState(state: SearchState): URLSearchParams {
  const params = new URLSearchParams();
  if (state.q) params.set("q", state.q);
  if (state.mode !== "hybrid") params.set("mode", state.mode);
  if (state.category) params.set("category", state.category);
  if (state.yearFrom !== null) params.set("from", String(state.yearFrom));
  if (state.yearTo !== null) params.set("to", String(state.yearTo));
  if (state.page > 1) params.set("page", String(state.page));
  if (state.pageSize !== PAGE_SIZE) params.set("size", String(state.pageSize));
  return params;
}

export function hasFilters(state: SearchState): boolean {
  return state.category !== null || state.yearFrom !== null || state.yearTo !== null;
}

/** Link to the search page for a query, keeping the other settings. */
export function searchHref(state: Partial<SearchState>): string {
  const params = writeSearchState({ ...DEFAULT_STATE, ...state });
  const query = params.toString();
  return query ? `/?${query}` : "/";
}
