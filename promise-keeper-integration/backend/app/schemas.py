from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

try:
    import email_validator as _ev  # noqa: F401
    from pydantic import EmailStr
except ImportError:
    EmailStr = Annotated[str, Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ==========================================
# 1. AUTH & PREFERENCES SCHEMAS
# ==========================================

class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserOut(ORMBase):
    id: int
    name: str
    email: str
    role: str


class LoginCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class PreferenceOut(ORMBase):
    display_name: str
    role: str
    email: str
    notifications: bool
    weekly_summary: bool


class PreferenceUpdate(BaseModel):
    display_name: Optional[str] = Field(default=None, max_length=120)
    role: Optional[str] = Field(default=None, max_length=120)
    email: Optional[EmailStr] = None
    notifications: Optional[bool] = None
    weekly_summary: Optional[bool] = None


# ==========================================
# 2. CUSTOMER SCHEMAS (/api & /api/v1)
# ==========================================

class CustomerCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: Optional[str] = None
    location: str = "Unknown"
    segment: str = "Regular"


class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    segment: Optional[str] = None
    risk: Optional[str] = None


class CustomerResponse(ORMBase):
    id: int
    public_id: str
    name: str
    email: str
    phone: Optional[str]
    created_at: datetime


class CustomerOut(BaseModel):
    id: str
    name: str
    initials: str
    email: str
    phone: str
    location: str
    segment: str
    joined: str
    registration_date: str
    risk: str
    avatar_tone: str
    previous_complaints: int


# ==========================================
# 3. ORDER SCHEMAS (/api & /api/v1)
# ==========================================

class OrderCreate(BaseModel):
    order_number: str = Field(min_length=1, max_length=50)
    customer_id: int | str
    product_name: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(ge=0)
    delivery_status: str = "processing"
    tracking_number: Optional[str] = None
    expected_delivery: str = ""
    payment_status: str = "Paid"


class OrderUpdate(BaseModel):
    delivery_status: Optional[str] = None
    tracking_number: Optional[str] = None
    status: Optional[str] = None
    refund_status: Optional[str] = None
    replacement_status: Optional[str] = None


class OrderResponse(ORMBase):
    id: int
    public_id: str
    order_number: str
    customer_id: int
    product_name: str
    amount: Decimal
    order_date: datetime
    delivery_status: str
    tracking_number: Optional[str]


class OrderOut(BaseModel):
    id: str
    customer_id: str
    date: str
    expected_delivery: str
    total: float
    status: str
    payment_status: str
    refund_status: str
    replacement_status: str
    items: list[str]
    tracking: str


# ==========================================
# 4. REFUND SCHEMAS
# ==========================================

class RefundCreate(BaseModel):
    order_id: int | str
    customer_id: int | str
    amount: Decimal = Field(gt=0)
    reason: str = Field(min_length=3)

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, v: str) -> str:
        s = v.strip()
        if len(s) < 3:
            raise ValueError("Reason must contain at least 3 non-whitespace characters.")
        return s


class RefundUpdate(BaseModel):
    status: str = Field(min_length=2, max_length=50)
    transaction_reference: Optional[str] = None


class RefundResponse(ORMBase):
    id: int
    public_id: str
    order_id: int
    customer_id: int
    amount: Decimal
    reason: str
    status: str
    initiated_at: datetime
    completed_at: Optional[datetime]
    transaction_reference: Optional[str]


# ==========================================
# 5. TICKET & MESSAGE SCHEMAS
# ==========================================

class TicketCreate(BaseModel):
    customer_id: int
    order_id: Optional[int] = None
    issue_description: str = Field(min_length=5)
    priority: str = "medium"


class TicketUpdate(BaseModel):
    priority: Optional[str] = None
    status: Optional[str] = None
    customer_id: Optional[int] = None
    order_id: Optional[int] = None


class TicketResponse(ORMBase):
    id: int
    public_id: str
    customer_id: int
    order_id: Optional[int]
    issue_description: str
    priority: str
    status: str
    created_at: datetime
    updated_at: datetime


class TicketCreateV1(BaseModel):
    customer_id: str = Field(min_length=1, max_length=30)
    order_id: Optional[str] = Field(default=None, min_length=1, max_length=50)
    category: str = Field(min_length=2, max_length=50)
    description: str = Field(min_length=3, max_length=2000)
    priority: Literal["Low", "Medium", "High"] = "Medium"
    employee: str = Field(min_length=2, max_length=120)
    department: str = Field(min_length=2, max_length=50)

    @field_validator("description")
    @classmethod
    def _strip_description(cls, v: str) -> str:
        s = v.strip()
        if len(s) < 3:
            raise ValueError("Description must contain at least 3 non-whitespace characters.")
        return s


class TicketOut(BaseModel):
    id: str
    customer_id: str
    order_id: str
    category: str
    description: str
    priority: str
    employee: str
    department: str
    created: str
    status: str


class MessageCreate(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    sender: Literal["agent", "customer"] = "agent"


class MessageOut(BaseModel):
    id: str
    ticket_id: str
    sender: str
    text: str
    time: str


# ==========================================
# 6. COMMITMENT & VERIFICATION SCHEMAS
# ==========================================

class CommitmentCreate(BaseModel):
    customer_id: int
    ticket_id: Optional[int] = None
    refund_id: Optional[int] = None
    order_id: Optional[int] = None
    promise_description: str = Field(min_length=5)
    responsible_person: Optional[str] = None
    responsible_department: Optional[str] = None
    due_date: datetime

    @field_validator("promise_description")
    @classmethod
    def _strip_promise_desc(cls, v: str) -> str:
        s = v.strip()
        if len(s) < 5:
            raise ValueError("Promise description must contain at least 5 non-whitespace characters.")
        return s


class CommitmentUpdate(BaseModel):
    responsible_person: Optional[str] = None
    responsible_department: Optional[str] = None
    due_date: Optional[datetime] = None


class CommitmentResponse(ORMBase):
    id: int
    public_id: str
    customer_id: int
    ticket_id: Optional[int]
    refund_id: Optional[int]
    promise_description: str
    responsible_person: Optional[str]
    responsible_department: Optional[str]
    due_date: datetime
    status: str
    verification_status: str
    verification_details: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]


class CommitmentCreateV1(BaseModel):
    customer_id: str
    order_id: str
    ticket_id: Optional[str] = None
    promise: str = Field(min_length=3, max_length=2000)
    owner: str = Field(min_length=2, max_length=120)
    department: str = Field(min_length=2, max_length=50)
    deadline: str = Field(min_length=3, max_length=50)
    deadline_date: Optional[int] = None

    @field_validator("promise")
    @classmethod
    def _strip_promise(cls, v: str) -> str:
        s = v.strip()
        if len(s) < 3:
            raise ValueError("Promise must contain at least 3 non-whitespace characters.")
        return s


class CommitmentUpdateV1(BaseModel):
    promise: Optional[str] = Field(default=None, max_length=2000)
    owner: Optional[str] = Field(default=None, max_length=120)
    department: Optional[str] = Field(default=None, max_length=50)
    deadline: Optional[str] = Field(default=None, max_length=50)
    deadline_date: Optional[int] = None
    status: Optional[Literal["Pending", "In Progress", "Overdue"]] = None


class CommitmentOut(BaseModel):
    id: str
    customer_id: str
    order_id: str
    ticket_id: Optional[str] = None
    promise: str
    owner: str
    department: str
    deadline: str
    deadline_date: Optional[int] = None
    status: str
    evidence_status: str
    evidence: str
    evidence_reference: Optional[str] = None
    verified_at: Optional[str] = None
    created_at: str
    history: list[str]


class VerifyRequest(BaseModel):
    result: Literal["Fulfilled", "Failed", "Insufficient Evidence"]
    source: str = Field(min_length=3, max_length=100)
    evidence: str = Field(min_length=3, max_length=3000)


# ==========================================
# 7. RESOLUTION & AUDIT SCHEMAS
# ==========================================

class ResolutionCreate(BaseModel):
    ticket_id: int
    problem_category: str
    action_taken: str
    outcome: Optional[str] = None
    success: Optional[bool] = None
    lessons_learned: Optional[str] = None


class ResolutionResponse(ORMBase):
    id: int
    ticket_id: int
    problem_category: str
    action_taken: str
    outcome: Optional[str]
    success: Optional[bool]
    lessons_learned: Optional[str]
    created_at: datetime


class AuditCreate(BaseModel):
    entity_type: str
    entity_id: int
    action: str
    description: Optional[str] = None
    actor: Optional[str] = None
    details: Optional[dict] = None


class AuditResponse(ORMBase):
    id: int
    entity_type: str
    entity_id: int
    action: str
    description: Optional[str]
    actor: Optional[str]
    details: Optional[dict]
    created_at: datetime


# ==========================================
# 8. MEMORY, LESSON, RECOMMENDATION & OPS SCHEMAS
# ==========================================

class MemoryOut(BaseModel):
    id: str
    customer_id: str
    issue: str
    category: str
    action: str
    department: str
    resolution_method: str
    outcome: str
    relevance: int
    lesson: str
    date: str


class LessonCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    observation: str = Field(min_length=3, max_length=2000)
    supporting_memory_ids: list[str] = Field(default_factory=list)
    pattern: Literal["Successful", "Failed", "Mixed"]
    improvement: str = Field(min_length=3, max_length=2000)


class LessonOut(BaseModel):
    id: str
    title: str
    observation: str
    supporting_memory_ids: list[str]
    pattern: str
    improvement: str
    created: str


class ActivityOut(BaseModel):
    id: str
    title: str
    detail: str
    time: str
    tone: str


class NotificationOut(BaseModel):
    id: str
    title: str
    detail: str
    time: str
    unread: bool


class RecommendationRequest(BaseModel):
    customer_id: str
    category: str = Field(min_length=2, max_length=50)
    issue: str = Field(min_length=3, max_length=2000)


class ApprovalRequest(BaseModel):
    approved: bool
    suggested_action: str = Field(min_length=3, max_length=2000)
    customer_id: Optional[str] = None
    order_id: Optional[str] = None
    owner: Optional[str] = None
    department: Optional[str] = None
    deadline: Optional[str] = None


# ==========================================
# 9. AI SUPPORT & PROMISE MEMORY SCHEMAS
# ==========================================

class AISupportRequest(BaseModel):
    customer_id: int | str
    message: str = Field(min_length=1, max_length=5000)


class AISupportResponse(BaseModel):
    customer_id: int
    customer_public_id: str
    customer_name: str
    customer_message: str
    ai_response: str


class MemoryRequest(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    customer_id: str = Field(min_length=1, max_length=60)
    context: str = Field(default="Customer interaction", max_length=500)


class PromiseRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=60)
    order_id: str = Field(min_length=1, max_length=60)
    promise_description: str = Field(min_length=3, max_length=2000)
    promised_by: str


class PromiseStatusRequest(BaseModel):
    promise_id: int | str
    status: str


class CustomerMessageRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=60)
    message: str = Field(min_length=1, max_length=5000)
