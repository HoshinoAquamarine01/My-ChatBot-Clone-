# Support Knowledge Base Assistant & Daily Sync

Fullstack support assistant and daily delta-sync pipeline backed by **Google Gemini File Search Store**:
- **Python Sync Job (`main.py`, `job/`)**: Scrapes ≥ 30 Zendesk Help Center articles, converts HTML to clean Markdown (`<slug>.md`), detects `added` / `updated` / `skipped` deltas via SHA-256 content hashes, and uploads only changed files to Gemini File Search Store via API.
- **Backend (`backend/`)**: Express + Node.js (TypeScript) API serving `/api/chat`, `/api/articles`, `/api/status`, and `/api/sync`.
- **Frontend (`frontend/`)**: React + TypeScript (Vite) chat widget + sync dashboard.

## Chunking Strategy

Documents are uploaded via `client.file_search_stores.upload_to_file_search_store` with `white_space_config`:
- `max_tokens_per_chunk = 400`, `max_overlap_tokens = 40` (configurable via `.env`).
- 400 tokens keeps step-by-step instructions together while staying focused for retrieval; 40-token overlap preserves context across boundaries. Each `.md` starts with `# Title` and `Article URL: ...` so citations stay grounded.

## Setup & Run Locally

```bash
cp .env.sample .env
# Edit .env and set GEMINI_API_KEY=<your-key>
```

**1. Run Python scraper + Gemini API upload (once):**
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python main.py            # or: python main.py --dry-run
pytest -v                 # run unit tests
```

**2. Run Express backend + React frontend:**
```bash
# Terminal 1 (Backend - http://localhost:4000)
cd backend && npm install && npm run dev

# Terminal 2 (Frontend - http://localhost:5173)
cd frontend && npm install && npm run dev
```

## Docker (Daily Job)

```bash
docker build -t kb-sync .
docker run --rm -e API_KEY="$GEMINI_API_KEY" kb-sync main.py
```

Runs one full scrape → delta-detect → upload cycle, logs `added` / `updated` / `skipped` + files/chunks embedded, and exits `0`.

## Daily Job Logs

Scheduled daily at `02:00 UTC` via [GitHub Actions](.github/workflows/daily-sync.yml) (add `GEMINI_API_KEY` to repository Secrets):
- **Live job logs & artifacts**: `https://github.com/<your-username>/<your-cryptic-repo>/actions/workflows/daily-sync.yml` *(replace after pushing)*

## Assistant Sanity Check Screenshot

Prompt: **"How do I add a YouTube video?"**

![Assistant Screenshot](docs/assistant-screenshot.png) *(add your screenshot to `docs/assistant-screenshot.png` after running with your API key)*
