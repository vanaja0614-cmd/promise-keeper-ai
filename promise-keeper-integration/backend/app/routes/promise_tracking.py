import json
import logging
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import ensure_record_access, get_current_user
from app.database import get_db
from app.models import AuditRecord, Commitment, User
from app.schemas import CustomerMessageRequest, PromiseRequest, PromiseStatusRequest
from app.services.ai_exceptions import AIAuthError, AIConfigurationError, AIError, AITimeoutError
from app.services.customer_context_service import get_customer_context
from app.services.hindsight_service import reflect_memory, retain_memory
from app.services.resolvers import (
    resolve_commitment,
    resolve_customer,
    resolve_order,
    safe_json_list,
)
from app.services.support_ai_service import generate_support_response

router = APIRouter()
logger = logging.getLogger(__name__)


def _commitment_to_promise_dict(c: Commitment) -> dict:
    return {
        "id": c.id,
        "public_id": c.public_id,
        "customer_id": c.customer.public_id if c.customer else str(c.customer_id),
        "order_id": c.order.public_id if c.order else "",
        "promise_description": c.promise_description,
        "promised_by": c.due_date.date().isoformat(),
        "status": c.status,
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "status_updated_at": c.completed_at.isoformat() if c.completed_at else None,
    }


@router.post("/promise/track")
def track_promise(
    request: PromiseRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Store a customer promise in SQLAlchemy Commitment table and retain in Hindsight memory."""
    try:
        parsed_date = date.fromisoformat(request.promised_by)
    except ValueError:
        raise HTTPException(status_code=400, detail="promised_by must be a valid ISO date (YYYY-MM-DD).")

    customer = resolve_customer(db, request.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)

    order = resolve_order(db, request.order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")

    due_dt = datetime(parsed_date.year, parsed_date.month, parsed_date.day, 23, 59, tzinfo=timezone.utc)
    commitment = Commitment(
        public_id=f"COM-{242 + db.query(Commitment).count()}",
        customer_id=customer.id,
        order_id=order.id,
        promise_description=request.promise_description,
        responsible_person=user.name,
        responsible_department="Customer Care",
        due_date=due_dt,
        deadline_label=parsed_date.isoformat(),
        status="Pending",
        verification_status="Not Checked",
        history_json='["Created via /promise/track as Pending"]',
        owner_user_id=user.id,
    )
    db.add(commitment)
    db.flush()
    db.add(
        AuditRecord(
            entity_type="commitment",
            entity_id=commitment.id,
            action="promise_tracked",
            description=commitment.promise_description,
            actor=user.email,
        )
    )
    db.commit()
    db.refresh(commitment)

    memory_retained = False
    try:
        retain_memory(
            customer_id=customer.public_id,
            content=(
                f"Support agent promised {request.promise_description} "
                f"for order {order.public_id} by {request.promised_by}."
            ),
            context="Support promise tracking",
        )
        memory_retained = True
    except Exception:
        logger.warning("Hindsight retain skipped/unavailable during /promise/track for %s", customer.public_id)

    return {
        "success": True,
        "message": "Customer promise stored successfully!",
        "promise_id": commitment.id,
        "public_id": commitment.public_id,
        "customer_id": customer.public_id,
        "order_id": order.public_id,
        "promised_by": request.promised_by,
        "memory_retained": memory_retained,
    }


@router.get("/promise/check")
def check_promises(
    customer_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Split a customer's pending promises into overdue and upcoming lists."""
    customer = resolve_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)

    query = db.query(Commitment).filter(Commitment.customer_id == customer.id)
    if user.role not in ("admin", "supervisor"):
        query = query.filter((Commitment.owner_user_id == user.id) | (Commitment.owner_user_id.is_(None)))
    promises = query.order_by(Commitment.due_date.asc()).all()
    today = date.today()
    overdue_promises = []
    upcoming_promises = []

    for c in promises:
        if c.status.lower() != "pending":
            continue
        item = _commitment_to_promise_dict(c)
        if c.due_date.date() < today:
            overdue_promises.append(item)
        else:
            upcoming_promises.append(item)

    return {
        "success": True,
        "customer_id": customer.public_id,
        "checked_on": today.isoformat(),
        "overdue_count": len(overdue_promises),
        "upcoming_count": len(upcoming_promises),
        "overdue_promises": overdue_promises,
        "upcoming_promises": upcoming_promises,
    }


@router.put("/promise/status")
def change_promise_status(
    request: PromiseStatusRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Update a promise status and record outcome learning in Hindsight."""
    allowed_map = {
        "Pending": "Pending",
        "Fulfilled": "Fulfilled",
        "Missed": "Failed",
        "Failed": "Failed",
    }
    if request.status not in allowed_map:
        raise HTTPException(status_code=400, detail="Status must be Pending, Fulfilled, Missed, or Failed.")

    commitment = resolve_commitment(db, request.promise_id)
    if commitment is None:
        raise HTTPException(status_code=404, detail="Promise not found.")
    ensure_record_access(commitment.owner_user_id, user)

    canonical_status = allowed_map[request.status]
    if commitment.status == canonical_status:
        return {
            "success": True,
            "message": "Promise already has this status. No duplicate memory created.",
            "promise_id": commitment.id,
            "customer_id": commitment.customer.public_id if commitment.customer else str(commitment.customer_id),
            "status": request.status,
        }

    commitment.status = canonical_status
    commitment.completed_at = datetime.now(timezone.utc)
    if canonical_status in ("Fulfilled", "Failed"):
        commitment.verification_status = "Verified"
        commitment.verified_at_label = commitment.completed_at.strftime("%b %d, %Y · %I:%M %p")

    history = safe_json_list(commitment.history_json)
    history.append(f"Status updated to {canonical_status} via /promise/status")
    commitment.history_json = json.dumps(history)

    db.add(
        AuditRecord(
            entity_type="commitment",
            entity_id=commitment.id,
            action="promise_status_updated",
            description=f"Status updated to {canonical_status}",
            actor=user.email,
        )
    )
    db.commit()
    db.refresh(commitment)

    cust_code = commitment.customer.public_id if commitment.customer else str(commitment.customer_id)
    order_code = commitment.order.public_id if commitment.order else ""
    try:
        retain_memory(
            customer_id=cust_code,
            content=(
                f"The promise to {commitment.promise_description} for order {order_code} "
                f"for customer {cust_code} was marked as {request.status}. "
                f"The original deadline was {commitment.due_date.date().isoformat()}."
            ),
            context="Promise outcome learning",
        )
    except Exception:
        logger.warning("Hindsight outcome retain skipped/unavailable for promise %s", commitment.public_id)

    return {
        "success": True,
        "message": "Promise status updated!",
        "promise_id": commitment.id,
        "public_id": commitment.public_id,
        "customer_id": cust_code,
        "order_id": order_code,
        "status": request.status,
    }


@router.get("/promise/history")
def promise_history(
    customer_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)

    query = db.query(Commitment).filter(Commitment.customer_id == customer.id)
    if user.role not in ("admin", "supervisor"):
        query = query.filter((Commitment.owner_user_id == user.id) | (Commitment.owner_user_id.is_(None)))
    promises = query.order_by(Commitment.created_at.desc()).all()
    serialized = [_commitment_to_promise_dict(c) for c in promises]
    return {
        "success": True,
        "customer_id": customer.public_id,
        "total_promises": len(serialized),
        "promises": serialized,
    }


@router.get("/customer/insights")
def customer_insights(
    customer_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)

    query = db.query(Commitment).filter(Commitment.customer_id == customer.id)
    if user.role not in ("admin", "supervisor"):
        query = query.filter((Commitment.owner_user_id == user.id) | (Commitment.owner_user_id.is_(None)))
    promises = query.order_by(Commitment.created_at.desc()).all()
    serialized = [_commitment_to_promise_dict(c) for c in promises]
    verified_summary = [
        {
            "order_id": item["order_id"],
            "description": item["promise_description"],
            "deadline": item["promised_by"],
            "status": item["status"],
            "verified_status_timestamp": item["status_updated_at"],
        }
        for item in serialized
    ]

    try:
        reflection = reflect_memory(
            customer_id=customer.public_id,
            query=(
                "Analyze only recurring customer concerns and general support patterns. "
                "Suggest useful future support actions. Do not report individual order "
                "statuses, exact dates, deadlines, or fulfillment timestamps."
            ),
        )
        insights_text = getattr(reflection, "text", str(reflection))
    except Exception:
        logger.warning("Hindsight reflect unavailable for /customer/insights (%s)", customer.public_id)
        insights_text = "Hindsight reflection is unavailable; showing verified SQLite promise history only."

    return {
        "success": True,
        "customer_id": customer.public_id,
        "total_promises": len(serialized),
        "promise_history": serialized,
        "verified_promise_summary": verified_summary,
        "learning_insights": insights_text,
    }


@router.post("/customer/personalized-response")
def personalized_response(
    request: CustomerMessageRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, request.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)

    promises = (
        db.query(Commitment)
        .filter(Commitment.customer_id == customer.id)
        .order_by(Commitment.due_date.asc())
        .all()
    )
    verified_promises = [
        {
            "order_id": c.order.public_id if c.order else "",
            "description": c.promise_description,
            "deadline": c.due_date.date().isoformat(),
            "current_status": c.status,
        }
        for c in promises
    ]

    try:
        retain_memory(
            customer_id=customer.public_id,
            content=(
                f"Customer {customer.public_id} explicitly said: {request.message}. "
                "Store this as a customer interaction."
            ),
            context="Customer's actual message",
        )
    except Exception:
        logger.warning("Hindsight retain skipped during personalized-response for %s", customer.public_id)

    try:
        reflection = reflect_memory(
            customer_id=customer.public_id,
            query=(
                f"The customer has sent this latest message: {request.message}\n\n"
                f"Verified current promise records: {verified_promises}\n\n"
                "Draft a helpful, empathetic response using only verified statuses and deadlines."
            ),
        )
        reply_text = getattr(reflection, "text", str(reflection))
    except Exception:
        try:
            db_context = get_customer_context(customer.id, db)
            reply_text = generate_support_response(customer.public_id, request.message, db_context)
        except AIConfigurationError:
            raise HTTPException(
                status_code=503,
                detail="Neither Hindsight nor Groq AI service is configured.",
            )
        except AIAuthError:
            raise HTTPException(
                status_code=502,
                detail="External AI provider authentication failed.",
            )
        except AITimeoutError:
            raise HTTPException(
                status_code=504,
                detail="External AI request timed out.",
            )
        except AIError:
            raise HTTPException(
                status_code=503,
                detail="External AI services are temporarily unavailable.",
            )

    return {
        "success": True,
        "customer_id": customer.public_id,
        "customer_message": request.message,
        "verified_promises": verified_promises,
        "personalized_response": reply_text,
    }
