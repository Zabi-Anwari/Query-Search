import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Marked } from "./Marked";

function marks(container: HTMLElement) {
  return [...container.querySelectorAll("mark.hl")].map((m) => m.textContent);
}

describe("Marked", () => {
  it("wraps each span in a highlighter mark and keeps the rest as text", () => {
    const text = "Photosynthesis turns light into sugar.";
    const { container } = render(
      <p>
        <Marked
          text={text}
          spans={[
            { start: 0, end: 14 },
            { start: 21, end: 26 },
          ]}
        />
      </p>,
    );
    expect(marks(container)).toEqual(["Photosynthesis", "light"]);
    expect(container.textContent).toBe(text);
  });

  it("staggers the sweep, continuing from an earlier snippet", () => {
    const { container } = render(
      <Marked
        text="one two"
        spans={[
          { start: 0, end: 3 },
          { start: 4, end: 7 },
        ]}
        delayFrom={2}
      />,
    );
    const delays = [...container.querySelectorAll<HTMLElement>("mark.hl")].map((m) =>
      m.style.getPropertyValue("--hl-delay"),
    );
    expect(delays).toEqual(["140", "210"]);
  });

  it("skips spans that overlap or run past the text", () => {
    const { container } = render(
      <Marked
        text="abcdef"
        spans={[
          { start: 0, end: 3 },
          { start: 2, end: 4 },
          { start: 4, end: 99 },
        ]}
      />,
    );
    expect(marks(container)).toEqual(["abc"]);
    expect(container.textContent).toBe("abcdef");
  });

  it("renders plain text when nothing matched", () => {
    const { container } = render(<Marked text="no marks here" spans={[]} />);
    expect(container.querySelector("mark")).toBeNull();
    expect(container.textContent).toBe("no marks here");
  });
});
