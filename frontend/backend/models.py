from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime
from database import Base

class User(Base):
    __tablename__="users"
    id: Mapped[int]=mapped_column(primary_key=True)
    email: Mapped[str]=mapped_column(String(255),unique=True,index=True)
    name: Mapped[str]=mapped_column(String(120))
    password_hash: Mapped[str]=mapped_column(String(255))
    role: Mapped[str]=mapped_column(String(30),default="agent")
    is_active: Mapped[bool]=mapped_column(Boolean,default=True)
    created_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)

class Customer(Base):
    __tablename__="customers"
    id: Mapped[str]=mapped_column(String(30),primary_key=True)
    name: Mapped[str]=mapped_column(String(120))
    initials: Mapped[str]=mapped_column(String(10))
    email: Mapped[str]=mapped_column(String(255),unique=True)
    phone: Mapped[str]=mapped_column(String(50))
    location: Mapped[str]=mapped_column(String(120))
    segment: Mapped[str]=mapped_column(String(30))
    joined: Mapped[str]=mapped_column(String(30))
    registration_date: Mapped[str]=mapped_column(String(30))
    risk: Mapped[str]=mapped_column(String(20))
    avatar_tone: Mapped[str]=mapped_column(String(30))
    previous_complaints: Mapped[int]=mapped_column(Integer,default=0)
    orders: Mapped[list["Order"]]=relationship(back_populates="customer")
    tickets: Mapped[list["Ticket"]]=relationship(back_populates="customer")

class Order(Base):
    __tablename__="orders"
    id: Mapped[str]=mapped_column(String(30),primary_key=True)
    customer_id: Mapped[str]=mapped_column(ForeignKey("customers.id"))
    date: Mapped[str]=mapped_column(String(30))
    expected_delivery: Mapped[str]=mapped_column(String(30))
    total: Mapped[float]=mapped_column(Float)
    status: Mapped[str]=mapped_column(String(30))
    payment_status: Mapped[str]=mapped_column(String(30))
    refund_status: Mapped[str]=mapped_column(String(30),default="None")
    replacement_status: Mapped[str]=mapped_column(String(30),default="None")
    items: Mapped[str]=mapped_column(Text)
    tracking: Mapped[str]=mapped_column(String(100))
    customer: Mapped["Customer"]=relationship(back_populates="orders")

class Ticket(Base):
    __tablename__="tickets"
    id: Mapped[str]=mapped_column(String(30),primary_key=True)
    customer_id: Mapped[str]=mapped_column(ForeignKey("customers.id"))
    order_id: Mapped[str]=mapped_column(String(30))
    category: Mapped[str]=mapped_column(String(50))
    description: Mapped[str]=mapped_column(Text)
    priority: Mapped[str]=mapped_column(String(20))
    employee: Mapped[str]=mapped_column(String(120))
    department: Mapped[str]=mapped_column(String(50))
    created: Mapped[str]=mapped_column(String(50))
    status: Mapped[str]=mapped_column(String(30))
    customer: Mapped["Customer"]=relationship(back_populates="tickets")

class Message(Base):
    __tablename__="messages"
    id: Mapped[str]=mapped_column(String(30),primary_key=True)
    ticket_id: Mapped[str]=mapped_column(ForeignKey("tickets.id"))
    sender: Mapped[str]=mapped_column(String(20))
    text: Mapped[str]=mapped_column(Text)
    time: Mapped[str]=mapped_column(String(30))

class Commitment(Base):
    __tablename__="commitments"
    id: Mapped[str]=mapped_column(String(30),primary_key=True)
    customer_id: Mapped[str]=mapped_column(ForeignKey("customers.id"))
    order_id: Mapped[str]=mapped_column(String(30))
    ticket_id: Mapped[str|None]=mapped_column(String(30),nullable=True)
    promise: Mapped[str]=mapped_column(Text)
    owner: Mapped[str]=mapped_column(String(120))
    department: Mapped[str]=mapped_column(String(50))
    deadline: Mapped[str]=mapped_column(String(50))
    deadline_date: Mapped[int|None]=mapped_column(Integer,nullable=True)
    status: Mapped[str]=mapped_column(String(30),default="Pending")
    evidence_status: Mapped[str]=mapped_column(String(30),default="Not Checked")
    evidence: Mapped[str]=mapped_column(Text,default="")
    evidence_reference: Mapped[str|None]=mapped_column(String(100),nullable=True)
    verified_at: Mapped[str|None]=mapped_column(String(50),nullable=True)
    created_at: Mapped[str]=mapped_column(String(50))
    history: Mapped[str]=mapped_column(Text,default="[]")

class Verification(Base):
    __tablename__="verifications"
    id: Mapped[str]=mapped_column(String(30),primary_key=True)
    commitment_id: Mapped[str]=mapped_column(ForeignKey("commitments.id"))
    source: Mapped[str]=mapped_column(String(100))
    result: Mapped[str]=mapped_column(String(30))
    evidence: Mapped[str]=mapped_column(Text)
    timestamp: Mapped[str]=mapped_column(String(50))

class Memory(Base):
    __tablename__="memories"
    id: Mapped[str]=mapped_column(String(30),primary_key=True)
    customer_id: Mapped[str]=mapped_column(ForeignKey("customers.id"))
    issue: Mapped[str]=mapped_column(Text)
    category: Mapped[str]=mapped_column(String(50))
    action: Mapped[str]=mapped_column(Text)
    department: Mapped[str]=mapped_column(String(50))
    resolution_method: Mapped[str]=mapped_column(Text)
    outcome: Mapped[str]=mapped_column(String(30))
    relevance: Mapped[int]=mapped_column(Integer)
    lesson: Mapped[str]=mapped_column(Text)
    date: Mapped[str]=mapped_column(String(30))

class Lesson(Base):
    __tablename__="lessons"
    id: Mapped[str]=mapped_column(String(30),primary_key=True)
    title: Mapped[str]=mapped_column(String(200))
    observation: Mapped[str]=mapped_column(Text)
    supporting_memory_ids: Mapped[str]=mapped_column(Text)
    pattern: Mapped[str]=mapped_column(String(30))
    improvement: Mapped[str]=mapped_column(Text)
    created: Mapped[str]=mapped_column(String(30))

class Activity(Base):
    __tablename__="activities"
    id: Mapped[str]=mapped_column(String(50),primary_key=True)
    title: Mapped[str]=mapped_column(String(200))
    detail: Mapped[str]=mapped_column(Text)
    time: Mapped[str]=mapped_column(String(30))
    tone: Mapped[str]=mapped_column(String(20))

class Notification(Base):
    __tablename__="notifications"
    id: Mapped[str]=mapped_column(String(50),primary_key=True)
    title: Mapped[str]=mapped_column(String(200))
    detail: Mapped[str]=mapped_column(Text)
    time: Mapped[str]=mapped_column(String(30))
    unread: Mapped[bool]=mapped_column(Boolean,default=True)

class Preference(Base):
    __tablename__="preferences"
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey("users.id"),unique=True)
    display_name: Mapped[str]=mapped_column(String(120),default="Maya Patel")
    role: Mapped[str]=mapped_column(String(120),default="Customer Operations")
    email: Mapped[str]=mapped_column(String(255),default="maya.patel@promise.ai")
    notifications: Mapped[bool]=mapped_column(Boolean,default=True)
    weekly_summary: Mapped[bool]=mapped_column(Boolean,default=False)
