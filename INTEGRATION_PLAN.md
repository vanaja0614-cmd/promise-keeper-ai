# PromiseKeeper AI — Phased Integration Plan (Phase 3)

**Date:** 2026-12-19  
**Objective:** Safely merge all four team members' contributions into one unified, tested, secure application (`promise-keeper-integration/` + `frontend/frontend/`), without breaking existing features.

---

## 1. Guiding Principles (Smallest Safe Changes)

1. **Preserve working code:** Use `promise-keeper-integration/backend` as the primary backend base and `frontend/frontend` as the primary UI base. Do not rewrite working UI layouts or working AI/verification business logic from scratch.
2. **No big-bang schema breakage:** Keep SQLAlchemy integer PKs and add `public_id` string codes (`C-1042`, `ORD-88213`, `TKT-5001`, `COM-241`) plus a dual lookup helper so `/api/*`, `/api/v1/*`, and `/promise/*` all share one database.
3. **Zero downtime for offline dev/CI:** Make Groq and Hindsight clients lazy-initialized so the app and test suite run cleanly even when external API keys are unset.
4. **Incremental verification:** Every step must pass `pytest` + `npm run build` before moving to the next step.

---

## 2. Step-by-Step Integration Roadmap

### Step 1: Backend Foundation, Config & Security Hardening
- **Actions:**
  1. Create `backend/app/core/config.py` (centralized env loading; standardize `HINDSIGHT_BASE_URL`; require explicit `JWT_SECRET` in non-dev/test).
  2. Port [`frontend/backend/security.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/backend/security.py) into `backend/app/core/security.py` (remove hardcoded `JWT_SECRET` fallback; keep `get_current_user`, `require_admin`, `hash_password`, `verify_password`).
  3. Add CORS middleware (`CORS_ORIGINS`), SlowAPI rate limiter, and global sanitized exception handlers (`app/core/errors.py`) in `backend/app/main.py`.
  4. Fix `backend/requirements.txt` (add `groq`, `PyJWT`, `bcrypt`, `slowapi`, `alembic`, `pytest`, `httpx`).
  5. Refactor `groq_service.py` and `hindsight_service.py` to lazy client initialization + unified Hindsight bank (`HINDSIGHT_BANK_ID`, `tags=[f"customer:{public_id}"]`, `tags_match="all_strict"`).
- **Exit Gate:** `uvicorn app.main:app` boots cleanly *without* `GROQ_API_KEY` or `HINDSIGHT_API_KEY` set; `GET /api/v1/health` returns `200 OK`.

### Step 2: Unified Database Models, Migrations & Seed
- **Actions:**
  1. Extend `backend/app/models.py` with:
     - `public_id` unique indexed columns on `Customer`, `Order`, `Refund`, `Ticket`, `Commitment` (plus UI metadata fields: `initials`, `segment`, `risk`, `avatar_tone`, `items`, `tracking`, `owner`, `department`, `deadline`, `evidence_status`, `history`, etc.).
     - New models from `frontend/backend/models.py`: `User`, `Message`, `Verification`, `Memory`, `Lesson`, `Activity`, `Notification`, `Preference`.
  2. Port `frontend/backend/migrations/` (`alembic.ini`, `env.py`) and generate a real initial Alembic migration (replacing the empty `712f9b619c44` `pass` script).
  3. Port `frontend/backend/seed.py` into `backend/app/services/seed.py`, gated behind `SEED_DEMO_DATA=true` inside `lifespan` (never at module import time).
- **Exit Gate:** `alembic upgrade head` creates all 15 tables cleanly; seeded demo data loads idempotently.

### Step 3: Consolidate Routes & Merge Unmerged Branch
- **Actions:**
  1. Add `auth.py`, `messages` sub-routes on `tickets.py`, `memories.py`, `lessons.py`, `recommendations.py`, `analytics.py`, `activities.py`, `notifications.py`, `settings.py` exposing the `/api/v1/*` contract.
  2. Merge `origin/feature/promise-memory-routes` (`promise_memory.py`, `promise_tracking.py`) and rewire them from raw `sqlite3` `promise_db.py` to SQLAlchemy `Commitment` + unified `hindsight_service.py` (retiring `promises.db` / `promise_db.py`).
  3. Expose Member 2's conversational flow cleanly via `POST /api/ai/support` and `POST /api/v1/ai/support`, and update `support_agent.py` to use the unified `HindsightService` / API.
  4. Apply `Depends(get_current_user)` across protected routes and `Depends(require_admin)` on destructive/diagnostic routes.
  5. Keep `/api/*` compatibility routers working via shared services.
- **Exit Gate:** All endpoints in `API_CONTRACT.md` respond with expected schemas and status codes; `frontend/backend/test_api.py` passes against the unified backend.

### Step 4: Wire & Harden Primary React Frontend (`frontend/frontend/`)
- **Actions:**
  1. Implement `src/context/AuthContext.tsx` and update `PromiseKeeperContext.tsx` so logging in via `/login` immediately triggers backend data fetching (fixing the post-login reload bug).
  2. Wire `SupportPage` to `GET /api/v1/tickets/{id}/messages` and add live AI draft support (`POST /api/v1/ai/support`) with clear fallback messaging when AI is unconfigured.
  3. Wire `MemoryCenterPage` Recall/Reflect tabs to `GET /api/v1/memories/recall` and `/memory/reflect`.
  4. Wire `ResolutionIntelligencePage` to `POST /api/v1/recommendations` and `POST /api/v1/recommendations/approve` (replacing the hardcoded 3-string array and hardcoded `ORD-88213` summary where active ticket context exists).
  5. Wire `SettingsPage` to `GET` / `PUT /api/v1/settings/preferences` and `OperationalInsightsPage` to `GET /api/v1/analytics/overview`.
  6. Add Commitment delete button (`DELETE /api/v1/commitments/{id}`) for unverified commitments, and remove unused duplicate `pages/Login.tsx` + 0-byte placeholder files (with team sign-off).
- **Exit Gate:** `npm run build` passes with zero TypeScript errors; full browser flow (`Login → Support → AI Draft → Create Commitment → Verify → Retain → Recall → Recommend → Approve`) works end-to-end against the unified backend.

### Step 5: Automated Testing & Cleanup
- **Actions:**
  1. Replace the 10 procedural `test_*.py` scripts (including the 2 broken Hindsight scripts) with isolated `pytest` unit + integration tests (mocked Groq/Hindsight + temporary SQLite DBs), keeping optional manual live-smoke tests marked `@pytest.mark.live`.
  2. Add frontend Vitest/Playwright smoke tests for critical user journeys.
  3. Archive/retire standalone duplicate folders (`promisekeeper/`, `PromiseKeeperAI/`, `frontend/backend/`) once all features are verified in the unified repo, and update the root `README.md`.
- **Exit Gate:** `pytest` passes 100% offline; `npm run build` and frontend smoke tests pass.

---

## 3. Rollback & Safety Strategy

- Perform all integration work on a dedicated Git branch (e.g., `feature/unified-integration`) inside `promise-keeper-integration/`.
- Do not delete standalone folders (`promisekeeper/`, `PromiseKeeperAI/`, `customer-support-agent/`, `frontend/backend/`) until the unified branch passes all Phase 5 verification checks and receives team sign-off.
- Keep `VITE_API_MODE=demo` functional as an explicit offline showcase toggle if needed.
