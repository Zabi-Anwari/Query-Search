import { Link } from "react-router";

import { useDocumentTitle } from "../lib/hooks";

export function NotFoundPage() {
  useDocumentTitle("Page not found");
  return (
    <div className="max-w-prose">
      <h1 className="text-3xl">This page is not in the library</h1>
      <p className="mt-3 text-graphite">The address may be mistyped, or the page has moved.</p>
      <p className="mt-6">
        <Link to="/" className="text-words underline underline-offset-4 hover:no-underline">
          Search the library
        </Link>
      </p>
    </div>
  );
}
