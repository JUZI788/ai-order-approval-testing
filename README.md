# AI Order Approval Testing Platform

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/JUZI788/ai-order-approval-testing)

AI order approval workflow demo for testing portfolios. The app includes a FastAPI backend, SQLite persistence, role-based approval flows, AI mock summary/suggestion/risk generation, and a static frontend served by the backend in production.

## Demo Accounts

All demo accounts use the password `password123`.

For a step-by-step beginner guide, see [USER_MANUAL.md](USER_MANUAL.md).

| Role | Username |
| --- | --- |
| Enterprise user | `enterprise_user` |
| Operator | `operator_user` |
| Admin | `admin_user` |

## Local Backend

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` for the production-like single-service app.

## Local Frontend Dev Server

```powershell
cd frontend
node server.mjs
```

Open `http://127.0.0.1:5173`.

## Render Deployment

This repository includes `render.yaml`. In Render, create a new Blueprint from this GitHub repository. Render will install dependencies and run:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

The frontend is served from the same FastAPI service, so the Render service URL opens the complete app.

## Validation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
node --check frontend\src\app.js
node --check frontend\src\api.js
```
