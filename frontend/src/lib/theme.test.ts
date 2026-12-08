import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { renderedScheme, syncSchemeAcrossTabs, toggleScheme } from "./theme";

function systemPrefers(scheme: "light" | "dark") {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: query === "(prefers-color-scheme: dark)" && scheme === "dark",
    media: query,
    addEventListener: () => {},
    removeEventListener: () => {},
  }));
}

const meta = () => document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]')!;

beforeEach(() => {
  document.head.innerHTML = '<meta name="color-scheme" content="light dark">';
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("theme toggle", () => {
  it("follows the system until the user picks", () => {
    systemPrefers("dark");
    expect(renderedScheme()).toBe("dark");
    systemPrefers("light");
    expect(renderedScheme()).toBe("light");
  });

  it("stores the opposite of the system and pins the page to it", () => {
    systemPrefers("light");
    toggleScheme();
    expect(localStorage.getItem("color-scheme")).toBe("dark");
    expect(meta().content).toBe("dark");
    expect(renderedScheme()).toBe("dark");
  });

  it("toggling back forgets the choice, so the site follows the system again", () => {
    systemPrefers("light");
    toggleScheme();
    toggleScheme();
    expect(localStorage.getItem("color-scheme")).toBeNull();
    expect(meta().content).toBe("light dark");
    expect(renderedScheme()).toBe("light");
  });

  it("applies a change made in another tab", () => {
    systemPrefers("light");
    const stop = syncSchemeAcrossTabs();
    localStorage.setItem("color-scheme", "dark");
    window.dispatchEvent(new StorageEvent("storage", { key: "color-scheme" }));
    expect(meta().content).toBe("dark");
    stop();
  });
});
