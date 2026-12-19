import type { Macros, Portion } from "./types";

/** Units every food supports, in grams. Food-specific portions are added on top. */
export const BASE_UNITS: Portion[] = [
  { label: "g", grams: 1 },
  { label: "oz", grams: 28.3495 },
];

export function unitOptions(portions: Portion[]): Portion[] {
  return [...portions, ...BASE_UNITS];
}

export function gramsFor(qty: number, unit: string, portions: Portion[]): number {
  const match = unitOptions(portions).find((p) => p.label === unit);
  return qty * (match ? match.grams : 1);
}

const round1 = (value: number) => Math.round(value * 10) / 10;

/** Scales per-100 g macros to a portion. */
export function scaleMacros(per100g: Macros, grams: number): Macros {
  const factor = grams / 100;
  return {
    calories: Math.round(per100g.calories * factor),
    protein: round1(per100g.protein * factor),
    carbs: round1(per100g.carbs * factor),
    fat: round1(per100g.fat * factor),
  };
}

export function todayISO(now = new Date()): string {
  const offset = now.getTimezoneOffset() * 60_000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}

export function shiftDate(iso: string, days: number): string {
  const date = new Date(`${iso}T12:00:00`);
  date.setDate(date.getDate() + days);
  return todayISO(date);
}

export function formatDay(iso: string, today = todayISO()): string {
  if (iso === today) return "Today";
  if (iso === shiftDate(today, -1)) return "Yesterday";
  return new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
}

export interface GoalProgress {
  /** Share of the goal reached, as a whole percent (can exceed 100). */
  percent: number;
  /** Fill width for a bar, clamped to 0..100. */
  fill: number;
  /** Calories left to reach the goal; 0 once it is reached. */
  remaining: number;
  /** Calories past the goal; 0 until it is passed. */
  over: number;
}

/** Progress of a day's calories toward a goal (food eaten or exercise burned). */
export function goalProgress(value: number, goal: number): GoalProgress {
  const safeValue = Math.max(0, value || 0);
  if (!goal || goal <= 0) return { percent: 0, fill: 0, remaining: 0, over: Math.round(safeValue) };
  const percent = Math.round((safeValue / goal) * 100);
  return {
    percent,
    fill: Math.min(100, (safeValue / goal) * 100),
    remaining: Math.max(0, Math.round(goal - safeValue)),
    over: Math.max(0, Math.round(safeValue - goal)),
  };
}
