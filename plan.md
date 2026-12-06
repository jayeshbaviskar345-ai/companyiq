# CompanyIQ Backend Foundation Plan

## Scope

Add a standalone Python backend under `backend/` with FastAPI, Pydantic, Pandas, NumPy, Uvicorn and python-dotenv. Preserve all existing Next.js and frontend files. Implement only configuration, CORS, logging, centralized API errors, `/api/v1/health`, basic tests and local startup documentation; do not add uploads, analytics or AI features.

## Architecture

- `backend/app/core/config.py`: typed, environment-driven application settings; load `backend/.env` when present and provide safe local defaults.
- `backend/app/core/logging_config.py`: central basic logging setup controlled by configuration.
- `backend/app/api/routes/health.py`: versioned health router and endpoint.
- `backend/app/schemas/health.py` and `errors.py`: Pydantic response models.
- `backend/app/main.py`: compose the FastAPI application, CORS middleware, API router and centralized exception handlers.
- `backend/tests/`: `TestClient` health and CORS checks.
- `backend/requirements.txt`, `.env.example`, and `README.md`: runtime/test dependencies, non-secret local configuration template, and startup/testing instructions.

## Interfaces and constraints

`GET /api/v1/health` returns application name, API status, and application version. Local CORS defaults allow only `http://localhost:3000` and `http://127.0.0.1:3000`; deployments can provide comma-separated origins through `CORS_ORIGINS`. No credentials, database, file processing routes, frontend changes, or new backend product features are in scope.

## Verification

Create an isolated Python virtual environment, install `backend/requirements.txt`, run the automated tests, then start Uvicorn locally and verify the live health JSON over HTTP. Keep the existing frontend code and runtime untouched.

## Dataset upload extension

Keep the current versioned health route and add `backend/app/api/routes/datasets.py`, typed dataset schemas, `services/dataset_service.py`, a SQLite-backed development metadata repository, and upload/file-format utilities. Stream each `UploadFile` to a temporary file under a configurable local storage root, enforce the configured 25 MB default while copying, validate suffix, MIME hint and file signature/content, parse through Pandas, then atomically move the data to a generated UUID filename. Original filenames are display metadata only. Excel processing uses non-macro readers and row/column/cell and archive-expansion caps; CSV metadata scanning uses bounded Pandas chunks. Persist metadata only after parsing succeeds and remove temporary/final files on errors.

Expose versioned upload, list, paginated preview and delete endpoints. Return Pydantic metadata without internal storage paths, keep errors sanitized through the existing handlers, and preserve the existing frontend and `/api/v1/health` response. Add Pandas Excel engines, configured storage/limit settings, and tests for CSV/XLSX/XLS, invalid/empty/corrupted uploads, listing, preview pagination and deletion. No Supabase, cleaning, analytics or AI features are in scope.

## Step 17: Conversational AI Business Analyst

### Scope and architecture

Continue the existing Step 16 Gemini implementation; do not replace its SDK, key handling, deterministic calculations, or dataset services. Add `backend/app/api/routes/chat.py`, `schemas/chat.py`, `services/chat_service.py`, and `services/conversation_repository.py`. The chat service calls the existing EDA/KPI, quality, and Business Intelligence services for the selected dataset, then sends only bounded JSON summaries, verified evidence, and a short persisted conversation window to Gemini. It never sends source rows and never executes model-provided SQL, Python, or tools. Validate generated claims against evidence identifiers; keep generated prose free of numeric literals and display verified figures separately from deterministic metrics.

Persist conversations and ordered messages in the existing SQLite metadata database, associating every conversation and message with exactly one dataset ID. Use parameterized SQL, generated opaque IDs, bounded message sizes/history, transactional exchange saves, and dataset-scoped lookup/deletion. Missing or deleted datasets and conversations return not-found; delete dataset cleanup removes its chat records without changing unrelated datasets.

### Frontend and serving

The active frontend is the existing Next.js App Router in `next-app/`, served by the declared `pnpm dev:next` runtime on port 3000. Add a focused `/ai-analyst` page and reusable chat component, using the existing AppShell, CompanyIQ palette, cards, spacing, and navigation. Load dataset choices and conversation history from the backend; show real dataset-based prompts, loading, empty, retry, and error states. A narrow Next.js route handler proxies only the required dataset-list and chat methods to a server-side `COMPANYIQ_BACKEND_URL` (development default `http://127.0.0.1:8000`); no provider key or backend origin is emitted into browser code. Keep backend port 8000 and frontend port 3000 independently configurable; production deployments must provide the server-side backend URL and run the Next server route handler.

### Project structure

- `backend/app/schemas/chat.py`: strict request, grounded response, message, history, and conversation-list models.
- `backend/app/services/conversation_repository.py`: SQLite schema initialization and transactional dataset-scoped persistence.
- `backend/app/services/chat_service.py`: bounded evidence assembly, safe Gemini prompting, output validation, and chat orchestration.
- `backend/app/api/routes/chat.py`: thin versioned chat/history/list/delete endpoints.
- `next-app/src/app/ai-analyst/page.tsx` and `components/ai-analyst/`: the routed page and responsive client interface.
- `next-app/src/app/api/companyiq/[...path]/route.ts`: allowlisted same-origin proxy for only the backend routes used by this page.
- `next-app/public/manus-routes.json`: synchronized route manifest for source-defined routes.
- `backend/tests/test_chat.py` and backend README: mocked-provider, persistence, isolation, endpoint, and setup documentation.

### Design direction

Reuse the approved premium enterprise CompanyIQ design: white and light-grey surfaces, deep-navy type, restrained blue/violet accents, quiet borders, compact typography, and responsive spacing. The chat uses a dataset context rail/history list and a focused conversation canvas, with clearly differentiated user and analyst messages, evidence chips rendered from backend-verified metrics, and no decorative imagery or demo answers.
