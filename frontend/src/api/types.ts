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
