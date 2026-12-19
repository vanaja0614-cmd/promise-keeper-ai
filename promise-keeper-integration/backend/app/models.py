from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def format_display_timestamp(dt: datetime | None = None) -> str:
    current = dt or utc_now()
    return current.strftime("%b %d, %Y · %I:%M %p")


# ==========================================
# 1. AUTH USERS & PREFERENCES
# ==========================================

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(30), default="agent", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    preference = relationship("Preference", back_populates="user", uselist=False)


class Preference(Base):
    __tablename__ = "preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    display_name = Column(String(120), default="Maya Patel", nullable=False)
    role = Column(String(120), default="Customer Operations", nullable=False)
    email = Column(String(255), default="maya.patel@promise.ai", nullable=False)
    notifications = Column(Boolean, default=True, nullable=False)
    weekly_summary = Column(Boolean, default=False, nullable=False)

    user = relationship("User", back_populates="preference")


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id = Column(Integer, primary_key=True, index=True)
    jti = Column(String(64), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    revoked_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)


# ==========================================
# 2. CUSTOMERS
# ==========================================

class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(30), unique=True, index=True, nullable=False)
    name = Column(String(150), nullable=False)
    initials = Column(String(10), default="PK", nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(50), nullable=True)
    location = Column(String(120), default="Unknown", nullable=False)
    segment = Column(String(30), default="Regular", nullable=False)
    joined = Column(String(30), default="", nullable=False)
    registration_date = Column(String(30), default="", nullable=False)
    risk = Column(String(20), default="Low", nullable=False)
    avatar_tone = Column(String(30), default="brown", nullable=False)
    previous_complaints = Column(Integer, default=0, nullable=False)
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    orders = relationship("Order", back_populates="customer")
    refunds = relationship("Refund", back_populates="customer")
    tickets = relationship("Ticket", back_populates="customer")
    commitments = relationship("Commitment", back_populates="customer")
    memories = relationship("Memory", back_populates="customer")


# ==========================================
# 3. ORDERS
# ==========================================

class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(50), unique=True, index=True, nullable=False)
    order_number = Column(String(50), unique=True, nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    product_name = Column(String(200), nullable=False)
    items_text = Column(Text, default="", nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    order_date = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    date_label = Column(String(30), default="", nullable=False)
    expected_delivery = Column(String(30), default="", nullable=False)
    delivery_status = Column(String(50), default="processing", nullable=False)
    payment_status = Column(String(30), default="Paid", nullable=False)
    refund_status = Column(String(30), default="None", nullable=False)
    replacement_status = Column(String(30), default="None", nullable=False)
    tracking_number = Column(String(100), nullable=True)

    customer = relationship("Customer", back_populates="orders")
    refunds = relationship("Refund", back_populates="order")
    tickets = relationship("Ticket", back_populates="order")
    commitments = relationship("Commitment", back_populates="order")

    __table_args__ = (
        CheckConstraint("amount >= 0", name="check_order_amount_nonnegative"),
    )


# ==========================================
# 4. REFUNDS
# ==========================================

class Refund(Base):
    __tablename__ = "refunds"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(30), unique=True, index=True, nullable=False)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    reason = Column(Text, nullable=False)
    status = Column(String(50), default="pending", nullable=False)
    initiated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    transaction_reference = Column(String(150), nullable=True)

    order = relationship("Order", back_populates="refunds")
    customer = relationship("Customer", back_populates="refunds")
    commitments = relationship("Commitment", back_populates="refund")

    __table_args__ = (
        CheckConstraint("amount >= 0", name="check_refund_amount_nonnegative"),
    )


# ==========================================
# 5. SUPPORT TICKETS & MESSAGES
# ==========================================

class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(30), unique=True, index=True, nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True)
    category = Column(String(50), default="General", nullable=False)
    issue_description = Column(Text, nullable=False)
    priority = Column(String(30), default="medium", nullable=False)
    employee = Column(String(120), default="Maya Lopez", nullable=False)
    department = Column(String(50), default="Customer Care", nullable=False)
    status = Column(String(50), default="open", nullable=False)
    created_label = Column(String(50), default="", nullable=False)
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    customer = relationship("Customer", back_populates="tickets")
    order = relationship("Order", back_populates="tickets")
    messages = relationship("Message", back_populates="ticket", cascade="all, delete-orphan")
    commitments = relationship("Commitment", back_populates="ticket")
    resolutions = relationship("ResolutionRecord", back_populates="ticket")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(40), unique=True, index=True, nullable=False)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False)
    sender = Column(String(20), nullable=False)
    text = Column(Text, nullable=False)
    time_label = Column(String(30), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    ticket = relationship("Ticket", back_populates="messages")


# ==========================================
# 6. COMMITMENTS & VERIFICATIONS
# ==========================================

class Commitment(Base):
    __tablename__ = "commitments"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(30), unique=True, index=True, nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=True)
    refund_id = Column(Integer, ForeignKey("refunds.id"), nullable=True)
    promise_description = Column(Text, nullable=False)
    responsible_person = Column(String(150), nullable=True)
    responsible_department = Column(String(100), nullable=True)
    due_date = Column(DateTime(timezone=True), nullable=False)
    deadline_label = Column(String(50), default="", nullable=False)
    deadline_date = Column(BigInteger, nullable=True)
    status = Column(String(50), default="Pending", nullable=False)
    verification_status = Column(String(50), default="Not Checked", nullable=False)
    verification_details = Column(Text, nullable=True)
    evidence_reference = Column(String(100), nullable=True)
    verified_at_label = Column(String(50), nullable=True)
    history_json = Column(Text, default="[]", nullable=False)
    created_label = Column(String(50), default="", nullable=False)
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    customer = relationship("Customer", back_populates="commitments")
    order = relationship("Order", back_populates="commitments")
    ticket = relationship("Ticket", back_populates="commitments")
    refund = relationship("Refund", back_populates="commitments")
    verifications = relationship("Verification", back_populates="commitment", cascade="all, delete-orphan")


class Verification(Base):
    __tablename__ = "verifications"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(40), unique=True, index=True, nullable=False)
    commitment_id = Column(Integer, ForeignKey("commitments.id"), nullable=False)
    source = Column(String(100), nullable=False)
    result = Column(String(30), nullable=False)
    evidence = Column(Text, nullable=False)
    timestamp_label = Column(String(50), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    commitment = relationship("Commitment", back_populates="verifications")


# ==========================================
# 7. RESOLUTION RECORDS & AUDIT TRAIL
# ==========================================

class ResolutionRecord(Base):
    __tablename__ = "resolution_records"

    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False)
    problem_category = Column(String(150), nullable=False)
    action_taken = Column(Text, nullable=False)
    outcome = Column(Text, nullable=True)
    success = Column(Boolean, nullable=True)
    lessons_learned = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    ticket = relationship("Ticket", back_populates="resolutions")


class AuditRecord(Base):
    __tablename__ = "audit_records"

    id = Column(Integer, primary_key=True, index=True)
    entity_type = Column(String(100), nullable=False)
    entity_id = Column(Integer, nullable=False)
    action = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    actor = Column(String(150), nullable=True)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


# ==========================================
# 8. OPERATIONAL MEMORIES, LESSONS, ACTIVITIES, NOTIFICATIONS
# ==========================================

class Memory(Base):
    __tablename__ = "memories"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(40), unique=True, index=True, nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    issue = Column(Text, nullable=False)
    category = Column(String(50), nullable=False)
    action = Column(Text, nullable=False)
    department = Column(String(50), nullable=False)
    resolution_method = Column(Text, nullable=False)
    outcome = Column(String(30), nullable=False)
    relevance = Column(Integer, default=75, nullable=False)
    lesson = Column(Text, nullable=False)
    date_label = Column(String(30), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    customer = relationship("Customer", back_populates="memories")

    __table_args__ = (
        CheckConstraint("relevance >= 0 AND relevance <= 100", name="check_memory_relevance_range"),
    )


class Lesson(Base):
    __tablename__ = "lessons"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(30), unique=True, index=True, nullable=False)
    title = Column(String(200), nullable=False)
    observation = Column(Text, nullable=False)
    supporting_memory_ids = Column(Text, default="[]", nullable=False)
    pattern = Column(String(30), nullable=False)
    improvement = Column(Text, nullable=False)
    created_label = Column(String(30), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class Activity(Base):
    __tablename__ = "activities"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(50), unique=True, index=True, nullable=False)
    title = Column(String(200), nullable=False)
    detail = Column(Text, nullable=False)
    time_label = Column(String(30), nullable=False)
    tone = Column(String(20), default="brown", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(50), unique=True, index=True, nullable=False)
    title = Column(String(200), nullable=False)
    detail = Column(Text, nullable=False)
    time_label = Column(String(30), nullable=False)
    unread = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


# ==========================================
# DATABASE INDEXES
# ==========================================

Index("ix_revoked_tokens_user_id", RevokedToken.user_id)
Index("ix_orders_customer_id", Order.customer_id)
Index("ix_refunds_order_id", Refund.order_id)
Index("ix_refunds_customer_id", Refund.customer_id)
Index("ix_tickets_customer_id", Ticket.customer_id)
Index("ix_tickets_order_id", Ticket.order_id)
Index("ix_messages_ticket_id", Message.ticket_id)
Index("ix_commitments_customer_id", Commitment.customer_id)
Index("ix_commitments_order_id", Commitment.order_id)
Index("ix_commitments_ticket_id", Commitment.ticket_id)
Index("ix_commitments_refund_id", Commitment.refund_id)
Index("ix_commitments_due_date", Commitment.due_date)
Index("ix_commitments_status", Commitment.status)
Index("ix_verifications_commitment_id", Verification.commitment_id)
Index("ix_resolutions_ticket_id", ResolutionRecord.ticket_id)
Index("ix_memories_customer_id", Memory.customer_id)
Index("ix_memories_category", Memory.category)
Index("ix_memories_department", Memory.department)
Index("ix_audit_entity", AuditRecord.entity_type, AuditRecord.entity_id)
