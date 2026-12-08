// Light/dark toggle with two states: "follow the system" and "the opposite of the
// system" (stored literally). The <meta name="color-scheme"> is the source of
// truth; index.css maps it to the `color-scheme` property, and the inline script
// in index.html applies the stored value before the first paint.

const KEY = "color-scheme";

type Scheme = "light" | "dark";

function meta(): HTMLMetaElement | null {
  return document.querySelector('meta[name="color-scheme"]');
}

function systemScheme(): Scheme {
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function storedScheme(): Scheme | null {
  try {
    const value = localStorage.getItem(KEY);
    return value === "light" || value === "dark" ? value : null;
  } catch {
    return null;
  }
}

export function renderedScheme(): Scheme {
  return storedScheme() ?? systemScheme();
}

function apply(stored: Scheme | null): void {
  const element = meta();
  if (element) element.content = stored ?? "light dark";
}

/** Switch to the opposite of what is on screen now. */
export function toggleScheme(): void {
  const target: Scheme = renderedScheme() === "dark" ? "light" : "dark";
  try {
    // Matching the system means the user is undoing their override: forget it,
    // so the site follows the system again. Only checked here, at storage time.
    if (target === systemScheme()) localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, target);
  } catch {
    // cannot persist: still switch for this page
  }
  apply(target === systemScheme() ? null : target);
}

/** Follow changes made in another tab. */
export function syncSchemeAcrossTabs(): () => void {
  const onStorage = (event: StorageEvent) => {
    if (event.key === KEY || event.key === null) apply(storedScheme());
  };
  window.addEventListener("storage", onStorage);
  return () => window.removeEventListener("storage", onStorage);
}
