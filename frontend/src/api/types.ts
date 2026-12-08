// Types of the Hikma REST API, written from backend/api/schemas.py
// (also published at /api/openapi.json).

export type Mode = "hybrid" | "bm25" | "semantic";
export const MODES: Mode[] = ["hybrid", "bm25", "semantic"];

export interface Span {
  start: number;
  end: number; // exclusive
}

export interface Snippet {
  text: string;
  spans: Span[];
  starts_mid: boolean;
  ends_mid: boolean;
}

export interface Highlight {
  literal_match: boolean;
  matched_terms: string[];
  title_spans: Span[];
  snippets: Snippet[];
}

export interface Explain {
  bm25_rank: number | null;
  bm25_score: number | null;
  semantic_rank: number | null;
  semantic_score: number | null;
  rrf_manual: number | null;
}

export interface Hit {
  rank: number;
  score: number;
  id: number;
  title: string;
  category: string;
  year: number;
  highlight: Highlight;
  explain: Explain;
}

export interface WordFix {
  original: string;
  kind: "exact" | "prefix" | "real_word" | "typo" | "unknown" | "stopword" | string;
  replacements: string[];
  distance: number | null;
}

export interface Correction {
  suggestion: string | null;
  corrected_text: string;
  search_terms: string[];
  expansions: Record<string, string[]>;
  words: WordFix[];
}

export interface Filters {
  category: string | null;
  year_from: number | null;
  year_to: number | null;
}

export interface SearchResponse {
  query: string;
  mode: Mode;
  filters: Filters;
  total: number;
  page: number;
  page_size: number;
  pages: number;
  has_next: boolean;
  has_previous: boolean;
  no_good_match: boolean;
  message: string | null;
  took_ms: number;
  correction: Correction;
  hits: Hit[];
}

export interface CompareResponse {
  query: string;
  bm25: SearchResponse;
  semantic: SearchResponse;
  hybrid: SearchResponse;
}

export interface DocumentSummary {
  id: number;
  title: string;
  category: string;
  year: number;
  words: number;
}

export interface DocumentDetail extends DocumentSummary {
  text: string;
  highlight: {
    literal_match: boolean;
    matched_terms: string[];
    title_spans: Span[];
    text_spans: Span[];
  } | null;
}

export interface Facets {
  documents: number;
  categories: { name: string; count: number }[];
  year_min: number;
  year_max: number;
}

export interface Metric {
  queries: number;
  hit_at_3: number;
  mrr: number;
}

export interface MethodEval {
  top: number[];
  scores: number[];
  rank: number | null;
  hit_at_3: boolean;
  reciprocal_rank: number;
  no_good_match: boolean;
}

export interface QueryEval {
  id: string;
  group: string;
  query: string;
  purpose: string;
  expected: number[];
  predicted_winner: string;
  in_report: boolean;
  filters: Filters;
  winners: Mode[];
  prediction_ok: boolean | null;
  methods: Record<Mode, MethodEval>;
}

export interface Check {
  id: string;
  group: string;
  query: string;
  purpose: string;
  filters: Filters;
  passed: boolean;
  note: string;
}

export interface Evaluation {
  model: string;
  semantic_threshold: number;
  rrf_k: number;
  summary_all: Record<Mode, Metric>;
  summary_report: Record<Mode, Metric>;
  predictions_correct: number;
  predictions_total: number;
  queries: QueryEval[];
  checks: Check[];
  took_ms: number;
}

export interface Health {
  status: "starting" | "ready" | "error";
  detail: string | null;
  version: string;
  documents: number;
  build_seconds: number | null;
  engine: {
    model: string;
    qdrant: string;
    bm25_k1: number;
    bm25_b: number;
    rrf_k: number;
    semantic_threshold: number;
  };
}
