# PromiseKeeper AI

## Start frontend

```powershell
cd frontend
npm install
npm run dev
```

Frontend: http://127.0.0.1:5173

The frontend uses `VITE_API_MODE=backend` when a valid local `.env` is present. It uses demo mode otherwise.

## Start backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Backend: http://127.0.0.1:8000

API documentation: http://127.0.0.1:8000/docs

## Demo account

A demo account can be registered through `/api/v1/auth/register` or seeded API mode. The frontend login in demo mode remains available without authentication.

## Database

SQLite defaults to `backend/promisekeeper.db`. It is persistent across server restarts. Synthetic demo records are seeded only when the database is empty.

## Security

- JWT bearer authentication
- Bcrypt password hashing
- Login rate limiting
- Pydantic validation
- Restricted CORS origins
- Generic server error responses

Set a strong `JWT_SECRET` in `backend/.env`. Never commit real `.env` files or credentials.
