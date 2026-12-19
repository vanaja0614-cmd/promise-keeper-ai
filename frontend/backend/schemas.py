from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Literal

class UserCreate(BaseModel):
    name: str=Field(min_length=2,max_length=120)
    email: EmailStr
    password: str=Field(min_length=8,max_length=128)

class UserOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int
    name:str
    email:str
    role:str

class LoginCreate(BaseModel):
    email: EmailStr
    password: str=Field(min_length=1,max_length=128)

class TokenOut(BaseModel):
    access_token:str
    token_type:str="bearer"
    user:UserOut

class CustomerOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:str
    name:str
    initials:str
    email:str
    phone:str
    location:str
    segment:str
    joined:str
    registration_date:str
    risk:str
    avatar_tone:str
    previous_complaints:int

class OrderOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:str
    customer_id:str
    date:str
    expected_delivery:str
    total:float
    status:str
    payment_status:str
    refund_status:str
    replacement_status:str
    items:list[str]
    tracking:str

class TicketCreate(BaseModel):
    customer_id:str=Field(min_length=1,max_length=30)
    order_id:str=Field(min_length=1,max_length=30)
    category:str=Field(min_length=2,max_length=50)
    description:str=Field(min_length=3,max_length=2000)
    priority:Literal["Low","Medium","High"]="Medium"
    employee:str=Field(min_length=2,max_length=120)
    department:str=Field(min_length=2,max_length=50)

class TicketOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:str
    customer_id:str
    order_id:str
    category:str
    description:str
    priority:str
    employee:str
    department:str
    created:str
    status:str

class MessageCreate(BaseModel):
    text:str=Field(min_length=1,max_length=4000)

class MessageOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:str
    ticket_id:str
    sender:str
    text:str
    time:str

class CommitmentCreate(BaseModel):
    customer_id:str
    order_id:str
    ticket_id:str|None=None
    promise:str=Field(min_length=3,max_length=2000)
    owner:str=Field(min_length=2,max_length=120)
    department:str=Field(min_length=2,max_length=50)
    deadline:str=Field(min_length=3,max_length=50)
    deadline_date:int|None=None

class CommitmentUpdate(BaseModel):
    promise:str|None=Field(default=None,max_length=2000)
    owner:str|None=Field(default=None,max_length=120)
    department:str|None=Field(default=None,max_length=50)
    deadline:str|None=Field(default=None,max_length=50)
    deadline_date:int|None=None
    status:Literal["Pending","In Progress","Overdue"]|None=None

class CommitmentOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:str
    customer_id:str
    order_id:str
    ticket_id:str|None
    promise:str
    owner:str
    department:str
    deadline:str
    deadline_date:int|None
    status:str
    evidence_status:str
    evidence:str
    evidence_reference:str|None
    verified_at:str|None
    created_at:str
    history:list[str]

class VerifyRequest(BaseModel):
    result:Literal["Fulfilled","Failed","Insufficient Evidence"]
    source:str=Field(min_length=3,max_length=100)
    evidence:str=Field(min_length=3,max_length=3000)

class MemoryOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:str
    customer_id:str
    issue:str
    category:str
    action:str
    department:str
    resolution_method:str
    outcome:str
    relevance:int
    lesson:str
    date:str

class LessonCreate(BaseModel):
    title:str=Field(min_length=3,max_length=200)
    observation:str=Field(min_length=3,max_length=2000)
    supporting_memory_ids:list[str]=Field(default_factory=list)
    pattern:Literal["Successful","Failed","Mixed"]
    improvement:str=Field(min_length=3,max_length=2000)

class LessonOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:str
    title:str
    observation:str
    supporting_memory_ids:list[str]
    pattern:str
    improvement:str
    created:str

class ActivityOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:str
    title:str
    detail:str
    time:str
    tone:str

class NotificationOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:str
    title:str
    detail:str
    time:str
    unread:bool

class PreferenceOut(BaseModel):
    display_name:str
    role:str
    email:str
    notifications:bool
    weekly_summary:bool

class PreferenceUpdate(BaseModel):
    display_name:str|None=Field(default=None,max_length=120)
    role:str|None=Field(default=None,max_length=120)
    email:EmailStr|None=None
    notifications:bool|None=None
    weekly_summary:bool|None=None

class RecommendationRequest(BaseModel):
    customer_id:str
    category:str=Field(min_length=2,max_length=50)
    issue:str=Field(min_length=3,max_length=2000)

class ApprovalRequest(BaseModel):
    approved:bool
    suggested_action:str=Field(min_length=3,max_length=2000)
    customer_id:str|None=None
    order_id:str|None=None
    owner:str|None=None
    department:str|None=None
    deadline:str|None=None
