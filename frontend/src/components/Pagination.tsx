import { Link } from "react-router";

import { PAGE_SIZES } from "../lib/searchState";

interface PaginationProps {
  page: number;
  pages: number;
  href: (page: number) => string;
}

export function Pagination({ page, pages, href }: PaginationProps) {
  if (pages <= 1) return null;
  const numbers = Array.from({ length: pages }, (_, i) => i + 1);
  const link = "inline-flex min-w-9 items-center justify-center rounded px-2 py-1 no-underline";
  // grey, not green, and not a link: readable (4.5:1) but clearly not something to press
  const inactive = `${link} text-graphite`;

  return (
    <nav aria-label="Result pages" className="flex flex-wrap items-center gap-2">
      {page > 1 ? (
        // from a page past the end (an old link), "Previous" goes to the last page
        <Link to={href(Math.min(page - 1, pages))} className={`${link} text-words hover:bg-words/10`}>
          Previous
        </Link>
      ) : (
        <span className={inactive} aria-hidden="true">
          Previous
        </span>
      )}
      <ul className="flex gap-1">
        {numbers.map((n) => (
          <li key={n}>
            <Link
              to={href(n)}
              aria-current={n === page ? "page" : undefined}
              className={`${link} figures ${n === page ? "bg-ink text-paper" : "hover:bg-rule/60"}`}
            >
              <span className="sr-only">Page </span>
              {n}
            </Link>
          </li>
        ))}
      </ul>
      {page < pages ? (
        <Link to={href(page + 1)} className={`${link} text-words hover:bg-words/10`}>
          Next
        </Link>
      ) : (
        <span className={inactive} aria-hidden="true">
          Next
        </span>
      )}
    </nav>
  );
}

/** How many results a page shows, as links (the choice is part of the URL). */
export function PageSizes({ value, href }: { value: number; href: (size: number) => string }) {
  return (
    <div className="flex items-center gap-2 text-[0.95rem]">
      <span id="page-size-label" className="text-graphite">
        Per page
      </span>
      <ul aria-labelledby="page-size-label" className="flex gap-1">
        {PAGE_SIZES.map((size) => (
          <li key={size}>
            <Link
              to={href(size)}
              aria-current={size === value ? "true" : undefined}
              className={`inline-flex min-w-9 items-center justify-center rounded px-2 py-1 no-underline figures ${
                size === value ? "bg-rule text-ink" : "text-words hover:bg-words/10"
              }`}
            >
              {size}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
