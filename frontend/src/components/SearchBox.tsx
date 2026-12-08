import type { FormEvent, RefObject } from "react";

interface SearchBoxProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (value: string) => void;
  inputRef: RefObject<HTMLInputElement | null>;
  label: string;
  placeholder?: string;
  size?: "large" | "compact";
  autoFocus?: boolean;
}

/** The search line. A real <form role="search">, so Enter submits natively (and safely for IME input). */
export function SearchBox({
  value,
  onChange,
  onSubmit,
  inputRef,
  label,
  placeholder = "Search by title, words, or what a text is about",
  size = "large",
  autoFocus = false,
}: SearchBoxProps) {
  const large = size === "large";

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSubmit(value);
  }

  return (
    <form role="search" onSubmit={submit} className="relative">
      <label htmlFor="q" className="sr-only">
        {label}
      </label>
      <input
        id="q"
        ref={inputRef}
        type="search"
        name="q"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={(event) => {
          // while an IME is composing, Escape cancels the composition: leave the box alone
          if (event.key === "Escape" && value && !event.nativeEvent.isComposing) {
            event.preventDefault();
            onChange("");
          }
        }}
        placeholder={placeholder}
        autoComplete="off"
        autoCorrect="off"
        spellCheck={false}
        enterKeyHint="search"
        maxLength={300}
        autoFocus={autoFocus}
        className={`query-line w-full font-serif text-ink ${
          large ? "py-2 pr-24 text-[1.6rem] sm:text-query" : "py-1.5 pr-20 text-xl"
        }`}
      />
      <div className="absolute inset-y-0 right-0 flex items-center gap-1">
        {value ? (
          <button
            type="button"
            onClick={() => {
              onChange("");
              inputRef.current?.focus();
            }}
            className="inline-flex size-9 items-center justify-center rounded-full text-graphite hover:bg-rule/60 hover:text-ink"
          >
            <svg viewBox="0 0 20 20" className="size-4" aria-hidden="true">
              <path d="M5 5l10 10M15 5L5 15" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
            </svg>
            <span className="sr-only">Clear the search</span>
          </button>
        ) : (
          <kbd
            aria-hidden="true"
            title="Press / to jump here"
            className="hidden rounded border border-rule px-1.5 font-sans text-xs text-graphite sm:inline-block"
          >
            /
          </kbd>
        )}
        <button
          type="submit"
          className="inline-flex size-10 items-center justify-center rounded-full text-words hover:bg-words/10"
        >
          <svg viewBox="0 0 20 20" className="size-5" aria-hidden="true">
            <circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" strokeWidth="1.8" />
            <path d="M12.7 12.7L17 17" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          </svg>
          <span className="sr-only">Search</span>
        </button>
      </div>
    </form>
  );
}
