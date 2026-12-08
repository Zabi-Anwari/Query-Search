import type { CSSProperties, ReactNode } from "react";

import type { Span } from "../api/types";

interface MarkedProps {
  text: string;
  spans: Span[];
  /** index of the first mark, so marks in several snippets sweep in one after another */
  delayFrom?: number;
}

/** Text with highlighter marks at the given spans (spans are sorted and never overlap). */
export function Marked({ text, spans, delayFrom = 0 }: MarkedProps) {
  const parts: ReactNode[] = [];
  let last = 0;
  spans.forEach((span, i) => {
    if (span.start < last || span.end > text.length) return; // ignore anything malformed
    if (span.start > last) parts.push(text.slice(last, span.start));
    const style = { "--hl-delay": (delayFrom + i) * 70 } as CSSProperties;
    parts.push(
      <mark className="hl" style={style} key={`${span.start}-${span.end}`}>
        {text.slice(span.start, span.end)}
      </mark>,
    );
    last = span.end;
  });
  if (last < text.length) parts.push(text.slice(last));
  return <>{parts}</>;
}
