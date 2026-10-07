export function setSearchParam(source: URLSearchParams, key: string, value: string): URLSearchParams {
  const next = new URLSearchParams(source);
  if (value) next.set(key, value);
  else next.delete(key);
  return next;
}
