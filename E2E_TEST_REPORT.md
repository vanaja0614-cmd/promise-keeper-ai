# PromiseKeeper AI — Phase 11 End-to-End (E2E) Test Report

**Test Date:** 2026-12-19  
**Browser Automation Stack:** Headless Google Chrome (`chrome.exe --headless=new --remote-debugging-port=9233 --remote-allow-origins=* --no-proxy-server`) driven over Chrome DevTools Protocol (CDP) via Python `websockets.connect(..., proxy=None)` (`C:\Users\mouni\.gemini\antigravity\brain\9215ac2f-89fd-4de0-bbc7-9c1a68d75f61\scratch\run_e2e_browser.py`), executing against the live FastAPI backend (`http://127.0.0.1:8000`) and Vite React TypeScript frontend (`http://127.0.0.1:5173`).  
**Primary Execution Evidence:** `task-715` (baseline 7-workflow failure diagnosis), `task-771` (isolated `wf3` verification), `task-820` (isolated `wf5` verification), `task-824` (final complete 7-workflow run, 49s total, exit code `0`, `151` API calls).  

> [!NOTE]
> Playwright (`npx playwright` / Python `playwright`) was not pre-installed in the workspace or offline Python environment (`PyPI` access blocked in sandbox), so browser E2E automation was executed in real headless Chromium (`Google Chrome`) via native CDP with live DOM interaction, computed rendering, SQLite DB verification, console/exception capture, network HTTP status logging, and PNG screenshots. Live Groq and Hindsight credentials were loaded strictly in-memory into the backend process environment and were never logged or written to disk.

---

## 1. Final Workflow PASS / FAIL Summary (`task-824`)

| Workflow | Name | Status | Duration (s) | Key Verified Outcome | Screenshot Evidence |
| :--- | :--- | :--- | :---: | :--- | :--- |
| Workflow 1 | Authentication | **PASS** | 4.56s | Protected `/dashboard` redirects unauthenticated users to `/login`; invalid login returns HTTP `401` and renders `.login-error`; registration creates user & enters `/dashboard`; `Sign out` blocks subsequent `/dashboard` access; re-login succeeds | [e2e_wf1_auth_login.png](file:///C:/Users/mouni/.gemini/antigravity/brain/9215ac2f-89fd-4de0-bbc7-9c1a68d75f61/e2e_wf1_auth_login.png), [e2e_wf1_dashboard.png](file:///C:/Users/mouni/.gemini/antigravity/brain/9215ac2f-89fd-4de0-bbc7-9c1a68d75f61/e2e_wf1_dashboard.png) |
| Workflow 2 | Customer Support | **PASS** | 9.06s | `/support` loaded conversation thread; `Draft AI reply` called `POST /api/v1/ai/support` (571 chars generated via Groq + Hindsight); submitting reply appended message (`POST /api/v1/tickets/TKT-5001/messages` `201`) and rendered it visibly in brown bubble styling | [e2e_wf2_support.png](file:///C:/Users/mouni/.gemini/antigravity/brain/9215ac2f-89fd-4de0-bbc7-9c1a68d75f61/e2e_wf2_support.png) |
| Workflow 3 | Customer Memory | **PASS** | 9.59s | `Recall` loaded relevant memory (`HTTP 200`); `Reflect` ran Hindsight reflection for `C-1042` (`HTTP 200`); `Create lesson` persisted `LES-101` (`HTTP 201`); verified customer memory isolation between `C-1042` (`Priya Sharma`) and `C-1038` (`Marcus Chen`) on `/customers` | [e2e_wf3_memory.png](file:///C:/Users/mouni/.gemini/antigravity/brain/9215ac2f-89fd-4de0-bbc7-9c1a68d75f61/e2e_wf3_memory.png) |
| Workflow 4 | Orders & Refunds | **PASS** | 0.98s | Selected `ORD-88213`; short refund reason validation (`< 3` chars) blocked submission; valid refund persisted `REF-A4BB0F` (`POST /api/v1/refunds` `201`) and updated SQLite `orders.refund_status = 'Requested'` | [e2e_wf4_orders.png](file:///C:/Users/mouni/.gemini/antigravity/brain/9215ac2f-89fd-4de0-bbc7-9c1a68d75f61/e2e_wf4_orders.png) |
| Workflow 5 | Support Tickets | **PARTIAL** | 0.83s | Created ticket `Open · TKT-5018` (`POST /api/v1/tickets` `201`) and retrieved/rendered its initial message (`POST /api/v1/tickets/TKT-5018/messages` `201`); **gap**: no UI control exists in `SupportPage` to update an existing ticket's status/priority (only `PATCH /api/v1/tickets/{ticket_id}` exists in backend) | [e2e_wf5_tickets.png](file:///C:/Users/mouni/.gemini/antigravity/brain/9215ac2f-89fd-4de0-bbc7-9c1a68d75f61/e2e_wf5_tickets.png) |
| Workflow 6 | Commitment Verification | **PASS** | 5.08s | Created Pending commitment `COM-246` and manually verified as `Fulfilled` (`POST /api/v1/commitments/COM-246/verify` `200`); created `COM-247` and ran `Auto-verify refund/due date` (`POST /api/v1/commitments/COM-247/verify-evidence` `200`, resolved `Failed`); retained `COM-246` into Hindsight/SQLite memory (`POST /api/v1/memories/retain/COM-246` `201`) | [e2e_wf6_commitments.png](file:///C:/Users/mouni/.gemini/antigravity/brain/9215ac2f-89fd-4de0-bbc7-9c1a68d75f61/e2e_wf6_commitments.png) |
| Workflow 7 | Complete System & Persistence | **PASS** | 7.09s | Verified navigation & non-blank rendering on `/workflow`, `/verification`, `/insights`, `/settings`, `/dashboard`, and `/resolution-intelligence` (live recommendation `HTTP 200`); restarted FastAPI backend with deterministic `JWT_SECRET` and confirmed `/dashboard` reloaded live persisted KPIs `['6', '6', '33%', '50%', '2', '3']` | [e2e_wf7_resolution.png](file:///C:/Users/mouni/.gemini/antigravity/brain/9215ac2f-89fd-4de0-bbc7-9c1a68d75f61/e2e_wf7_resolution.png), [e2e_wf7_dashboard_persisted.png](file:///C:/Users/mouni/.gemini/antigravity/brain/9215ac2f-89fd-4de0-bbc7-9c1a68d75f61/e2e_wf7_dashboard_persisted.png) |

**Result Tally:** **6 PASS, 1 PARTIAL, 0 FAIL, 0 BLOCKED** across all 7 workflows (`task-824`).

---

## 2. Failure History & Root-Cause Analysis (`task-715` through `task-824`)

During end-to-end execution, real defects were uncovered in both the application code and the test harness, isolated, and fixed sequentially:

1. **Workflow 3 (`task-715`) — `POST /api/v1/lessons` returned `HTTP 422` (Application Bug)**
   - **Root Cause:** In `frontend/frontend/src/pages/WorkflowPages.tsx`, `MemoryCenterPage` passed the full unclipped Hindsight reflection text as `observation` when clicking `Create lesson`. Live Hindsight/Groq Markdown reflections exceeded `2000` characters, violating `LessonCreate.observation: str = Field(max_length=2000)` in `promise-keeper-integration/backend/app/schemas.py`.
   - **Fix Applied:** Clamped `observation` to `.slice(0, 2000)` in `WorkflowPages.tsx`.
   - **Verification:** Isolated `wf3` (`task-771`: `PASS` in `11.51s`, `HTTP 201`) and full run `task-824` (`PASS` in `9.59s`, `Lesson LES-101 created.`).

2. **Browser Asset 404 (`task-715`) — `GET /favicon.ico` returned `HTTP 404`**
   - **Root Cause:** `frontend/frontend/index.html` did not define an `<link rel="icon">` entry, causing Chromium to request `/favicon.ico` on initial page load.
   - **Fix Applied:** Added an inline SVG data-URI favicon in `frontend/frontend/index.html`.
   - **Verification:** Zero `404` responses in `task-742`, `task-771`, `task-820`, and `task-824`.

3. **Workflow 7 (`task-715`) — `net::ERR_CONNECTION_REFUSED` on `POST /api/v1/recommendations` + backend restart `401` (Harness Timing Bug)**
   - **Root Cause:** Two issues combined in `task-715`:
     - First, the test runner started the backend with `SECRET_KEY` instead of `JWT_SECRET`, causing `auth.py` to generate an ephemeral per-process JWT secret (`JWT_SECRET not configured; using an ephemeral per-process development secret`) so the browser's `sessionStorage` token returned `401` after backend restart (`e2e_backend_restart.log`).
     - Second, the runner navigated away from `/resolution-intelligence` using a fixed `asyncio.sleep(0.5)` while `POST /api/v1/recommendations` was still in-flight, and killed the backend immediately afterward.
   - **Fix Applied:** Passed `JWT_SECRET` in `run_e2e_browser.py`, added event-driven `CDPClient.wait_for_api("/api/v1/recommendations", ...)` waiting for the live HTTP response + DOM completion, and removed fixed sleeps around Hindsight/recommendation calls.

4. **Workflow 3 (`task-742`) — Customer isolation check referenced `C-1039` (Test Selector Mismatch)**
   - **Root Cause:** `promisekeeper.db` seeds Marcus Chen as `C-1038` (not `C-1039`) and the sidebar label in `Sidebar.tsx` is `"Customers"` (not `"Customer Profiles"`).
   - **Fix Applied:** Updated `run_e2e_browser.py` to select `"Customers"` and compare `C-1042` (`Priya Sharma`) vs `C-1038` (`Marcus Chen`).

5. **Visual Defects Observed in Screenshots (`task-742`) — Blank Agent Message Text & Horizontal Commitments Table (Application CSS Bugs)**
   - **Root Cause A (Support Conversation Bubbles):** In `frontend/frontend/src/styles/premium.css`, `.message>div { background: var(--parchment); }` appeared *after* `.message--agent>div { background: var(--brown); color: var(--parchment); }` with equal CSS specificity, causing agent messages (`PromiseKeeper Assistant`) to render cream `#FAF2DF` text on cream `#FAF2DF` background.
   - **Root Cause B (Commitments Table Layout):** In `premium.css`, `.commitment-grid { grid-template-columns: 1fr 1.15fr .9fr 1fr 100px }` targeted the outer `.data-table` container instead of `.commitment-grid .table-row`, laying commitment rows out horizontally across columns instead of stacking vertically.
   - **Fix Applied:** Updated `premium.css` so `.message.message--agent>div` overrides `.message>div` with `var(--brown)` background/border, and scoped `.commitment-grid .table-row` in both desktop and `@media(max-width:640px)` rules. Verified in `e2e_wf2_support.png`, `e2e_wf5_tickets.png`, and `e2e_wf6_commitments.png`.

6. **Workflow 5 (`task-807`) — Newly created ticket message disappeared from UI (Application Async Race Bug)**
   - **Root Cause:** In `AllPages.tsx`, `SupportPage` opens a `useEffect(() => void loadTicketMessages(ticket.id), [ticket?.id])` as soon as `addTicket()` sets `TKT-5018`, concurrently with `addMessage(created.id, ticketDescription)`. When `GET /api/v1/tickets/TKT-5018/messages` (`200 OK`, empty `[]`) overlapped with `POST /api/v1/tickets/TKT-5018/messages` (`201 Created`) (`e2e_backend.log` lines 89–91), `loadTicketMessages()` overwrote `messages` with `[...current.filter(m => m.ticketId !== ticketId), ...mapped]`, erasing the just-created message from React state.
   - **Fix Applied:** Updated `loadTicketMessages` in `frontend/frontend/src/context/PromiseKeeperContext.tsx` to preserve any client-appended/newer messages for `ticketId` whose IDs are not yet in `fetched` when merging state.
   - **Verification:** Rebuilt frontend (`vite build` passed), verified isolated `wf5` (`task-820`: `1.09s`, `TKT-5018` message rendered), and re-ran full suite `task-824`.

---

## 3. Infrastructure & Environment Checks

- **CDP WebSocket & Proxy Bypass:** Verified `websockets.connect(ws_url, proxy=None)` connects cleanly to Chromium `--remote-debugging-port=9233 --remote-allow-origins=* --no-proxy-server`, bypassing `HTTP_PROXY`/`HTTPS_PROXY` (`127.0.0.1:58448`).
- **Database Schema Verification (`orders` & `refunds`):** Verified against `promisekeeper.db` (`app/models.py`) using `orders.public_id` and `refunds JOIN orders ON refunds.order_id = orders.id ORDER BY refunds.id DESC`: `ORD-88213` updated to `refund_status = 'Requested'` and refund `REF-A4BB0F` persisted.
- **Browser Console, Exceptions & Network Errors (`task-824`):**
  - Total Backend API Calls Logged: `151` (`200 OK` / `201 Created`, plus 1 expected `401`).
  - Uncaught Page Exceptions: `0` (`[]`).
  - Console Warnings: `0` (`[]`).
  - Network Failures: `0` (`[]`).
  - Unexpected HTTP Errors (`>= 400`): `0` (`[]`).
  - Expected Negative Test Error: `POST http://127.0.0.1:8000/api/v1/auth/login` -> `401 Unauthorized` (intentional invalid-password check in Workflow 1).
- **Backend Server Logs:** Clean execution in `e2e_backend.log` (lines 1–122) and post-restart `e2e_backend_restart.log` (lines 1–39, all `200 OK`).

---

## 4. Files Modified During Phase 11

| File | Reason |
| :--- | :--- |
| [WorkflowPages.tsx](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/src/pages/WorkflowPages.tsx) | Clamp `Create lesson` observation text to 2000 chars to satisfy `LessonCreate` backend validation (`HTTP 422` fix) |
| [index.html](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/index.html) | Add inline SVG favicon to eliminate `/favicon.ico` `HTTP 404` error |
| [premium.css](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/src/styles/premium.css) | Fix `.message.message--agent>div` specificity contrast bug and `.commitment-grid .table-row` grid row layout bug |
| [PromiseKeeperContext.tsx](file:///c:/Users/mouni/Downloads/Customer-support-agent/frontend/frontend/src/context/PromiseKeeperContext.tsx) | Merge existing ticket messages by `id` in `loadTicketMessages` so concurrent `GET` never overwrites an `addMessage` `POST` |
| [run_e2e_browser.py](file:///C:/Users/mouni/.gemini/antigravity/brain/9215ac2f-89fd-4de0-bbc7-9c1a68d75f61/scratch/run_e2e_browser.py) | Browser CDP E2E test harness with proxy bypass, `JWT_SECRET` persistence test, SQLite schema queries, `--only` isolated rerun mode, and event-driven API/DOM waits |

---

## 5. Remaining Blockers / Open Gaps

- **Workflow 5 (`SupportPage` Ticket Update UI):** `PATCH /api/v1/tickets/{ticket_id}` is implemented and passes backend integration tests (`Phase 10`), and ticket creation (`POST /api/v1/tickets`) plus message retrieval/creation work end-to-end in the React UI. However, `SupportPage` (`AllPages.tsx`) does not include a status/priority update control for existing tickets, so ticket updates cannot be performed from the browser UI (`PARTIAL`).
- **Playwright Package:** Because `npx playwright` / Python `playwright` could not be installed offline in the test environment, E2E execution used native headless Chrome via CDP (`run_e2e_browser.py`) rather than `@playwright/test`.
