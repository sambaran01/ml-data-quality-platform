// @vitest-environment jsdom
import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { usePermissions } from "./usePermissions";

describe("usePermissions", () => {
  it("allows operators to run gates and transition incidents", () => {
    for (const role of ["Admin", "Engineer"]) {
      const { result } = renderHook(() => usePermissions(role));
      expect(result.current.canRunGate).toBe(true);
      expect(result.current.canTransitionIncidents).toBe(true);
      expect(result.current.canManageContracts).toBe(role === "Admin");
    }
  });

  it("keeps viewer actions read only", () => {
    const { result } = renderHook(() => usePermissions("Viewer"));
    expect(result.current).toEqual({ canRunGate: false, canTransitionIncidents: false, canManageContracts: false });
  });
});
