# Prayer Time API

FastAPI backend for the Prayer Time application. It stores user profiles,
prizes, and monthly scores in MongoDB.

## Requirements

- Python 3.10 or later
- A MongoDB database and connection string

## Setup

From this directory, create a local environment file and set its MongoDB
connection string:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set `MONGODB_URL`. Do not commit `.env` or share its contents.
`CORS_ORIGINS` is a comma-separated list of allowed web origins.

Install dependencies and run the API:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The service provides its interactive API documentation at `/docs` and a
health check at `/health`.

## Tests

```powershell
python -m unittest discover -s tests
```

## Seed data

`seed.py` is an optional development utility. It drops and recreates the
`cities`, `prayer_times`, and `users` collections in the configured database.
Only run it against a disposable development database.
