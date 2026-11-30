# Physionexs

Physiotherapy platform: patients find and book physios and follow their care plan; clinics run their practice from one console; platform staff administer everything.

| Folder | What | Stack | Deploys to |
|---|---|---|---|
| `backend/` | API | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Postgres (Neon) | Vercel → `api.physionexs.com` |
| `frontend/web/` | Website: patient web (`/app`), practice console (`/clinic`), Super Admin (`/admin`) | React 19, Vite, Tailwind 4, React Router, TanStack Query | Vercel → `physionexs.com` |
| `frontend/mobile/` | One iOS/Android app; screens switch by role (patient / physio & staff) | Expo SDK 57, Expo Router | EAS Build → App Store / Play Store |
| `frontend/shared/` | Design tokens + API types generated from the backend's OpenAPI schema | TypeScript | — |

`Physionexs standalone.html` is the clickable prototype (still branded with the old name, PhysioLekha). Logos live in `brand/`.

## Local development

### Backend

```sh
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt     # macOS/Linux: .venv/bin/pip
cp .env.example .env                                   # fill in DATABASE_URL, DATABASE_URL_DIRECT, JWT_SECRET
.venv/Scripts/alembic upgrade head
.venv/Scripts/python -m app.cli seed-settings
.venv/Scripts/python -m app.cli create-admin --name "Your Name" --email you@physionexs.com
.venv/Scripts/uvicorn app.main:app --reload --port 8000
```

- API docs: http://localhost:8000/docs (dev only).
- Without MSG91 keys, login OTPs are printed to the API log instead of being sent by SMS.
- Without Razorpay keys, checkout is simulated (orders start with `order_dev_`; the app asks you to confirm a fake payment). This is refused when `ENVIRONMENT=production`.
- Demo data: `python -m app.cli seed-demo` adds 3 verified physios in Pune with weekly hours (password `demo-physio-123`, emails `iap-demo-100X@demo.physionexs.com`); `python -m app.cli purge-demo` removes them.
- Exercise library: `python -m app.cli sync-exercises` makes the platform library exactly the master list in `backend/app/seed/exercises.py` (17 exercises: knee, shoulder, back, neck), published, each with its animation from `frontend/web/public/exercises/`. Other platform exercises are taken out of the library but stay in programs that already use them. Safe to run again after editing the list. The animations ship with the website, so deploy the web app too.
- Tests: `.venv/Scripts/python -m pytest` (unit). The end-to-end booking tests write to the configured database and clean up afterwards: `PNX_INTEGRATION=1 .venv/Scripts/python -m pytest` — point them at a Neon dev branch, not production.

### Web

```sh
cd frontend/web
npm install
npm run dev          # http://localhost:5173 — /api is proxied to localhost:8000
```

### Mobile

```sh
cd frontend/mobile
npm install
cp .env.example .env   # EXPO_PUBLIC_API_URL=http://<your-computer's-LAN-IP>:8000
npx expo start
```

Run the API with `--host 0.0.0.0` so a phone on the same Wi-Fi can reach it.

#### Android APK (install and test on a phone or emulator)

```sh
cd frontend/mobile
npm run apk            # → dist/Physionexs-<version>.apk, talking to the live API
adb install -r dist/Physionexs-1.0.0.apk
```

`API_URL=http://<LAN-IP>:8000 npm run apk` builds one that talks to a local backend instead. The build runs on this
machine (no EAS account needed), as in the Jaymont Maison app: `expo prebuild` regenerates `android/` from `app.json`
(it is never committed), then Gradle builds the release APK with the JavaScript bundled in, so no dev server is
needed to run it. It needs **JDK 17** on `JAVA_HOME` (Java 21+ fails) and the Android SDK on `ANDROID_HOME`; the
first build downloads missing SDK parts and takes 15–30 minutes. It's signed with the debug key unless
`PHYSIONEXS_UPLOAD_*` is set in `~/.gradle/gradle.properties` (see `plugins/withReleaseSigning.js`); a debug-signed
APK installs and runs fine but can't go on the Play Store. Bump `version` and `android.versionCode` in `app.json`
for each build you hand out, so it installs over the previous one.

"Continue with Google" in the app reuses the website's Google client: Google returns to
`<web>/auth/google/callback` (already registered), which hands the reply to `physionexs://google-auth`, and the app
finishes with PKCE. So it needs the current web and API deployed; `EXPO_PUBLIC_WEB_URL` picks the web host
(default `https://physionexs-web.vercel.app`).

### After changing API schemas

```sh
cd backend && .venv/Scripts/python scripts/export_openapi.py
cd ../frontend/web && npm run gen:api     # regenerates frontend/shared/api-types.ts for web + mobile
```

### Database migrations

```sh
cd backend
.venv/Scripts/alembic revision --autogenerate -m "describe change"   # review the generated file!
.venv/Scripts/alembic upgrade head
```

Migrations use `DATABASE_URL_DIRECT` (Neon host without `-pooler`); the app uses the pooled `DATABASE_URL`.

## Deploying to Vercel

**Live now** (Vercel team *Mitesh*, Hobby plan):

| Project | URL | Root directory |
|---|---|---|
| `physionexs-api` | https://physionexs-api.vercel.app | `backend` (functions in `sin1`) |
| `physionexs-web` | https://physionexs-web.vercel.app | `frontend/web` (`/api/*` → the API) |

Deploy from the repo root (the root `.vercelignore` keeps `.env`, `.venv` and `node_modules` out of uploads):

```sh
VERCEL_ORG_ID=team_Vih2RymeoDoFRbXTwluKU6iA VERCEL_PROJECT_ID=prj_bmJ7UY8G3ZgRaNJFDSbyXFCQmYgD npx vercel deploy --prod --yes   # API
VERCEL_ORG_ID=team_Vih2RymeoDoFRbXTwluKU6iA VERCEL_PROJECT_ID=prj_gqBYiozXtOoOfYCAMV7FG1Xrc5sr npx vercel deploy --prod --yes   # web
```

When `api.physionexs.com` is attached to the API project, change the `/api/:path*` destination in `frontend/web/vercel.json` back to it and redeploy the web project.

Create **two Vercel projects** from this repo:

1. **physionexs-api**: Root Directory `backend`. Framework preset: Other.
   - Environment variables: everything in `backend/.env.example`, with `ENVIRONMENT=production`.
   - Domain: `api.physionexs.com`.
2. **physionexs-web**: Root Directory `frontend/web`. Framework preset: Vite.
   - Domain: `physionexs.com` (+ `www`).
   - `vercel.json` proxies `/api/*` to `api.physionexs.com`, so the login cookie stays first-party.

Run migrations from your machine or CI before deploying backend changes; they are not run on deploy.

The API project pins its functions to Vercel's Singapore region (`sin1`, in `backend/vercel.json`) to sit next to the Neon database in ap-southeast-1 — keep them in the same region or every query pays a cross-region round trip.

### Scheduled jobs (Vercel Cron)

`backend/vercel.json` schedules two jobs; set `CRON_SECRET` in the API project and Vercel sends it automatically:

| Job | Schedule | Does |
|---|---|---|
| `/cron/hourly` | daily 08:00 IST on Hobby (hourly on Pro: `5 * * * *`) | expires unpaid booking holds; 24 h and 2 h appointment reminders |
| `/cron/daily` | 09:00 IST | marks lapsed PMS subscriptions overdue; reminders 3 days before due |

The Hobby plan runs cron jobs at most once a day — the hourly job needs Vercel Pro.

### Razorpay

1. Put `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` in the API project's environment variables (test keys first).
2. Razorpay Dashboard → Webhooks → add `https://api.physionexs.com/webhooks/razorpay` with events `payment.captured`, `order.paid`, `payment.failed`, and set the same secret as `RAZORPAY_WEBHOOK_SECRET`. The webhook confirms bookings even if the patient closes the app right after paying.
3. Booking money flow: the patient pays the full fee (minus Health Points) to the platform account. `payments.platform_fee_paise` and `payments.meta.payout_paise` record the split per clinic; automatic payouts to clinics (Razorpay Route) are a later step. Cancelled paid bookings are flagged with `meta.refund_required` for now — refund them from the Razorpay dashboard.

## Security notes

- Secrets live only in `.env` files (git-ignored) and Vercel environment variables. Never commit them.
- Physios who register a clinic and Super Admins sign in with a password plus an authenticator app (TOTP). Patients, and team members added by a clinic owner (staff or physiotherapists), sign in with a phone OTP.
- Every clinic-scoped endpoint must use `require_clinic_member()` (`backend/app/core/deps.py`) so clinics can never see each other's data.
- Sensitive actions are written to `audit_logs` (Super Admin → Audit log).
- In production, Super Admin pages refuse access until two-factor authentication is on (Super Admin → Security). Physios can turn it on from the practice console's Security page.
- The Super Admin records browser only offers audited, reversible actions (deactivate/activate users and clinics, change a clinic's fee, hide/restore reviews). Financial and clinical records are never edited or deleted from the UI.
- Clinic plans: **Monthly** (₹500) and **Yearly** (₹5,000) have no fee on app bookings; **Pay per booking** has no subscription and Physionexs keeps 3% of each app booking. Changing plan updates the clinic's booking fee.
- Practice-console sign-in has **Doctor-Admin** (mobile or email + password, 2FA when on) and **Staff** tabs. Staff can't self-register — the Doctor-Admin adds them under Staff management, and the Staff tab refuses numbers no clinic has added. Google sign-in is for patients only.
- Platform settings (rewards, support contacts, PMS pricing, platform fee) are edited in Super Admin → Settings and validated server-side; new clinics pick up the current pricing, fee and trial length at sign-up.
