export interface User {
  id: number;
  username: string;
  email: string;
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface Macros {
  calories: number;
  protein: number;
  carbs: number;
  fat: number;
}

export interface FoodEntry extends Macros {
  id: number;
  name: string;
  serving_qty: number;
  serving_unit: string;
  fdc_id: number | null;
  date: string;
  created_at: string;
}

export type NewFoodEntry = Omit<FoodEntry, "id" | "created_at">;

export interface DaySummary {
  date: string;
  total_calories: number;
  total_protein: number;
  total_carbs: number;
  total_fat: number;
  entry_count: number;
  daily_limit: number;
  remaining: number;
  total_burned: number;
  workout_minutes: number;
  workout_count: number;
  fitness_goal: number;
  fitness_remaining: number;
  steps: number;
}

export interface Goals {
  daily_limit: number;
  fitness_goal: number;
}

export type WorkoutSource = "manual" | "strava" | "google_health" | "apple_health" | "health_connect";

export interface Workout {
  id: number;
  activity: string;
  name: string;
  duration_minutes: number;
  calories: number;
  distance_km: number | null;
  date: string;
  started_at: string | null;
  source: WorkoutSource;
  external_id: string;
  created_at: string;
}

export interface NewWorkout {
  activity: string;
  name?: string;
  duration_minutes: number;
  /** Leave out to have the server estimate it. */
  calories?: number;
  distance_km?: number | null;
  date: string;
}

export interface Activity {
  id: string;
  label: string;
  met: number;
}

export interface Integration {
  provider: WorkoutSource;
  name: string;
  kind: "oauth" | "device";
  configured: boolean;
  connected: boolean;
  connected_at: string | null;
  last_synced_at: string | null;
}

export interface SyncResult {
  created: number;
  updated: number;
  step_days: number;
}

export interface Portion {
  label: string;
  grams: number;
}

export interface LookupResult extends Macros {
  fdc_id: number;
  name: string;
  brand: string;
  data_type: string;
  serving_qty: number;
  serving_unit: string;
  grams: number;
  per_100g: Macros;
  portions: Portion[];
  /** Barcode of branded foods ("" for generic ones). */
  gtin: string;
}
