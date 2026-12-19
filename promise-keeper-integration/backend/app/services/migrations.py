import logging
from datetime import datetime, timezone

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app.database import Base

logger = logging.getLogger(__name__)

CURRENT_MIGRATION_VERSION = "0001_unified_schema"


def _ensure_legacy_columns(engine: Engine) -> list[str]:
    """Safely add missing additive columns when upgrading an existing legacy SQLite DB."""
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    applied_changes: list[str] = []

    additive_columns: dict[str, list[tuple[str, str]]] = {
        "customers": [
            ("public_id", "VARCHAR(30)"),
            ("initials", "VARCHAR(10) NOT NULL DEFAULT 'PK'"),
            ("location", "VARCHAR(120) NOT NULL DEFAULT 'Unknown'"),
            ("segment", "VARCHAR(30) NOT NULL DEFAULT 'Regular'"),
            ("joined", "VARCHAR(30) NOT NULL DEFAULT ''"),
            ("registration_date", "VARCHAR(30) NOT NULL DEFAULT ''"),
            ("risk", "VARCHAR(20) NOT NULL DEFAULT 'Low'"),
            ("avatar_tone", "VARCHAR(30) NOT NULL DEFAULT 'brown'"),
            ("previous_complaints", "INTEGER NOT NULL DEFAULT 0"),
            ("owner_user_id", "INTEGER"),
        ],
        "orders": [
            ("public_id", "VARCHAR(50)"),
            ("items_text", "TEXT NOT NULL DEFAULT ''"),
            ("date_label", "VARCHAR(30) NOT NULL DEFAULT ''"),
            ("expected_delivery", "VARCHAR(30) NOT NULL DEFAULT ''"),
            ("payment_status", "VARCHAR(30) NOT NULL DEFAULT 'Paid'"),
            ("refund_status", "VARCHAR(30) NOT NULL DEFAULT 'None'"),
            ("replacement_status", "VARCHAR(30) NOT NULL DEFAULT 'None'"),
        ],
        "refunds": [
            ("public_id", "VARCHAR(30)"),
        ],
        "tickets": [
            ("public_id", "VARCHAR(30)"),
            ("category", "VARCHAR(50) NOT NULL DEFAULT 'General'"),
            ("employee", "VARCHAR(120) NOT NULL DEFAULT 'Maya Lopez'"),
            ("department", "VARCHAR(50) NOT NULL DEFAULT 'Customer Care'"),
            ("created_label", "VARCHAR(50) NOT NULL DEFAULT ''"),
            ("owner_user_id", "INTEGER"),
        ],
        "commitments": [
            ("public_id", "VARCHAR(30)"),
            ("order_id", "INTEGER"),
            ("deadline_label", "VARCHAR(50) NOT NULL DEFAULT ''"),
            ("deadline_date", "BIGINT"),
            ("evidence_reference", "VARCHAR(100)"),
            ("verified_at_label", "VARCHAR(50)"),
            ("history_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("created_label", "VARCHAR(50) NOT NULL DEFAULT ''"),
            ("owner_user_id", "INTEGER"),
        ],
    }

    with engine.begin() as conn:
        for table_name, columns in additive_columns.items():
            if table_name not in existing_tables:
                continue
            existing_cols = {col["name"] for col in inspector.get_columns(table_name)}
            for col_name, col_ddl in columns:
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}"))
                    applied_changes.append(f"{table_name}.{col_name}")

        # Backfill public_id for any legacy rows that existed prior to unification
        backfill_specs = [
            ("customers", "C-LEG-"),
            ("orders", "ORD-LEG-"),
            ("refunds", "REF-LEG-"),
            ("tickets", "TKT-LEG-"),
            ("commitments", "COM-LEG-"),
        ]
        for table_name, prefix in backfill_specs:
            if table_name in existing_tables:
                conn.execute(
                    text(
                        f"UPDATE {table_name} SET public_id = :prefix || id "
                        f"WHERE public_id IS NULL OR public_id = ''"
                    ),
                    {"prefix": prefix},
                )
                if table_name == "orders":
                    conn.execute(
                        text(
                            "UPDATE orders SET public_id = order_number "
                            "WHERE public_id LIKE 'ORD-LEG-%' AND order_number IS NOT NULL AND order_number != ''"
                        )
                    )
                conn.execute(
                    text(
                        f"CREATE UNIQUE INDEX IF NOT EXISTS ix_{table_name}_public_id "
                        f"ON {table_name} (public_id)"
                    )
                )

    return applied_changes


def run_migrations(engine: Engine) -> dict:
    """Idempotently apply unified schema creation, additive legacy upgrades, and version tracking."""
    # Ensure all models are imported before metadata.create_all
    from app import models  # noqa: F401

    added_columns = _ensure_legacy_columns(engine)
    Base.metadata.create_all(bind=engine)

    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version VARCHAR(64) PRIMARY KEY,
                    applied_at VARCHAR(64) NOT NULL
                )
                """
            )
        )
        existing = conn.execute(
            text("SELECT version FROM schema_migrations WHERE version = :v"),
            {"v": CURRENT_MIGRATION_VERSION},
        ).fetchone()
        if existing is None:
            conn.execute(
                text("INSERT INTO schema_migrations (version, applied_at) VALUES (:v, :ts)"),
                {"v": CURRENT_MIGRATION_VERSION, "ts": datetime.now(timezone.utc).isoformat()},
            )

    if added_columns:
        logger.info("Applied additive schema columns: %s", ", ".join(added_columns))

    return {
        "version": CURRENT_MIGRATION_VERSION,
        "added_columns": added_columns,
        "tables": inspect(engine).get_table_names(),
    }
