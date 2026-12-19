import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import ensure_record_access, get_current_user
from app.database import get_db
from app.models import AuditRecord, Customer, Refund, User
from app.schemas import RefundCreate, RefundResponse, RefundUpdate
from app.services.resolvers import resolve_customer, resolve_order, resolve_refund

router = APIRouter()


@router.post("/", response_model=RefundResponse, status_code=status.HTTP_201_CREATED)
@router.post("", response_model=RefundResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_refund(
    refund_data: RefundCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = resolve_order(db, refund_data.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    customer = resolve_customer(db, refund_data.customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)

    if order.customer_id != customer.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The customer does not own this order.")

    if order.amount > 0 and refund_data.amount > order.amount:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Refund amount cannot exceed the original order amount.",
        )

    existing_active = (
        db.query(Refund)
        .filter(
            Refund.order_id == order.id,
            Refund.status.in_(["pending", "processing", "approved", "completed"]),
        )
        .first()
    )
    if existing_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A refund request already exists for this order.",
        )

    refund = Refund(
        public_id=f"REF-{uuid.uuid4().hex[:6].upper()}",
        order_id=order.id,
        customer_id=customer.id,
        amount=refund_data.amount,
        reason=refund_data.reason,
    )
    order.refund_status = "Requested"
    db.add(refund)
    db.flush()
    db.add(
        AuditRecord(
            entity_type="refund",
            entity_id=refund.id,
            action="refund_requested",
            description=refund.reason,
            actor=user.email,
        )
    )

    try:
        db.commit()
        db.refresh(refund)
        return refund
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create this refund due to a database conflict.",
        )


@router.get("/", response_model=list[RefundResponse])
@router.get("", response_model=list[RefundResponse], include_in_schema=False)
def get_refunds(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Refund).join(Customer, Refund.customer_id == Customer.id)
    if user.role not in ("admin", "supervisor"):
        query = query.filter((Customer.owner_user_id == user.id) | (Customer.owner_user_id.is_(None)))
    return query.order_by(Refund.id).offset(offset).limit(limit).all()


@router.get("/{refund_id}", response_model=RefundResponse)
def get_refund(
    refund_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    refund = resolve_refund(db, refund_id)
    if refund is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Refund not found.")
    ensure_record_access(refund.customer.owner_user_id if refund.customer else None, user)
    return refund


@router.put("/{refund_id}", response_model=RefundResponse)
def update_refund(
    refund_id: str,
    refund_data: RefundUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    refund = resolve_refund(db, refund_id)
    if refund is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Refund not found.")
    ensure_record_access(refund.customer.owner_user_id if refund.customer else None, user)

    normalized_status = refund_data.status.strip().lower()
    if normalized_status in ("approved", "completed") and user.role not in ("supervisor", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Supervisor or administrator approval is required to approve or complete refunds.",
        )

    update_data = refund_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(refund, key, value)

    if normalized_status == "completed":
        if refund.completed_at is None:
            refund.completed_at = datetime.now(timezone.utc)
        if refund.order:
            refund.order.refund_status = "Completed"
    elif normalized_status == "approved" and refund.order:
        refund.order.refund_status = "Approved"

    db.add(
        AuditRecord(
            entity_type="refund",
            entity_id=refund.id,
            action=f"refund_{normalized_status}",
            description=f"Refund status updated to {refund.status}",
            actor=user.email,
        )
    )

    try:
        db.commit()
        db.refresh(refund)
        return refund
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Could not update this refund.")
