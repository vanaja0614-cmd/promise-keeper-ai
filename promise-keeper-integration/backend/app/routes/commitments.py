import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import ensure_record_access, get_current_user
from app.database import get_db
from app.models import Activity, AuditRecord, Commitment, Refund, User, Verification
from app.schemas import (
    CommitmentCreate,
    CommitmentCreateV1,
    CommitmentOut,
    CommitmentResponse,
    CommitmentUpdate,
    CommitmentUpdateV1,
    VerifyRequest,
)
from app.services.resolvers import (
    commitment_to_v1,
    parse_deadline_to_utc,
    resolve_commitment,
    resolve_customer,
    resolve_order,
    resolve_refund,
    resolve_ticket,
    safe_json_list,
)

router = APIRouter()
router_v1 = APIRouter()
logger = logging.getLogger(__name__)


def _run_automated_evidence_verification(commitment: Commitment, db: Session) -> Commitment:
    now = datetime.now(timezone.utc)

    if commitment.refund_id is not None:
        refund = db.query(Refund).filter(Refund.id == commitment.refund_id).first()
        if refund is None:
            commitment.verification_status = "unverified"
            commitment.status = "Pending"
            commitment.verification_details = "Refund record not found. Fulfillment cannot be verified."
        elif refund.status.lower() == "completed" and refund.completed_at is not None:
            commitment.verification_status = "verified"
            commitment.status = "Fulfilled"
            commitment.verification_details = (
                f"Verified using refund record #{refund.id}. Refund completion timestamp exists."
            )
            if commitment.completed_at is None:
                commitment.completed_at = refund.completed_at
            commitment.verified_at_label = now.strftime("%b %d, %Y · %I:%M %p")
        else:
            due_date = commitment.due_date
            if due_date.tzinfo is None:
                due_date = due_date.replace(tzinfo=timezone.utc)
            if now > due_date:
                commitment.verification_status = "failed"
                commitment.status = "Failed"
                commitment.verification_details = (
                    f"Deadline passed. Refund #{refund.id} currently has status '{refund.status}'. "
                    "No completed refund evidence exists."
                )
            else:
                commitment.verification_status = "unverified"
                commitment.status = "Pending"
                commitment.verification_details = (
                    f"Refund #{refund.id} is currently '{refund.status}'. Waiting for confirmed completion."
                )
    else:
        due_date = commitment.due_date
        if due_date.tzinfo is None:
            due_date = due_date.replace(tzinfo=timezone.utc)
        if now > due_date:
            commitment.verification_status = "failed"
            commitment.status = "Failed"
            commitment.verification_details = "Deadline passed without linked business evidence."
        else:
            commitment.verification_status = "unverified"
            commitment.status = "Pending"
            commitment.verification_details = "No linked business record is available. Manual verification is required."

    history_items = safe_json_list(commitment.history_json)
    history_items.append(f"Automated check: {commitment.status} ({commitment.verification_status})")
    commitment.history_json = json.dumps(history_items)

    db.add(
        AuditRecord(
            entity_type="commitment",
            entity_id=commitment.id,
            action="commitment_verification",
            description=commitment.verification_details,
            actor="PromiseKeeper System",
            details={
                "commitment_status": commitment.status,
                "verification_status": commitment.verification_status,
                "refund_id": commitment.refund_id,
            },
        )
    )
    db.commit()
    db.refresh(commitment)
    return commitment


# ==========================================
# CANONICAL /api/v1/commitments ROUTES
# ==========================================

@router_v1.get("", response_model=list[CommitmentOut])
@router_v1.get("/", response_model=list[CommitmentOut], include_in_schema=False)
def list_commitments_v1(
    customer_id: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Commitment)
    if user.role not in ("admin", "supervisor"):
        query = query.filter((Commitment.owner_user_id == user.id) | (Commitment.owner_user_id.is_(None)))
    if customer_id:
        customer = resolve_customer(db, customer_id)
        if customer is None:
            return []
        ensure_record_access(customer.owner_user_id, user)
        query = query.filter(Commitment.customer_id == customer.id)
    if status_filter:
        query = query.filter(Commitment.status == status_filter)
    return [commitment_to_v1(c) for c in query.order_by(Commitment.id).offset(offset).limit(limit).all()]


@router_v1.post("", response_model=CommitmentOut, status_code=201)
@router_v1.post("/", response_model=CommitmentOut, status_code=201, include_in_schema=False)
def create_commitment_v1(
    payload: CommitmentCreateV1,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, payload.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    ensure_record_access(customer.owner_user_id, user)

    order = resolve_order(db, payload.order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    ticket = None
    if payload.ticket_id:
        ticket = resolve_ticket(db, payload.ticket_id)
        if ticket is None:
            raise HTTPException(status_code=404, detail="Ticket not found")
        ensure_record_access(ticket.owner_user_id, user)

    public_id = f"COM-{242 + db.query(Commitment).count()}"
    commitment = Commitment(
        public_id=public_id,
        customer_id=customer.id,
        order_id=order.id,
        ticket_id=ticket.id if ticket else None,
        promise_description=payload.promise,
        responsible_person=payload.owner,
        responsible_department=payload.department,
        due_date=parse_deadline_to_utc(payload.deadline),
        deadline_label=payload.deadline,
        deadline_date=payload.deadline_date,
        status="Pending",
        verification_status="Not Checked",
        verification_details="No synthetic business record checked yet.",
        created_label=datetime.now(timezone.utc).strftime("%b %d, %Y · %I:%M %p"),
        history_json='["Created as Pending"]',
        owner_user_id=user.id,
    )
    db.add(commitment)
    db.flush()

    db.add(
        AuditRecord(
            entity_type="commitment",
            entity_id=commitment.id,
            action="commitment_created",
            description="New customer support commitment created.",
            actor=user.email,
        )
    )
    db.add(
        Activity(
            public_id=f"ACT-{uuid.uuid4().hex[:12]}",
            title="New commitment created",
            detail=f"{commitment.public_id} · {commitment.promise_description}",
            time_label="Just now",
            tone="brown",
        )
    )
    db.commit()
    db.refresh(commitment)
    return commitment_to_v1(commitment)


@router_v1.patch("/{commitment_id}", response_model=CommitmentOut)
def update_commitment_v1(
    commitment_id: str,
    payload: CommitmentUpdateV1,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    commitment = resolve_commitment(db, commitment_id)
    if commitment is None:
        raise HTTPException(status_code=404, detail="Commitment not found")
    ensure_record_access(commitment.owner_user_id, user)
    if commitment.status in ("Fulfilled", "Failed", "Insufficient Evidence"):
        raise HTTPException(status_code=409, detail="Verified commitments cannot be edited")

    changes = payload.model_dump(exclude_unset=True)
    if "promise" in changes and changes["promise"] is not None:
        commitment.promise_description = changes["promise"]
    if "owner" in changes and changes["owner"] is not None:
        commitment.responsible_person = changes["owner"]
    if "department" in changes and changes["department"] is not None:
        commitment.responsible_department = changes["department"]
    if "deadline" in changes and changes["deadline"] is not None:
        commitment.deadline_label = changes["deadline"]
        commitment.due_date = parse_deadline_to_utc(changes["deadline"])
    if "deadline_date" in changes:
        commitment.deadline_date = changes["deadline_date"]
    if "status" in changes and changes["status"] is not None:
        commitment.status = changes["status"]

    values = safe_json_list(commitment.history_json)
    values.append("Details updated · Just now")
    commitment.history_json = json.dumps(values)

    db.add(
        AuditRecord(
            entity_type="commitment",
            entity_id=commitment.id,
            action="commitment_updated",
            description="Customer support commitment updated.",
            actor=user.email,
        )
    )
    db.commit()
    db.refresh(commitment)
    return commitment_to_v1(commitment)


@router_v1.delete("/{commitment_id}", status_code=204)
def delete_commitment_v1(
    commitment_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    commitment = resolve_commitment(db, commitment_id)
    if commitment is None:
        raise HTTPException(status_code=404, detail="Commitment not found")
    ensure_record_access(commitment.owner_user_id, user)
    if commitment.status in ("Fulfilled", "Failed"):
        raise HTTPException(status_code=409, detail="Verified commitments cannot be deleted")
    db.delete(commitment)
    db.commit()


@router_v1.post("/{commitment_id}/verify", response_model=CommitmentOut)
def verify_commitment_v1(
    commitment_id: str,
    payload: VerifyRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    commitment = resolve_commitment(db, commitment_id)
    if commitment is None:
        raise HTTPException(status_code=404, detail="Commitment not found")
    ensure_record_access(commitment.owner_user_id, user)

    ts = datetime.now(timezone.utc).strftime("%b %d, %Y · %I:%M %p")
    record = Verification(
        public_id=f"VER-{uuid.uuid4().hex[:12]}",
        commitment_id=commitment.id,
        source=payload.source,
        result=payload.result,
        evidence=payload.evidence,
        timestamp_label=ts,
    )
    db.add(record)

    commitment.status = payload.result
    commitment.verification_status = "Insufficient" if payload.result == "Insufficient Evidence" else "Verified"
    commitment.verification_details = payload.evidence
    commitment.evidence_reference = record.public_id
    commitment.verified_at_label = ts
    if payload.result == "Fulfilled" and commitment.completed_at is None:
        commitment.completed_at = datetime.now(timezone.utc)

    values = safe_json_list(commitment.history_json)
    values.append(f"Verified as {payload.result} · {ts}")
    commitment.history_json = json.dumps(values)

    db.add(
        AuditRecord(
            entity_type="commitment",
            entity_id=commitment.id,
            action="commitment_verification",
            description=payload.evidence,
            actor=user.email,
            details={"source": payload.source, "result": payload.result, "verification_id": record.public_id},
        )
    )
    db.commit()
    db.refresh(commitment)
    return commitment_to_v1(commitment)


@router_v1.post("/{commitment_id}/verify-evidence", response_model=CommitmentOut)
def verify_commitment_evidence_v1(
    commitment_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    commitment = resolve_commitment(db, commitment_id)
    if commitment is None:
        raise HTTPException(status_code=404, detail="Commitment not found")
    ensure_record_access(commitment.owner_user_id, user)
    return commitment_to_v1(_run_automated_evidence_verification(commitment, db))


# ==========================================
# COMPATIBILITY /api/commitments ROUTES
# ==========================================

@router.post("/", response_model=CommitmentResponse, status_code=status.HTTP_201_CREATED)
def create_commitment(
    commitment_data: CommitmentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, commitment_data.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)

    ticket = None
    if commitment_data.ticket_id is not None:
        ticket = resolve_ticket(db, commitment_data.ticket_id)
        if ticket is None:
            raise HTTPException(status_code=404, detail="Support ticket not found.")
        if ticket.customer_id != customer.id:
            raise HTTPException(status_code=400, detail="The ticket does not belong to this customer.")

    refund = None
    if commitment_data.refund_id is not None:
        refund = resolve_refund(db, commitment_data.refund_id)
        if refund is None:
            raise HTTPException(status_code=404, detail="Refund not found.")
        if refund.customer_id != customer.id:
            raise HTTPException(status_code=400, detail="The refund does not belong to this customer.")

    order_id = commitment_data.order_id or (ticket.order_id if ticket else None) or (refund.order_id if refund else None)
    commitment = Commitment(
        public_id=f"COM-{242 + db.query(Commitment).count()}",
        customer_id=customer.id,
        ticket_id=ticket.id if ticket else None,
        order_id=order_id,
        refund_id=refund.id if refund else None,
        promise_description=commitment_data.promise_description,
        responsible_person=commitment_data.responsible_person,
        responsible_department=commitment_data.responsible_department,
        due_date=commitment_data.due_date,
        deadline_label=commitment_data.due_date.strftime("%b %d, %Y · %I:%M %p"),
        status="Pending",
        verification_status="unverified",
        history_json='["Created as Pending"]',
        owner_user_id=user.id,
    )
    db.add(commitment)

    try:
        db.flush()
        db.add(
            AuditRecord(
                entity_type="commitment",
                entity_id=commitment.id,
                action="commitment_created",
                description="New customer support commitment created.",
                actor="PromiseKeeper System",
            )
        )
        db.commit()
        db.refresh(commitment)
        return commitment
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not create the commitment.")


@router.get("/", response_model=list[CommitmentResponse])
def get_commitments(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Commitment)
    if user.role not in ("admin", "supervisor"):
        query = query.filter((Commitment.owner_user_id == user.id) | (Commitment.owner_user_id.is_(None)))
    return query.order_by(Commitment.id).offset(offset).limit(limit).all()


@router.get("/{commitment_id}", response_model=CommitmentResponse)
def get_commitment(
    commitment_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    commitment = resolve_commitment(db, commitment_id)
    if commitment is None:
        raise HTTPException(status_code=404, detail="Commitment not found.")
    ensure_record_access(commitment.owner_user_id, user)
    return commitment


@router.put("/{commitment_id}", response_model=CommitmentResponse)
def update_commitment(
    commitment_id: str,
    commitment_data: CommitmentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    commitment = resolve_commitment(db, commitment_id)
    if commitment is None:
        raise HTTPException(status_code=404, detail="Commitment not found.")
    ensure_record_access(commitment.owner_user_id, user)

    update_data = commitment_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(commitment, key, value)
    if "due_date" in update_data and update_data["due_date"] is not None:
        commitment.deadline_label = update_data["due_date"].strftime("%b %d, %Y · %I:%M %p")

    try:
        db.add(
            AuditRecord(
                entity_type="commitment",
                entity_id=commitment.id,
                action="commitment_updated",
                description="Customer support commitment updated.",
                actor="PromiseKeeper System",
            )
        )
        db.commit()
        db.refresh(commitment)
        return commitment
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not update the commitment.")


@router.post("/{commitment_id}/verify", response_model=CommitmentResponse)
def verify_commitment(
    commitment_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    commitment = resolve_commitment(db, commitment_id)
    if commitment is None:
        raise HTTPException(status_code=404, detail="Commitment not found.")
    ensure_record_access(commitment.owner_user_id, user)
    return _run_automated_evidence_verification(commitment, db)
