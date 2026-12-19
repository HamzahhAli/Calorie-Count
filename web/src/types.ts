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
}

export type Sex = "male" | "female" | "";
export type ActivityLevel = "sedentary" | "light" | "moderate" | "active" | "very_active";

export interface BodyProfile {
  daily_limit: number;
  sex: Sex;
  birth_date: string | null;
  height_cm: number | null;
  weight_kg: number | null;
  activity_level: ActivityLevel;
  age: number | null;
  bmr: number | null;
  maintenance_calories: number | null;
  bmi: number | null;
  missing: string[];
}

export type Balance = "deficit" | "surplus" | "maintenance";

export interface DayEnergy {
  date: string;
  profile_complete: boolean;
  missing: string[];
  food_calories: number;
  bmr: number | null;
  activity_level: ActivityLevel;
  activity_factor: number;
  baseline_burn: number | null;
  workout_calories: number;
  steps: number;
  step_calories: number;
  total_burn: number | null;
  net_calories: number | null;
  balance: Balance | null;
  logged?: boolean;
}

export interface EnergyHistory {
  start: string;
  end: string;
  profile_complete: boolean;
  logged_days: number;
  total_net_calories: number | null;
  average_net_calories: number | null;
  balance: Balance | null;
  estimated_weight_change_kg: number | null;
  days: DayEnergy[];
}
