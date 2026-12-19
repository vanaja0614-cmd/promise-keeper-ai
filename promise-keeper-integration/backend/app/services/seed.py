from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import (
    Activity,
    Commitment,
    Customer,
    Lesson,
    Memory,
    Message,
    Notification,
    Order,
    Refund,
    Ticket,
)


def seed_demo(db: Session) -> None:
    """Seed synthetic demo records only when the customers table is empty."""
    if db.query(Customer).first():
        return

    customers_data = [
        ("C-1042", "Priya Sharma", "PS", "priya.sharma@example.com", "+1 (415) 555-0142", "San Francisco, CA", "Premium", "Mar 2024", "March 12, 2024", "Medium", "terracotta", 3),
        ("C-1038", "Marcus Chen", "MC", "marcus.chen@example.com", "+1 (650) 555-0188", "Palo Alto, CA", "Regular", "Aug 2023", "August 8, 2023", "Low", "gold", 1),
        ("C-1029", "Elena Rivera", "ER", "elena.rivera@example.com", "+1 (510) 555-0116", "Oakland, CA", "Premium", "Nov 2023", "November 19, 2023", "High", "sage", 4),
        ("C-1017", "Daniel Kim", "DK", "daniel.kim@example.com", "+1 (408) 555-0194", "San Jose, CA", "Regular", "Jan 2024", "January 21, 2024", "Low", "chocolate", 0),
        ("C-1008", "Amina Okafor", "AO", "amina.okafor@example.com", "+1 (206) 555-0131", "Seattle, WA", "Premium", "Jun 2023", "June 4, 2023", "Medium", "peach", 2),
    ]
    cust_map: dict[str, Customer] = {}
    for c in customers_data:
        obj = Customer(
            public_id=c[0], name=c[1], initials=c[2], email=c[3], phone=c[4],
            location=c[5], segment=c[6], joined=c[7], registration_date=c[8],
            risk=c[9], avatar_tone=c[10], previous_complaints=c[11],
        )
        db.add(obj)
        cust_map[c[0]] = obj
    db.flush()

    orders_data = [
        ("ORD-88213", "C-1042", "May 18, 2026", "May 20, 2026", Decimal("248.00"), "Delayed", "Paid", "None", "Requested", "Wireless headphones|Travel case", "UPS 1Z82 4A26 9912"),
        ("ORD-88192", "C-1042", "Apr 29, 2026", "May 2, 2026", Decimal("96.00"), "Delivered", "Paid", "None", "None", "USB-C hub", "FedEx 7812 4401"),
        ("ORD-88074", "C-1038", "May 16, 2026", "May 21, 2026", Decimal("184.00"), "In Transit", "Paid", "None", "Shipped", "Mechanical keyboard", "USPS 9400 1208"),
        ("ORD-87921", "C-1029", "May 12, 2026", "May 16, 2026", Decimal("420.00"), "Refunded", "Refunded", "Completed", "None", "Espresso machine", "UPS 1Z22 9941"),
    ]
    order_map: dict[str, Order] = {}
    for o in orders_data:
        obj = Order(
            public_id=o[0], order_number=o[0], customer_id=cust_map[o[1]].id,
            product_name=o[9].split("|")[0], items_text=o[9], amount=o[4],
            date_label=o[2], expected_delivery=o[3], delivery_status=o[5],
            payment_status=o[6], refund_status=o[7], replacement_status=o[8],
            tracking_number=o[10],
        )
        db.add(obj)
        order_map[o[0]] = obj
    db.flush()

    refund_obj = Refund(
        public_id="REF-301",
        order_id=order_map["ORD-87921"].id,
        customer_id=cust_map["C-1029"].id,
        amount=Decimal("420.00"),
        reason="Espresso machine arrived defective",
        status="completed",
        completed_at=datetime(2026, 5, 16, 14, 0, tzinfo=timezone.utc),
        transaction_reference="TXN-REF-87921",
    )
    db.add(refund_obj)
    db.flush()

    tickets_data = [
        ("TKT-5001", "C-1042", "ORD-88213", "Delivery Delay", "Laptop delivery missed the promised Monday date.", "High", "Maya Lopez", "Logistics", "May 20, 2026 · 10:18 AM", "Open"),
        ("TKT-5003", "C-1038", "ORD-88074", "Tracking", "Replacement tracking number not visible.", "Medium", "Maya Lopez", "Customer Care", "May 18, 2026 · 11:02 AM", "In Progress"),
    ]
    ticket_map: dict[str, Ticket] = {}
    for t in tickets_data:
        obj = Ticket(
            public_id=t[0], customer_id=cust_map[t[1]].id, order_id=order_map[t[2]].id,
            category=t[3], issue_description=t[4], priority=t[5],
            employee=t[6], department=t[7], created_label=t[8], status=t[9],
        )
        db.add(obj)
        ticket_map[t[0]] = obj
    db.flush()

    db.add(Message(public_id="MSG-1", ticket_id=ticket_map["TKT-5001"].id, sender="customer", text="My laptop was supposed to arrive on Monday. It is now delayed.", time_label="10:32 AM"))
    db.add(Message(public_id="MSG-2", ticket_id=ticket_map["TKT-5001"].id, sender="agent", text="I have linked this conversation to ORD-88213.", time_label="10:33 AM"))

    db.add(Commitment(
        public_id="COM-241",
        customer_id=cust_map["C-1042"].id,
        order_id=order_map["ORD-88213"].id,
        ticket_id=ticket_map["TKT-5001"].id,
        promise_description="Deliver the laptop and confirm arrival by 6:00 PM",
        responsible_person="Dev Patel",
        responsible_department="Logistics",
        due_date=datetime(2026, 5, 21, 18, 0, tzinfo=timezone.utc),
        deadline_label="May 21, 2026 · 6:00 PM",
        status="Pending",
        verification_status="Not Checked",
        verification_details="No synthetic business record checked yet.",
        created_label="May 20, 2026 · 10:42 AM",
        history_json='["Created as Pending by Maya Patel"]',
    ))

    db.add(Memory(
        public_id="MEM-0871", customer_id=cust_map["C-1029"].id,
        issue="Late delivery on same carrier", category="Delivery Delay",
        action="Next-day delivery promise", department="Logistics",
        resolution_method="Repeat carrier promise", outcome="Failed", relevance=92,
        lesson="Avoid repeating a next-day promise when the carrier has an open delay pattern.",
        date_label="Apr 28, 2026",
    ))
    db.add(Memory(
        public_id="MEM-0764", customer_id=cust_map["C-1042"].id,
        issue="Delayed premium-order shipment", category="Delivery Delay",
        action="Replacement from another warehouse", department="Logistics",
        resolution_method="Cross-warehouse replacement", outcome="Successful", relevance=81,
        lesson="A cross-warehouse replacement resolved the complaint faster than another carrier promise.",
        date_label="Mar 14, 2026",
    ))

    db.add(Lesson(
        public_id="LES-001",
        title="Do not repeat an active carrier promise",
        observation="Failed synthetic cases show repeated carrier promises are ineffective.",
        supporting_memory_ids='["MEM-0871","MEM-0764"]',
        pattern="Mixed",
        improvement="Use a cross-warehouse replacement after evidence confirms delay.",
        created_label="May 20, 2026",
    ))

    db.add(Activity(public_id="ACT-1", title="Demo workspace initialized", detail="Synthetic records are available.", time_label="Just now", tone="gold"))
    db.add(Notification(public_id="NOT-1", title="Synthetic demo ready", detail="No real customer or business action has occurred.", time_label="Just now", unread=True))
    db.commit()
