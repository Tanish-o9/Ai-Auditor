# AI Auditor

Audit GitHub repositories for security risks, AI quality, and production readiness.

## Local Setup (Docker Compose)
1. Copy `.env.example` to `.env` and fill in `GEMINI_API_KEY` (or `GROQ_API_KEY` / Ollama), `AUTH_SECRET`, `AUTH_GITHUB_ID`, `AUTH_GITHUB_SECRET`, and optional `LANGFUSE_*` keys.
2. Start all services (`frontend`, `api`, `worker`, `postgres` with `pgvector`, `redis`):
   ```bash
   docker compose up --build
   ```
3. Open `http://localhost:3000`, sign in with GitHub, and submit a `https://github.com/user/repo` URL.

## Run Tests Locally
- Backend: `backend/.venv/Scripts/pytest backend -v` (or `pytest backend -v`)
- Frontend: `cd frontend && npx tsc --noEmit && npm run build`

## Deploy
- **Frontend (Vercel):** Import `frontend/` in Vercel, set `NEXT_PUBLIC_API_URL`, `AUTH_SECRET`, `AUTH_GITHUB_ID`, and `AUTH_GITHUB_SECRET`, then deploy.
- **Backend (Render):** Use `render.yaml` to deploy `ai-auditor-api`, `ai-auditor-worker`, `ai-auditor-redis`, and `ai-auditor-db` (ensure `pgvector` extension is enabled on Postgres; `init_db()` runs `CREATE EXTENSION IF NOT EXISTS vector`). Set `CORS_ORIGINS` to your Vercel URL.
