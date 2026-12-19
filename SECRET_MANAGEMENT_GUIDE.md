# PromiseKeeper AI — Secret Management Guide

**Audience:** All PromiseKeeper AI Developers, Integration Lead, and DevOps  
**Effective Date:** 2026-12-19

---

## 1. Core Secret Management Rules

1. **Never commit secrets to Git.** `.env`, `.env.*` (except `.env.example`), `*.pem`, `*.key`, and local `*.db` files must remain gitignored at all times.
2. **Keep `.env.example` strictly placeholder-only.** Only template keys and dummy instructions (e.g., `your_groq_api_key_here`) belong in `.env.example`.
3. **Never place backend secrets in the frontend.**
   - Only public, non-sensitive values may use the `VITE_` prefix in `frontend/frontend/` (`VITE_API_BASE_URL`, `VITE_API_TIMEOUT_MS`, `VITE_API_MODE`).
   - `GROQ_API_KEY`, `HINDSIGHT_API_KEY`, `JWT_SECRET`, and authenticated `DATABASE_URL` values are **strictly server-side** and must never appear in `VITE_*` variables or frontend JavaScript/TypeScript.
   - All AI (Groq) and Hindsight memory operations from the UI must proxy through authenticated FastAPI backend endpoints.
4. **Never log or print secret values.** Do not `print()` API keys, bearer tokens, passwords, or `.env` contents in code, terminal screenshots, CI logs, or error responses.

---

## 2. Standard Environment Variable Naming

To eliminate conflicts across team modules, use these canonical variable names:

| Variable | Scope | Purpose | Placeholder / Example |
|---|---|---|---|
| `DATABASE_URL` | Backend | SQLAlchemy DB connection string | `sqlite:///./promisekeeper.db` |
| `JWT_SECRET` | Backend | Cryptographic key for HS256 JWT signing (min 32 bytes random; **no hardcoded fallback in production**) | `replace-with-a-long-random-cryptographic-secret` |
| `JWT_ALGORITHM` | Backend | JWT signing algorithm | `HS256` |
| `JWT_EXPIRE_MINUTES` | Backend | Access token expiration window | `60` |
| `CORS_ORIGINS` | Backend | Comma-separated allowlisted frontend origins (never `*` with credentials) | `http://localhost:5173,http://127.0.0.1:5173` |
| `GROQ_API_KEY` | Backend | Groq LLM API secret key | `your_groq_api_key_here` |
| `HINDSIGHT_API_KEY` | Backend | Hindsight Cloud API secret key | `your_hindsight_api_key_here` |
| `HINDSIGHT_BASE_URL` | Backend | Hindsight service base URL *(standardize over `HINDSIGHT_API_URL`)* | `https://api.hindsight.ai` |
| `HINDSIGHT_BANK_ID` | Backend | Shared Hindsight memory bank ID | `promisekeeper-customers` |
| `VITE_API_BASE_URL` | Frontend | Public URL of FastAPI backend | `http://127.0.0.1:8000` |
| `VITE_API_TIMEOUT_MS` | Frontend | HTTP client timeout (ms) | `10000` |
| `VITE_API_MODE` | Frontend | `demo` or `backend` | `backend` |

---

## 3. Local Development Setup

1. Copy the template to `.env` inside the active backend/frontend folder:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Generate a strong local `JWT_SECRET` (never reuse `"change-this-local-development-secret"`):
   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
3. Populate `GROQ_API_KEY` and `HINDSIGHT_API_KEY` directly in your local `.env` file (never via shell commands recorded in shared docs or scripts).
4. Before committing any changes, verify `.env` is ignored:
   ```powershell
   git status --ignored
   ```

---

## 4. Production Secret Storage

For staging and production deployments, do **not** deploy `.env` files. Inject environment variables via an approved secrets manager:
- **Cloud Platforms (Render / Railway / Fly.io / Vercel):** Platform encrypted environment secret store.
- **AWS / GCP / Azure:** AWS Secrets Manager / SSM Parameter Store, Google Cloud Secret Manager, or Azure Key Vault.
- **GitHub Actions / CI:** Repository or Environment Encrypted Secrets (`${{ secrets.GROQ_API_KEY }}`), never plaintext workflow YAML.

---

## 5. Incident Response & Credential Rotation Protocol

If a secret is ever committed, pasted into chat/screenshots, or shared in a ZIP archive:
1. **Rotate immediately** in the provider console (Groq Console, Hindsight Dashboard, database provider, and regenerate `JWT_SECRET` to invalidate all active tokens).
2. **Revoke the old key** — do not leave both active.
3. **Remove from working tree and verify `.gitignore`**, recognizing that deleting a file in a new commit **does not remove it from Git history**.
4. **Escalate to the Integration Lead** before performing any Git history rewrite (`git filter-repo` / BFG) — **never force-push or rewrite shared Git history without full team approval**.
