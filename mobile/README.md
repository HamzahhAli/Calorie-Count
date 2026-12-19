# Calorie Count for iOS

SwiftUI iPhone/iPad client for the Calorie Count Django REST API in this repo. It talks to the
same backend as the TypeScript web app, so accounts, food logs and limits are shared.

This lives in `mobile/` for now and is self-contained, so it can move to its own
`calorie-count-mobile-ui` repo later by copying the folder (and `.github/workflows/ios.yml`).

## Features

- Sign in / create account (DRF token auth, token stored in the Keychain)
- Daily log: calories ring against your limit, protein/carbs/fat totals, swipe to delete, tap to edit
- Goal lines for food (calories eaten vs. your limit) and fitness (workout calories vs. `fitness_goal`, shown when the backend sends `fitness_goal` and `total_burned`). Tap a line, or hover with a pointer on iPad, to see the percentage and kcal left or over
- Add food with USDA FoodData Central lookup (via the backend): pick a result and name, portion
  and macros autofill; change the amount or unit (g, oz, cup, tbsp, …) and macros recalculate
- History: 7/30-day chart against your limit
- Settings: daily limit, server address, sign out

## Requirements

- Xcode 16 or newer (the project uses Xcode 16 folder-synced groups), iOS 17+ deployment target
- The backend running locally: from the repo root, start Django on `127.0.0.1:8000`

## Run it

1. Start the backend (see the root README) on port 8000.
2. Open `mobile/CalorieCount.xcodeproj` in Xcode.
3. Pick an iPhone simulator and press Run. Debug builds point at `http://127.0.0.1:8000`.

On a physical iPhone, `127.0.0.1` is the phone itself. Run Django with
`python manage.py runserver 0.0.0.0:8000`, add your Mac's LAN IP to `ALLOWED_HOSTS`, and enter
`http://<your-mac-ip>:8000` under Settings → Server in the app.

Tests: `⌘U` in Xcode, or
`xcodebuild test -project CalorieCount.xcodeproj -scheme CalorieCount -destination 'platform=iOS Simulator,name=iPhone 16'`.

## Configuration

| File | What it sets |
| --- | --- |
| `Config/Shared.xcconfig` | Bundle id, Apple team id, version and build number |
| `Config/Debug.xcconfig` | `API_BASE_URL` for development (localhost) |
| `Config/Release.xcconfig` | `API_BASE_URL` for App Store builds (placeholder, must be HTTPS) |

## Shipping to TestFlight / App Store

1. Join the Apple Developer Program and create the app in App Store Connect with the bundle id
   from `Shared.xcconfig` (change it if `com.hamzahhali.caloriecount` is taken).
2. Put your team id in `DEVELOPMENT_TEAM` in `Shared.xcconfig`.
3. Deploy the backend over HTTPS and set `API_BASE_URL` in `Release.xcconfig`.
4. Add a 1024×1024 PNG to `CalorieCount/Assets.xcassets/AppIcon.appiconset` and reference it in
   its `Contents.json` (`"filename": "icon.png"`).
5. Bump `CURRENT_PROJECT_VERSION` for every upload, then either Product → Archive in Xcode, or:
   ```
   xcodebuild archive -project CalorieCount.xcodeproj -scheme CalorieCount -configuration Release \
     -destination 'generic/platform=iOS' -archivePath build/CalorieCount.xcarchive
   xcodebuild -exportArchive -archivePath build/CalorieCount.xcarchive \
     -exportOptionsPlist ExportOptions.plist -exportPath build/export
   ```
6. Since the app has accounts, App Review requires in-app account deletion; add a backend
   endpoint and a Settings button for it before submitting.

## API used

All JSON, snake_case keys, `Authorization: Token <key>`:

`POST /api/auth/register/`, `POST /api/auth/login/`, `POST /api/auth/logout/`, `GET /api/auth/me/`,
`GET|POST /api/foods/?date=YYYY-MM-DD`, `PATCH|DELETE /api/foods/{id}/`, `GET|PUT /api/limit/`,
`GET /api/summary/?date=`, `GET /api/history/?days=`, `GET /api/lookup/?query=&qty=&unit=`,
`GET /api/lookup/{fdc_id}/?qty=&unit=`.

## Layout

```
CalorieCount/        App sources (folder-synced: new files are picked up automatically)
  App/               Entry point and tab layout
  Models/            Codable API models and portion math
  Networking/        APIClient
  Stores/            Observable state: session, day log, food form
  Views/             SwiftUI screens
  Utilities/         Config, Keychain, date helpers
CalorieCountTests/   Unit tests (decoding, portion math, request building)
Config/              xcconfigs and Info.plist
```
