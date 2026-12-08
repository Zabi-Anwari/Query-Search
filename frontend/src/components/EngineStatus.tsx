import { useHealth } from "../api/hooks";

/** A slim banner while the search index loads, or when the server cannot be used. */
export function EngineStatus() {
  // The health check retries until the server answers, so a failure shows up as a failure count, never as `error`.
  const { data, failureCount } = useHealth();

  let tone: "wait" | "error" | null = null;
  let text = "";
  if (failureCount > 0) {
    tone = "error";
    text = "Hikma can't reach its search server. Start the API (python -m api.dev in the backend folder) and this page will connect by itself.";
  } else if (data?.status === "starting") {
    tone = "wait";
    text = "Opening the library: loading the language model and building the index. This takes about 20 seconds after the server starts.";
  } else if (data?.status === "error") {
    tone = "error";
    text = data.detail ?? "The search index could not be built.";
  }

  return (
    <div role={tone === "error" ? "alert" : "status"} aria-live="polite">
      {tone && (
        <div className={tone === "error" ? "bg-danger/10 text-danger" : "bg-marker/35 text-ink"}>
          <p className="mx-auto flex max-w-6xl items-center gap-3 px-5 py-2.5 text-[0.95rem] sm:px-8">
            {tone === "wait" && (
              <span aria-hidden="true" className="size-2 shrink-0 rounded-full bg-words motion-safe:animate-pulse" />
            )}
            {text}
          </p>
        </div>
      )}
    </div>
  );
}
