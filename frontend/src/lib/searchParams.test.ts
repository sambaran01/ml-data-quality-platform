import { describe, expect, it } from "vitest";
import { setSearchParam } from "./searchParams";

describe("shareable view filters", () => {
  it("preserves the selected column and run when a filter changes", () => {
    const current = new URLSearchParams("run=run-42&column=income");
    const next = setSearchParam(current, "decision", "BLOCK");
    expect(next.get("run")).toBe("run-42");
    expect(next.get("column")).toBe("income");
    expect(next.get("decision")).toBe("BLOCK");
  });

  it("removes cleared filters while retaining the rest of the URL state", () => {
    const current = new URLSearchParams("decision=WARN&q=customer&column=income");
    const next = setSearchParam(current, "q", "");
    expect(next.has("q")).toBe(false);
    expect(next.get("decision")).toBe("WARN");
    expect(next.get("column")).toBe("income");
  });
});
