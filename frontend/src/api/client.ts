import type {
  CompareResponse,
  DocumentDetail,
  DocumentSummary,
  Evaluation,
  Facets,
  Health,
  SearchResponse,
} from "./types";
import type { SearchState } from "../lib/searchState";

// Empty in development (Vite proxies /api); set VITE_API_URL when the API lives elsewhere.
const BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");

/** An error the API explained: `message` can be shown to the user as it is. */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }

  /** 503: the search index is still loading (or could not be built). */
  get unavailable(): boolean {
    return this.status === 503;
  }
}

type Params = Record<string, string | number | null | undefined>;

async function get<T>(path: string, params: Params = {}, signal?: AbortSignal): Promise<T> {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== null && value !== undefined && value !== "") query.set(key, String(value));
  }
  const url = `${BASE}/api${path}${query.size ? `?${query}` : ""}`;
  let response: Response;
  try {
    response = await fetch(url, { signal, headers: { Accept: "application/json" } });
  } catch (error) {
    if ((error as Error).name === "AbortError") throw error;
    throw new ApiError(0, "Hikma's search server is not reachable. Start the API and reload this page.");
  }
  if (!response.ok) {
    let message = `The server answered ${response.status}.`;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") message = body.detail;
    } catch {
      // keep the generic message
    }
    throw new ApiError(response.status, message);
  }
  return response.json() as Promise<T>;
}

function filterParams(state: Pick<SearchState, "category" | "yearFrom" | "yearTo">): Params {
  return { category: state.category, year_from: state.yearFrom, year_to: state.yearTo };
}

export const api = {
  health: (signal?: AbortSignal) => get<Health>("/health", {}, signal),

  search: (state: SearchState, signal?: AbortSignal) =>
    get<SearchResponse>(
      "/search",
      { q: state.q, mode: state.mode, page: state.page, page_size: state.pageSize, ...filterParams(state) },
      signal,
    ),

  compare: (q: string, limit: number, signal?: AbortSignal) =>
    get<CompareResponse>("/compare", { q, limit }, signal),

  documents: (signal?: AbortSignal) => get<DocumentSummary[]>("/documents", {}, signal),

  document: (id: number, q: string, signal?: AbortSignal) =>
    get<DocumentDetail>(`/documents/${id}`, { q }, signal),

  facets: (signal?: AbortSignal) => get<Facets>("/facets", {}, signal),

  evaluation: (signal?: AbortSignal) => get<Evaluation>("/evaluation", {}, signal),
};
