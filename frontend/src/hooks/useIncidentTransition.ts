import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { Incident } from "../api/client";
import { api } from "../api/client";

export type IncidentTransition = "ACKNOWLEDGED" | "RESOLVED" | "IGNORED";
type Variables = { to_status: IncidentTransition; reason?: string };
type Snapshot = { detail: Incident | undefined; lists: Array<[readonly unknown[], Incident[] | undefined]> };

export function useIncidentTransition(incidentId: string) {
  const queryClient = useQueryClient();
  return useMutation<Incident, Error, Variables, Snapshot>({
    mutationFn: ({ to_status, reason }) => api.transitionIncident(incidentId, to_status, reason),
    onMutate: async ({ to_status, reason }) => {
      await Promise.all([
        queryClient.cancelQueries({ queryKey: ["incident", incidentId] }),
        queryClient.cancelQueries({ queryKey: ["incidents"] }),
      ]);
      const detail = queryClient.getQueryData<Incident>(["incident", incidentId]);
      const lists = queryClient.getQueriesData<Incident[]>({ queryKey: ["incidents"] });
      const now = new Date().toISOString();
      const update = (item: Incident): Incident => ({
        ...item,
        status: to_status,
        updated_at: now,
        events: [...item.events, {
          id: `optimistic-${now}`,
          event_type: "STATUS_CHANGED",
          from_status: item.status,
          to_status,
          actor: "dashboard",
          reason: reason ?? null,
          created_at: now,
        }],
      });
      if (detail) queryClient.setQueryData(["incident", incidentId], update(detail));
      for (const [key, items] of lists) {
        if (items) queryClient.setQueryData(key, items.map((item) => item.id === incidentId ? update(item) : item));
      }
      return { detail, lists };
    },
    onError: (_error, _variables, snapshot) => {
      if (snapshot) {
        queryClient.setQueryData(["incident", incidentId], snapshot.detail);
        for (const [key, data] of snapshot.lists) queryClient.setQueryData(key, data);
      }
    },
    onSettled: () => Promise.all([
      queryClient.invalidateQueries({ queryKey: ["incident", incidentId] }),
      queryClient.invalidateQueries({ queryKey: ["incidents"] }),
    ]),
  });
}
