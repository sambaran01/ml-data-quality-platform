export interface Permissions {
  canRunGate: boolean;
  canTransitionIncidents: boolean;
  canManageContracts: boolean;
}

export function usePermissions(role: string | null | undefined): Permissions {
  const operator = role === "Admin" || role === "Engineer";
  return {
    canRunGate: operator,
    canTransitionIncidents: operator,
    canManageContracts: role === "Admin",
  };
}
