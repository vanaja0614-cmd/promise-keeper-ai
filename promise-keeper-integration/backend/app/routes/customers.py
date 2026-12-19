import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import ensure_record_access, get_current_user, require_admin
from app.database import get_db
from app.models import Customer, User
from app.schemas import CustomerCreate, CustomerOut, CustomerResponse, CustomerUpdate
from app.services.resolvers import customer_to_v1, resolve_customer

router = APIRouter()
router_v1 = APIRouter()


def _make_initials(name: str) -> str:
    parts = [p[0].upper() for p in name.strip().split() if p]
    return "".join(parts[:2]) or "PK"


def _create_customer_record(customer_data: CustomerCreate, db: Session, owner_user_id: int | None = None) -> Customer:
    public_id = f"C-{1050 + db.query(Customer).count()}-{uuid.uuid4().hex[:4].upper()}"
    customer = Customer(
        public_id=public_id,
        name=customer_data.name,
        initials=_make_initials(customer_data.name),
        email=str(customer_data.email).lower(),
        phone=customer_data.phone,
        location=customer_data.location,
        segment=customer_data.segment,
        owner_user_id=owner_user_id,
    )
    db.add(customer)
    try:
        db.commit()
        db.refresh(customer)
        return customer
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A customer with this email already exists.",
        )


# ==========================================
# CANONICAL /api/v1/customers ROUTES
# ==========================================

@router_v1.get("", response_model=list[CustomerOut])
@router_v1.get("/", response_model=list[CustomerOut], include_in_schema=False)
def list_customers_v1(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Customer)
    if user.role not in ("admin", "supervisor"):
        query = query.filter((Customer.owner_user_id == user.id) | (Customer.owner_user_id.is_(None)))
    items = query.order_by(Customer.id).offset(offset).limit(limit).all()
    return [customer_to_v1(c) for c in items]


@router_v1.get("/{customer_id}", response_model=CustomerOut)
def get_customer_v1(
    customer_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    ensure_record_access(customer.owner_user_id, user)
    return customer_to_v1(customer)


@router_v1.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
@router_v1.post("/", response_model=CustomerOut, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_customer_v1(
    customer_data: CustomerCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return customer_to_v1(_create_customer_record(customer_data, db, owner_user_id=user.id))


# ==========================================
# COMPATIBILITY /api/customers ROUTES
# ==========================================

@router.post("/", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(
    customer_data: CustomerCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return _create_customer_record(customer_data, db, owner_user_id=user.id)


@router.get("/", response_model=list[CustomerResponse])
def get_customers(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Customer)
    if user.role not in ("admin", "supervisor"):
        query = query.filter((Customer.owner_user_id == user.id) | (Customer.owner_user_id.is_(None)))
    return query.order_by(Customer.id).offset(offset).limit(limit).all()


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)
    return customer


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: str,
    customer_data: CustomerUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)

    update_data = customer_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(customer, key, value)

    try:
        db.commit()
        db.refresh(customer)
        return customer
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The updated email may already belong to another customer.",
        )


@router.delete("/{customer_id}")
def delete_customer(
    customer_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    customer = resolve_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    has_related_records = (
        db.query(Customer)
        .filter(Customer.id == customer.id)
        .filter(
            (Customer.orders.any())
            | (Customer.refunds.any())
            | (Customer.tickets.any())
            | (Customer.commitments.any())
        )
        .first()
    )
    if has_related_records:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a customer who has related records.",
        )

    db.delete(customer)
    db.commit()
    return {"message": "Customer deleted successfully."}
