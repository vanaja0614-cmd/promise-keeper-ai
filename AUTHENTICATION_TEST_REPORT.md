# PromiseKeeper AI — Phase 5 Authentication Test Report

**Date:** 2026-12-19  
**Test Suites Executed:**
1. `python -m pytest promise-keeper-integration/backend/test_unified_api.py promise-keeper-integration/backend/test_auth.py -v`
2. Live Uvicorn HTTP auth verification on `http://127.0.0.1:8012`
3. Frontend TypeScript + Vite build: `npm --prefix frontend/frontend run build`

---

## 1. Automated Pytest Results (`16 passed` in `11.05s`)

### Authentication & Authorization Suite ([`test_auth.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/test_auth.py))

| Test Case | Requirement Covered | Result |
|---|---|---|
| `test_argon2_password_hashing_and_never_plaintext` | Argon2id hashing (`$argon2`), verification, never plaintext | **PASSED** |
| `test_valid_and_invalid_login_and_inactive_user` | Valid login (`200`), wrong password (`401`), nonexistent email (`401`), deactivated user (`401`), no password/hash in JSON response | **PASSED** |
| `test_missing_malformed_and_expired_tokens_rejected` | Missing token (`401`), malformed JWT (`401`), and expired JWT (`401`) across 19 protected endpoints | **PASSED** |
| `test_logout_revokes_token_immediately` | `POST /api/v1/auth/logout` (`200`) revokes `jti`; immediate reuse on `/me` & `/customers` rejected (`401 Token has been revoked`) | **PASSED** |
| `test_role_based_restrictions_and_no_client_escalation` | Client-supplied `role="admin"` ignored on register (`agent` assigned); `agent` blocked (`403`) on audit/admin routes; `supervisor` allowed audit (`200`) and blocked on admin (`403`); `admin` allowed (`200`) | **PASSED** |
| `test_ownership_prevents_accessing_another_users_records` | Agent B receives `403 Forbidden` (and filtered list exclusion) when attempting to access, edit, message, verify, delete, or run AI/promise checks on Agent A's customer, ticket, or commitment | **PASSED** |
| `test_rate_limiting_on_login_and_registration` | 6th consecutive login attempt returns `429`; 6th consecutive registration attempt returns `429` | **PASSED** |

### Regression Integration Suite ([`test_unified_api.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/test_unified_api.py))

| Test Case | Result |
|---|---|
| `test_health_and_root` | **PASSED** |
| `test_auth_protection_login_and_me` | **PASSED** |
| `test_admin_diagnostic_routes_require_admin` | **PASSED** |
| `test_customers_orders_and_refunds_parity` | **PASSED** |
| `test_tickets_and_messages` | **PASSED** |
| `test_commitments_automated_and_manual_verification` | **PASSED** |
| `test_promise_tracking_and_overdue_routes` | **PASSED** |
| `test_memories_lessons_recommendations_and_ops` | **PASSED** |
| `test_ai_support_unconfigured_and_mocked` | **PASSED** |

---

## 2. Live Uvicorn HTTP Verification (`127.0.0.1:8012`)

| Check | HTTP Method & Path | Observed Status & Output |
|---|---|---|
| Missing token | `GET /api/v1/customers` | `401` |
| User registration | `POST /api/v1/auth/register` | `200` (`role: "agent"`) |
| Invalid password login | `POST /api/v1/auth/login` | `401` |
| Valid login | `POST /api/v1/auth/login` | `200` |
| Authenticated profile | `GET /api/v1/auth/me` | `200` |
| Agent access to supervisor audit route | `GET /api/audit/` | `403` |
| Agent access to admin diagnostic route | `GET /database/tables` | `403` |
| Logout | `POST /api/v1/auth/logout` | `200` |
| Reuse token after logout | `GET /api/v1/auth/me` | `401 {'detail': 'Token has been revoked'}` |

---

## 3. Frontend Build & TypeScript Verification

Command: `npm --prefix frontend/frontend run build` (`tsc -b && vite build`)

```text
vite v8.4.4 building client environment for production...
transforming...
✓ 2246 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                   0.57 kB │ gzip:   0.32 kB
dist/assets/index-BYjbzeXe.css   40.81 kB │ gzip:   8.04 kB
dist/assets/index-CjkiRxfg.js   364.99 kB │ gzip: 108.36 kB
✓ built in 2.33s
```

*(Note: Live browser E2E UI testing of the React login/logout flow against the running backend is queued for Phase 6 End-to-End Integration & Testing.)*
