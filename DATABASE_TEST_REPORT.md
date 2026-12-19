# PromiseKeeper AI — Phase 6 Database Test Report

**Date:** 2026-12-19  
**Test Suites Executed:**
1. `python -m pytest promise-keeper-integration/backend/test_database.py promise-keeper-integration/backend/test_unified_api.py promise-keeper-integration/backend/test_auth.py -v`
2. Live multi-process Uvicorn restart persistence & legacy import check (`verify_db_restart.py`)

---

## 1. Automated Pytest Results (`22 passed` in `10.70s`)

### Database Validation Suite ([`test_database.py`](file:///c:/Users/mouni/Downloads/Customer-support-agent/promise-keeper-integration/backend/test_database.py))

| Test Case | Scenarios Verified | Result |
|---|---|---|
| `test_schema_tables_foreign_keys_and_indexes` | All 17 tables created, `PRAGMA foreign_keys == 1` active, `schema_migrations` version `0001_unified_schema` recorded, commitment indexes present | **PASSED** |
| `test_crud_relationships_and_allowed_deletes` | Create & read across all 16 business/auth tables, ORM relationship traversal (`customer.orders/refunds/tickets/commitments/memories`, `ticket.messages`, `commitment.verifications`, `user.preference`), updates persisted, cascade delete on `Commitment` → `Verification` | **PASSED** |
| `test_invalid_relationships_check_constraints_and_duplicates` | `IntegrityError` on missing FK `customer_id=9999`, duplicate `Customer.email`, negative `Order.amount`, out-of-range `Memory.relevance=150`, and FK delete block when `Customer` has linked `Order` | **PASSED** |
| `test_transaction_rollback_leaves_no_partial_state` | Valid `Customer` insert flushed + invalid `Order` insert in same transaction → `db.rollback()` leaves zero partial rows | **PASSED** |
| `test_restart_persistence_across_engine_disposal` | Write + update + `engine.dispose()`, reopen brand-new engine & re-run `run_migrations()`, verify persisted `Customer`, `Order`, and `Fulfilled` `Commitment` | **PASSED** |
| `test_legacy_backups_upgrade_and_idempotent_import` | In-place additive upgrade of `promisekeeper.legacy.bak.db` copy + idempotent import of both `promisekeeper.legacy.bak.db` and `promises.legacy.bak.db` (`Missed` → `Failed`), 0 new rows on 2nd pass | **PASSED** |

Plus full regression pass across `test_unified_api.py` (9 tests) and `test_auth.py` (7 tests): **22 / 22 PASSED**.

---

## 2. Live Legacy Migration & Uvicorn Restart Persistence Verification

Observed output from running two separate Uvicorn server processes (`:8013` → terminate → `:8014`) against `promise-keeper-integration/backend/promisekeeper.db`:

```text
Migration: 0001_unified_schema tables: 17
Legacy imports promisekeeper.db: {'customers': 2, 'orders': 2, 'refunds': 1, 'tickets': 3, 'commitments': 1, 'resolutions': 1, 'audit': 2}
Legacy imports promises.db: {'customers': 1, 'orders': 2, 'commitments': 2}
Boot 1 created commitment: COM-246
Boot 2 counts -> customers: 8 orders: 8 refunds: 2 tickets: 5 commitments: 5 memories: 2
LIVE RESTART PERSISTENCE VERIFIED OK!
```

Confirmed after server restart on Boot 2:
- **8 customers** (5 synthetic demo + 2 from `promisekeeper.db` + 1 `CUST-1003` from `promises.db`)
- **8 orders** (4 demo + 2 `PK-1001`/`PK-1002` + 2 `ORD-1003`/`ORD-1004`)
- **2 refunds** (1 demo + 1 from `promisekeeper.db`)
- **5 tickets** (2 demo + 3 from `promisekeeper.db`)
- **5 commitments** (1 demo + 1 from `promisekeeper.db` + 2 from `promises.db` + `COM-246` created live on Boot 1)
- **2 memories** (demo operational memories)
