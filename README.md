<div align="center">

# CompanyIQ

**AI-powered business intelligence workspace**
Turn raw CSV and Excel files into transparent analysis, data-quality findings, business insights, conversational answers, and executive PDF reports.

[Live Demo](https://companyiq-next-app.vercel.app) · [API Docs](https://companyiq.onrender.com/docs) · [Report a Bug](https://github.com/jayeshbaviskar345-ai/companyiq/issues)

![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=next.js)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Python-009688?logo=fastapi&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-NumPy-150458?logo=pandas&logoColor=white)
![Gemini](https://img.shields.io/badge/Google-Gemini-4285F4?logo=google&logoColor=white)

</div>

---

## Live Demo

**Try it now: [https://companyiq-next-app.vercel.app](https://companyiq-next-app.vercel.app)**

Backend API (Swagger docs): [https://companyiq.onrender.com/docs](https://companyiq.onrender.com/docs)

> The backend runs on a free tier and sleeps when idle. If data does not load, open the API docs link once, wait about a minute, then refresh the app.

---

## Table of Contents

- [Live Demo](#live-demo)
- [Screenshots](#screenshots)
- [Overview](#overview)
- [Key Features](#key-features)
- [How It Works](#how-it-works)
- [Tech Stack](#tech-stack)
- [Architecture](#architecture)
- [Live Deployment](#live-deployment)
- [Getting Started](#getting-started)
- [Environment Variables](#environment-variables)
- [API Quick Start](#api-quick-start)
- [Testing](#testing)
- [Deployment Guide](#deployment-guide)
- [Security and Data Handling](#security-and-data-handling)
- [Known Limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Author](#author)

---

## Overview

Business teams often have data but no time to clean it, analyse it, and explain it. **CompanyIQ** closes that gap. Upload a spreadsheet and the platform profiles the data, scores its quality, proposes safe cleaning steps, detects what the columns mean, calculates KPIs, draws charts from the real values, and writes an executive-ready report.

The design principle is **evidence first, AI second**:

1. Deterministic **Pandas/NumPy** services calculate every number.
2. **Gemini** is used only to interpret that verified evidence and suggest recommendations.
3. API credentials stay on the backend and are never exposed to the browser.

This keeps results transparent and auditable, and avoids invented figures.

## Screenshots

<table>
  <tr>
    <td align="center"><b>Overview Dashboard</b><br><img src="docs/screenshots/overview.png" alt="Overview dashboard" width="100%"></td>
    <td align="center"><b>Data Sources</b><br><img src="docs/screenshots/data-sources.png" alt="Data sources page" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><b>Data Quality</b><br><img src="docs/screenshots/data-quality.png" alt="Data quality page" width="100%"></td>
    <td align="center"><b>Analytics</b><br><img src="docs/screenshots/analytics.png" alt="Analytics page" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><b>AI Analyst</b><br><img src="docs/screenshots/ai-analyst.png" alt="AI Analyst chat" width="100%"></td>
    <td align="center"><b>Executive Reports</b><br><img src="docs/screenshots/reports.png" alt="Reports page" width="100%"></td>
  </tr>
</table>

---

## Key Features

| Area | What you get |
| --- | --- |
| **Safe uploads** | CSV, XLSX and legacy XLS with validation of size, format, content and dataset dimensions |
| **Profiling** | Dataset metadata, preview, column profiling and data-quality scoring |
| **Data cleaning** | Cleaning preview, apply step, and a full cleaning history |
| **Automated EDA** | Detected column roles, supported KPIs, distributions, trends, correlations and stated limitations |
| **Dynamic charts** | Charts generated from the selected dataset's actual columns and values |
| **Business findings** | Ranked insights covering performance, risks, opportunities, trends and anomalies |
| **AI Insights** | Gemini narrative grounded in the calculated evidence |
| **AI Analyst** | Dataset-scoped conversational analysis with persisted conversation history |
| **Executive PDF reports** | Corporate styling, verified figures, charts, Gemini narrative, recommendations, page numbers and data warnings |
| **Dashboard** | Responsive pages for Overview, Data Sources, Data Quality, Analytics, AI Insights, AI Analyst, Reports and Settings |

## How It Works

```
Upload file ──► Validate ──► Profile & score quality ──► Clean (preview → apply)
                                                              │
                                   ┌──────────────────────────┘
                                   ▼
                  Deterministic analytics (Pandas / NumPy)
              EDA · KPIs · charts · ranked business findings
                                   │
                                   ▼
                  Gemini interprets the verified evidence
              AI Insights · AI Analyst chat · executive PDF report
```

The deterministic endpoints work **without** a Gemini key. Only AI Insights, AI Analyst answers and report narrative need one.

## Tech Stack

**Frontend**
- Next.js 16 (App Router), React 19, TypeScript
- Tailwind CSS 4, shadcn/ui components, Lucide icons
- Recharts for data visualisation
- Same-origin API proxy route that forwards allow-listed calls to the backend

**Backend**
- FastAPI with versioned REST endpoints and automatic OpenAPI docs
- Pandas and NumPy for ingestion, quality, EDA and charts
- Pydantic for strict request and response schemas
- ReportLab for PDF generation
- Google Gemini for evidence-grounded interpretation
- SQLite for local runtime persistence
- pytest for the test suite

**Hosting**
- Frontend on Vercel, backend on Render

## Architecture

```
companyiq/
├── next-app/                      Next.js App Router frontend
│   └── src/
│       ├── app/                   Routes and the same-origin API proxy
│       ├── components/            Shared shell and feature pages
│       └── lib/                   Typed frontend API helpers
├── backend/                       FastAPI service
│   ├── app/
│   │   ├── api/routes/            Versioned dataset, analytics, chat and report APIs
│   │   ├── services/              Ingestion, quality, EDA, charts, BI, Gemini, PDF
│   │   ├── schemas/               Strict Pydantic models
│   │   └── sample_data/           Safe sales, HR and marketing demo CSVs
│   └── tests/                     Backend and integration-oriented tests
└── storage/                       Local runtime data (ignored by Git)
```

The frontend runs on port `3000` and proxies allow-listed operations to the backend on port `8000`. When the backend is elsewhere, set the server-only variable `COMPANYIQ_BACKEND_URL`.

## Live Deployment

| Component | URL |
| --- | --- |
| Frontend (Vercel) | https://companyiq-next-app.vercel.app |
| Backend API docs (Render) | https://companyiq.onrender.com/docs |

> **Note:** The backend runs on a free hosting tier and sleeps after inactivity. If the app looks empty or slow, open the API docs link once and wait about a minute for it to wake up, then refresh the app.

## Getting Started

### Prerequisites

- Node.js 20 or newer
- pnpm 10 or newer
- Python 3.10 or newer
- A Gemini API key (only needed for AI Insights, AI Analyst and report narrative)

### 1. Clone the repository

```bash
git clone https://github.com/jayeshbaviskar345-ai/companyiq.git
cd companyiq
```

### 2. Install frontend dependencies

```bash
pnpm install --frozen-lockfile
```

### 3. Set up the backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Open `backend/.env` and set `GEMINI_API_KEY`.

### 4. Run the backend

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Interactive API docs: http://127.0.0.1:8000/docs

### 5. Run the frontend

In a second terminal, from the repository root:

```bash
pnpm dev:next
```

Open http://localhost:3000.

## Environment Variables

| Variable | Where | Required | Purpose |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | Backend | For AI features only | Gemini access for insights, chat and reports |
| `COMPANYIQ_BACKEND_URL` | Frontend (server-only) | When the backend is not at `http://127.0.0.1:8000` | Base URL the Next.js proxy forwards to |

Never place the Gemini key in frontend variables and never commit `.env`. Only `backend/.env.example` is committed as a template.

## API Quick Start

Upload one of the included sample datasets:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/datasets/upload \
  -F 'file=@backend/sample_data/sales_demo.csv;type=text/csv'
```

Use the returned `dataset_id` with the analysis endpoints:

```bash
curl http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/preview
curl http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/profile
curl http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/quality
curl http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/analysis
curl http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/charts
curl http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/business-insights
```

With `GEMINI_API_KEY` configured:

```bash
# AI insights
curl -X POST http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/ai-insights

# Conversational analysis
curl -X POST http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/chat \
  -H 'Content-Type: application/json' \
  -d '{"question":"Summarize the strongest observed trends."}'

# Executive PDF report
curl -X POST http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID/reports \
  -H 'Content-Type: application/json' -d '{}'
```

Reports can be listed with `GET /api/v1/datasets/{dataset_id}/reports`, downloaded from `/reports/{report_id}/download`, and deleted with `DELETE /reports/{report_id}`.

## Testing

Backend test suite:

```bash
cd backend
source .venv/bin/activate
pytest -q
```

Frontend type checks and production build (from the repository root):

```bash
pnpm check
pnpm build:next
```

The backend tests cover upload validation, previews, profiling, quality, cleaning, EDA, charts, business insights, Gemini error handling, conversation persistence and isolation, and PDF report generation, download and deletion. Report tests use mocked Gemini output while exercising the real ReportLab renderer and the deterministic analytics services.

## Deployment Guide

The project is deployed as two services.

### Backend on Render (free tier)

| Setting | Value |
| --- | --- |
| Runtime | Python 3 |
| Root Directory | `backend` |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Instance Type | Free |
| Environment | `GEMINI_API_KEY`, `PYTHON_VERSION=3.11.9` |

### Frontend on Vercel

| Setting | Value |
| --- | --- |
| Root Directory | repository root (leave empty) |
| Framework Preset | Next.js |
| Build Command | `pnpm build:next && rm -rf .next && cp -r next-app/.next .next` |
| Environment | `COMPANYIQ_BACKEND_URL=https://<your-render-service>.onrender.com` (no trailing slash) |

Why the custom build command: the Next.js app lives in `next-app/` inside a pnpm workspace, while Vercel looks for `.next` at the project root. The command copies the finished build to where Vercel expects it. An alternative is to leave the build command as `pnpm build:next` and set the Output Directory to `next-app/.next`.

After changing an environment variable on Vercel, redeploy for it to take effect. Turn off Vercel Deployment Protection if the site should be public.

## Security and Data Handling

- Uploaded filenames are display metadata only. Stored datasets and reports use generated, opaque filenames under configured storage roots and are protected against path traversal.
- Uploads are bounded by configurable limits on file size, rows, columns, cell count and Excel expansion.
- Files are parsed strictly as data. Excel macros are never executed.
- Report and conversation APIs validate dataset ownership and opaque identifiers.
- The repository ignores `.env`, SQLite runtime files, storage directories, Python caches, Node dependencies and Next.js build output.
- No secrets are included in the sample datasets.

## Known Limitations

- Gemini-backed features need a valid backend key, model access and available quota.
- The Overview dashboard currently shows illustrative sample figures. Real analysis comes from datasets uploaded through the backend API.
- The browser upload panel on the Data Sources page is a frontend demonstration. Real backend datasets for AI Analyst and Reports are uploaded through the FastAPI upload endpoint or an integrated uploader.
- On free hosting tiers the backend sleeps when idle, and uploaded data and reports are lost on restart because storage is not persistent.
- Deterministic metrics are transparent heuristics. Review them against your own business definitions before making management decisions.

## Roadmap

- [ ] Connect the Data Sources upload panel directly to the backend upload endpoint
- [ ] Replace Overview sample figures with live dataset metrics
- [ ] Persistent storage (managed database and object storage)
- [ ] User accounts and per-user workspaces
- [ ] Scheduled and shareable reports

## Author

**Jayesh Baviskar**
GitHub: [@jayeshbaviskar345-ai](https://github.com/jayeshbaviskar345-ai)

---

<div align="center">
Built for a hackathon. If you find this project useful, consider giving it a star.
</div>
