import ranges from "../../../api/src/snow_melt_api/snow_palette.json";

const bands = ranges.map(({ min, colors }, index) => {
  const next = ranges[index + 1]?.min;
  return {
    label: min === 0 ? `<${next}` : next ? `${min}–${next}` : `${min}+`,
    color: colors.length === 1 ? colors[0] : "linear-gradient(to right, " + colors.join(", ") + ")"
  };
});

// Old publications can remain in browser and edge caches during rollout.
const legacyBands = [
  { label: "<1", color: "#9fe8f3" }, { label: "1–2", color: "#5dc1eb" },
  { label: "2–3", color: "#4491e4" }, { label: "3–6", color: "#5767da" },
  { label: "6–12", color: "#844bcb" }, { label: "12–24", color: "#b539b2" },
  { label: "24–60", color: "#d02d82" }, { label: "60+", color: "#951f4f" }
];

export function usesLegacyPalette(url: string | null) {
  return !!url && /\/tiles\/v[78]\//.test(url);
}

export function snowBands(url: string | null) {
  return usesLegacyPalette(url) ? legacyBands : bands;
}

const rgb = (hex: string) => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
export const legacyColors = legacyBands.map(band => rgb(band.color));

// Match the API's quarter-inch samples. Only the hovered pixel is inspected.
const samples = ranges.flatMap(({ min, colors }, band) => {
  const stops = colors.map(rgb);
  if (stops.length === 1) return [{ band, color: stops[0] }];
  const count = (ranges[band + 1].min - min) * 4;
  return Array.from({ length: count }, (_, i) => {
    const pos = i * (stops.length - 1) / count;
    const left = Math.floor(pos);
    const color = stops[left].map((v, c) => v + (pos - left) * (stops[left + 1][c] - v));
    return { band, color };
  });
});

export function nearestSnowBand(pixel: ArrayLike<number>): number | null {
  let best = Infinity;
  let result = null;
  for (const { band, color } of samples) {
    const distance = color.reduce((sum, v, i) => sum + (pixel[i] - v) ** 2, 0);
    if (distance < best) {
      best = distance;
      result = band;
    }
  }
  return best <= 3 ** 2 ? result : null;
}
