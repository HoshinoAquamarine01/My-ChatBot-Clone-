# Support Docs Sync & Chat Assistant

A small fullstack support bot built around Google Gemini File Search.

- `main.py` & `job/` (Python): pulls help articles via the Zendesk API, cleans the HTML into Markdown (`<slug>.md`), tracks content hashes so only new or edited articles get uploaded, and pushes them to a Gemini File Search Store via API.
- `backend/` (Node.js / Express + TypeScript): wraps the Gemini File Search query endpoint (`/api/chat`) and exposes article/sync status endpoints.
- `frontend/` (React + TypeScript): simple chat widget and sync dashboard for testing locally.

## Chunking

Files are uploaded through `upload_to_file_search_store` using `white_space_config` with `max_tokens_per_chunk=400` and `max_overlap_tokens=40` (configurable in `.env`). 400 tokens is big enough to keep most setup steps intact without pulling in unrelated sections, and the 40-token overlap avoids cutting sentences mid-step. Each Markdown file starts with its title and `Article URL:` so the model can cite sources directly.

## Setup & Local Run

Copy `.env.sample` to `.env` and add your Gemini API key (`GEMINI_API_KEY`).

Run the scraper + upload job:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python main.py          # use --dry-run to scrape without uploading
pytest -v               # unit tests
```

Run the backend and frontend (optional web UI):

```bash
# terminal 1 (port 4000)
cd backend && npm install && npm run dev

# terminal 2 (port 5173)
cd frontend && npm install && npm run dev
```

## Docker

```bash
docker build -t kb-sync .
docker run --rm -e API_KEY="$GEMINI_API_KEY" kb-sync main.py
```

Runs one scrape/delta-sync pass, logs `added / updated / skipped` along with uploaded file and chunk counts, and exits `0`.

## Daily Job Logs

Scheduled daily at `02:00 UTC` via [GitHub Actions](.github/workflows/daily-sync.yml) (runs the Docker image and saves `sync.log` + `last_run.json` as artifacts):

- https://github.com/HoshinoAquamarine01/My-ChatBot-Clone-/actions/workflows/daily-sync.yml

## Sample Response

Question: *"How do I add a YouTube video?"*

![Assistant Screenshot](docs/assistant-screenshot.png)
