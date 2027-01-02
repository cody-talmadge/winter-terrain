import { describe, expect, it } from "vitest";
import { bandForPixel as sample } from "./snowTileColor";

describe("legacy snow tile colors", () => {
  const bandForPixel = (pixel: number[]) => sample(pixel, true);
  it("matches color stops and intermediate shades to the depth bands", () => {
    const colors = [
      [159, 232, 243], [93, 193, 235], [68, 145, 228], [87, 103, 218],
      [132, 75, 203], [181, 57, 178], [208, 45, 130], [149, 31, 79]
    ];
    colors.forEach((color, index) => expect(bandForPixel([...color, 185])).toBe(index));
    expect(bandForPixel([126, 213, 239, 185])).toBe(0);
    expect(bandForPixel([179, 38, 105, 185])).toBe(6);
  });

  it("does not highlight transparent or unrelated colors", () => {
    expect(bandForPixel([159, 232, 243, 0])).toBeNull();
    expect(bandForPixel([0, 255, 0, 185])).toBeNull();
  });

  it("recognizes the capped color after canvas channel rounding", () => {
    expect(bandForPixel([149, 30, 79, 185])).toBe(7);
    expect(bandForPixel([149, 31, 79, 255])).toBe(7);
  });
});

describe("v9 snow tile colors", () => {
  it("distinguishes 24–36, 36–60 and the capped color", () => {
    expect(sample([190, 57, 101, 197])).toBe(5);
    expect(sample([204, 83, 56, 208])).toBe(6);
    expect(sample([216, 121, 44, 232])).toBe(6);
    expect(sample([217, 172, 88, 255])).toBe(7);
    expect(sample([0, 0, 0, 0])).toBeNull();
  });
});
