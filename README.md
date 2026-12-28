# SmartSupport

A lightweight customer-support ticket management system built with **FastAPI**, **SQLite**, and a responsive vanilla JavaScript dashboard.

## Features

- Create, view, search, filter, and update support tickets.
- Track priority, status, customer details, and ticket categories.
- Add replies to a ticket and review its conversation history.
- Dashboard metrics for total, open, in-progress, and resolved tickets.
- SQLite persistence with automatic database/table initialization.
- Optional AI-assisted reply drafting through an OpenAI-compatible API; a helpful local fallback is used when no API key is configured.
- Responsive interface suitable for desktop and mobile.

## Tech stack

- Backend: Python 3.10+, FastAPI, Pydantic
- Database: SQLite
- Frontend: HTML, CSS, vanilla JavaScript
- Server: Uvicorn

## Run locally

1. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Start the server from the project root:

   ```bash
   uvicorn app.main:app --reload
   ```

4. Open http://127.0.0.1:8000

Interactive API documentation is available at http://127.0.0.1:8000/docs.

## Optional AI reply drafting

Set an OpenAI-compatible endpoint and API key before starting the server:

- `OPENAI_API_KEY`
- `OPENAI_BASE_URL` (optional; defaults to the OpenAI API base URL)
- `OPENAI_MODEL` (optional; defaults to `gpt-4o-mini`)

If no key is set, the app generates a simple context-aware draft locally. Do not commit API keys to GitHub.

## Project structure

```
SmartSupport/
├── app/
│   └── main.py
├── static/
│   ├── index.html
│   ├── style.css
│   └── app.js
├── .gitignore
├── requirements.txt
└── README.md
```

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/tickets` | List tickets; supports search and status/priority filters |
| POST | `/api/tickets` | Create a ticket |
| GET | `/api/tickets/{id}` | Get one ticket and its messages |
| PATCH | `/api/tickets/{id}` | Update ticket fields |
| POST | `/api/tickets/{id}/messages` | Add a reply |
| GET | `/api/stats` | Dashboard metrics |
| POST | `/api/ai/draft` | Draft a suggested support reply |

## Notes

This is a portfolio/demo application. For production use, add authentication, role-based permissions, rate limiting, audit logging, secure deployment settings, and automated tests.
