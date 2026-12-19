import shutil
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core.security import hash_password
from app.database import configure_engine
from app.models import (
    Activity,
    AuditRecord,
    Commitment,
    Customer,
    Lesson,
    Memory,
    Message,
    Notification,
    Order,
    Preference,
    Refund,
    ResolutionRecord,
    RevokedToken,
    Ticket,
    User,
    Verification,
)
from app.services.legacy_importer import import_legacy_promisekeeper_db, import_legacy_promises_db
from app.services.migrations import run_migrations

BACKEND_ROOT = Path(__file__).resolve().parent


def _make_session(db_file: Path):
    eng = configure_engine(f"sqlite:///{db_file.as_posix()}")
    run_migrations(eng)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    return eng, Session


def test_schema_tables_foreign_keys_and_indexes(tmp_path: Path):
    db_file = tmp_path / "schema_test.db"
    eng, Session = _make_session(db_file)
    try:
        inspector = inspect(eng)
        tables = set(inspector.get_table_names())
        expected = {
            "users", "preferences", "revoked_tokens", "customers", "orders",
            "refunds", "tickets", "messages", "commitments", "verifications",
            "resolution_records", "audit_records", "memories", "lessons",
            "activities", "notifications", "schema_migrations",
        }
        assert expected.issubset(tables)

        with Session() as db:
            fk_state = db.execute(text("PRAGMA foreign_keys")).scalar()
            assert fk_state == 1
            mig = db.execute(text("SELECT version FROM schema_migrations")).fetchone()
            assert mig is not None and mig[0] == "0001_unified_schema"

        # Verify critical indexes exist
        commitment_indexes = {ix["name"] for ix in inspector.get_indexes("commitments")}
        assert "ix_commitments_customer_id" in commitment_indexes
        assert "ix_commitments_due_date" in commitment_indexes
        assert "ix_commitments_status" in commitment_indexes
    finally:
        eng.dispose()


def test_crud_relationships_and_allowed_deletes(tmp_path: Path):
    db_file = tmp_path / "crud_test.db"
    eng, Session = _make_session(db_file)
    try:
        with Session() as db:
            # CREATE across all core entities
            user = User(name="DB Tester", email="dbtester@example.com", password_hash=hash_password("Pass1234!"))
            db.add(user)
            db.flush()

            pref = Preference(user_id=user.id, display_name="DB Tester", email=user.email)
            rev = RevokedToken(jti=uuid.uuid4().hex, user_id=user.id)
            cust = Customer(public_id="C-9001", name="Asha Rao", initials="AR", email="asha@example.com", phone="555-0100")
            db.add_all([pref, rev, cust])
            db.flush()

            order = Order(
                public_id="ORD-9001", order_number="ORD-9001", customer_id=cust.id,
                product_name="Monitor", items_text="Monitor|HDMI Cable", amount=Decimal("399.99"),
                delivery_status="Delayed", tracking_number="TRK-9001",
            )
            db.add(order)
            db.flush()

            refund = Refund(
                public_id="REF-9001", order_id=order.id, customer_id=cust.id,
                amount=Decimal("399.99"), reason="Screen flicker", status="pending",
            )
            ticket = Ticket(
                public_id="TKT-9001", customer_id=cust.id, order_id=order.id,
                category="Damage", issue_description="Monitor flickers on boot", priority="High",
            )
            db.add_all([refund, ticket])
            db.flush()

            msg = Message(public_id="MSG-9001", ticket_id=ticket.id, sender="customer", text="Flickering screen", time_label="10:00 AM")
            com = Commitment(
                public_id="COM-9001", customer_id=cust.id, order_id=order.id, ticket_id=ticket.id,
                refund_id=refund.id, promise_description="Process full refund",
                due_date=datetime(2026, 12, 25, 18, 0, tzinfo=timezone.utc), status="Pending",
            )
            res = ResolutionRecord(ticket_id=ticket.id, problem_category="Hardware", action_taken="Approved refund", success=True)
            db.add_all([msg, com, res])
            db.flush()

            ver = Verification(public_id="VER-9001", commitment_id=com.id, source="Billing", result="Fulfilled", evidence="Refund posted", timestamp_label="Just now")
            mem = Memory(
                public_id="MEM-9001", customer_id=cust.id, issue="Monitor flicker",
                category="Damage", action="Refund", department="Billing",
                resolution_method="Direct refund", outcome="Successful", relevance=90,
                lesson="Verify display logs early.", date_label="Dec 19, 2026",
            )
            les = Lesson(
                public_id="LES-9001", title="Hardware refund rule", observation="Confirmed defects refund fastest.",
                supporting_memory_ids='["MEM-9001"]', pattern="Successful", improvement="Fast-track defect refunds.",
                created_label="Dec 19, 2026",
            )
            act = Activity(public_id="ACT-9001", title="Refund verified", detail="COM-9001", time_label="Now", tone="green")
            notif = Notification(public_id="NOT-9001", title="Done", detail="COM-9001 complete", time_label="Now", unread=True)
            audit = AuditRecord(entity_type="commitment", entity_id=com.id, action="verified", actor="dbtester@example.com")
            db.add_all([ver, mem, les, act, notif, audit])
            db.commit()

            # READ via ORM relationships
            loaded_cust = db.query(Customer).filter(Customer.public_id == "C-9001").one()
            assert len(loaded_cust.orders) == 1
            assert len(loaded_cust.refunds) == 1
            assert len(loaded_cust.tickets) == 1
            assert len(loaded_cust.commitments) == 1
            assert len(loaded_cust.memories) == 1
            assert loaded_cust.tickets[0].messages[0].text == "Flickering screen"
            assert loaded_cust.commitments[0].verifications[0].result == "Fulfilled"
            assert user.preference.display_name == "DB Tester"

            # UPDATE
            loaded_cust.orders[0].delivery_status = "Refunded"
            loaded_cust.commitments[0].status = "Fulfilled"
            db.commit()
            assert db.query(Order).filter(Order.public_id == "ORD-9001").one().delivery_status == "Refunded"

            # DELETE allowed: cascade delete of commitment removes verifications
            db.delete(loaded_cust.commitments[0])
            db.commit()
            assert db.query(Verification).filter(Verification.public_id == "VER-9001").first() is None
    finally:
        eng.dispose()


def test_invalid_relationships_check_constraints_and_duplicates(tmp_path: Path):
    db_file = tmp_path / "constraints_test.db"
    eng, Session = _make_session(db_file)
    try:
        with Session() as db:
            # Invalid FK: Order referencing missing customer_id=9999
            db.add(Order(public_id="ORD-BAD", order_number="ORD-BAD", customer_id=9999, product_name="X", amount=Decimal("10.00")))
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

            cust = Customer(public_id="C-DUP", name="Dup User", email="dup@example.com")
            db.add(cust)
            db.commit()

            # Duplicate email
            db.add(Customer(public_id="C-DUP2", name="Dup User 2", email="dup@example.com"))
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

            # CheckConstraint: negative order amount
            db.add(Order(public_id="ORD-NEG", order_number="ORD-NEG", customer_id=cust.id, product_name="X", amount=Decimal("-5.00")))
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

            # CheckConstraint: memory relevance > 100
            db.add(Memory(
                public_id="MEM-BAD", customer_id=cust.id, issue="x", category="Refund",
                action="x", department="Billing", resolution_method="x",
                outcome="Successful", relevance=150, lesson="x", date_label="Today",
            ))
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

            # FK delete protection: cannot delete Customer referenced by an Order
            valid_ord = Order(public_id="ORD-OK", order_number="ORD-OK", customer_id=cust.id, product_name="Cable", amount=Decimal("12.00"))
            db.add(valid_ord)
            db.commit()

            db.delete(cust)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        eng.dispose()


def test_transaction_rollback_leaves_no_partial_state(tmp_path: Path):
    db_file = tmp_path / "rollback_test.db"
    eng, Session = _make_session(db_file)
    try:
        with Session() as db:
            # Step 1: valid customer insert
            db.add(Customer(public_id="C-RB1", name="Rollback Cust", email="rb1@example.com"))
            db.flush()
            # Step 2: invalid order insert in same transaction
            db.add(Order(public_id="ORD-RB", order_number="ORD-RB", customer_id=99999, product_name="Fail", amount=Decimal("5.00")))
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

            # Neither record may exist after rollback
            assert db.query(Customer).filter(Customer.public_id == "C-RB1").first() is None
            assert db.query(Order).filter(Order.public_id == "ORD-RB").first() is None
    finally:
        eng.dispose()


def test_restart_persistence_across_engine_disposal(tmp_path: Path):
    db_file = tmp_path / "restart_persist.db"

    # Boot 1: write and update records, then shut down engine completely
    eng1, Session1 = _make_session(db_file)
    with Session1() as db:
        c = Customer(public_id="C-PERSIST", name="Persistent User", email="persist@example.com")
        db.add(c)
        db.flush()
        o = Order(public_id="ORD-PERSIST", order_number="ORD-PERSIST", customer_id=c.id, product_name="Keyboard", amount=Decimal("99.50"))
        db.add(o)
        db.flush()
        com = Commitment(
            public_id="COM-PERSIST", customer_id=c.id, order_id=o.id,
            promise_description="Deliver before Friday",
            due_date=datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc), status="Pending",
        )
        db.add(com)
        db.commit()
        com.status = "Fulfilled"
        db.commit()
    eng1.dispose()

    # Boot 2: fresh engine & re-run migrations (simulate server restart)
    eng2, Session2 = _make_session(db_file)
    try:
        with Session2() as db:
            persisted_c = db.query(Customer).filter(Customer.public_id == "C-PERSIST").one()
            assert persisted_c.name == "Persistent User"
            assert persisted_c.orders[0].order_number == "ORD-PERSIST"
            assert persisted_c.commitments[0].status == "Fulfilled"
    finally:
        eng2.dispose()


def test_legacy_backups_upgrade_and_idempotent_import(tmp_path: Path):
    pk_bak = BACKEND_ROOT / "backups" / "promisekeeper.legacy.bak.db"
    pr_bak = BACKEND_ROOT / "backups" / "promises.legacy.bak.db"
    assert pk_bak.exists() and pr_bak.exists()

    # 1. Test in-place upgrade of a copy of legacy promisekeeper.db
    upgraded_copy = tmp_path / "upgraded_legacy.db"
    shutil.copy2(pk_bak, upgraded_copy)
    eng_up, Session_up = _make_session(upgraded_copy)
    try:
        with Session_up() as db:
            customers = db.query(Customer).order_by(Customer.id).all()
            assert len(customers) == 2
            assert customers[0].public_id == "C-LEG-1"
            assert db.query(Order).count() == 2
            assert db.query(Refund).count() == 1
            assert db.query(Ticket).count() == 3
            assert db.query(Commitment).count() == 1
    finally:
        eng_up.dispose()

    # 2. Test importing both legacy DBs into a unified DB (and idempotency on 2nd run)
    unified_db = tmp_path / "unified_imported.db"
    eng_uni, Session_uni = _make_session(unified_db)
    try:
        with Session_uni() as db:
            s1 = import_legacy_promisekeeper_db(pk_bak, db)
            s2 = import_legacy_promises_db(pr_bak, db)
            assert s1["customers"] == 2 and s1["orders"] == 2 and s1["commitments"] == 1
            assert s2["customers"] == 1 and s2["orders"] == 2 and s2["commitments"] == 2

            # Verify mapped statuses from promises.db ("Missed" -> "Failed")
            cust_1003 = db.query(Customer).filter(Customer.public_id == "CUST-1003").one()
            statuses = sorted(c.status for c in cust_1003.commitments)
            assert statuses == ["Failed", "Fulfilled"]

            # Second run must be completely idempotent (0 new rows)
            s1_again = import_legacy_promisekeeper_db(pk_bak, db)
            s2_again = import_legacy_promises_db(pr_bak, db)
            assert sum(s1_again.values()) == 0
            assert sum(s2_again.values()) == 0
    finally:
        eng_uni.dispose()
