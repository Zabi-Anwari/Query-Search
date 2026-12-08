import { useEffect } from "react";

import { syncSchemeAcrossTabs, toggleScheme } from "../lib/theme";

function Moon() {
  return (
    <svg viewBox="0 0 20 20" className="size-5" aria-hidden="true">
      <path d="M15.5 12.6A6.5 6.5 0 0 1 7.4 4.5a6.5 6.5 0 1 0 8.1 8.1Z" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
    </svg>
  );
}

function Sun() {
  return (
    <svg viewBox="0 0 20 20" className="size-5" aria-hidden="true">
      <circle cx="10" cy="10" r="3.4" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M10 2.5v2M10 15.5v2M2.5 10h2M15.5 10h2M4.7 4.7l1.4 1.4M13.9 13.9l1.4 1.4M4.7 15.3l1.4-1.4M13.9 6.1l1.4-1.4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

/** Shows the action for the scheme on screen; CSS picks the right half, so no state is needed. */
export function ThemeToggle() {
  useEffect(() => syncSchemeAcrossTabs(), []);
  return (
    <button
      type="button"
      onClick={toggleScheme}
      className="inline-flex size-10 items-center justify-center rounded-full text-graphite hover:bg-rule/60 hover:text-ink"
    >
      <span className="theme-when-light">
        <Moon />
        <span className="sr-only">Switch to dark theme</span>
      </span>
      <span className="theme-when-dark">
        <Sun />
        <span className="sr-only">Switch to light theme</span>
      </span>
    </button>
  );
}
