export function usePollingStatus(isFetching: boolean, updatedAt: number): string {
  if (isFetching) return "SYNCING";
  if (!updatedAt) return "WAITING FOR FIRST SYNC";
  return `UPDATED ${new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(updatedAt)}`;
}
