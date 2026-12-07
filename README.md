# CompanyIQ

CompanyIQ is an AI-powered business intelligence workspace for turning uploaded CSV and Excel datasets into transparent analysis, data-quality findings, business insights, conversational analysis, and executive PDF reports.

The project is split into a Next.js App Router frontend and a standalone FastAPI backend. Deterministic Pandas/NumPy services calculate the evidence first; Gemini is used only for evidence-grounded interpretation and recommendations. API credentials remain on the backend.

## Features

- Safe CSV, XLSX, and legacy XLS upload with size, format, content, and dataset-dimension validation.
- Dataset metadata, preview, profiling, data-quality scoring, cleaning preview/apply, and cleaning history.
- Automated EDA with detected column roles, supported KPIs, distributions, trends, correlations, and limitations.
- Dynamic charts generated from the selected dataset's actual columns and values.
- Ranked business findings covering performance, risks, opportunities, trends, and anomalies.
- Gemini AI Insights and dataset-scoped conversational AI Analyst with persisted conversation history.
- Executive PDF reports with corporate styling, verified figures, dynamic charts, Gemini narrative, recommendations, page numbering, and data warnings.
- Responsive CompanyIQ dashboard pages for Overview, Data Sources, Data Quality, Analytics, AI Analyst, and Reports.

## Architecture

```text
next-app/                         Next.js App Router frontend
  src/app/                       Routes, including /reports and same-origin API proxy
  src/components/                Shared shell and feature pages
  src/lib/                       Typed frontend API helpers
backend/                          FastAPI service
  app/api/routes/                Versioned dataset, analytics, chat, and report APIs
  app/services/                  Ingestion, quality, EDA, charts, BI, Gemini, PDF services
  app/schemas/                   Strict Pydantic request and response models
  app/sample_data/               Safe sales, HR, and marketing demonstration CSVs
  tests/                         Backend and integration-oriented tests
storage/                          Local runtime data; ignored by Git
```

The frontend runs on port 3000 and proxies allowlisted operations to the backend on port 8000. Set the server-only `COMPANYIQ_BACKEND_URL` when the backend is not at `http://127.0.0.1:8000`.

## Requirements

- Node.js 20 or newer
- pnpm 10 or newer
- Python 3.10 or newer
- A Gemini API key only for Gemini Insights, AI Analyst answers, and executive report generation

## Local setup

Install frontend dependencies:

```bash
pnpm install --frozen-lockfile
```

Create and install the backend environment:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and set `GEMINI_API_KEY` for AI features. Never put the key in frontend environment variables or commit the `.env` file. Deterministic upload, quality, cleaning, EDA, chart, and business-insight endpoints continue to work without a Gemini key.

Start the backend:

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal, start the Next.js frontend:

```bash
pnpm dev:next
```

Open `http://localhost:3000`. The backend OpenAPI documentation is available at `http://127.0.0.1:8000/docs`.

## Example workflow

Upload one of the included safe sample datasets or your own CSV/XLSX/XLS file:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/datasets/upload \
  -F 'file=@backend/sample_data/sales_demo.csv;type=text/csv'
```

Use the returned `dataset_id` with the dataset preview, profile, quality, cleaning, analysis, charts, and business-insights endpoints:

```bash
curl http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/preview
curl http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/profile
curl http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/quality
curl http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/analysis
curl http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/charts
curl http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/business-insights
```

With `GEMINI_API_KEY` configured, use AI Insights, chat, and reports:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/ai-insights
curl -X POST http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/chat \
  -H 'Content-Type: application/json' \
  -d '{"question":"Summarize the strongest observed trends."}'
curl -X POST http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/reports \
  -H 'Content-Type: application/json' -d '{}'
```

List reports with `GET /api/v1/datasets/{dataset_id}/reports`, download them from `/reports/{report_id}/download`, and delete them with `DELETE /reports/{report_id}`. The Reports page provides the same operations in the frontend.

## Testing and verification

Run the complete backend suite:

```bash
cd backend
source .venv/bin/activate
pytest -q
```

Run frontend diagnostics and the production build:

```bash
cd ..
pnpm check
pnpm build:next
```

The backend tests cover upload validation, previews, profiling, quality, cleaning, EDA, charts, business insights, Gemini error handling, conversational persistence/isolation, and PDF report generation/download/deletion. The report tests use mocked Gemini output while exercising the actual ReportLab renderer and deterministic analytics services.

## Security and data handling

Uploaded filenames are display metadata only. Stored datasets and reports use generated opaque filenames, are kept under configured local storage roots, and are protected against path traversal. Uploads are bounded by configurable file, row, column, cell-count, and Excel expansion limits. Uploaded files are parsed as data; macros are not executed. Report and conversation APIs validate dataset ownership and opaque identifiers.

The repository ignores `.env`, SQLite runtime files, storage directories, Python caches, Node dependencies, and Next.js build output. Only `backend/.env.example` is committed as a configuration template. No API key is required for deterministic analytics, and no secrets are included in the sample datasets.

## GitHub preparation

This extracted handoff contains the complete working source tree but does not include a Git history or remote. To publish it manually:

```bash
git init
git add .
git commit -m "Complete CompanyIQ integration and executive reporting"
git branch -M main
git remote add origin https://github.com/<your-account>/<your-repository>.git
git push -u origin main
```

Review `git status --ignored` before committing and confirm that `.env`, `storage/`, `.venv/`, `node_modules/`, and `.next/` are excluded.

## Production deployment

Deploy the Next.js frontend to Vercel as usual, then deploy the FastAPI service separately. The repository includes `backend/Dockerfile` and `render.yaml` for a Render Web Service. In Render, create the service from this repository and set `CORS_ORIGINS` to `https://companyiq-next-app.vercel.app` (or the final frontend origin) and `GEMINI_API_KEY` as a secret. The Blueprint mounts `/app/storage` on a persistent disk so uploaded datasets, SQLite metadata, conversations, and generated reports survive service restarts.

After the backend is healthy at its Render URL, add the Vercel server-side environment variable `COMPANYIQ_BACKEND_URL=https://<backend-service>.onrender.com/` and redeploy the frontend. Verify `GET https://<backend-service>.onrender.com/api/v1/health`, then upload a CSV from Data Sources and confirm preview, Data Quality, Analytics, AI Analyst, and Reports against that uploaded dataset.

## Known limitations

Gemini-backed features require a valid backend Gemini key, enabled model access, and available quota. The Data Sources browser uploader now sends CSV/XLSX/XLS files through the same-origin Next.js proxy to FastAPI, and all analysis pages use the selected backend dataset rather than substituting sample metrics. Deterministic metrics are transparent heuristics and should be reviewed against business definitions before management decisions. A persistent backend disk or external database/object store is required for durable production data; the included Render disk is a practical starter deployment.
