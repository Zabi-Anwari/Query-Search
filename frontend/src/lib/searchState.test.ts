import { describe, expect, it } from "vitest";

import { DEFAULT_STATE, hasFilters, PAGE_SIZE, readSearchState, searchHref, writeSearchState } from "./searchState";

const read = (query: string) => readSearchState(new URLSearchParams(query));

describe("readSearchState", () => {
  it("gives the defaults for an empty URL", () => {
    expect(read("")).toEqual(DEFAULT_STATE);
  });

  it("reads every setting", () => {
    expect(read("q=black+holes&mode=semantic&category=Science&from=2015&to=2024&page=3")).toEqual({
      ...DEFAULT_STATE,
      q: "black holes",
      mode: "semantic",
      category: "science",
      yearFrom: 2015,
      yearTo: 2024,
      page: 3,
    });
  });

  it("reads a page size it offers and ignores any other", () => {
    expect(read("q=x&size=10").pageSize).toBe(10);
    expect(read("q=x&size=20").pageSize).toBe(20);
    expect(read("q=x&size=7").pageSize).toBe(PAGE_SIZE);
    expect(read("q=x&size=all").pageSize).toBe(PAGE_SIZE);
  });

  it("ignores values it cannot use", () => {
    const state = read("mode=fuzzy&from=soon&to=1e9&page=0&category=%20%20");
    expect(state.mode).toBe("hybrid");
    expect(state.yearFrom).toBeNull();
    expect(state.yearTo).toBeNull();
    expect(state.page).toBe(1);
    expect(state.category).toBeNull();
  });

  it("puts years given the wrong way round in order", () => {
    const state = read("q=x&from=2020&to=2010");
    expect([state.yearFrom, state.yearTo]).toEqual([2010, 2020]);
  });
});

describe("writeSearchState", () => {
  it("leaves defaults out so links stay short", () => {
    expect(writeSearchState({ ...DEFAULT_STATE, q: "rumi" }).toString()).toBe("q=rumi");
  });

  it("round-trips through the URL", () => {
    const state = { ...DEFAULT_STATE, q: "space", mode: "bm25" as const, category: "history", yearTo: 2020, page: 2, pageSize: 20 };
    expect(readSearchState(writeSearchState(state))).toEqual(state);
  });
});

describe("helpers", () => {
  it("knows when a filter is set", () => {
    expect(hasFilters(DEFAULT_STATE)).toBe(false);
    expect(hasFilters({ ...DEFAULT_STATE, yearFrom: 2000 })).toBe(true);
  });

  it("builds search links", () => {
    expect(searchHref({})).toBe("/");
    expect(searchHref({ q: "python", category: "courses" })).toBe("/?q=python&category=courses");
    expect(searchHref({ q: "python", pageSize: 10 })).toBe("/?q=python&size=10");
  });
});
