import type { Mode } from "../api/types";

/** The ink swatch of a search method: green = words, blue = meaning, both = hybrid. */
export function InkDot({ mode, className = "" }: { mode: Mode; className?: string }) {
  const fill =
    mode === "bm25"
      ? "bg-words"
      : mode === "semantic"
        ? "bg-meaning"
        : "bg-[linear-gradient(90deg,var(--color-words)_50%,var(--color-meaning)_50%)]";
  return <span aria-hidden="true" className={`inline-block size-2.5 shrink-0 rounded-full ${fill} ${className}`} />;
}

/** A thin two-ink bar: how much each method contributed to a fused (RRF) score. */
export function FusionBar({ words, meaning, max }: { words: number; meaning: number; max: number }) {
  const w = Math.max(0, Math.min(1, words / max)) * 100;
  const m = Math.max(0, Math.min(1, meaning / max)) * 100;
  return (
    <span aria-hidden="true" className="flex h-1.5 w-full overflow-hidden rounded-full bg-rule">
      <span className="h-full bg-words" style={{ width: `${w}%` }} />
      <span className="h-full bg-meaning" style={{ width: `${m}%` }} />
    </span>
  );
}
