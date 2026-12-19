import { describe, expect, it } from "vitest";
import { estimateCalories, formatMinutes } from "./fitness";

describe("estimateCalories", () => {
  it("uses MET x kg x hours", () => {
    expect(estimateCalories({ id: "running", label: "Running", met: 9.8 }, 30, 70)).toBe(343);
  });
  it("is 0 without an activity or minutes", () => {
    expect(estimateCalories(undefined, 30, 70)).toBe(0);
    expect(estimateCalories({ id: "x", label: "x", met: 5 }, 0, 70)).toBe(0);
  });
});

describe("formatMinutes", () => {
  it("formats minutes and hours", () => {
    expect(formatMinutes(45)).toBe("45 min");
    expect(formatMinutes(60)).toBe("1 h");
    expect(formatMinutes(95)).toBe("1 h 35 min");
  });
});
