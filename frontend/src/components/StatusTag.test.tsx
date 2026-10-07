// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { decisionPattern, StatusTag } from "./StatusTag";

describe("decision status encoding", () => {
  it.each([
    ["PASS", "solid"],
    ["WARN", "hatched"],
    ["BLOCK", "outlined"],
  ] as const)("encodes %s with the %s pattern and text", (decision, pattern) => {
    render(<StatusTag decision={decision} />);
    const tag = screen.getByLabelText(`Decision: ${decision}`);
    expect(tag.classList.contains("status-tag")).toBe(true);
    expect(tag.classList.contains(pattern)).toBe(true);
    expect(decisionPattern(decision)).toBe(pattern);
  });
});
