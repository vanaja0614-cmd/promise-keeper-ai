import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import ensure_record_access, get_current_user
from app.database import get_db
from app.models import Activity, AuditRecord, Commitment, Memory, User
from app.schemas import ApprovalRequest, RecommendationRequest
from app.services.hindsight_service import recall_memory
from app.services.resolvers import (
    commitment_to_v1,
    parse_deadline_to_utc,
    resolve_customer,
    resolve_order,
)

router_v1 = APIRouter()
logger = logging.getLogger(__name__)


@router_v1.post("")
@router_v1.post("/", include_in_schema=False)
def recommend(
    payload: RecommendationRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    recalled = (
        db.query(Memory)
        .filter(Memory.category == payload.category)
        .order_by(Memory.relevance.desc())
        .all()
    )
    successful = next((m for m in recalled if m.outcome == "Successful"), None)
    failed = next((m for m in recalled if m.outcome == "Failed"), None)

    cloud_hits: list[str] = []
    customer = resolve_customer(db, payload.customer_id)
    if customer:
        try:
            cloud = recall_memory(customer_id=customer.public_id, query=payload.issue)
            cloud_hits = [getattr(item, "text", "") for item in getattr(cloud, "results", [])[:2]]
        except Exception:
            logger.debug("Hindsight cloud recall unavailable during recommendation; using SQLite memories.")

    action = (
        "Offer a cross-warehouse replacement only after delivery evidence is confirmed."
        if successful
        else "Escalate for evidence review before making a new promise."
    )
    reason = (
        "Recommendation combines verified operational memories with Hindsight customer history."
        if cloud_hits
        else "Recommendation uses available verified memory patterns."
    )
    return {
        "suggested_action": action,
        "reason": reason,
        "supporting_memories": [m.public_id for m in recalled[:3]],
        "successful_memory": successful.public_id if successful else None,
        "failed_memory": failed.public_id if failed else None,
        "confidence": max([m.relevance for m in recalled[:3]], default=0),
        "human_approval_required": True,
        "hindsight_context": cloud_hits,
    }


@router_v1.post("/approve")
def approve(
    payload: ApprovalRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.add(
        Activity(
            public_id=f"ACT-{uuid.uuid4().hex[:12]}",
            title="Recommendation decision",
            detail="Approved" if payload.approved else "Rejected",
            time_label="Just now",
            tone="green" if payload.approved else "red",
        )
    )
    db.commit()

    if not payload.approved:
        return {"approved": False, "commitment": None}

    if not all([payload.customer_id, payload.order_id, payload.owner, payload.department, payload.deadline]):
        raise HTTPException(
            status_code=422,
            detail="customer_id, order_id, owner, department and deadline are required",
        )

    customer = resolve_customer(db, payload.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    ensure_record_access(customer.owner_user_id, user)

    order = resolve_order(db, payload.order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    commitment = Commitment(
        public_id=f"COM-{242 + db.query(Commitment).count()}",
        customer_id=customer.id,
        order_id=order.id,
        promise_description=payload.suggested_action,
        responsible_person=payload.owner,
        responsible_department=payload.department,
        due_date=parse_deadline_to_utc(payload.deadline),
        deadline_label=payload.deadline,
        status="Pending",
        verification_status="Not Checked",
        verification_details="No synthetic business record checked yet.",
        created_label=datetime.now(timezone.utc).strftime("%b %d, %Y · %I:%M %p"),
        history_json='["Created from approved recommendation"]',
        owner_user_id=user.id,
    )
    db.add(commitment)
    db.flush()
    db.add(
        AuditRecord(
            entity_type="commitment",
            entity_id=commitment.id,
            action="recommendation_approved",
            description=commitment.promise_description,
            actor=user.email,
        )
    )
    db.commit()
    db.refresh(commitment)
    return {"approved": True, "commitment": commitment_to_v1(commitment)}
