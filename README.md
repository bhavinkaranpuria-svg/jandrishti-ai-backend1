# JanDrishti AI – Backend

A runnable FastAPI backend for the JanDrishti AI grievance-intelligence prototype. It provides grievance ingestion, PII redaction, multilingual text similarity, recurring-pattern clusters, trend alerts, district aggregates, preventive recommendations, officer feedback, interventions and audit records.

> **Prototype / data notice:** The default demo dataset is synthetic. It does not come from CM Helpline 181 or any Madhya Pradesh government department. Root-cause outputs are evidence-based hypotheses and are not proof of causation. Officers must verify findings before acting.

## 1. Requirements

- Python 3.11 or newer
- PostgreSQL for shared/deployed environments (SQLite is used by default for local development)
- Optional: additional packages for transformer-based multilingual embeddings

## 2. Run locally (Windows PowerShell)

```powershell
cd jandrishti-backend
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

On first startup with `DEMO_MODE=true`, the API creates its tables and seeds 500 fictional grievance records, recurring pattern clusters and recommendations. Open:

- API: http://127.0.0.1:8000
- Swagger docs: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

## 3. Run locally (Linux/macOS)

```bash
cd jandrishti-backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

## 4. Optional multilingual sentence-transformer model

The default `EMBEDDING_BACKEND=tfidf` uses character n-gram TF-IDF. This is lightweight and useful for finding similar wording, including within Devanagari text, but it is **not a true cross-language semantic model**.

For better Hindi/English semantic matching, install the optional model dependencies:

```bash
pip install -r requirements-ml.txt
```

Then set in `.env`:

```env
EMBEDDING_BACKEND=sentence-transformers
EMBEDDING_MODEL_NAME=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
```

The model is downloaded on first use, so allow network access and sufficient memory. In production, pre-download/cache the model and test latency before enabling it.

## 5. PostgreSQL

Set `DATABASE_URL` in `.env` to a PostgreSQL connection string, for example:

```env
DATABASE_URL=postgresql+psycopg://postgres:password@localhost:5432/jandrishti
```

The SQLAlchemy database layer supports SQLite for local development and PostgreSQL for deployment.

## 6. Docker Compose

```bash
docker compose up --build
```

This starts the API and PostgreSQL. API docs will be available at http://localhost:8000/docs.

## 7. Useful API endpoints

| Purpose | Method | Endpoint |
|---|---|---|
| Health | GET | `/health` |
| Baseline text classification | POST | `/api/classify` |
| Dashboard KPIs/charts | GET | `/api/dashboard` |
| Grievance search/filter | GET | `/api/grievances` |
| Grievance detail | GET | `/api/grievances/{id}` |
| Similar grievances | GET | `/api/grievances/{id}/similar` |
| Root-cause clusters | GET | `/api/root-causes` |
| Root-cause evidence | GET | `/api/root-causes/{id}/evidence` |
| Cluster grievances | GET | `/api/root-causes/{id}/related-grievances` |
| Geographic analytics | GET | `/api/geographic-insights` |
| District analytics | GET | `/api/geographic-insights/{district}` |
| Trends | GET | `/api/trends` |
| Trend alerts | GET | `/api/trends/alerts` |
| Recommendations | GET | `/api/recommendations` |
| Recommendation decision | POST | `/api/recommendations/{id}/decision` |
| Interventions | GET/POST | `/api/interventions` |
| Update intervention | PATCH | `/api/interventions/{id}` |
| Officer feedback | GET/POST | `/api/officer-feedback` |
| Audit timeline | GET | `/api/audit` |
| Upload CSV | POST | `/api/admin/import-csv` |
| Import status | GET | `/api/admin/imports/{id}` |
| Export grievances | GET | `/api/reports/grievances.csv` |
| Report summary | GET | `/api/reports/summary` |

### Grievance filters

`GET /api/grievances?page=1&page_size=20&search=water&district=Indore&department=Public%20Health%20Engineering&repeat_only=true`

Other optional filters: `category`, `status`, `start_date`, `end_date`.

### Example recommendation decision

```json
{
  "decision": "Approved",
  "comments": "Demo approval after departmental review",
  "actor": "district-demo-officer"
}
```

This only updates the prototype workflow. It does not execute or authorize a real government intervention.

### Example officer feedback

```json
{
  "finding_type": "root_cause",
  "finding_id": 1,
  "decision": "Needs Review",
  "comments": "Please compare with infrastructure maintenance records."
}
```

### CSV upload

Required columns (header names may be `description`, `complaint description` or `grievance description`):

- Complaint description
- Department
- District

Optional columns include `grievance id`, `category`, `subcategory`, `received_at`, `status`, `reopened`, `repeat_indicator`, `block`, and `locality_code`.

In development/demo mode the import endpoint can be used without a key. In production, set `APP_ENV=production`, `DEMO_MODE=false` and configure `ADMIN_API_KEY`; send it as the `X-Admin-API-Key` request header.

## 8. Frontend connection (Vercel)

Set the frontend environment variable:

```env
NEXT_PUBLIC_API_BASE_URL=https://your-backend-host.example.com
```

Set backend CORS origins to include the deployed frontend origin:

```env
CORS_ORIGINS=http://localhost:3000,https://your-app.vercel.app
```

Use the API response's `data` property for wrapped endpoints. Paginated grievance endpoints return `data` plus `pagination`.

## 9. Important implementation notes

- PII redaction is pattern-based and cannot guarantee detection of every sensitive identifier. Review/redact data before production ingestion.
- Exact duplicate detection uses normalized data; near-duplicate detection uses TF-IDF character n-grams by default or optional multilingual sentence embeddings. Root-cause clusters surface repeated locality codes and resolution-quality indicators when supplied.
- Root-cause clusters in this MVP group records by department, category and district, then report repeat/reopen evidence, trend and frequent terms. The potential cause is a transparent category-level hypothesis. It is not a learned causal model.
- Trend alerts are descriptive volume-change signals. Small baselines can exaggerate percentage change; alerts include counts so officers can assess context.
- The `confidence_score` field is an illustrative heuristic evidence-strength score, not a calibrated probability.
- Production mutations and imports require the configured admin API key. Real deployment still needs proper officer authentication, role-based authorization, access controls and security review before connecting government records.
- SQLite is appropriate for local demo use; use PostgreSQL for shared or deployed use.

## 10. Run tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

## 11. Deployment

Deploy this directory to a Python-compatible service (Render, Railway, Fly.io, or an equivalent container host), not to Vercel's static frontend runtime. Configure `DATABASE_URL`, `CORS_ORIGINS`, `APP_ENV`, `DEMO_MODE` and `ADMIN_API_KEY` in the host's environment settings. Run Alembic migrations before starting the API when using PostgreSQL:

```bash
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 12. Deploy the backend on Render (recommended for this prototype)

1. Push the contents of this backend folder to a GitHub repository. If this backend is inside a larger monorepo, set Render's **Root Directory** to the backend folder name (for example, `jandrishti-backend`).
2. In Render, create a **New + → PostgreSQL** database. Choose a region and keep the backend web service in the same region. Copy the database's **Internal Database URL** from its Connect panel.
3. Create a **New + → Web Service**, connect the GitHub repository, and select the Python runtime.
4. Set **Build Command** to `pip install -r requirements.txt`.
5. Set **Start Command** to `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
6. Set **Health Check Path** to `/health`.
7. Add these environment variables in the Render service:

```env
APP_NAME=JanDrishti AI API
APP_ENV=production
DEMO_MODE=true
DATABASE_URL=<Render Internal Database URL>
CORS_ORIGINS=https://YOUR-VERCEL-DOMAIN.vercel.app
ADMIN_API_KEY=<a-long-random-secret>
MAX_UPLOAD_MB=10
SIMILARITY_THRESHOLD=0.78
EMBEDDING_BACKEND=tfidf
EMBEDDING_MODEL_NAME=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
```

This project normalizes Render's `postgres://` or `postgresql://` URL to the installed `psycopg` 3 SQLAlchemy driver automatically. Keep the database URL secret. `DEMO_MODE=true` seeds the synthetic demo dataset; `APP_ENV=production` still protects mutation/import endpoints with `ADMIN_API_KEY`.

After deploy, test `https://YOUR-RENDER-SERVICE.onrender.com/health` and open `/docs` to inspect the API. Use PostgreSQL for deployed data; SQLite files on ephemeral web-service storage are not durable.

**Free-tier warning:** Render's free web services spin down after 15 minutes without traffic and can take about a minute to wake. Render's free PostgreSQL database expires after 30 days. Use a persistent paid database plan (or another managed PostgreSQL provider) for data you need to keep. Check current provider pricing and limits before choosing a plan.

## 13. Connect the Vercel frontend

In the Vercel project, open **Settings → Environment Variables** and add:

```env
NEXT_PUBLIC_API_BASE_URL=https://YOUR-RENDER-SERVICE.onrender.com
```

Add the variable to Production (and Preview/Development if needed), save it, and redeploy. The frontend should call API paths such as `/api/dashboard`, `/api/grievances`, `/api/root-causes` and `/api/recommendations` against this base URL. Use the `data` property from wrapped responses; the grievance list also has a `pagination` property.

Never place `ADMIN_API_KEY` in a `NEXT_PUBLIC_` variable or browser code. For write operations protected by the admin key, use a Next.js server-side route handler as a proxy, or implement real officer authentication and role-based authorization first.
