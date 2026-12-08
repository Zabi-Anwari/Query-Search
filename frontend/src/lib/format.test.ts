import { describe, expect, it } from "vitest";

import { filterText, percent, plural, rrfFraction, rrfPart, score } from "./format";

describe("RRF parts", () => {
  it("counts first place as 1/k, like Qdrant (ranks start at 0)", () => {
    expect(rrfPart(1, 60)).toBeCloseTo(1 / 60);
    expect(rrfPart(3, 60)).toBeCloseTo(1 / 62);
    expect(rrfFraction(1, 60)).toBe("1/60");
    expect(rrfFraction(2, 60)).toBe("1/61");
  });
});

describe("filterText", () => {
  const none = { category: null, year_from: null, year_to: null };

  it("is empty without filters", () => {
    expect(filterText(none)).toBe("");
  });

  it("describes a shelf and a year range", () => {
    expect(filterText({ ...none, category: "literature" })).toBe("in literature");
    expect(filterText({ ...none, year_from: 2020 })).toBe("from 2020");
    expect(filterText({ ...none, year_to: 2019 })).toBe("up to 2019");
    expect(filterText({ category: "science", year_from: 2015, year_to: 2024 })).toBe("in science, 2015–2024");
  });
});

describe("small formatters", () => {
  it("formats numbers for people", () => {
    expect(plural(1, "result")).toBe("1 result");
    expect(plural(3, "result")).toBe("3 results");
    expect(score(0.8888)).toBe("0.89");
    expect(score(null)).toBe("–");
    expect(percent(0.789)).toBe("79%");
  });
});
