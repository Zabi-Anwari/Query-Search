import { onlineManager, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { EngineStatus } from "../components/EngineStatus";
import { Shelves } from "../components/Shelves";
import { ComparePage } from "../pages/ComparePage";
import { ApiError } from "./client";
import { apiAvailable, engineState, queryClient, shouldRetry } from "./hooks";
import type { DocumentSummary, Health } from "./types";

const BUILD_FAILED = "The search index could not be built (OSError: no space left on device).";
const LOADING = "The search index is still loading. Try again in a few seconds.";

function health(status: Health["status"]): Health {
  return {
    status,
    detail: status === "error" ? BUILD_FAILED : null,
    version: "test",
    documents: 15,
    build_seconds: null,
    engine: { model: "test-model", qdrant: "in memory", bm25_k1: 1.5, bm25_b: 0.75, rrf_k: 60, semantic_threshold: 0.23 },
  };
}

const DOCUMENTS: DocumentSummary[] = [
  { id: 1, title: "Photosynthesis: How Leaves Capture Light", category: "science", year: 2019, words: 120 },
];

function app(ui: ReactNode, path = "/") {
  return (
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter>
    </QueryClientProvider>
  );
}

describe("engineState", () => {
  it("waits until the health check says ready or error", () => {
    expect(engineState(undefined)).toBe("waiting");
    expect(engineState("starting")).toBe("waiting");
    expect(engineState("ready")).toBe("ready");
    expect(engineState("error")).toBe("failed");
  });
});

describe("apiAvailable", () => {
  it("is true once the engine is ready, or has failed so the pages can say why", () => {
    expect(apiAvailable(health("ready"), 0)).toBe(true);
    expect(apiAvailable(health("error"), 0)).toBe(true);
  });

  it("is false while the engine loads, before the first answer, and while the server does not answer", () => {
    expect(apiAvailable(health("starting"), 0)).toBe(false);
    expect(apiAvailable(undefined, 0)).toBe(false);
    expect(apiAvailable(health("ready"), 1)).toBe(false);
  });
});

describe("shouldRetry", () => {
  const loading = new ApiError(503, LOADING);

  it("retries while the server is loading or unreachable", () => {
    expect(shouldRetry(1, loading, "ready")).toBe(true);
    expect(shouldRetry(1, new ApiError(0, "not reachable"), "waiting")).toBe(true);
  });

  it("stops when the index could not be built, on other errors, and after 30 tries", () => {
    expect(shouldRetry(1, loading, "failed")).toBe(false);
    expect(shouldRetry(1, new ApiError(422, "Unknown category"), "ready")).toBe(false);
    expect(shouldRetry(1, new Error("bug"), "ready")).toBe(false);
    expect(shouldRetry(30, loading, "ready")).toBe(false);
  });
});

describe("requests to the API", () => {
  let requested: string[];
  let answer: (path: string) => { status: number; body: unknown };

  beforeEach(() => {
    requested = [];
    answer = (path) => (path === "/api/documents" ? { status: 200, body: DOCUMENTS } : { status: 200, body: health("ready") });
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        const path = new URL(url, "http://hikma.test").pathname;
        requested.push(path);
        const { status, body } = answer(path);
        return { ok: status < 400, status, json: async () => body };
      }),
    );
  });

  afterEach(async () => {
    cleanup();
    await queryClient.cancelQueries();
    queryClient.clear();
    vi.unstubAllGlobals();
  });

  it("wait until the engine is ready, then ask once", async () => {
    queryClient.setQueryData(["health"], health("starting"));
    render(app(<Shelves />));
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(requested).toEqual([]);

    act(() => {
      queryClient.setQueryData(["health"], health("ready"));
    });
    expect(await screen.findByText(DOCUMENTS[0].title)).toBeTruthy();
    expect(requested).toEqual(["/api/documents"]);
  });

  it("when the server turns out to be loading again (it restarted), wait for it instead of asking every 2 s", async () => {
    const { rerender } = render(app(<EngineStatus />));
    await waitFor(() => expect(requested).toEqual(["/api/health"]));
    expect(onlineManager.isOnline()).toBe(true);

    // the server restarts: requests get 503 until the engine is ready again
    answer = (path) =>
      path === "/api/health" ? { status: 200, body: health("starting") } : { status: 503, body: { detail: LOADING } };
    rerender(
      app(
        <>
          <EngineStatus />
          <Shelves />
        </>,
      ),
    );
    expect(await screen.findByText(/Opening the library/)).toBeTruthy();
    expect(requested.slice(0, 3)).toEqual(["/api/health", "/api/documents", "/api/health"]);
    expect(onlineManager.isOnline()).toBe(false);

    answer = (path) => (path === "/api/documents" ? { status: 200, body: DOCUMENTS } : { status: 200, body: health("ready") });
    expect(await screen.findByText(DOCUMENTS[0].title, {}, { timeout: 5000 })).toBeTruthy();
    expect(requested.filter((path) => path === "/api/documents")).toHaveLength(2);
  });

  it("show why when the index could not be built, without retrying", async () => {
    queryClient.setQueryData(["health"], health("error"));
    answer = () => ({ status: 503, body: { detail: BUILD_FAILED } });
    render(app(<ComparePage />, "/compare?q=light"));
    expect((await screen.findByRole("alert")).textContent).toBe(BUILD_FAILED);
    expect(requested.filter((path) => path === "/api/compare")).toHaveLength(1);
  });

  it("say so when the server cannot be reached", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new TypeError("Failed to fetch");
      }),
    );
    render(app(<EngineStatus />));
    expect((await screen.findByRole("alert")).textContent).toMatch(/can't reach its search server/);
  });
});
