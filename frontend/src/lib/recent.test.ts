import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { addRecent, useRecentSearches } from "./recent";

describe("addRecent", () => {
  it("puts the newest query first", () => {
    expect(addRecent(["rumi"], "apollo")).toEqual(["apollo", "rumi"]);
  });

  it("tidies spaces and ignores very short queries", () => {
    expect(addRecent([], "  black   holes ")).toEqual(["black holes"]);
    expect(addRecent(["rumi"], "a")).toEqual(["rumi"]);
  });

  it("keeps one entry per query, ignoring case", () => {
    expect(addRecent(["Rumi", "apollo"], "rumi")).toEqual(["rumi", "apollo"]);
  });

  it("replaces the keystrokes of search as you type with the finished query", () => {
    let list: string[] = [];
    for (const typed of ["ph", "photo", "photosyn", "photosynthesis"]) list = addRecent(list, typed);
    expect(list).toEqual(["photosynthesis"]);
    // going back to a shorter form replaces the longer one too
    expect(addRecent(list, "photo")).toEqual(["photo"]);
  });

  it("keeps at most six", () => {
    const list = ["a1", "b2", "c3", "d4", "e5", "f6"];
    expect(addRecent(list, "g7")).toEqual(["g7", "a1", "b2", "c3", "d4", "e5"]);
  });
});

describe("useRecentSearches", () => {
  it("remembers, forgets and clears, and keeps the list in localStorage", () => {
    const { result } = renderHook(() => useRecentSearches());
    act(() => result.current.remember("rumi"));
    act(() => result.current.remember("apollo"));
    expect(result.current.recent).toEqual(["apollo", "rumi"]);
    expect(JSON.parse(localStorage.getItem("hikma:recent-searches")!)).toEqual(["apollo", "rumi"]);

    act(() => result.current.forget("apollo"));
    expect(result.current.recent).toEqual(["rumi"]);

    act(() => result.current.clear());
    expect(result.current.recent).toEqual([]);
  });

  it("survives a broken stored value", () => {
    localStorage.setItem("hikma:recent-searches", "{not json");
    const { result } = renderHook(() => useRecentSearches());
    expect(result.current.recent).toEqual([]);
  });
});
