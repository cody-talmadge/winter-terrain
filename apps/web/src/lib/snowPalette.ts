const deepSnowGold = "#D9AC58";
const ranges = [
  { min: 0, label: "<1", colors: ["#B8CAFF"] },
  { min: 1, label: "1–3", colors: ["#769AFC"] },
  { min: 3, label: "3–6", colors: ["#416FF2", "#3047C5"] },
  { min: 6, label: "6–12", colors: ["#3047C5", "#6544A9"] },
  { min: 12, label: "12–24", colors: ["#6544A9", "#822DB8", "#99358D"] },
  { min: 24, label: "24–36", colors: ["#99358D", "#BE3965", "#CC5338"] },
  { min: 36, label: "36–60", colors: ["#CC5338", "#D8792C", deepSnowGold] },
  { min: 60, label: "60+", colors: [deepSnowGold] }
];

export const SNOW_DEPTH_BANDS = ranges.map(({ label, colors }) => ({
  label,
  color: colors.length === 1 ? colors[0] : "linear-gradient(to right, " + colors.join(", ") + ")"
}));

// Existing published tiles use this RGB ramp. Browser recoloring and point
// sampling both decode depth against these source colors and inch stops.
const SNOW_SOURCE_COLORS = [
  [159, 232, 243], [93, 193, 235], [68, 145, 228], [87, 103, 218],
  [132, 75, 203], [181, 57, 178], [208, 45, 130], [149, 31, 79]
];
const SNOW_SOURCE_DEPTHS = [0, 1, 2, 3, 6, 12, 24, 60];

export function sourceDepthForPixel(pixel: ArrayLike<number>): number | null {
  let bestDistance = Infinity;
  let bestDepth: number | null = null;
  for (let index = 0; index < SNOW_SOURCE_COLORS.length - 1; index++) {
    const a = SNOW_SOURCE_COLORS[index];
    const b = SNOW_SOURCE_COLORS[index + 1];
    const direction = b.map((value, channel) => value - a[channel]);
    const lengthSquared = direction.reduce((sum, value) => sum + value * value, 0);
    const t = Math.max(0, Math.min(1, direction.reduce(
      (sum, value, channel) => sum + (pixel[channel] - a[channel]) * value, 0
    ) / lengthSquared));
    const distance = direction.reduce((sum, value, channel) =>
      sum + (pixel[channel] - a[channel] - t * value) ** 2, 0);
    if (distance < bestDistance) {
      bestDistance = distance;
      bestDepth = SNOW_SOURCE_DEPTHS[index] + t * (SNOW_SOURCE_DEPTHS[index + 1] - SNOW_SOURCE_DEPTHS[index]);
    }
  }
  return bestDistance <= 20 ** 2 ? bestDepth : null;
}

export function bandForSnowDepth(depth: number): number {
  const next = ranges.findIndex(range => range.min > depth);
  return next === -1 ? ranges.length - 1 : Math.max(0, next - 1);
}

const stops = ranges.map(range => range.colors.map(hex =>
  [1, 3, 5].map(offset => parseInt(hex.slice(offset, offset + 2), 16))
));

export function recoloredSnowRgb(pixel: ArrayLike<number>): number[] | null {
  const depth = sourceDepthForPixel(pixel);
  if (depth === null) return null;
  const index = bandForSnowDepth(depth);
  const colors = stops[index];
  if (colors.length === 1) return colors[0];
  const min = ranges[index].min;
  const position = (depth - min) / (ranges[index + 1].min - min) * (colors.length - 1);
  const left = Math.floor(position);
  return colors[left].map((value, channel) =>
    Math.round(value + (position - left) * (colors[left + 1][channel] - value))
  );
}
