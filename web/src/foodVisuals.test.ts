import { describe, expect, it } from "vitest";
import { foodEmoji, foodInitial } from "./foodVisuals";

describe("food placeholders", () => {
  it("matches common foods by name", () => {
    expect(foodEmoji("Bananas, raw")).toBe("🍌");
    expect(foodEmoji("Peanut Butter (Acme Foods)")).toBe("🥜");
    expect(foodEmoji("Chicken breast, roasted")).toBe("🍗");
  });

  it("falls back to an initial", () => {
    expect(foodEmoji("Quinoa")).toBeNull();
    expect(foodInitial("quinoa")).toBe("Q");
    expect(foodInitial("—")).toBe("?");
  });
});
