import { afterEach, describe, expect, it, vi } from "vitest";
import { getPlaceLocation, searchPlaces } from "./placeSearch";

vi.mock("./region", () => ({ DEFAULT_REGION: "mt_hood", REGION_BOUNDS: { west: -122.45, south: 45.18, east: -121.25, north: 45.82 } }));

describe("searchPlaces", () => {
  afterEach(() => vi.unstubAllGlobals());
  it("constrains results to Mt Hood and biases requests to the live map center", async () => {
    const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ features: [
      { properties: { gid: "park", name: "Trillium Lake", coarse_location: "Oregon" } },
      { properties: { gid: "outside", name: "Outside" } }
    ] }) });
    vi.stubGlobal("fetch", fetcher);
    const results = await searchPlaces("Trillium", [-121.6, 45.4]);
    const url = new URL(fetcher.mock.calls[0]![0] as string);
    expect(url.pathname).toBe("/geocoding/v2/autocomplete");
    expect(url.searchParams.get("boundary.rect.min_lon")).toBe("-122.45");
    expect(url.searchParams.get("focus.point.lon")).toBe("-121.6");
    expect(url.searchParams.get("size")).toBe("6");
    expect(results).toEqual([
      { id: "park", gid: "park", name: "Trillium Lake", context: "Oregon" },
      { id: "outside", gid: "outside", name: "Outside", context: "" }
    ]);
  });
  it("passes cancellation through and reports provider status codes", async () => {
    const aborter = new AbortController();
    const fetcher = vi.fn().mockRejectedValue(new DOMException("aborted", "AbortError"));
    vi.stubGlobal("fetch", fetcher);
    await expect(searchPlaces("Hood", [-121.7, 45.3], aborter.signal)).rejects.toThrow("aborted");
    fetcher.mockResolvedValue({ ok: false, status: 429 });
    await expect(searchPlaces("Hood", [-121.7, 45.3])).rejects.toMatchObject({ status: 429 });
  });
  it("looks up selected v2 GIDs and rejects points outside the active region", async () => {
    const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ features: [
      { geometry: { coordinates: [-121.74, 45.27] } }
    ] }) });
    vi.stubGlobal("fetch", fetcher);
    expect(await getPlaceLocation("openstreetmap:node/5")).toEqual([-121.74, 45.27]);
    const url = new URL(fetcher.mock.calls[0]![0] as string);
    expect(url.pathname).toBe("/geocoding/v2/place_details");
    expect(url.searchParams.get("ids")).toBe("openstreetmap:node/5");
    fetcher.mockResolvedValue({ ok: true, json: async () => ({ features: [{ geometry: { coordinates: [-123, 45.27] } }] }) });
    await expect(getPlaceLocation("outside")).rejects.toThrow("outside this region");
  });
});
