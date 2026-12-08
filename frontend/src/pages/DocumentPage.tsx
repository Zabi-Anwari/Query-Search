import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router";

import { ApiError } from "../api/client";
import { useDocument } from "../api/hooks";
import { Marked } from "../components/Marked";
import { capitalize, plural } from "../lib/format";
import { useDocumentTitle } from "../lib/hooks";
import { searchHref } from "../lib/searchState";

export function DocumentPage() {
  const { id = "" } = useParams();
  const [params] = useSearchParams();
  const q = params.get("q") ?? "";
  const docId = Number(id);
  const { data, error, isPending } = useDocument(docId, q);
  const navigate = useNavigate();
  const location = useLocation();
  useDocumentTitle(data?.title ?? "");

  // "Back" returns to the exact results page when we came from one
  const cameFromApp = location.key !== "default";
  const back = (
    <div className="mb-8">
      {cameFromApp ? (
        <button type="button" onClick={() => navigate(-1)} className="text-words underline underline-offset-4 hover:no-underline">
          Back
        </button>
      ) : (
        <Link to={q ? searchHref({ q }) : "/"} className="text-words underline underline-offset-4 hover:no-underline">
          {q ? `Search for “${q}”` : "Search the library"}
        </Link>
      )}
    </div>
  );

  if (!Number.isSafeInteger(docId) || docId <= 0 || (error instanceof ApiError && error.status === 404)) {
    return (
      <div>
        {back}
        <h1 className="text-3xl">This text is not in the library</h1>
        <p className="mt-3 max-w-prose text-graphite">
          {Number.isSafeInteger(docId) ? `No text has the number ${docId}.` : `“${id}” is not a text number.`} Search
          for what you need, or browse the shelves on the{" "}
          <Link to="/" className="text-words underline underline-offset-4 hover:no-underline">
            search page
          </Link>
          .
        </p>
      </div>
    );
  }

  if (error) {
    return (
      <div>
        {back}
        <p role="alert" className="text-danger">
          {error.message}
        </p>
      </div>
    );
  }

  if (isPending || !data) return <div>{back}<p className="text-graphite">Opening the text…</p></div>;

  const marks = data.highlight;
  const count = marks ? marks.text_spans.length + marks.title_spans.length : 0;

  return (
    <article className="swipe">
      {back}
      <header className="max-w-[40rem]">
        <p className="text-graphite">
          {capitalize(data.category)}, added <span className="figures">{data.year}</span>, {data.words} words
        </p>
        <h1 className="mt-2 text-[2.1rem] leading-tight sm:text-display">
          <Marked text={data.title} spans={marks?.title_spans ?? []} />
        </h1>
        {marks && (
          <p className="mt-4 text-[0.98rem] text-graphite">
            {marks.literal_match ? (
              <>
                {plural(count, "match", "matches")} for “{q}”: {marks.matched_terms.join(", ")}.
              </>
            ) : (
              <span className="text-meaning italic">
                None of the words in “{q}” appear here. This text was found by its meaning.
              </span>
            )}
          </p>
        )}
      </header>
      <div className="oldstyle mt-8 max-w-[38rem] font-serif text-[1.2rem] leading-[1.7]">
        <p>
          <Marked text={data.text} spans={marks?.text_spans ?? []} delayFrom={marks?.title_spans.length ?? 0} />
        </p>
      </div>
    </article>
  );
}
