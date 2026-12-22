export function getThumbnailUrl(path?: string | null, version?: string | number | null): string | null {
  if (!path?.startsWith("documents/")) return null;
  return version ? `${path}?v=${version}` : path;
}
