# Calorie Count

Track calories and macros per day, plus the calories you burn working out.
One Django REST backend serves both the TypeScript web app in this repo and
the SwiftUI iOS app.

- **Backend:** Django 5.2 + Django REST Framework, SQLite, token auth (`caloriecount/`)
- **Web app:** React + TypeScript + Vite, mobile friendly (`web/`)
- **Food lookup:** [USDA FoodData Central](https://fdc.nal.usda.gov/), proxied through the backend so no API key ships in any client
- **Fitness:** workouts logged by hand (calories estimated from MET values) or imported from Strava, Fitbit / Google Health and Apple Health, a daily burn goal and daily steps

## Run it locally

Requirements: Python 3.11+ and Node 20+.

```bash
# 1. Backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                 # then edit it (see below)
python caloriecount/manage.py migrate
python caloriecount/manage.py runserver   # http://127.0.0.1:8000

# 2. Web app (second terminal)
cd web
npm install
npm run dev                          # http://localhost:5173, proxies /api to :8000
```

To serve everything from Django instead (one server, like production):

```bash
cd web && npm run build && cd ..
python caloriecount/manage.py runserver   # web app at http://127.0.0.1:8000
```

### Configuration (`.env`)

| Variable | Default | Notes |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | none | Required unless `DJANGO_DEBUG=true` |
| `DJANGO_DEBUG` | `false` | `true` for local development |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1]` | Comma separated |
| `USDA_API_KEY` | `DEMO_KEY` | Free key at https://fdc.nal.usda.gov/api-key-signup. `DEMO_KEY` is limited to about 30 requests an hour, which the search-as-you-type box uses up quickly, so set your own key |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173` in debug | Only needed for browsers on another origin. Native iOS needs none |
| `SQLITE_PATH` | `caloriecount/db.sqlite3` | |
| `DJANGO_TIME_ZONE` | `UTC` | Decides "today" when a request doesn't send a date |
| `PUBLIC_BASE_URL` | request host | Base of OAuth redirect URLs. `http://localhost:5173` with the Vite dev server |
| `FITNESS_RETURN_URL` | `/` | Where the browser lands after connecting a fitness app |
| `STRAVA_CLIENT_ID`, `STRAVA_CLIENT_SECRET` | empty | From https://www.strava.com/settings/api. Empty hides Strava's Connect button |
| `STRAVA_API_BASE` | `https://www.strava.com/api/v3` | Strava moves to `api-v3.strava.com` from 2027-01-04 |
| `GOOGLE_HEALTH_CLIENT_ID`, `GOOGLE_HEALTH_CLIENT_SECRET` | empty | Google Cloud OAuth client with the Google Health API enabled (Fitbit, Pixel Watch) |

### Tests

```bash
python caloriecount/manage.py test calorieapp   # backend (run with DJANGO_DEBUG=true or a .env)
cd web && npm test && npm run typecheck          # web
```

## API

Base path `/api/`. All bodies are JSON and all numbers are JSON numbers.
Every endpoint except register and login needs the header:

```
Authorization: Token <token>
```

Errors come back as `{"detail": "message"}` or, for validation errors,
`{"field": ["message", ...]}` with status 400. A missing or bad token gives 401.

### Auth

| Method | Path | Body | Response |
| --- | --- | --- | --- |
| POST | `/api/auth/register/` | `{username, password, email?}` | 201 `{token, user: {id, username, email}}` |
| POST | `/api/auth/login/` | `{username, password}` | 200 `{token, user}` (400 if wrong) |
| POST | `/api/auth/logout/` | none | 204, deletes the token |
| GET | `/api/auth/me/` | | `{id, username, email, daily_limit}` (body stats are at `/api/profile/`) |

Passwords must pass Django's validators (8+ characters, not all numbers, not common).

### Food log

A food entry:

```json
{
  "id": 1,
  "name": "Apples, raw, with skin",
  "calories": 130.0,
  "protein": 0.7,
  "carbs": 34.5,
  "fat": 0.4,
  "serving_qty": 2.0,
  "serving_unit": "1 cup, chopped",
  "fdc_id": 171705,
  "date": "2026-12-18",
  "created_at": "2026-12-18T04:05:46.297112Z"
}
```

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/foods/?date=YYYY-MM-DD` | The user's entries for that day (default today), oldest first |
| POST | `/api/foods/` | `name` is required. Macros default to 0, `serving_qty` to 1, `serving_unit` to `"serving"`, `date` to today, `fdc_id` to null. Negative numbers are rejected |
| GET/PATCH/PUT/DELETE | `/api/foods/{id}/` | 404 for other users' entries |

Clients should send `date` in the user's local time zone.

### Daily limit, summary and history

| Method | Path | Response |
| --- | --- | --- |
| GET | `/api/limit/` | `{daily_limit}` (new users start at 2000) |
| PUT | `/api/limit/` | body `{daily_limit}`, returns `{daily_limit}` |
| GET | `/api/summary/?date=YYYY-MM-DD` | a day summary (below) |
| GET | `/api/history/?days=30&end=YYYY-MM-DD` | list of day summaries for `days` days ending at `end` (default today), newest first, including days with nothing logged. `days` is 1 to 366 |

```json
{
  "date": "2026-12-18",
  "total_calories": 750.5,
  "total_protein": 35.0,
  "total_carbs": 60.0,
  "total_fat": 22.0,
  "entry_count": 2,
  "daily_limit": 1800,
  "remaining": 1049.5
}
```

`remaining` goes negative when the user is over their limit.

### Body stats and net calories

Net calories answer "am I in a deficit?". For each day:

```
burned = BMR × activity factor + workout calories + step calories
net    = food eaten − burned          (negative = deficit, positive = surplus)
```

- **BMR** (calories burned just by existing) uses Mifflin-St Jeor:
  `10 × kg + 6.25 × cm − 5 × age + 5` for men, `− 161` for women, and the
  midpoint `− 78` when sex isn't given.
- **Activity factor** covers normal daily movement and digestion: sedentary 1.2,
  light 1.375, moderate 1.55, active 1.725, very_active 1.9. Users who log
  workouts and steps should pick sedentary so activity isn't counted twice.
- **Workouts and steps** come from the fitness tables (`WorkoutEntry`,
  `DailySteps`) when they exist. Steps add `steps × kg × 0.5 / 1300` kcal
  (ACSM walking cost above resting). Steps implied by a logged run, walk or
  hike (`distance_km × 1300`) are taken off first so they aren't counted twice.
- Within ±100 kcal of even is `maintenance`. 7,700 kcal ≈ 1 kg of body fat.

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/profile/` | `{daily_limit, sex, birth_date, height_cm, weight_kg, activity_level, age, bmr, maintenance_calories, bmi, missing}`. The last five are computed. `missing` lists the fields still needed for BMR |
| PATCH | `/api/profile/` | Any of `daily_limit`, `sex` (`male`, `female`, `""`), `birth_date` (YYYY-MM-DD, age 13 to 120), `height_cm` (50 to 272), `weight_kg` (20 to 400), `activity_level`. Metric only; clients convert |
| GET | `/api/energy/?date=YYYY-MM-DD` | One day's balance (below) |
| GET | `/api/energy/history/?days=7&end=YYYY-MM-DD` | `{start, end, profile_complete, logged_days, total_net_calories, average_net_calories, balance, estimated_weight_change_kg, days: [day balance + logged]}`. Days with no food logged are listed but left out of the totals |

```json
{
  "date": "2026-12-18",
  "profile_complete": true,
  "missing": [],
  "food_calories": 1280.0,
  "bmr": 1797.5,
  "activity_level": "sedentary",
  "activity_factor": 1.2,
  "baseline_burn": 2157.0,
  "workout_calories": 0.0,
  "steps": 0,
  "step_calories": 0.0,
  "total_burn": 2157.0,
  "net_calories": -877.0,
  "balance": "deficit"
}
```

Until height, weight and birth date are set, `profile_complete` is false and
the burn, net and balance fields are null.

### Food lookup (USDA FoodData Central)

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/lookup/?query=apple&qty=100&unit=g` | Up to 10 matches, each scaled to `qty` × `unit`. `unit` is `g`, `oz`, `lb`, `kg`, `ml` or `serving` (label serving for branded foods, 100 g otherwise). Defaults `qty=100`, `unit=g` |
| GET | `/api/lookup/image/?gtin=00051500255162` | `{"image_url": "https://…" \| null}`: a product photo from [Open Food Facts](https://world.openfoodfacts.org) for a branded food's barcode (the `gtin` field of lookup results). USDA has no images; generic foods have no barcode, so the web app shows an emoji placeholder. Cached for a week |
| GET | `/api/lookup/{fdc_id}/?qty=1&unit=1 cup, chopped` | One food with its full list of household portions. `unit` can also be any portion `label` |

Each result:

```json
{
  "fdc_id": 171705,
  "name": "Apples, raw, with skin",
  "brand": "",
  "data_type": "SR Legacy",
  "calories": 130.0,
  "protein": 0.7,
  "carbs": 34.5,
  "fat": 0.4,
  "serving_qty": 2.0,
  "serving_unit": "1 cup, chopped",
  "grams": 250.0,
  "per_100g": {"calories": 52.0, "protein": 0.26, "carbs": 13.8, "fat": 0.17},
  "portions": [{"label": "1 cup, chopped", "grams": 125.0}, {"label": "1 medium", "grams": 182.0}]
}
```

Search results only include the label serving for branded foods. Call the
detail endpoint to get household measures (cup, tbsp, medium, …). To rescale
on the client without another request: `macro = per_100g[macro] * grams / 100`,
where `grams = qty × portion.grams` (or `qty × 28.3495` for oz, `qty` for g).

Upstream problems map to: 404 food not found, 503 USDA rate limit hit (set your
own `USDA_API_KEY`), 502 USDA unreachable. Responses are cached for a day.

### Fitness: workouts, goal, steps

A workout:

```json
{
  "id": 3,
  "activity": "running",
  "name": "Morning run",
  "duration_minutes": 32.0,
  "calories": 366.0,
  "distance_km": 5.2,
  "date": "2026-12-19",
  "started_at": null,
  "source": "manual",
  "external_id": "",
  "created_at": "2026-12-19T05:15:02Z"
}
```

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/activities/` | `[{id, label, met}]`. `activity` must be one of these ids |
| GET | `/api/workouts/?date=YYYY-MM-DD` | The day's workouts, manual and imported |
| POST | `/api/workouts/` | `activity`, `duration_minutes`, optional `name`, `distance_km`, `date`, `calories`. Without `calories` the server estimates `MET × weight kg × hours` (70 kg until body weight is set) |
| GET/PATCH/PUT/DELETE | `/api/workouts/{id}/` | Changing activity or minutes without `calories` re-estimates |
| GET | `/api/goals/` | `{daily_limit, fitness_goal}` (fitness goal starts at 500 kcal burned) |
| PATCH | `/api/goals/` | any of `{daily_limit, fitness_goal}` |
| GET | `/api/steps/?date=` | `{date, steps, by_source}`. A day's steps are the highest count any source reported |
| PUT | `/api/steps/?date=` | `{steps}` sets the manual count |

Day summaries (`/api/summary/`, `/api/history/`) also carry `total_burned`,
`workout_minutes`, `workout_count`, `fitness_goal`, `fitness_remaining`
(negative once the goal is passed) and `steps`. `remaining` is still food only.

### Fitness apps

| App | How it connects | What comes in |
| --- | --- | --- |
| Strava | OAuth in the browser, backend pulls `/athlete/activities` | Workouts with Strava's calories (from the detailed activity, or ride kilojoules), else estimated |
| Fitbit / Pixel Watch | OAuth with Google, [Google Health API](https://developers.google.com/health) `exercise` data points and `steps` daily roll-up | Workouts with calories and distance, daily steps |
| Apple Health | No web API exists. The iPhone app reads HealthKit and posts to `/api/workouts/import/` | Workouts and daily steps |
| Health Connect (Android) | Same import endpoint from an Android app | Workouts and daily steps |

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/integrations/` | `[{provider, name, kind: "oauth"\|"device", configured, connected, connected_at, last_synced_at}]` |
| POST | `/api/integrations/{provider}/connect/` | `{authorize_url}`. Send the browser there. 503 if the app's keys aren't in `.env` |
| GET | `/api/integrations/{provider}/callback/` | The app redirects here. Saves tokens, imports the last 30 days, then redirects to `FITNESS_RETURN_URL?connected={provider}` (or `?fitness_error=...`) |
| POST | `/api/integrations/{provider}/sync/` | `{days?: 1-90}` (default 30). Returns `{created, updated, step_days}` |
| DELETE | `/api/integrations/{provider}/` | Revokes access and deletes that app's imported workouts (`?keep_workouts=true` keeps them) |
| POST | `/api/workouts/import/` | `{source: "apple_health"\|"health_connect", workouts: [{external_id, activity, name?, date, started_at?, duration_minutes, calories?, distance_km?}], steps: [{date, steps}]}`. Upserts on `external_id` / `date`, so resending is safe. `activity` may be a HealthKit name such as `traditionalStrengthTraining` |

`provider` is `strava` or `google_health`. Re-syncing updates imported
workouts in place, so edits to an imported workout are overwritten on the next
sync. Tokens are stored in the database; treat the SQLite file as a secret.

Google Health API scopes are "restricted": for anyone other than test users
on your OAuth consent screen, Google requires an app verification and security
review. Strava apps start in single-player mode (only your own account) until
Strava approves more athletes.

## Data model

| Table | What it holds | Relations |
| --- | --- | --- |
| `auth_user` + `Profile` | The users table: account, daily limit, fitness goal, body stats | `user.profile`, `user.food_entries`, `user.workouts`, `user.daily_steps`, `user.daily_logs` |
| `FoodEntry` | One food eaten on a day | `entry.day` → `DailyLog`, back-populated as `log.food_entries` |
| `WorkoutEntry`, `DailySteps` | Workouts (manual or synced) and daily step counts per source | `workout.day` / `steps.day` → `DailyLog`, back-populated as `log.workouts` and `log.step_counts` |
| `DailyLog` | One row per user per day tying food and fitness together, with cached totals: food, BMR, burn, net, balance, and the weight used | `log.user`, `log.food_entries`, `log.workouts`, `log.step_counts` |

`DailyLog` totals refresh automatically when a linked row is saved or deleted,
and today's log refreshes when the profile changes. Past days keep the weight
the user had then. `python manage.py recalculate_logs` rebuilds them all.
The Django admin shows Users with their profile inline, and each daily log with
its foods, workouts and steps.

## Project layout

```
caloriecount/            Django project
  caloriecount/          settings, root urls
  calorieapp/            models, API views, USDA client, fitness apps (fitness.py, activities.py), tests
web/                     TypeScript web app (Vite + React)
requirements.txt
.env.example
```
