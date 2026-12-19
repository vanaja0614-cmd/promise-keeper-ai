# PromiseKeeper AI — Security Audit Report (Phase 2)

**Audit Date:** 2026-12-19  
**Role:** Application Security Engineer  
**Workspace Root:** `c:\Users\mouni\Downloads\Customer-support-agent`  
**Policy:** Zero secret values are printed or logged in this report. Shared application logic was not modified without approval; non-code hygiene remediations (`.env.example` and `.gitignore` protections) were applied in Phase 2.

---

## 1. Executive Summary

A full security scan was performed across all five workspace directories (`promisekeeper/`, `promise-keeper-integration/`, `customer-support-agent/`, `PromiseKeeperAI/`, and `frontend/`), including Python/TypeScript/JavaScript source files, compiled frontend bundle (`frontend/frontend/dist/`), SQLite databases (`promisekeeper.db`, `promises.db`), `.env` / `.env.example` files, `.gitignore` rules, and Git histories (`promisekeeper` and `promise-keeper-integration`).

### Key Conclusions
1. **No hardcoded live API keys** (`GROQ_API_KEY`, `HINDSIGHT_API_KEY`, DB passwords, or JWTs) were found in any source code, frontend bundle, SQLite database, or Git commit history.
2. **Two local `.env` files on disk** contain active non-placeholder credentials (`customer-support-agent/.env` and `promisekeeper/backend/.env`). Neither file is tracked in Git, **but `customer-support-agent/.gitignore` was 0 bytes (empty)** and the workspace root lacked a `.gitignore`. Both have now been remediated.
3. **One hardcoded fallback secret** exists in application code: [`frontend/backend/security.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/backend/security.py#L11) defaults `JWT_SECRET` to a predictable literal string when `JWT_SECRET` is unset.
4. **High-severity architectural exposures** exist in `promise-keeper-integration/backend` and `PromiseKeeperAI/backend`: zero authentication/authorization, missing CORS configuration, missing rate limiting, and raw exception strings (`str(error)`) returned in HTTP `500` / health responses.

---

## 2. Inspection Results Across the 10 Audit Areas

| # | Audit Area | Result | Evidence & Details |
|---|---|---|---|
| 1 | **Actual API keys in source code** | **Pass (None in source)** | Zero live API keys found in `.py`, `.ts`, `.tsx`, `.js`, `.md`, or `.json` files, `promisekeeper.db`, or `promises.db`. |
| 2 | **Groq credentials** | **Local `.env` only** | Present (non-empty) in untracked local files `customer-support-agent/.env` and `promisekeeper/backend/.env`. All `.env.example` templates contain placeholders only. |
| 3 | **Hindsight credentials** | **Local `.env` only** | `HINDSIGHT_API_KEY` and `HINDSIGHT_BASE_URL` present (non-empty) in `customer-support-agent/.env` and `promisekeeper/backend/.env` (`HINDSIGHT_BANK_ID` also set in the latter). Naming inconsistency detected: `frontend/backend/.env.example` uses `HINDSIGHT_API_URL` instead of `HINDSIGHT_BASE_URL`. |
| 4 | **Database passwords** | **Pass (None found)** | No database passwords or authenticated PostgreSQL/MySQL/MongoDB/Redis connection URIs exist in code, `.env`, or `.env.example`. Local `.env` uses SQLite (`DATABASE_URL`). |
| 5 | **Hardcoded tokens / secrets** | **Finding (Medium/High)** | [`frontend/backend/security.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/backend/security.py#L11) hardcodes a fallback `JWT_SECRET` (`"change-this-local-development-secret"`). No hardcoded Bearer tokens, GitHub PATs, AWS keys, or private keys found. `frontend/backend/test_api.py` uses synthetic test password `"Secure123!"` in pytest cases only. |
| 6 | **Credentials in frontend JS/TS** | **Pass (No secrets)** | Inspected `frontend/frontend/src/` and `frontend/frontend/dist/assets/index-IqvT7CcL.js`. Only public `VITE_API_BASE_URL`, `VITE_API_TIMEOUT_MS`, and `VITE_API_MODE` are used. Zero references to `GROQ_API_KEY`, `HINDSIGHT_API_KEY`, `JWT_SECRET`, or `DATABASE_URL`. *(Note: `localStorage` holds runtime `pk_access_token` JWT after login; mitigate XSS rigorously.)* |
| 7 | **Tracked `.env` files** | **Pass (None tracked)** | Verified via `git ls-files` in `promisekeeper` (only `backend/.env.example`), `promise-keeper-integration` (only `backend/.env.example`), and parent directory Git index (`[]` under this workspace). |
| 8 | **Missing `.gitignore` entries** | **Finding → Remediated** | Root `.gitignore` was missing; `customer-support-agent/.gitignore` was **0 bytes** despite sitting beside `.env`; `frontend/backend/.gitignore` was missing; `frontend/frontend/.gitignore` omitted `.env`; `PromiseKeeperAI/.gitignore` omitted `.env.*` and `*.db`. All updated in Phase 2. |
| 9 | **Exposed credentials in Git history** | **Pass (0 exposures)** | Scanned all commits across all refs (`promisekeeper`: 1 commit; `promise-keeper-integration`: 6 commits across `main`, `origin/feature/promise-memory-routes`, `origin/member-2-customer-support-agent`), plus tags and stashes. Zero secret values or `.env` files found in commit history. (`customer-support-agent/`, `PromiseKeeperAI/`, and `frontend/` have no `.git` directories.) |
| 10 | **Insecure config & debug settings** | **Findings (High/Medium)** | Detailed in Section 4 below (unauthenticated APIs, missing CORS, verbose `str(error)` leakage, import-time DB/seeding side effects, stdout PII printing in CLI script). |

---

## 3. Credential Presence & Exposure Assessment

### Active Local `.env` Files Observed (Values Redacted)
1. **`customer-support-agent/.env`** *(untracked; no `.git` in folder)*
   - Contains keys: `GROQ_API_KEY` (non-empty), `HINDSIGHT_API_KEY` (non-empty), `HINDSIGHT_BASE_URL` (non-empty).
   - **Risk Prior to Remediation:** [`customer-support-agent/.gitignore`](file:///c:/Users/mouni/Downloads/Customer-support-agent/customer-support-agent/.gitignore) was 0 bytes, creating a high risk of accidental commit if Git was initialized or files were copied into `promise-keeper-integration/`.
2. **`promisekeeper/backend/.env`** *(untracked; ignored by `promisekeeper/backend/.gitignore`)*
   - Contains keys: `HINDSIGHT_API_KEY` (non-empty), `HINDSIGHT_BASE_URL` (non-empty), `HINDSIGHT_BANK_ID` (non-empty), `GROQ_API_KEY` (non-empty), `DATABASE_URL` (non-empty SQLite path).

### Rotation Guidance
- Although **no Git commit exposure** was detected in `promisekeeper` or `promise-keeper-integration`, if either `customer-support-agent/.env` or `promisekeeper/backend/.env` was ever shared via ZIP archives, messaging apps, cloud sync folders, or shared laptops during team collaboration, **rotate both `GROQ_API_KEY` and `HINDSIGHT_API_KEY` immediately** in the Groq Console and Hindsight dashboard, and replace the local `.env` values.
- Note: Deleting a file in a later Git commit never removes it from Git history. Because neither `.env` file was ever committed to `promisekeeper` or `promise-keeper-integration`, no history rewrite is needed.

---

## 4. Insecure Configurations & Application Vulnerabilities (Pending Approval)

*(Per Phase 2 policy, shared application logic was not modified; the items below are queued for Phase 3 remediation upon approval.)*

| ID | Severity | Location | Vulnerability / Insecure Setting | Recommended Fix |
|---|---|---|---|---|
| **SEC-01** | **High** | [`promise-keeper-integration/backend/app/main.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/main.py) & `PromiseKeeperAI/backend/main.py` | **No Authentication / Authorization:** All routes (`/api/customers`, `/api/orders`, `/api/refunds`, `/api/commitments`, `/api/ai/support`, `/database/tables`, `/promise/*`, `/memory/*`) are completely public. | Enforce JWT authentication (`Depends(get_current_user)`) and role checks on all non-health endpoints. |
| **SEC-02** | **High** | [`frontend/backend/security.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/backend/security.py#L11) | **Hardcoded JWT Secret Fallback:** `os.getenv("JWT_SECRET", "change-this-local-development-secret")` allows token forgery if deployed without `JWT_SECRET`. | Fail fast (`RuntimeError`) if `JWT_SECRET` is missing or matches known placeholders in non-test environments. |
| **SEC-03** | **High** | [`promise-keeper-integration/backend/app/main.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/main.py) | **Missing CORS & Rate Limiting:** No `CORSMiddleware` and no `SlowAPI` rate limiting (AI endpoint `POST /api/ai/support` can be abused for Groq quota exhaustion). | Add strict origin-allowlisted `CORSMiddleware` and rate limiting on auth and AI endpoints. |
| **SEC-04** | **Medium** | [`PromiseKeeperAI/backend/main.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/PromiseKeeperAI/backend/main.py), `origin/feature/promise-memory-routes`, & [`promise-keeper-integration/backend/app/main.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/app/main.py#L76-L81) | **Exception Detail Leakage:** `HTTPException(status_code=500, detail=str(error))` and `"detail": str(error)` expose internal SQL/SDK exceptions to callers. | Log full exceptions server-side with `logger.exception(...)` and return generic client error messages. |
| **SEC-05** | **Medium** | [`frontend/frontend/src/services/api.ts`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/src/services/api.ts#L59-L70) | **Bearer Token in `localStorage` + `credentials: "include"`:** `pk_access_token` in `localStorage` is readable by any script if XSS occurs; `credentials: "include"` is unnecessary for header-based JWT. | Prefer `HttpOnly; Secure; SameSite=Lax` cookies for production, or keep strict CSP and remove unnecessary `credentials: "include"` when using `Authorization` headers. |
| **SEC-06** | **Medium** | [`customer-support-agent/support_agent.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/customer-support-agent/support_agent.py#L53-L54) | **PII/Memory Logging:** Prints full `memory_context` to stdout. | Avoid logging raw customer messages or PII in production logs; log IDs and status only. |
| **SEC-07** | **Low** | [`frontend/backend/.env.example`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/backend/.env.example#L7) | **Env Variable Name Mismatch & Long JWT TTL:** Uses `HINDSIGHT_API_URL` instead of `HINDSIGHT_BASE_URL`; `JWT_EXPIRE_MINUTES=480` (8 hours). | Standardize on `HINDSIGHT_BASE_URL` and reduce access token lifetime (e.g., 30–60 minutes) or add refresh flow. |
| **SEC-08** | **Low** | [`frontend/backend/main.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/backend/main.py#L18-L23) | **Import-Time DB Init / Seeding & Unbounded Queries:** `seed_demo()` runs on module import; `promise-keeper-integration/backend` `GET /` routes have no `limit`/`offset` pagination. | Move DB init to `lifespan`, disable auto-seeding in production, and add pagination limits. |

---

## 5. Phase 2 Remediation Status

| Action | Target File | Status |
|---|---|---|
| Created unified placeholder-only template | [`.env.example`](file:///c:/Users/mouni/Downloads/Customer-support-agent/.env.example) | **Completed** |
| Created workspace root ignore rules | [`.gitignore`](file:///c:/Users/mouni/Downloads/Customer-support-agent/.gitignore) | **Completed** |
| Populated previously empty `.gitignore` (protecting `.env`) | [`customer-support-agent/.gitignore`](file:///c:/Users/mouni/Downloads/Customer-support-agent/customer-support-agent/.gitignore) | **Completed** |
| Created missing backend ignore rules (`.env`, `*.db`) | [`frontend/backend/.gitignore`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/backend/.gitignore) | **Completed** |
| Added `.env` / `.env.*` ignore rules | [`frontend/frontend/.gitignore`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/.gitignore) | **Completed** |
| Added `.env.*` and `*.db` ignore rules | [`PromiseKeeperAI/.gitignore`](file:///c:/Users/mouni/Downloads/Customer-support-agent/PromiseKeeperAI/.gitignore) | **Completed** |
| Created team secret management policy | [`SECRET_MANAGEMENT_GUIDE.md`](file:///c:/Users/mouni/Downloads/Customer-support-agent/SECRET_MANAGEMENT_GUIDE.md) | **Completed** |
| Application logic security fixes (`SEC-01` – `SEC-08`) | Backend & Frontend source files | **Pending Team Approval (Phase 3)** |
