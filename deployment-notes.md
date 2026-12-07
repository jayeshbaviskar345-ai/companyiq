# CompanyIQ deployment notes

- GitHub repository verified: https://github.com/jayeshbaviskar345-ai/companyiq
- Current public frontend: https://companyiq-next-app.vercel.app
- Live homepage and /reports load successfully, but /api/companyiq/api/v1/health and /api/companyiq/api/v1/datasets returned 404 with `This CompanyIQ API operation is not available.`
- Live Data Sources page states sample workspace data and that uploaded files are not persisted; AI Analyst and Reports report no backend datasets.
- Official Vercel FastAPI docs: https://vercel.com/docs/frameworks/backend/fastapi — Vercel supports FastAPI with a FastAPI `app` at supported entrypoints, and Vercel Services can deploy FastAPI plus Next.js. Vercel functions do not provide durable local application storage; use external persistence for durable data.
- Official Render deployment docs: https://render.com/docs/your-first-deploy — Web Services can deploy from GitHub or Docker; ordinary filesystem changes are lost on deploy, while paid disks or managed datastores provide persistence. Every service gets an `onrender.com` URL.
- Current project backend is FastAPI under `backend/app/main.py`, with upload, quality, EDA, chart, business-insight, chat, and report routes. Frontend proxy was updated to forward uploads and all dataset API operations.
- Local verification after changes: `pnpm check` passed; `pnpm build:next` passed; backend `backend/.venv/bin/pytest -q` passed with 88 tests.
