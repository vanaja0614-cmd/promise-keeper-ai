import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import ensure_record_access, get_current_user
from app.database import get_db
from app.models import Activity, Message, Ticket, User
from app.schemas import (
    MessageCreate,
    MessageOut,
    TicketCreate,
    TicketCreateV1,
    TicketOut,
    TicketResponse,
    TicketUpdate,
)
from app.services.hindsight_service import retain_memory
from app.services.resolvers import resolve_customer, resolve_order, resolve_ticket, ticket_to_v1

router = APIRouter()
router_v1 = APIRouter()
logger = logging.getLogger(__name__)


def retain_ticket_memory(
    customer_tag_id: str,
    ticket_id: str | int,
    issue_description: str,
    order_id: str | int | None = None,
) -> None:
    try:
        content = f"Customer support ticket #{ticket_id}. Issue reported: {issue_description}."
        if order_id is not None:
            content += f" Related order: {order_id}."
        retain_memory(
            customer_id=customer_tag_id,
            content=content,
            context=f"PromiseKeeper support ticket #{ticket_id}",
        )
    except Exception:
        logger.warning("Hindsight ticket retention skipped/unavailable for ticket %s", ticket_id)


# ==========================================
# CANONICAL /api/v1/tickets ROUTES
# ==========================================

@router_v1.get("", response_model=list[TicketOut])
@router_v1.get("/", response_model=list[TicketOut], include_in_schema=False)
def list_tickets_v1(
    customer_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Ticket)
    if user.role not in ("admin", "supervisor"):
        query = query.filter((Ticket.owner_user_id == user.id) | (Ticket.owner_user_id.is_(None)))
    if customer_id:
        customer = resolve_customer(db, customer_id)
        if customer is None:
            return []
        ensure_record_access(customer.owner_user_id, user)
        query = query.filter(Ticket.customer_id == customer.id)
    return [ticket_to_v1(t) for t in query.order_by(Ticket.id).offset(offset).limit(limit).all()]


@router_v1.post("", response_model=TicketOut, status_code=201)
@router_v1.post("/", response_model=TicketOut, status_code=201, include_in_schema=False)
def create_ticket_v1(
    payload: TicketCreateV1,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, payload.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    ensure_record_access(customer.owner_user_id, user)

    order = None
    if payload.order_id:
        order = resolve_order(db, payload.order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        if order.customer_id != customer.id:
            raise HTTPException(status_code=400, detail="The customer does not own this order.")

    public_id = f"TKT-{5013 + db.query(Ticket).count()}"
    ticket = Ticket(
        public_id=public_id,
        customer_id=customer.id,
        order_id=order.id if order else None,
        category=payload.category,
        issue_description=payload.description,
        priority=payload.priority,
        employee=payload.employee,
        department=payload.department,
        created_label=datetime.now(timezone.utc).strftime("%b %d, %Y · %I:%M %p"),
        status="Open",
        owner_user_id=user.id,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    db.add(
        Activity(
            public_id=f"ACT-{uuid.uuid4().hex[:12]}",
            title="Complaint ticket created",
            detail=f"{ticket.public_id} · {ticket.category}",
            time_label="Just now",
            tone="brown",
        )
    )
    db.commit()

    background_tasks.add_task(
        retain_ticket_memory,
        customer.public_id,
        ticket.public_id,
        ticket.issue_description,
        order.public_id if order else None,
    )
    return ticket_to_v1(ticket)


@router_v1.patch("/{ticket_id}", response_model=TicketOut)
def patch_ticket_v1(
    ticket_id: str,
    payload: TicketUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ticket = resolve_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    ensure_record_access(ticket.owner_user_id, user)

    changes = payload.model_dump(exclude_unset=True)
    if "priority" in changes and changes["priority"] is not None:
        ticket.priority = changes["priority"]
    if "status" in changes and changes["status"] is not None:
        ticket.status = changes["status"]

    db.commit()
    db.refresh(ticket)
    return ticket_to_v1(ticket)


@router_v1.get("/{ticket_id}/messages", response_model=list[MessageOut])
def list_ticket_messages(
    ticket_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ticket = resolve_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    ensure_record_access(ticket.owner_user_id, user)
    msgs = db.query(Message).filter(Message.ticket_id == ticket.id).order_by(Message.id).all()
    return [
        {
            "id": m.public_id,
            "ticket_id": ticket.public_id,
            "sender": m.sender,
            "text": m.text,
            "time": m.time_label,
        }
        for m in msgs
    ]


@router_v1.post("/{ticket_id}/messages", response_model=MessageOut, status_code=201)
def add_ticket_message(
    ticket_id: str,
    payload: MessageCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ticket = resolve_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    ensure_record_access(ticket.owner_user_id, user)
    message = Message(
        public_id=f"MSG-{uuid.uuid4().hex[:12]}",
        ticket_id=ticket.id,
        sender=payload.sender,
        text=payload.text,
        time_label=datetime.now(timezone.utc).strftime("%I:%M %p"),
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return {
        "id": message.public_id,
        "ticket_id": ticket.public_id,
        "sender": message.sender,
        "text": message.text,
        "time": message.time_label,
    }


# ==========================================
# COMPATIBILITY /api/tickets ROUTES
# ==========================================

@router.post("/", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
def create_ticket(
    ticket_data: TicketCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, ticket_data.customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)

    if ticket_data.order_id is not None:
        order = resolve_order(db, ticket_data.order_id)
        if order is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
        if order.customer_id != customer.id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The customer does not own this order.")

    ticket = Ticket(
        public_id=f"TKT-{5013 + db.query(Ticket).count()}",
        customer_id=customer.id,
        order_id=ticket_data.order_id,
        issue_description=ticket_data.issue_description,
        priority=ticket_data.priority,
        owner_user_id=user.id,
    )
    db.add(ticket)
    try:
        db.commit()
        db.refresh(ticket)
        background_tasks.add_task(
            retain_ticket_memory,
            customer.public_id,
            ticket.id,
            ticket.issue_description,
            ticket.order_id,
        )
        return ticket
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Could not create the support ticket.")


@router.get("/", response_model=list[TicketResponse])
def get_tickets(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Ticket)
    if user.role not in ("admin", "supervisor"):
        query = query.filter((Ticket.owner_user_id == user.id) | (Ticket.owner_user_id.is_(None)))
    return query.order_by(Ticket.id).offset(offset).limit(limit).all()


@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket(
    ticket_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ticket = resolve_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")
    ensure_record_access(ticket.owner_user_id, user)
    return ticket


@router.put("/{ticket_id}", response_model=TicketResponse)
def update_ticket(
    ticket_id: str,
    ticket_data: TicketUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ticket = resolve_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")
    ensure_record_access(ticket.owner_user_id, user)

    update_data = ticket_data.model_dump(exclude_unset=True)
    if "customer_id" in update_data:
        customer = resolve_customer(db, update_data["customer_id"])
        if customer is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    if "order_id" in update_data and update_data["order_id"] is not None:
        order = resolve_order(db, update_data["order_id"])
        if order is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
        resulting_customer_id = update_data.get("customer_id", ticket.customer_id)
        if order.customer_id != resulting_customer_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The customer does not own this order.")

    for key, value in update_data.items():
        setattr(ticket, key, value)

    try:
        db.commit()
        db.refresh(ticket)
        return ticket
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Could not update the support ticket.")
