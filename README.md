# Cash2Cart

[![CI](https://github.com/<your-username>/Cash2Cart/actions/workflows/ci.yml/badge.svg)](https://github.com/<your-username>/Cash2Cart/actions/workflows/ci.yml)

**Know when you will run out of stock, and out of cash.**

A forecasting and cash-flow tool for small Indian retailers. Upload your sales, stock and expenses, and get future sales, an order plan and a cash projection in plain language. Try what-if changes before you commit.

**Live demo:** https://<your-vercel-url> (click "Try live demo"; the first load can take ~50 seconds on free hosting)
**API docs:** https://<your-render-url>/docs

<!-- Add 3-4 screenshots or one short GIF here: docs/img/overview.png, forecast.png, inventory.png, cashflow.png -->

## What it does

1. **Demand forecast per product** with a likely range. Holt-Winters for regular sellers, Croston for slow movers, plus a festival lift (Diwali, Holi, Dussehra, Eid, Christmas) learned from each shop's own past sales.
2. **"What to do today" list**: which products to order, how many, and by when. Downloadable as a CSV for suppliers, or as a WhatsApp-ready message in English and Hindi.
3. **Cash runway** with what-if sliders: sales change, late supplier, late customers, supplier credit.
4. **Bring your own data**: Excel, CSV or text PDF, plus Tally XML, Flipkart, Amazon and Shopify exports (auto-detected). Large imports run as background jobs with progress.
5. **Insights**: best sellers, growing and falling products, money stuck in slow stock, low-profit products, best weekday, expenses.

<details>
<summary>More details</summary>

- Plain-language upload report (what was read, what was skipped, and why)
- Model scores are intentionally not shown in the app; they are measured offline (see Accuracy)
- Guest demo with automatic cleanup after 24 hours
- Category column on products (from your files, Tally stock groups, Shopify product types)
- Account export and audit log
- Auth: scrypt password hashes, httpOnly cookie JWT with token revocation, rate limits, password reset, per-tenant data isolation
- Alembic migrations run automatically on startup, so old databases are upgraded in place

</details>

## Accuracy

Forecast quality is measured offline with rolling-origin cross-validation (4 folds x 14 days) against a seasonal-naive baseline on the public [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) dataset. Full method, results and caveats: [docs/EVAL.md](docs/EVAL.md).

| Online Retail II | Seasonal-naive (MASE) | Holt-Winters | ETS | App model (`auto`) | Fill rate vs 28-day-average policy |
|---|---|---|---|---|---|
| 150 SKUs | 1.001 | 0.916 | 0.907 | 1.020 | 91.1% vs 88.0% |
| 300 SKUs | 1.126 | 1.027 | 1.020 | 1.140 | 90.5% vs 87.4% |

- Holt-Winters and ETS beat the seasonal-naive baseline by about 8-9% at both sizes.
- The app's automatic model selection (`auto`) is roughly level with the baseline at 150 SKUs and slightly behind at 300. Improving how lumpy products are routed is the next step.
- The higher fill rate comes with 6-12% more stock on hand, and it does not reach the 95% service target.
- This is UK wholesale data, not Indian retail data, so these results do not prove accuracy for Indian shops. Festival adjustments are not measured by this evaluation.

To reproduce (Windows PowerShell: set the cap first with `$env:MAX_SKUS = "300"`):

```bash
cd backend
MAX_SKUS=300 python scripts/eval_real.py data/online_retail_II.xlsx --horizon 14 --folds 4 --policy
```

## Tech stack

- **Backend:** FastAPI, SQLAlchemy 2 (SQLite / Postgres), Alembic, pandas, statsmodels
- **Frontend:** Next.js 14, Tailwind, Recharts, TanStack Table
- **Ops:** Docker, GitHub Actions (ruff, pytest with coverage, pip-audit, build), Dependabot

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

FastAPI with interactive docs at `/docs` (Swagger UI) and `/redoc`.

| Area | Examples |
|---|---|
| Auth | `POST /api/signup`, `/api/login`, `/api/guest`, `GET /api/me` |
| Data | `POST /api/upload/{kind}`, `POST /api/demo`, `GET /api/status` |
| Imports | `POST /api/import/{tally\|flipkart\|amazon\|shopify\|auto}`, `GET /api/jobs/{id}` |
| Analytics | `GET /api/dashboard`, `/api/sku/{sku}`, `/api/insights`, `PUT /api/festivals` |
| Health | `GET /health`, `/health/ready` |

## Design decisions

- **Holt-Winters + Croston, not a deep model.** Each shop has little history per product, so simple, interpretable models are more reliable and easy to explain to a shopkeeper.
- **Festival lift is learned per shop.** A fixed "Diwali = +30%" would be wrong for most shops, so the lift is estimated from that shop's own past sales, and shops can switch festivals on or off.
- **DB-backed job queue, no Redis.** Imports and large uploads need background work, but a worker-thread queue backed by the database keeps hosting simple and jobs survive restarts. The trade-off is one API process (see Limitations).
- **Cookie JWT with revocation.** The token lives in an httpOnly cookie (not readable by JavaScript), and changing the password invalidates old tokens and reset links.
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

## Deploy

1. **Database:** create a Neon Postgres project and copy the connection string.
2. **API (Render):** web service, root directory `backend`, runtime Docker. Environment: `ENV=prod`, `JWT_SECRET` (random, 64 chars), `DATABASE_URL`, `APP_URL` (the exact web URL, https, no trailing slash), `TRUST_PROXY=true`, `PROXY_HOPS=2` (Vercel rewrite -> Render; otherwise all visitors share one rate-limit bucket). Add `SMTP_*` only if you want password-reset emails.
3. **Web (Vercel):** root directory `web`, environment `BACKEND_URL` (the Render URL). Set it **before** building, because rewrites are baked in at build time.
4. Update `APP_URL` on Render with the final Vercel URL and redeploy.

## Limitations

- Forecasting needs 1+ year of history for the festival effect; with less, there is no festival lift. No promotion inputs. Forecasts can run high for a few weeks right after a festival, because the model is fitted on history that includes the festival spike.
- The cash view is a simple estimate: constant daily expenses, cost of goods paid as items sell, GST approximated as a rate on monthly profit margin, loan EMI as a flat monthly amount. If no cash balance is entered, it assumes a placeholder of Rs 10,00,000.
- Returns are netted against same-day sales of the same product. A return with no same-day sale is ignored.
- Scanned or photo PDFs are not supported (needs OCR).
- Products come from file uploads; there is no in-app product editor yet.
- Rate limiter and cache are in-process, so run a single API worker. Behind a proxy, set `TRUST_PROXY=true` so clients are counted separately.
- No automated frontend tests yet. See [docs/ROADMAP.md](docs/ROADMAP.md) for planned work.

## License

MIT. See [LICENSE](LICENSE).