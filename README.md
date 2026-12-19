# Calorie Count

Track calories and macros per day. One Django REST backend serves both the
TypeScript web app in this repo and the SwiftUI iOS app.

- **Backend:** Django 5.2 + Django REST Framework, SQLite, token auth (`caloriecount/`)
- **Web app:** React + TypeScript + Vite, mobile friendly (`web/`)
- **Food lookup:** [USDA FoodData Central](https://fdc.nal.usda.gov/), proxied through the backend so no API key ships in any client
- **AI meal suggestions:** "What can I still eat?" asks Claude, through the separate `calorie-count-model` service, for foods that fit in today's remaining calories, with every pick's calories checked against the USDA lookup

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
| `USDA_API_KEY` | `DEMO_KEY` | Free key at https://fdc.nal.usda.gov/api-key-signup. `DEMO_KEY` is limited to about 30 requests an hour |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173` in debug | Only needed for browsers on another origin. Native iOS needs none |
| `SQLITE_PATH` | `caloriecount/db.sqlite3` | |
| `DJANGO_TIME_ZONE` | `UTC` | Decides "today" when a request doesn't send a date |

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
| GET | `/api/auth/me/` | | `{id, username, email, daily_limit}` |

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

### Food lookup (USDA FoodData Central)

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/lookup/?query=apple&qty=100&unit=g` | Up to 10 matches, each scaled to `qty` × `unit`. `unit` is `g`, `oz`, `lb`, `kg`, `ml` or `serving` (label serving for branded foods, 100 g otherwise). Defaults `qty=100`, `unit=g` |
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

### AI meal suggestions

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/api/suggestions/` | Body `{"date": "2026-12-19", "preferences": "vegetarian", "meal": "dinner"}`, all optional (date defaults to today). Returns foods that fit in that day's remaining calories |

The backend sends the day's limit, what was eaten and the remaining calories to the
`calorie-count-model` service (`MODEL_SERVICE_URL`, shared secret `MODEL_SERVICE_KEY`). There,
Claude looks foods up through this server's `/api/lookup/` with the user's own token, and the
service re-looks up every pick at its portion and rejects the list until the total fits. This
server also refuses an answer whose total is over the remaining calories. Limited to
`SUGGESTIONS_RATE` (default `30/hour`) per user, since each call is a paid Claude API request.

```json
{
  "date": "2026-12-19",
  "summary": "A warm, protein-heavy dinner that leaves about 150 kcal spare.",
  "suggestions": [
    {"fdc_id": 123, "name": "Lentil soup", "brand": null, "qty": 300, "unit": "g",
     "calories": 270, "protein": 18, "carbs": 40, "fat": 3, "portions": [],
     "reason": "Warm, filling and high in protein."}
  ],
  "total_calories": 370, "total_protein": 35, "total_carbs": 46, "total_fat": 3.7,
  "remaining_calories": 520, "remaining_after": 150, "model": "claude-opus-5-5"
}
```

Errors: 503 when `MODEL_SERVICE_URL` isn't set or the model is busy, 504 when no fit was found
in time, 502 for other service failures, 429 when the rate limit is hit.

## Project layout

```
caloriecount/            Django project
  caloriecount/          settings, root urls
  calorieapp/            models, API views, USDA client, tests
web/                     TypeScript web app (Vite + React)
requirements.txt
.env.example
```
