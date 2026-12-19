from sqlalchemy.orm import Session

from app.models import Commitment, Customer, Order, Refund, Ticket
from app.services.resolvers import resolve_customer


def get_customer_context(customer_id: int | str, db: Session) -> str:
    customer = resolve_customer(db, customer_id)
    if customer is None:
        raise ValueError("Customer not found")

    context = [
        "VERIFIED CUSTOMER INFORMATION",
        f"Customer ID: {customer.id} ({customer.public_id})",
        f"Customer Name: {customer.name}",
        f"Email: {customer.email}",
    ]
    if customer.phone:
        context.append(f"Phone: {customer.phone}")

    orders = (
        db.query(Order)
        .filter(Order.customer_id == customer.id)
        .order_by(Order.id.desc())
        .all()
    )
    context.append("\nCUSTOMER ORDERS")
    if not orders:
        context.append("No orders found.")
    for order in orders:
        context.append(
            f"\nOrder ID: {order.id} ({order.public_id})\n"
            f"Order Number: {order.order_number}\n"
            f"Product: {order.product_name}\n"
            f"Amount: {order.amount}\n"
            f"Delivery Status: {order.delivery_status}\n"
            f"Refund Status: {order.refund_status}\n"
            f"Tracking Number: {order.tracking_number or 'Not available'}\n"
        )

    refunds = (
        db.query(Refund)
        .filter(Refund.customer_id == customer.id)
        .order_by(Refund.id.desc())
        .all()
    )
    context.append("\nCUSTOMER REFUNDS")
    if not refunds:
        context.append("No refunds found.")
    for refund in refunds:
        context.append(
            f"\nRefund ID: {refund.id} ({refund.public_id})\n"
            f"Order ID: {refund.order_id}\n"
            f"Amount: {refund.amount}\n"
            f"Reason: {refund.reason}\n"
            f"Status: {refund.status}\n"
            f"Initiated At: {refund.initiated_at}\n"
            f"Completed At: {refund.completed_at or 'Not completed'}\n"
            f"Transaction Reference: {refund.transaction_reference or 'Not available'}\n"
        )

    tickets = (
        db.query(Ticket)
        .filter(Ticket.customer_id == customer.id)
        .order_by(Ticket.id.desc())
        .all()
    )
    context.append("\nCUSTOMER SUPPORT TICKETS")
    if not tickets:
        context.append("No support tickets found.")
    for ticket in tickets:
        context.append(
            f"\nTicket ID: {ticket.id} ({ticket.public_id})\n"
            f"Order ID: {ticket.order_id}\n"
            f"Issue: {ticket.issue_description}\n"
            f"Priority: {ticket.priority}\n"
            f"Status: {ticket.status}\n"
        )

    commitments = (
        db.query(Commitment)
        .filter(Commitment.customer_id == customer.id)
        .order_by(Commitment.id.desc())
        .all()
    )
    context.append("\nCUSTOMER COMMITMENTS")
    if not commitments:
        context.append("No commitments found.")
    for commitment in commitments:
        context.append(
            f"\nCommitment ID: {commitment.id} ({commitment.public_id})\n"
            f"Ticket ID: {commitment.ticket_id}\n"
            f"Refund ID: {commitment.refund_id}\n"
            f"Promise: {commitment.promise_description}\n"
            f"Responsible Person: {commitment.responsible_person or 'Not specified'}\n"
            f"Responsible Department: {commitment.responsible_department or 'Not specified'}\n"
            f"Due Date: {commitment.due_date}\n"
            f"Status: {commitment.status}\n"
            f"Verification Status: {commitment.verification_status}\n"
            f"Verification Details: {commitment.verification_details or 'Not available'}\n"
            f"Completed At: {commitment.completed_at or 'Not completed'}\n"
        )

    return "\n".join(context)
