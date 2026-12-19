import type { Balance } from "./types";

export const KG_PER_LB = 0.45359237;
export const CM_PER_IN = 2.54;

export const lbToKg = (lb: number) => lb * KG_PER_LB;
export const kgToLb = (kg: number) => kg / KG_PER_LB;

export function feetInchesToCm(feet: number, inches: number): number {
  return (feet * 12 + inches) * CM_PER_IN;
}

export function cmToFeetInches(cm: number): { feet: number; inches: number } {
  const totalInches = Math.round(cm / CM_PER_IN);
  return { feet: Math.floor(totalInches / 12), inches: totalInches % 12 };
}

export const ACTIVITY_LABELS: Record<string, string> = {
  sedentary: "Sedentary: desk job, little exercise",
  light: "Lightly active: exercise 1 to 3 days a week",
  moderate: "Moderately active: 3 to 5 days a week",
  active: "Very active: 6 to 7 days a week",
  very_active: "Extra active: physical job or training twice a day",
};

/** One line describing a net calorie number, e.g. "520 kcal deficit". */
export function describeBalance(net: number | null, balance: Balance | null): string {
  if (net === null || balance === null) return "";
  const amount = Math.abs(Math.round(net));
  if (balance === "maintenance") return `About even (${net > 0 ? "+" : net < 0 ? "−" : ""}${amount} kcal)`;
  return `${amount} kcal ${balance}`;
}

/** Weight change implied by a calorie balance, in the user's unit. */
export function formatWeightChange(kg: number, imperial: boolean): string {
  const value = imperial ? kgToLb(kg) : kg;
  const unit = imperial ? "lb" : "kg";
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}${Math.abs(value).toFixed(1)} ${unit}`;
}

const UNITS_KEY = "calorie-count-units";
export const getImperial = () => localStorage.getItem(UNITS_KEY) === "imperial";
export const setImperial = (imperial: boolean) => localStorage.setItem(UNITS_KEY, imperial ? "imperial" : "metric");
