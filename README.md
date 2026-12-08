# JARVIS – AI-Powered Personal Assistant

A student-built AI assistant web application using Python, Flask, Gemini API, HTML, CSS, JavaScript and SQL.

## Features
- User registration, login and logout
- Password hashing
- Individual user conversation history
- Create, open and delete conversations
- Context-aware follow-up messages (last 12 messages)
- Responsive dark JARVIS-inspired interface
- Gemini API integration through a server-side request
- Basic health endpoint

## Technology
- Python + Flask
- Flask-SQLAlchemy
- Gemini API (API key stored in environment variables)
- SQLite for local development; PostgreSQL supported for deployment
- HTML, CSS and JavaScript
- GitHub + Render

## Run locally (Windows PowerShell)

1. Install Python 3.11 or newer.
2. Extract this project and open its folder in VS Code.
3. Open Terminal and run:

```powershell
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

4. Open `.env` and set `GEMINI_API_KEY` and a strong `SECRET_KEY`.
5. Load environment variables in your terminal (PowerShell example):

```powershell
Get-Content .env | ForEach-Object {
  if ($_ -match '^(\\w+)=(.*)$' -and $matches[2] -notmatch '^replace_with') {
    [Environment]::SetEnvironmentVariable($matches[1], $matches[2], 'Process')
  }
}
python app.py
```

6. Open http://127.0.0.1:5000

Never upload `.env` or share your API key.

## Deployment notes

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Add environment variables in Render:
  - `SECRET_KEY`: long random secret
  - `GEMINI_API_KEY`: your Gemini API key
  - `GEMINI_MODEL`: `gemini-2.5-flash` (confirm model availability for your API account)
  - `DATABASE_URL`: Supabase PostgreSQL connection string (optional for initial testing; SQLite is not persistent on typical Render free instances)
  - `COOKIE_SECURE`: `true`
- If using Supabase, use its PostgreSQL connection string and follow its current connection-pooling guidance.
- Render free web services can sleep and free database/provider limits may change. This is a demo/student deployment, not a guaranteed always-on production service.

## Important limitations and honest interview points
- Gemini free-tier availability, rate limits and model access depend on Google's current plan, region and account. Check current terms before use.
- One API request does not have a universal fixed cost. Cost depends on model, input/output tokens and the applicable pricing tier.
- No email verification, password reset, billing controls or production-grade abuse protection is included in this student MVP.
- Do not claim features or user counts that have not been tested.
- Before real public use, add rate limiting, stronger operational monitoring, database migrations and privacy documentation.

## Project explanation
JARVIS is not a new AI model. It is a web application that integrates an existing generative AI API with its own interface, user authentication, database-backed conversation history and context handling.
