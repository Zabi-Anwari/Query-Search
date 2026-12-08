import { keepPreviousData, onlineManager, QueryClient, queryOptions, useQuery } from "@tanstack/react-query";

import type { SearchState } from "../lib/searchState";
import { ApiError, api } from "./client";
import type { Health } from "./types";

/**
 * Where the search engine is, from the last answer of /api/health:
 * "waiting" until the server says it is ready (or has not answered yet),
 * "failed" when it says the index could not be built.
 */
export type EngineState = "waiting" | "ready" | "failed";

export function engineState(status: Health["status"] | undefined): EngineState {
  if (status === "ready") return "ready";
  if (status === "error") return "failed";
  return "waiting";
}

/**
 * Whether the API can serve the library: its health check gets answers (no failure since the
 * last one) and the engine is ready, or has failed for good, so that pages can show why.
 */
export function apiAvailable(health: Health | undefined, failures: number): boolean {
  return failures === 0 && engineState(health?.status) !== "waiting";
}

const MAX_RETRIES = 30;

/**
 * Retry while the server is briefly unreachable or still loading the index (503),
 * but not once it has said the index could not be built: that will not fix itself.
 */
export function shouldRetry(failures: number, error: unknown, engine: EngineState): boolean {
  return (
    error instanceof ApiError &&
    (error.unavailable || error.status === 0) &&
    engine !== "failed" &&
    failures < MAX_RETRIES
  );
}

const healthQuery = queryOptions({
  queryKey: ["health"],
  queryFn: ({ signal }) => api.health(signal),
  networkMode: "always", // ask even while the API counts as offline (see below): this is how the app finds out
  retry: true, // keep asking until the server answers
  retryDelay: 2000,
});

export const queryClient: QueryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: Infinity, // the library does not change while the app is open
      refetchOnWindowFocus: false,
      retry: (failures, error) => {
        const engine = engineState(queryClient.getQueryData(healthQuery.queryKey)?.status);
        if (engine === "ready" && error instanceof ApiError && (error.unavailable || error.status === 0)) {
          // The server restarted or went away: ask /api/health again. Until it is ready,
          // the API counts as offline, so this retry waits instead of asking again every 2 s.
          void queryClient.invalidateQueries({ queryKey: healthQuery.queryKey });
        }
        return shouldRetry(failures, error, engine);
      },
      retryDelay: 2000,
    },
  },
});

// TanStack Query holds queries, and their retries, while it thinks the app is offline, and resumes them
// when it is back online. Here "online" means the API can serve the library, so the app never sends
// requests while the index is still loading (the server would answer 503) or while the server is down.
onlineManager.setEventListener((setOnline) => {
  const update = () => {
    const health = queryClient.getQueryState(healthQuery.queryKey);
    setOnline(apiAvailable(health?.data, health?.fetchFailureCount ?? 0));
  };
  update();
  return queryClient.getQueryCache().subscribe(({ query }) => {
    if (query.queryKey[0] === "health") update();
  });
});

/** The engine status. EngineStatus (on every page) uses it, so it is always checked and kept fresh. */
export function useHealth() {
  return useQuery({
    ...healthQuery,
    staleTime: 0,
    // poll while the engine is loading, then stop; also in a background tab, so the page is ready when you look
    refetchInterval: (query) => (query.state.data?.status === "starting" ? 1500 : false),
    refetchIntervalInBackground: true,
  });
}

export function useSearch(state: SearchState) {
  return useQuery({
    queryKey: ["search", state],
    queryFn: ({ signal }) => api.search(state, signal),
    enabled: state.q.trim().length > 0,
    placeholderData: keepPreviousData, // keep the old results on screen while typing
  });
}

export function useCompare(q: string, limit: number) {
  return useQuery({
    queryKey: ["compare", q, limit],
    queryFn: ({ signal }) => api.compare(q, limit, signal),
    enabled: q.trim().length > 0,
    placeholderData: keepPreviousData,
  });
}

export function useDocuments() {
  return useQuery({ queryKey: ["documents"], queryFn: ({ signal }) => api.documents(signal) });
}

export function useDocument(id: number, q: string) {
  return useQuery({
    queryKey: ["document", id, q],
    queryFn: ({ signal }) => api.document(id, q, signal),
    enabled: Number.isSafeInteger(id) && id > 0,
  });
}

export function useFacets() {
  return useQuery({ queryKey: ["facets"], queryFn: ({ signal }) => api.facets(signal) });
}

export function useEvaluation() {
  return useQuery({ queryKey: ["evaluation"], queryFn: ({ signal }) => api.evaluation(signal) });
}
