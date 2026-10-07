// @vitest-environment jsdom
import type { PropsWithChildren } from "react";
import { act, renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api, type Incident } from "../api/client";
import { useIncidentTransition } from "./useIncidentTransition";

const incident: Incident = {
  id: "incident-1", dataset_id: "dataset-1", contract_id: "contract-1",
  first_quality_run_id: "run-1", latest_quality_run_id: "run-1", check_name: "range",
  title: "Range check failed", description: "Observed outside bounds", severity: "HIGH",
  status: "OPEN", occurrence_count: 1, created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z", events: [],
};

afterEach(() => vi.restoreAllMocks());

describe("incident transition mutation", () => {
  it("shows the optimistic state and restores the saved state after failure", async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
    client.setQueryData(["incident", incident.id], incident);
    client.setQueryData(["incidents"], [incident]);
    let rejectTransition!: (error: Error) => void;
    vi.spyOn(api, "transitionIncident").mockImplementation(() => new Promise((_resolve, reject) => {
      rejectTransition = reject;
    }));
    const wrapper = ({ children }: PropsWithChildren) => <QueryClientProvider client={client}>{children}</QueryClientProvider>;
    const { result } = renderHook(() => useIncidentTransition(incident.id), { wrapper });

    act(() => result.current.mutate({ to_status: "ACKNOWLEDGED", reason: "review started" }));
    await waitFor(() => expect(client.getQueryData<Incident>(["incident", incident.id])?.status).toBe("ACKNOWLEDGED"));
    act(() => rejectTransition(new Error("network unavailable")));
    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(client.getQueryData<Incident>(["incident", incident.id])?.status).toBe("OPEN");
    expect(client.getQueryData<Incident[]>(["incidents"])?.[0].status).toBe("OPEN");
  });
});
