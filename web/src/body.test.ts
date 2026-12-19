import { describe, expect, it } from "vitest";
import { cmToFeetInches, describeBalance, feetInchesToCm, formatWeightChange, kgToLb, lbToKg } from "./body";

describe("body helpers", () => {
  it("converts weight and height", () => {
    expect(lbToKg(180)).toBeCloseTo(81.65, 2);
    expect(kgToLb(lbToKg(150))).toBeCloseTo(150, 6);
    expect(feetInchesToCm(5, 10)).toBeCloseTo(177.8, 1);
    expect(cmToFeetInches(177.8)).toEqual({ feet: 5, inches: 10 });
    expect(cmToFeetInches(182.88)).toEqual({ feet: 6, inches: 0 });
  });

  it("describes a balance", () => {
    expect(describeBalance(-523.4, "deficit")).toBe("523 kcal deficit");
    expect(describeBalance(310, "surplus")).toBe("310 kcal surplus");
    expect(describeBalance(-40, "maintenance")).toBe("About even (−40 kcal)");
    expect(describeBalance(null, null)).toBe("");
  });

  it("formats weight change", () => {
    expect(formatWeightChange(-0.45, false)).toBe("−0.5 kg");
    expect(formatWeightChange(-0.45359237, true)).toBe("−1.0 lb");
    expect(formatWeightChange(0.2, true)).toBe("+0.4 lb");
  });
});
