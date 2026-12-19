import type {
  Activity,
  AuthResponse,
  BodyProfile,
  DayEnergy,
  DaySummary,
  EnergyHistory,
  FoodEntry,
  Goals,
  Integration,
  LookupResult,
  NewFoodEntry,
  NewWorkout,
  SyncResult,
  User,
  Workout,
} from "./types";

const TOKEN_KEY = "calorie-count-token";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

/** Turns a DRF error body ({detail} or {field: [msgs]}) into one readable line. */
export function errorMessage(body: unknown, fallback: string): string {
  if (!body || typeof body !== "object") return fallback;
  const record = body as Record<string, unknown>;
  if (typeof record.detail === "string") return record.detail;
  const parts = Object.entries(record).map(([field, value]) => {
    const text = Array.isArray(value) ? value.join(" ") : String(value);
    return field === "non_field_errors" ? text : `${field}: ${text}`;
  });
  return parts.join(" ") || fallback;
}

async function request<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Token ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const response = await fetch(`/api${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401) setToken(null);
    throw new ApiError(errorMessage(data, `Request failed (${response.status})`), response.status);
  }
  return data as T;
}

const qs = (params: Record<string, string | number | undefined>) => {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) if (value !== undefined) search.set(key, String(value));
  const text = search.toString();
  return text ? `?${text}` : "";
};

export const api = {
  register: (username: string, password: string, email = "") =>
    request<AuthResponse>("POST", "/auth/register/", { username, password, email }),
  login: (username: string, password: string) => request<AuthResponse>("POST", "/auth/login/", { username, password }),
  logout: () => request<void>("POST", "/auth/logout/"),
  me: () => request<User & Goals>("GET", "/auth/me/"),

  foods: (date: string) => request<FoodEntry[]>("GET", `/foods/${qs({ date })}`),
  addFood: (entry: Partial<NewFoodEntry> & { name: string }) => request<FoodEntry>("POST", "/foods/", entry),
  updateFood: (id: number, entry: Partial<NewFoodEntry>) => request<FoodEntry>("PATCH", `/foods/${id}/`, entry),
  deleteFood: (id: number) => request<void>("DELETE", `/foods/${id}/`),

  getLimit: () => request<{ daily_limit: number }>("GET", "/limit/"),
  setLimit: (daily_limit: number) => request<{ daily_limit: number }>("PUT", "/limit/", { daily_limit }),
  summary: (date: string) => request<DaySummary>("GET", `/summary/${qs({ date })}`),
  history: (days: number, end: string) => request<DaySummary[]>("GET", `/history/${qs({ days, end })}`),

  profile: () => request<BodyProfile>("GET", "/profile/"),
  updateProfile: (changes: Partial<BodyProfile>) => request<BodyProfile>("PATCH", "/profile/", changes),
  energy: (date: string) => request<DayEnergy>("GET", `/energy/${qs({ date })}`),
  energyHistory: (days: number, end: string) => request<EnergyHistory>("GET", `/energy/history/${qs({ days, end })}`),
  getGoals: () => request<Goals>("GET", "/goals/"),
  setGoals: (goals: Partial<Goals>) => request<Goals>("PATCH", "/goals/", goals),

  workouts: (date: string) => request<Workout[]>("GET", `/workouts/${qs({ date })}`),
  addWorkout: (workout: NewWorkout) => request<Workout>("POST", "/workouts/", workout),
  deleteWorkout: (id: number) => request<void>("DELETE", `/workouts/${id}/`),
  activities: () => request<Activity[]>("GET", "/activities/"),
  setSteps: (date: string, steps: number) =>
    request<{ date: string; steps: number }>("PUT", `/steps/${qs({ date })}`, { steps }),

  integrations: () => request<Integration[]>("GET", "/integrations/"),
  connectIntegration: (provider: string) =>
    request<{ authorize_url: string }>("POST", `/integrations/${provider}/connect/`),
  syncIntegration: (provider: string, days = 30) =>
    request<SyncResult>("POST", `/integrations/${provider}/sync/`, { days }),
  disconnectIntegration: (provider: string) => request<void>("DELETE", `/integrations/${provider}/`),

  lookup: (query: string, signal?: AbortSignal) =>
    request<LookupResult[]>("GET", `/lookup/${qs({ query, qty: 100, unit: "g" })}`, undefined, signal),
  /** Product photo for a branded food's barcode (from Open Food Facts), or null. */
  lookupImage: (gtin: string) => request<{ image_url: string | null }>("GET", `/lookup/image/${qs({ gtin })}`),
  lookupFood: (fdcId: number) => request<LookupResult>("GET", `/lookup/${fdcId}/${qs({ qty: 100, unit: "g" })}`),
};
