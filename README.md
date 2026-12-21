# Cash2Cart

[![CI](https://github.com/Vidh0905/Cash2Cart/actions/workflows/ci.yml/badge.svg)](https://github.com/Vidh0905/Cash2Cart/actions/workflows/ci.yml)

**Forecast + reorder + cash runway for small Indian shops.**

Know when you will run out of stock, and out of cash. Upload your sales, stock and expenses, and get future sales, an order plan and a cash projection in plain language. Try what-if changes before you commit.

**Live demo:** https://cash2-cart.vercel.app (click "Try live demo", no signup)
**API health:** https://cash2cart-api.onrender.com

> Free hosting: the API sleeps when idle, so the first click on "Try live demo" can take up to a minute. After that it is fast.

**Honest numbers:** Holt-Winters beats a seasonal-naive baseline by about 8-9% (MASE 0.916 vs 1.001) on the public UCI Online Retail II dataset. That is UK wholesale data, not Indian retail data. Method and caveats: [docs/EVAL.md](docs/EVAL.md).

## Screenshots

### Landing Page
<img src="docs/images/landing.png" width="100%">

### Dashboard Overview
<img src="docs/images/overview.png" width="100%">

### Inventory Management
<img src="docs/images/inventory.png" width="100%">

### Demand Forecast
<img src="docs/images/forecast.png" width="100%">

### Cash Flow
<img src="docs/images/cashflow.png" width="100%">

## Why?

Small shops often reorder by gut feel. Overstock locks up cash, understock loses sales, and festival weeks make both worse. Cash2Cart answers three questions: what will sell, what should I order today, and will my cash last?

## How It Works

1. **Data Ingestion:** Upload business data through supported files and platform exports.
2. **Validation & Normalization:** Clean and standardize records into a consistent product-level dataset.
3. **Forecasting Engine:** Generate SKU-level demand forecasts with weekly-seasonal Holt-Winters (moving average for products with under 4 weeks of history).
4. **Decision Engine:** Convert forecasts into reorder quantities, order deadlines and cash-flow projections.
5. **Dashboard & Exports:** Display recommendations, insights and what-if scenarios through the dashboard and downloadable reports.

**Workflow:** Data Upload → Processing → Forecasting → Recommendations → Dashboard

## What it does

1. **Demand forecast per product** with a likely range. Weekly-seasonal Holt-Winters for every product with 4+ weeks of history (moving average below that), plus a festival lift (Diwali, Holi, Dussehra, Eid, Christmas) learned from each shop's own past sales.
2. **"What to do today" list**: which products to order, how many, and by when. Downloadable as a CSV for suppliers, or as a WhatsApp-ready message in English and Hindi.
3. **Cash runway** with what-if sliders: sales change, late supplier, late customers, supplier credit.
4. **Bring your own data**: Excel, CSV or text PDF, plus one combined file (sales, expenses and stock together), Tally XML, Flipkart, Amazon and Shopify exports (auto-detected). Large imports run as background jobs with progress.
5. **Insights**: best sellers, growing and falling products, money stuck in slow stock, low-profit products, best weekday, expenses.

<details>
<summary>More details</summary>

- Plain-language upload report (what was read, what was skipped, and why)
- Model scores are intentionally not shown in the app; they are measured offline (see Accuracy)
- Guest demo with automatic cleanup after 24 hours
- Category column on products (from your files, Tally stock groups, Shopify product types)
- Account export and audit log
- Auth: scrypt password hashes, httpOnly cookie JWT with token revocation (the token is not returned in the login response body), rate limits, per-tenant data isolation, password-reset API (the login link is hidden until SMTP is configured)
- Alembic migrations run automatically on startup, so old databases are upgraded in place

</details>

## Accuracy

Forecast quality is measured offline with rolling-origin cross-validation (4 folds x 14 days) against a seasonal-naive baseline on the public [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) dataset. Full method, results and caveats: [docs/EVAL.md](docs/EVAL.md).

| Online Retail II | Seasonal-naive (MASE) | Holt-Winters | ETS | App model (`auto`) | Fill rate vs 28-day-average policy |
|---|---|---|---|---|---|
| 150 SKUs | 1.001 | 0.916 | 0.907 | 0.916 | 89.1% vs 88.0% |
| 300 SKUs | 1.126 | 1.027 | 1.020 | 1.027 | 88.5% vs 87.4% |

- The app model is now plain Holt-Winters. It beats the seasonal-naive baseline by about 8-9% at both sizes (WAPE 95.6% vs 104.8% at 150 SKUs). An earlier version that routed slow products to Croston scored worse than plain Holt-Winters, so the routing was removed.
- Error is still high in absolute terms (WAPE about 96-98%): this data is noisy and lumpy, so the gain over the baseline is modest.
- 80% prediction ranges contain the actual demand about 91% of the time. That is conservative: safe for stock planning, but it means more safety stock than needed.
- In the reorder replay the fill rate is 1.1 points above a 28-day-average policy, with 8-18% more stock on hand. It does not reach the 95% service target. A separate `SAFETY_K` setting raises safety stock only: 1.0 gives 90.8% fill rate at +31% stock (150 SKUs), so the default stays 0.85. The earlier Croston-routed version had a better fill-rate-for-stock trade-off in this replay (91.1% at +12% stock), so safety-stock calibration is the next thing to improve.
- This is UK wholesale data, not Indian retail data, so these results do not prove accuracy for Indian shops. Festival adjustments are not measured by this evaluation.

Download the dataset from the UCI link above and place it at `backend/data/online_retail_II.xlsx`. To reproduce (Windows PowerShell: set the cap first with `$env:MAX_SKUS = "300"`):

```bash
cd backend
MAX_SKUS=300 python scripts/eval_real.py data/online_retail_II.xlsx --horizon 14 --folds 4 --policy
```

## Tech Stack

### Frontend
- Next.js 15 (App Router) + React 19 + TypeScript
- Tailwind CSS 3, next-themes (dark/light), lucide-react icons
- Recharts (charts), TanStack Table (data tables), Sonner (toasts)

### Backend
- Python 3.13 + FastAPI + Uvicorn
- Pydantic / pydantic-settings (validation, config)
- SQLAlchemy 2 + Alembic (ORM, migrations)
- JWT auth (PyJWT), rate limiting, GZip, structured JSON logging
- Built-in background job queue + scheduler (uploads, imports, cleanup)

### Data and ML
- pandas + NumPy (cleaning, ingestion)
- statsmodels (demand forecasting)
- Inventory, reorder and cash-flow engines, festival-aware forecast adjustments
- pdfplumber (PDF table reading), openpyxl (Excel)
- defusedxml (safe Tally XML parsing)
- Importers: Tally XML, Flipkart, Amazon, Shopify, combined single-file upload

### Database
- PostgreSQL (production, psycopg2)
- SQLite (local dev and tests)

### DevOps and Quality
- Docker + docker-compose
- GitHub Actions CI, Dependabot
- pytest, pytest-cov (80% coverage gate), Hypothesis, Ruff (lint + format), pip-audit
- Playwright browser smoke tests (landing page, demo login, dashboard, cash flow) run in CI
- reportlab (PDF report generation in tests)

## Run locally

Requires Python 3.13 and Node 20.

**Backend**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
uvicorn app.main:app --reload
```

**Web** (new terminal)

```bash
cd web
npm install
cp .env.example .env.local       # Windows: copy .env.example .env.local
npm run dev
```

Open http://localhost:3000 and click "Try live demo".

**Docker** (API + Postgres on :8000): `docker compose up --build`. The credentials in `docker-compose.yml` are for local development only.

## API

FastAPI. Interactive Swagger docs at `/docs` in local/dev only (disabled when `ENV=prod`). Login sets an httpOnly cookie. The JSON body has no token unless `EXPOSE_TOKEN=true` (off by default, used by the test suite).

| Area | Examples |
|---|---|
| Auth | `POST /api/signup`, `/api/login`, `/api/guest`, `GET /api/me` |
| Data | `POST /api/upload/{kind}`, `POST /api/demo`, `GET /api/status` |
| Imports | `POST /api/import/{tally\|flipkart\|amazon\|shopify\|auto}`, `POST /api/upload-combined`, `GET /api/jobs/{id}` |
| Analytics | `GET /api/dashboard`, `/api/sku/{sku}`, `/api/insights`, `PUT /api/festivals` |
| Health | `GET /health`, `/health/ready` |

## Design decisions

- **Holt-Winters, not a deep model.** Each shop has little history per product, so a simple, interpretable model is more reliable and easy to explain to a shopkeeper. Per-product routing to Croston was tried and removed because it measured worse (see Accuracy).
- **Festival lift is learned per shop.** A fixed "Diwali = +30%" would be wrong for most shops, so the lift is estimated from that shop's own past sales, and shops can switch festivals on or off.
- **DB-backed job queue, no Redis.** Imports and large uploads need background work, but a worker-thread queue backed by the database keeps hosting simple and jobs survive restarts. The trade-off is one API process (see Limitations).
- **Cookie-only login.** The token lives in an httpOnly cookie (not readable by JavaScript) and is not sent in the response body, so an XSS bug cannot copy it. Changing the password invalidates old tokens and reset links.
- **Locale-safe holiday names.** The `holidays` package picks holiday names from the system locale, which silently dropped Eid from the forecast on one machine. The language is now pinned to `en_IN`, and a test checks that every festival resolves.
- **Migrations on startup.** Alembic runs automatically so a deploy never leaves the schema behind the code, and a test fails if models and migrations drift apart.

## Database migrations

Migrations run on startup (`AUTO_MIGRATE=true`). Manually: `make migrate` (or `cd backend && alembic upgrade head`).
Changing a model? Add a migration with `make revision m="add something"`, edit it, and keep `app/db.py` in sync.

## Background jobs

`app/jobs.py` is a small DB-backed queue with worker threads. Add a handler with `@jobs.handler("kind")` and a timer with `@jobs.schedule("name", every=seconds)`, then register them in `app/tasks.py`. Run only ONE API process (see Limitations).

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest -q --cov=app
```

Browser smoke tests (need the API on :8000 and the web app on :3000):

```bash
cd e2e
npm install
npx playwright install chromium
npx playwright test
```

## Deploy

1. **Database:** create a Neon Postgres project and copy the connection string.
2. **API (Render):** web service, root directory `backend`, runtime Docker. Environment: `ENV=prod`, `JWT_SECRET` (random, 64 chars), `DATABASE_URL`, `APP_URL` (the exact web URL, https, no trailing slash), `TRUST_PROXY=true`, `PROXY_HOPS=2` (Vercel rewrite -> Render; otherwise all visitors share one rate-limit bucket). Add `SMTP_*` and re-add the "Forgot password?" link in `web/components/auth-form.tsx` if you want password-reset emails.
3. **Web (Vercel):** root directory `web`, environment `BACKEND_URL` (the Render URL). Set it **before** building, because rewrites are baked in at build time.
4. Update `APP_URL` on Render with the final Vercel URL and redeploy.
5. **Optional, free-tier cold start:** Render free sleeps after 15 minutes idle. A free cron service (for example cron-job.org) calling `GET /health` every 10 minutes keeps it awake. Use `/health`, not `/health/ready`, so the free Neon database can still sleep.

## Limitations

- Forecasting needs 1+ year of history for the festival effect; with less, there is no festival lift. No promotion inputs. Forecasts can run high for a few weeks right after a festival, because the model is fitted on history that includes the festival spike.
- The cash view is a simple estimate: constant daily expenses, cost of goods paid as items sell, GST approximated as a rate on monthly profit margin, loan EMI as a flat monthly amount. Until the owner enters a cash balance, the app asks for it instead of showing a runway; the demo uses a sample balance of Rs 10,00,000 and says so.
- Returns are netted against same-day sales of the same product. A return with no same-day sale is ignored.
- Scanned or photo PDFs are not supported (needs OCR).
- Only the top 150 products by sales are used by default (`MAX_SKUS`).
- Products come from file uploads; there is no in-app product editor yet.
- Rate limiter and cache are in-process, so run a single API worker. Behind a proxy, set `TRUST_PROXY=true` so clients are counted separately.
- Free hosting sleeps when idle, so the first request after a quiet period is slow.

## License

MIT. See [LICENSE](LICENSE).