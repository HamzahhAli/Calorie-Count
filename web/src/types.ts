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

export interface Suggestion extends Macros {
  fdc_id: number;
  name: string;
  brand: string | null;
  qty: number;
  unit: string;
  portions: string[];
  reason: string;
}

export interface SuggestionResponse {
  date: string;
  summary: string;
  suggestions: Suggestion[];
  total_calories: number;
  total_protein: number;
  total_carbs: number;
  total_fat: number;
  remaining_calories: number;
  remaining_after: number;
  model: string;
}
