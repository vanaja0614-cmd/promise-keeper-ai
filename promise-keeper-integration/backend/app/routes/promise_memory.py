import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import ensure_record_access, get_current_user
from app.database import get_db
from app.models import Commitment, User
from app.schemas import MemoryRequest
from app.services.ai_exceptions import (
    AIAuthError,
    AIConfigurationError,
    AIServiceUnavailableError,
    AITimeoutError,
)
from app.services.hindsight_service import recall_memory, reflect_memory, retain_memory
from app.services.resolvers import resolve_customer

router = APIRouter()
logger = logging.getLogger(__name__)


def _raise_hindsight_http(exc: Exception, customer_tag: str) -> None:
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, AIConfigurationError):
        raise HTTPException(status_code=503, detail="Hindsight memory service is not configured.")
    if isinstance(exc, AIAuthError):
        logger.error("Hindsight authentication failed for customer %s", customer_tag)
        raise HTTPException(status_code=502, detail="Hindsight provider authentication failed.")
    if isinstance(exc, AITimeoutError):
        raise HTTPException(status_code=504, detail="Hindsight memory request timed out.")
    if isinstance(exc, AIServiceUnavailableError):
        raise HTTPException(status_code=503, detail="Hindsight memory service is temporarily unavailable.")
    logger.warning("Hindsight failure for customer %s (%s)", customer_tag, type(exc).__name__)
    raise HTTPException(status_code=503, detail="Hindsight memory service is temporarily unavailable.")


@router.post("/memory/retain")
def store_memory(
    request: MemoryRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, request.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)
    tag_id = customer.public_id

    try:
        retain_memory(customer_id=tag_id, content=request.content, context=request.context)
    except Exception as exc:
        _raise_hindsight_http(exc, tag_id)

    return {
        "success": True,
        "message": "Memory stored successfully!",
        "customer_id": tag_id,
    }


@router.get("/memory/recall")
def get_memory(
    query: str,
    customer_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)
    tag_id = customer.public_id

    try:
        results = recall_memory(customer_id=tag_id, query=query)
        memories = [m.text for m in getattr(results, "results", [])]
    except Exception as exc:
        _raise_hindsight_http(exc, tag_id)

    return {
        "success": True,
        "customer_id": tag_id,
        "memories": memories,
    }


@router.get("/memory/reflect")
def get_reflection(
    query: str,
    customer_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)

    commitments = db.query(Commitment).filter(Commitment.customer_id == customer.id).all()
    verified_promises = [
        {
            "order_id": c.order.public_id if c.order else "",
            "description": c.promise_description,
            "deadline": c.due_date.date().isoformat(),
            "current_status": c.status,
            "status_updated_at": c.completed_at.isoformat() if c.completed_at else None,
        }
        for c in commitments
    ]

    enhanced_query = f"""
    Analyze the following customer memories.
    Customer ID: {customer.public_id}
    User's question: {query}
    Verified current promise records from database: {verified_promises}
    Rules:
    1. Treat relational DB records as authoritative.
    2. Fulfilled status alone does not prove on-time completion without a timestamp.
    3. Do not claim recommended actions have already been performed.
    """

    try:
        result = reflect_memory(customer_id=customer.public_id, query=enhanced_query)
        reflection_text = getattr(result, "text", str(result))
    except Exception as exc:
        _raise_hindsight_http(exc, customer.public_id)

    return {
        "success": True,
        "customer_id": customer.public_id,
        "verified_promises": verified_promises,
        "reflection": reflection_text,
    }
