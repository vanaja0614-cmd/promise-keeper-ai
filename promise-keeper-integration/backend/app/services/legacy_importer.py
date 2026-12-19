import json
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy.orm import Session

from app.models import (
    AuditRecord,
    Commitment,
    Customer,
    Order,
    Refund,
    ResolutionRecord,
    Ticket,
)


def _parse_dt(raw: str | None) -> datetime:
    if not raw:
        return datetime.now(timezone.utc)
    cleaned = raw.strip().replace(" ", "T")
    try:
        dt = datetime.fromisoformat(cleaned)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.now(timezone.utc)


def import_legacy_promisekeeper_db(source_path: Path, db: Session) -> dict:
    """Safely and idempotently import records from legacy promisekeeper.db (read-only source)."""
    if not source_path.exists():
        return {"skipped": True, "reason": "source not found"}

    con = sqlite3.connect(f"file:{source_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    stats = {"customers": 0, "orders": 0, "refunds": 0, "tickets": 0, "commitments": 0, "resolutions": 0, "audit": 0}

    try:
        cust_id_map: dict[int, Customer] = {}
        for row in con.execute("SELECT * FROM customers ORDER BY id").fetchall():
            email = row["email"].lower()
            existing = db.query(Customer).filter(Customer.email == email).first()
            if existing:
                cust_id_map[row["id"]] = existing
                continue
            parts = [p[0].upper() for p in row["name"].split() if p]
            obj = Customer(
                public_id=f"C-LEG-{row['id']}",
                name=row["name"],
                initials="".join(parts[:2]) or "PK",
                email=email,
                phone=row["phone"],
                created_at=_parse_dt(row["created_at"]),
            )
            db.add(obj)
            db.flush()
            cust_id_map[row["id"]] = obj
            stats["customers"] += 1

        order_id_map: dict[int, Order] = {}
        for row in con.execute("SELECT * FROM orders ORDER BY id").fetchall():
            existing = db.query(Order).filter(Order.order_number == row["order_number"]).first()
            if existing:
                order_id_map[row["id"]] = existing
                continue
            cust = cust_id_map[row["customer_id"]]
            obj = Order(
                public_id=row["order_number"],
                order_number=row["order_number"],
                customer_id=cust.id,
                product_name=row["product_name"],
                items_text=row["product_name"],
                amount=Decimal(str(row["amount"])),
                order_date=_parse_dt(row["order_date"]),
                delivery_status=row["delivery_status"] or "processing",
                tracking_number=row["tracking_number"],
            )
            db.add(obj)
            db.flush()
            order_id_map[row["id"]] = obj
            stats["orders"] += 1

        refund_id_map: dict[int, Refund] = {}
        for row in con.execute("SELECT * FROM refunds ORDER BY id").fetchall():
            pub = f"REF-LEG-{row['id']}"
            existing = db.query(Refund).filter(Refund.public_id == pub).first()
            if existing:
                refund_id_map[row["id"]] = existing
                continue
            obj = Refund(
                public_id=pub,
                order_id=order_id_map[row["order_id"]].id,
                customer_id=cust_id_map[row["customer_id"]].id,
                amount=Decimal(str(row["amount"])),
                reason=row["reason"],
                status=row["status"] or "pending",
                initiated_at=_parse_dt(row["initiated_at"]),
                completed_at=_parse_dt(row["completed_at"]) if row["completed_at"] else None,
                transaction_reference=row["transaction_reference"],
            )
            db.add(obj)
            db.flush()
            refund_id_map[row["id"]] = obj
            stats["refunds"] += 1

        ticket_id_map: dict[int, Ticket] = {}
        for row in con.execute("SELECT * FROM tickets ORDER BY id").fetchall():
            pub = f"TKT-LEG-{row['id']}"
            existing = db.query(Ticket).filter(Ticket.public_id == pub).first()
            if existing:
                ticket_id_map[row["id"]] = existing
                continue
            obj = Ticket(
                public_id=pub,
                customer_id=cust_id_map[row["customer_id"]].id,
                order_id=order_id_map[row["order_id"]].id if row["order_id"] else None,
                issue_description=row["issue_description"],
                priority=row["priority"] or "medium",
                status=row["status"] or "open",
                created_at=_parse_dt(row["created_at"]),
                updated_at=_parse_dt(row["updated_at"]),
            )
            db.add(obj)
            db.flush()
            ticket_id_map[row["id"]] = obj
            stats["tickets"] += 1

        for row in con.execute("SELECT * FROM commitments ORDER BY id").fetchall():
            pub = f"COM-LEG-{row['id']}"
            if db.query(Commitment).filter(Commitment.public_id == pub).first():
                continue
            ticket = ticket_id_map[row["ticket_id"]]
            obj = Commitment(
                public_id=pub,
                customer_id=cust_id_map[row["customer_id"]].id,
                order_id=ticket.order_id,
                ticket_id=ticket.id,
                refund_id=refund_id_map[row["refund_id"]].id if row["refund_id"] else None,
                promise_description=row["promise_description"],
                responsible_person=row["responsible_person"],
                responsible_department=row["responsible_department"],
                due_date=_parse_dt(row["due_date"]),
                deadline_label=_parse_dt(row["due_date"]).strftime("%b %d, %Y · %I:%M %p"),
                status=(row["status"] or "Pending").title(),
                verification_status=row["verification_status"] or "unverified",
                verification_details=row["verification_details"],
                created_at=_parse_dt(row["created_at"]),
                completed_at=_parse_dt(row["completed_at"]) if row["completed_at"] else None,
                history_json='["Imported from legacy promisekeeper.db"]',
            )
            db.add(obj)
            stats["commitments"] += 1

        for row in con.execute("SELECT * FROM resolution_records ORDER BY id").fetchall():
            tkt = ticket_id_map[row["ticket_id"]]
            exists = (
                db.query(ResolutionRecord)
                .filter(
                    ResolutionRecord.ticket_id == tkt.id,
                    ResolutionRecord.action_taken == row["action_taken"],
                )
                .first()
            )
            if exists:
                continue
            db.add(
                ResolutionRecord(
                    ticket_id=tkt.id,
                    problem_category=row["problem_category"],
                    action_taken=row["action_taken"],
                    outcome=row["outcome"],
                    success=bool(row["success"]) if row["success"] is not None else None,
                    lessons_learned=row["lessons_learned"],
                    created_at=_parse_dt(row["created_at"]),
                )
            )
            stats["resolutions"] += 1

        for row in con.execute("SELECT * FROM audit_records ORDER BY id").fetchall():
            marker = f"legacy_pk_audit:{row['id']}"
            exists = db.query(AuditRecord).filter(AuditRecord.actor == marker).first()
            if exists:
                continue
            details = None
            if row["details"]:
                try:
                    details = json.loads(row["details"])
                except Exception:
                    details = {"raw": row["details"]}
            db.add(
                AuditRecord(
                    entity_type=row["entity_type"],
                    entity_id=row["entity_id"],
                    action=row["action"],
                    description=row["description"],
                    actor=marker,
                    details=details,
                    created_at=_parse_dt(row["created_at"]),
                )
            )
            stats["audit"] += 1

        db.commit()
        return stats
    except Exception:
        db.rollback()
        raise
    finally:
        con.close()


def import_legacy_promises_db(source_path: Path, db: Session) -> dict:
    """Safely and idempotently import records from legacy PromiseKeeperAI promises.db (read-only source)."""
    if not source_path.exists():
        return {"skipped": True, "reason": "source not found"}

    con = sqlite3.connect(f"file:{source_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    stats = {"customers": 0, "orders": 0, "commitments": 0}

    try:
        for row in con.execute("SELECT * FROM promises ORDER BY id").fetchall():
            cust_code = row["customer_id"]
            cust = db.query(Customer).filter(Customer.public_id == cust_code).first()
            if cust is None:
                cust = Customer(
                    public_id=cust_code,
                    name=f"Customer {cust_code}",
                    initials="CU",
                    email=f"{cust_code.lower()}@legacy.promisekeeper.local",
                )
                db.add(cust)
                db.flush()
                stats["customers"] += 1

            ord_code = row["order_id"]
            order = db.query(Order).filter((Order.public_id == ord_code) | (Order.order_number == ord_code)).first()
            if order is None:
                order = Order(
                    public_id=ord_code,
                    order_number=ord_code,
                    customer_id=cust.id,
                    product_name="Legacy Imported Order",
                    items_text="Legacy Imported Order",
                    amount=Decimal("0.00"),
                    delivery_status="processing",
                )
                db.add(order)
                db.flush()
                stats["orders"] += 1

            pub = f"COM-PR-{row['id']}"
            if db.query(Commitment).filter(Commitment.public_id == pub).first():
                continue

            raw_status = row["status"] or "Pending"
            mapped_status = "Failed" if raw_status == "Missed" else raw_status
            due_dt = _parse_dt(f"{row['promised_by']}T23:59:00+00:00")
            db.add(
                Commitment(
                    public_id=pub,
                    customer_id=cust.id,
                    order_id=order.id,
                    promise_description=row["promise_description"],
                    responsible_person="Support Agent",
                    responsible_department="Customer Care",
                    due_date=due_dt,
                    deadline_label=row["promised_by"],
                    status=mapped_status,
                    verification_status="Verified" if mapped_status in ("Fulfilled", "Failed") else "Not Checked",
                    created_at=_parse_dt(row["created_at"]),
                    completed_at=_parse_dt(row["status_updated_at"]) if row["status_updated_at"] else None,
                    history_json=f'["Imported from legacy promises.db ({raw_status})"]',
                )
            )
            stats["commitments"] += 1

        db.commit()
        return stats
    except Exception:
        db.rollback()
        raise
    finally:
        con.close()
