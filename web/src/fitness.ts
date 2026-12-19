import type { Activity, WorkoutSource } from "./types";

/** Same formula as the backend: kcal = MET x weight (kg) x hours. */
export function estimateCalories(activity: Activity | undefined, minutes: number, weightKg: number): number {
  if (!activity || !(minutes > 0)) return 0;
  return Math.round(activity.met * weightKg * (minutes / 60));
}

export const DEFAULT_WEIGHT_KG = 70;

export const SOURCE_LABELS: Record<WorkoutSource, string> = {
  manual: "Logged",
  strava: "Strava",
  google_health: "Fitbit",
  apple_health: "Apple Health",
  health_connect: "Health Connect",
};

export function formatMinutes(minutes: number): string {
  const total = Math.round(minutes);
  if (total < 60) return `${total} min`;
  const hours = Math.floor(total / 60);
  const rest = total % 60;
  return rest ? `${hours} h ${rest} min` : `${hours} h`;
}

/** Reads and removes the ?connected= / ?fitness_error= params the backend adds after a fitness app sign-in. */
export function takeOAuthResult(location: Location = window.location): { connected?: string; error?: string } | null {
  const params = new URLSearchParams(location.search);
  const connected = params.get("connected") ?? undefined;
  const error = params.get("fitness_error") ?? undefined;
  if (!connected && !error) return null;
  ["connected", "fitness_error", "provider"].forEach((key) => params.delete(key));
  const search = params.toString();
  window.history.replaceState(null, "", `${location.pathname}${search ? `?${search}` : ""}${location.hash}`);
  return { connected, error };
}
