import { describe, expect, it } from "vitest";
import { errorMessage } from "./api";
import { gramsFor, scaleMacros, shiftDate, todayISO } from "./nutrition";

describe("nutrition helpers", () => {
  const portions = [{ label: "1 cup", grams: 125 }];

  it("converts units and portions to grams", () => {
    expect(gramsFor(2, "1 cup", portions)).toBe(250);
    expect(gramsFor(150, "g", portions)).toBe(150);
    expect(gramsFor(1, "oz", portions)).toBeCloseTo(28.35, 2);
  });

  it("scales per-100 g macros", () => {
    expect(scaleMacros({ calories: 52, protein: 0.26, carbs: 13.8, fat: 0.17 }, 250)).toEqual({
      calories: 130,
      protein: 0.7,
      carbs: 34.5,
      fat: 0.4,
    });
  });

  it("handles dates", () => {
    expect(shiftDate("2026-03-01", -1)).toBe("2026-02-28");
    expect(todayISO(new Date(2026, 0, 5, 23, 30))).toBe("2026-01-05");
  });

  it("formats DRF errors", () => {
    expect(errorMessage({ detail: "Nope" }, "x")).toBe("Nope");
    expect(errorMessage({ username: ["That username is taken."] }, "x")).toBe("username: That username is taken.");
    expect(errorMessage(null, "fallback")).toBe("fallback");
  });
});
