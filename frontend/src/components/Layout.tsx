import { NavLink, Outlet } from "react-router";

import { EngineStatus } from "./EngineStatus";
import { ThemeToggle } from "./ThemeToggle";

const NAV = [
  { to: "/", label: "Search", end: true },
  { to: "/compare", label: "Compare" },
  { to: "/evaluation", label: "Evaluation" },
  { to: "/how-it-works", label: "How it works" },
];

function Wordmark() {
  return (
    <NavLink to="/" className="group flex items-baseline gap-2.5 no-underline" aria-label="Hikma, home">
      <span className="font-serif text-[1.75rem] leading-none font-semibold tracking-tight text-ink">Hikma</span>
      <span lang="ar" dir="rtl" className="font-arabic text-xl leading-none text-words">
        حكمة
      </span>
    </NavLink>
  );
}

export function Layout() {
  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#content"
        className="sr-only z-50 rounded bg-ink px-3 py-2 text-paper focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        Skip to content
      </a>
      <header className="border-b border-rule">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-8 gap-y-2 px-5 py-4 sm:px-8">
          <Wordmark />
          <nav aria-label="Main" className="order-3 -mx-2 w-full sm:order-none sm:w-auto">
            <ul className="flex flex-wrap gap-x-1 text-[0.98rem]">
              {NAV.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) =>
                      `inline-block rounded px-2 py-1 no-underline ${
                        isActive
                          ? "font-medium text-ink underline decoration-words decoration-2 underline-offset-[0.4em]"
                          : "text-graphite hover:text-ink"
                      }`
                    }
                  >
                    {item.label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
          <div className="ml-auto">
            <ThemeToggle />
          </div>
        </div>
      </header>

      <EngineStatus />

      <main id="content" className="mx-auto w-full max-w-6xl flex-1 px-5 pt-8 pb-16 sm:px-8 sm:pt-12">
        <Outlet />
      </main>

      <footer className="border-t border-rule">
        <p className="mx-auto max-w-6xl px-5 py-6 text-sm text-graphite sm:px-8">
          Hikma searches 15 library texts with BM25 keyword search, all-MiniLM-L6-v2 embeddings in Qdrant, and
          Reciprocal Rank Fusion. Built for the IWS hybrid search task.
        </p>
      </footer>
    </div>
  );
}
