import { REGION_BOUNDS } from "./region";

export type PlaceResult = {
  id: string;
  gid: string;
  name: string;
  context: string;
  center?: [number, number];
};

type StadiaFeature = {
  properties?: { name?: string; label?: string; gid?: string; layer?: string; coarse_location?: string; locality?: string; region?: string; country?: string };
  geometry?: { type?: string; coordinates?: number[] };
};

export async function searchPlaces(query: string, focus: [number, number], signal?: AbortSignal): Promise<PlaceResult[]> {
  const params = new URLSearchParams({
    text: query,
    lang: "en",
    size: "6",
    layers: "poi,locality,neighbourhood,borough,county,region",
    "boundary.rect.min_lon": String(REGION_BOUNDS.west),
    "boundary.rect.min_lat": String(REGION_BOUNDS.south),
    "boundary.rect.max_lon": String(REGION_BOUNDS.east),
    "boundary.rect.max_lat": String(REGION_BOUNDS.north),
    "focus.point.lon": String(focus[0]),
    "focus.point.lat": String(focus[1])
  });
  const response = await fetch(`https://api.stadiamaps.com/geocoding/v2/autocomplete?${params}`, { signal });
  if (!response.ok) {
    const error = new Error(`Place search failed (${response.status})`);
    (error as Error & { status?: number }).status = response.status;
    throw error;
  }
  const body = await response.json() as { features?: StadiaFeature[] };
  return (body.features ?? []).flatMap((feature, index) => {
    const p = feature.properties ?? {};
    const name = p.name || p.label?.split(",")[0];
    if (!name || !p.gid) return [];
    const context = p.coarse_location || [p.locality, p.region, p.country].filter((value) => value && value !== name).join(", ");
    return [{ id: p.gid || `${name}-${index}`, gid: p.gid, name, context }];
  });
}

export async function getPlaceLocation(gid: string, signal?: AbortSignal): Promise<[number, number]> {
  const params = new URLSearchParams({ ids: gid, lang: "en" });
  const response = await fetch(`https://api.stadiamaps.com/geocoding/v2/place_details?${params}`, { signal });
  if (!response.ok) {
    const error = new Error(`Place lookup failed (${response.status})`);
    (error as Error & { status?: number }).status = response.status;
    throw error;
  }
  const body = await response.json() as { features?: StadiaFeature[] };
  const [lon, lat] = body.features?.[0]?.geometry?.coordinates ?? [];
  if (!Number.isFinite(lon) || !Number.isFinite(lat) || lon! < REGION_BOUNDS.west || lon! > REGION_BOUNDS.east || lat! < REGION_BOUNDS.south || lat! > REGION_BOUNDS.north) {
    throw new Error("The selected place is outside this region or has no map point.");
  }
  return [lon!, lat!];
}

export function isPlaceSearchLimit(error: unknown) {
  return typeof error === "object" && error !== null && "status" in error && (error as { status: number }).status === 429;
}

export function isPlaceSearchConfigurationError(error: unknown) {
  return typeof error === "object" && error !== null && "status" in error && (error as { status: number }).status === 403;
}
