from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import ensure_record_access, get_current_user, require_admin
from app.database import get_db
from app.models import Customer, Order, User
from app.schemas import OrderCreate, OrderOut, OrderResponse, OrderUpdate
from app.services.resolvers import order_to_v1, resolve_customer, resolve_order

router = APIRouter()
router_v1 = APIRouter()


def _create_order_record(order_data: OrderCreate, db: Session, user: User) -> Order:
    customer = resolve_customer(db, order_data.customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)

    order = Order(
        public_id=order_data.order_number,
        order_number=order_data.order_number,
        customer_id=customer.id,
        product_name=order_data.product_name,
        items_text=order_data.product_name,
        amount=order_data.amount,
        delivery_status=order_data.delivery_status,
        tracking_number=order_data.tracking_number,
        expected_delivery=order_data.expected_delivery,
        payment_status=order_data.payment_status,
    )
    db.add(order)
    try:
        db.commit()
        db.refresh(order)
        return order
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An order with this order number may already exist.",
        )


# ==========================================
# CANONICAL /api/v1/orders ROUTES
# ==========================================

@router_v1.get("", response_model=list[OrderOut])
@router_v1.get("/", response_model=list[OrderOut], include_in_schema=False)
def list_orders_v1(
    customer_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Order).join(Customer, Order.customer_id == Customer.id)
    if user.role not in ("admin", "supervisor"):
        query = query.filter((Customer.owner_user_id == user.id) | (Customer.owner_user_id.is_(None)))
    if customer_id:
        customer = resolve_customer(db, customer_id)
        if customer is None:
            return []
        ensure_record_access(customer.owner_user_id, user)
        query = query.filter(Order.customer_id == customer.id)
    return [order_to_v1(o) for o in query.order_by(Order.id).offset(offset).limit(limit).all()]


@router_v1.get("/{order_id}", response_model=OrderOut)
def get_order_v1(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = resolve_order(db, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    ensure_record_access(order.customer.owner_user_id if order.customer else None, user)
    return order_to_v1(order)


@router_v1.patch("/{order_id}", response_model=OrderOut)
def patch_order_v1(
    order_id: str,
    payload: OrderUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = resolve_order(db, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    ensure_record_access(order.customer.owner_user_id if order.customer else None, user)

    changes = payload.model_dump(exclude_unset=True)
    if "status" in changes and changes["status"] is not None:
        order.delivery_status = str(changes["status"])[:50]
    if "delivery_status" in changes and changes["delivery_status"] is not None:
        order.delivery_status = str(changes["delivery_status"])[:50]
    if "refund_status" in changes and changes["refund_status"] is not None:
        order.refund_status = str(changes["refund_status"])[:30]
    if "replacement_status" in changes and changes["replacement_status"] is not None:
        order.replacement_status = str(changes["replacement_status"])[:30]
    if "tracking_number" in changes:
        order.tracking_number = changes["tracking_number"]

    db.commit()
    db.refresh(order)
    return order_to_v1(order)


# ==========================================
# COMPATIBILITY /api/orders ROUTES
# ==========================================

@router.post("/", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(
    order_data: OrderCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return _create_order_record(order_data, db, user)


@router.get("/", response_model=list[OrderResponse])
def get_orders(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Order).join(Customer, Order.customer_id == Customer.id)
    if user.role not in ("admin", "supervisor"):
        query = query.filter((Customer.owner_user_id == user.id) | (Customer.owner_user_id.is_(None)))
    return query.order_by(Order.id).offset(offset).limit(limit).all()


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = resolve_order(db, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    ensure_record_access(order.customer.owner_user_id if order.customer else None, user)
    return order


@router.put("/{order_id}", response_model=OrderResponse)
def update_order(
    order_id: str,
    order_data: OrderUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = resolve_order(db, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    ensure_record_access(order.customer.owner_user_id if order.customer else None, user)

    update_data = order_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if key == "status" and value is not None:
            order.delivery_status = value
        else:
            setattr(order, key, value)

    try:
        db.commit()
        db.refresh(order)
        return order
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The updated order number may already exist.",
        )


@router.delete("/{order_id}")
def delete_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    order = resolve_order(db, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    if order.refunds or order.tickets:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete an order linked to refunds or support tickets.",
        )

    db.delete(order)
    db.commit()
    return {"message": "Order deleted successfully."}
