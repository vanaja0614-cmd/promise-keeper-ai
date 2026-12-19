import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import Commitment, Customer, Order, Refund, Ticket


def resolve_customer(db: Session, identifier: int | str) -> Customer | None:
    if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
        item = db.query(Customer).filter(Customer.id == int(identifier)).first()
        if item:
            return item
    return db.query(Customer).filter(Customer.public_id == str(identifier)).first()


def resolve_order(db: Session, identifier: int | str) -> Order | None:
    if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
        item = db.query(Order).filter(Order.id == int(identifier)).first()
        if item:
            return item
    val = str(identifier)
    return db.query(Order).filter((Order.public_id == val) | (Order.order_number == val)).first()


def resolve_refund(db: Session, identifier: int | str) -> Refund | None:
    if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
        item = db.query(Refund).filter(Refund.id == int(identifier)).first()
        if item:
            return item
    return db.query(Refund).filter(Refund.public_id == str(identifier)).first()


def resolve_ticket(db: Session, identifier: int | str) -> Ticket | None:
    if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
        item = db.query(Ticket).filter(Ticket.id == int(identifier)).first()
        if item:
            return item
    return db.query(Ticket).filter(Ticket.public_id == str(identifier)).first()


def resolve_commitment(db: Session, identifier: int | str) -> Commitment | None:
    if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
        item = db.query(Commitment).filter(Commitment.id == int(identifier)).first()
        if item:
            return item
    return db.query(Commitment).filter(Commitment.public_id == str(identifier)).first()


def parse_deadline_to_utc(raw: str) -> datetime:
    cleaned = raw.strip()
    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    for fmt in ("%b %d, %Y · %I:%M %p", "%b %d, %Y, %I:%M %p", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(cleaned, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return datetime.now(timezone.utc)


def safe_json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def customer_to_v1(customer: Customer) -> dict:
    return {
        "id": customer.public_id,
        "name": customer.name,
        "initials": customer.initials,
        "email": customer.email,
        "phone": customer.phone or "",
        "location": customer.location,
        "segment": customer.segment,
        "joined": customer.joined,
        "registration_date": customer.registration_date,
        "risk": customer.risk,
        "avatar_tone": customer.avatar_tone,
        "previous_complaints": customer.previous_complaints,
    }


def order_to_v1(order: Order) -> dict:
    items = [item for item in order.items_text.split("|") if item] if order.items_text else [order.product_name]
    return {
        "id": order.public_id,
        "customer_id": order.customer.public_id if order.customer else str(order.customer_id),
        "date": order.date_label or order.order_date.strftime("%b %d, %Y"),
        "expected_delivery": order.expected_delivery,
        "total": float(order.amount),
        "status": order.delivery_status,
        "payment_status": order.payment_status,
        "refund_status": order.refund_status,
        "replacement_status": order.replacement_status,
        "items": items,
        "tracking": order.tracking_number or "",
    }


def ticket_to_v1(ticket: Ticket) -> dict:
    return {
        "id": ticket.public_id,
        "customer_id": ticket.customer.public_id if ticket.customer else str(ticket.customer_id),
        "order_id": ticket.order.public_id if ticket.order else "",
        "category": ticket.category,
        "description": ticket.issue_description,
        "priority": ticket.priority,
        "employee": ticket.employee,
        "department": ticket.department,
        "created": ticket.created_label or ticket.created_at.strftime("%b %d, %Y · %I:%M %p"),
        "status": ticket.status,
    }


def commitment_to_v1(commitment: Commitment) -> dict:
    return {
        "id": commitment.public_id,
        "customer_id": commitment.customer.public_id if commitment.customer else str(commitment.customer_id),
        "order_id": commitment.order.public_id if commitment.order else "",
        "ticket_id": commitment.ticket.public_id if commitment.ticket else None,
        "promise": commitment.promise_description,
        "owner": commitment.responsible_person or "Support Agent",
        "department": commitment.responsible_department or "Customer Care",
        "deadline": commitment.deadline_label or commitment.due_date.strftime("%b %d, %Y · %I:%M %p"),
        "deadline_date": commitment.deadline_date,
        "status": commitment.status,
        "evidence_status": commitment.verification_status,
        "evidence": commitment.verification_details or "",
        "evidence_reference": commitment.evidence_reference,
        "verified_at": commitment.verified_at_label,
        "created_at": commitment.created_label or commitment.created_at.strftime("%b %d, %Y · %I:%M %p"),
        "history": safe_json_list(commitment.history_json),
    }
