# Deploying STOCKSENTRY: API on Render, frontend on Vercel

The API and the web app are two services on two sites:

```
browser ──> https://<your-app>.vercel.app        (static React build, Vercel)
   │
   └── fetch + "Authorization: Bearer <token>" ──> https://<your-api>.onrender.com/api/...   (FastAPI, Render)
```

The API only accepts browser calls from the origins listed in `STOCKSENTRY_CORS_ORIGINS`, and every write needs a signed-in user.

## 1. API on Render (do this first)

1. In Render: **New → Web Service → Build and deploy from a Git repository**, and pick this repository and branch.
2. Settings:
   - **Runtime:** Docker
   - **Dockerfile path:** `FULL_CODE/deploy/Dockerfile`
   - **Docker build context:** `.` (the repository root)
   - **Health check path:** `/api/health`
   - **Plan:** Free works (the server uses about 180 MB of memory).
3. **Environment** (Render → your service → Environment). Never put these values in git.

   | Variable | Value |
   |---|---|
   | `STOCKSENTRY_ENV` | `production` |
   | `STOCKSENTRY_JWT_SECRET` | press **Generate** (or paste a random value of at least 32 characters) |
   | `STOCKSENTRY_ADMIN_EMAIL` | the first admin's email |
   | `STOCKSENTRY_ADMIN_PASSWORD` | a strong password of at least 12 characters |
   | `STOCKSENTRY_CORS_ORIGINS` | your Vercel URL, e.g. `https://stocksentry.vercel.app` (https, no trailing slash; comma-separate several) |
   | `STOCKSENTRY_PUBLIC_READ` | `true` for the judge demo (anyone can view lists and charts, nobody can change anything without signing in); `false` to require sign-in for everything |
   | `STOCKSENTRY_DEMO_CONTROLS` | `false` |
   | `STOCKSENTRY_DB_URL` | optional, see step 5 |

4. Deploy. The Docker build loads the R1 data into SQLite (about a minute), so the server starts in seconds. Check `https://<your-api>.onrender.com/api/health` returns `{"status":"ok"}`, and `/api/r1/stores/STR-0XRP/lists/2026-09-10` returns 20 items.
5. **Keeping data across restarts (do this for anything beyond a quick look).** A free Render service sleeps after about 15 minutes idle, and its disk is reset on every restart and deploy. The R1 data comes back automatically (it is in the image), and the admin account is re-created from the environment, but **shelf checks, stock entries and extra users are lost**. The server logs a warning at every start while it runs on SQLite in production. To keep them, create a PostgreSQL database and set `STOCKSENTRY_DB_URL` to its URL (`postgresql://...`):
   * Render Postgres (same dashboard; the free instance [expires after 30 days](https://render.com/changelog/free-postgresql-instances-now-expire-after-30-days-previously-90), enough for the event), or Neon / Supabase free tiers.
   * On first start the API creates the tables (Alembic migrations) and loads the R1 data with PostgreSQL `COPY`: about 1 minute and under 400 MB of memory, once. Later starts take seconds.
   * Schema changes ship as migrations in `FULL_CODE/backend/migrations/versions/` and are applied at start-up; they only add, never drop. Two instances starting together are serialised by a database lock.
6. A blueprint is in `FULL_CODE/deploy/render.yaml`. Render reads blueprints from the repository root, and the R1 rules allow only README.md, submission/, FULL_CODE/ and .gitignore there, so the step-by-step setup above is the supported route.

## 2. Frontend on Vercel

1. In Vercel: **Add New → Project**, import this repository.
2. **Root Directory:** `FULL_CODE/frontend`. Vercel detects Vite. `vercel.json` sets the build, the single-page-app routing and the security headers.
3. **Environment Variables:** `VITE_API_BASE` = `https://<your-api>.onrender.com` (no trailing slash, no `/api`). It is baked into the build, so redeploy after changing it. Never put a secret in a `VITE_` variable: it ends up in the browser.
4. Deploy, then copy the production URL back into Render's `STOCKSENTRY_CORS_ORIGINS` and let Render redeploy.
5. `vercel.json` allows API calls only to `https://*.onrender.com`. If you move the API to a custom domain, add it to `connect-src` there.

## 3. Check the security after deploying

```bash
API=https://<your-api>.onrender.com
curl -s $API/api/health                                         # {"status":"ok"}
curl -s -o /dev/null -w "%{http_code}\n" -X POST $API/api/demo/clear    # 401: writes need sign-in
curl -s -o /dev/null -w "%{http_code}\n" $API/docs                      # 404: API docs are off in production
curl -s -i -X OPTIONS $API/api/r1/shelf-checks -H "Origin: https://evil.example" \
     -H "Access-Control-Request-Method: POST" | head -1                 # 400: other sites are refused
curl -s -I $API/api/health | grep -i strict-transport                   # HSTS is on
```

## 4. Known limits

* The free Render service takes up to a minute to wake after it sleeps. Open it a minute before a demo.
* The current frontend has no sign-in screen yet. Until it has one, its write actions (alert updates, CSV import, settings) get "Sign in to do this." from the API. Reading works when `STOCKSENTRY_PUBLIC_READ=true`. The sign-in screen comes with the new frontend.
* Rate limits are kept in memory per server process, which is right for one Render instance. Several instances would need a shared store.
