import type { Filters, Mode } from "../api/types";

export const MODE_INFO: Record<Mode, { label: string; hint: string; long: string }> = {
  hybrid: { label: "Hybrid", hint: "words and meaning", long: "Hybrid (BM25 + MiniLM, fused with RRF)" },
  bm25: { label: "Keyword", hint: "exact words", long: "Keyword (BM25)" },
  semantic: { label: "Semantic", hint: "meaning", long: "Semantic (all-MiniLM-L6-v2)" },
};

export function capitalize(word: string): string {
  return word ? word[0].toUpperCase() + word.slice(1) : word;
}

export function plural(n: number, one: string, many = `${one}s`): string {
  return `${n} ${n === 1 ? one : many}`;
}

export function score(value: number | null | undefined, digits = 2): string {
  return value === null || value === undefined ? "–" : value.toFixed(digits);
}

/** RRF contribution of a 1-based rank. Qdrant counts ranks from 0, so first place is 1/k. */
export function rrfPart(rank: number, k: number): number {
  return 1 / (k + rank - 1);
}

export function rrfFraction(rank: number, k: number): string {
  return `1/${k + rank - 1}`;
}

export function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

/** Filters as a short phrase, e.g. "in literature, 2020–2025". Empty when no filter is set. */
export function filterText(filters: Filters): string {
  const { category, year_from: from, year_to: to } = filters;
  const years = from != null && to != null ? `${from}–${to}` : from != null ? `from ${from}` : to != null ? `up to ${to}` : "";
  return [category ? `in ${category}` : "", years].filter(Boolean).join(", ");
}
