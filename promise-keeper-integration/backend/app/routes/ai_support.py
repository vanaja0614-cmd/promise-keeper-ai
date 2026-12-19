import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import ensure_record_access, get_current_user
from app.database import get_db
from app.models import AuditRecord, User
from app.schemas import AISupportRequest, AISupportResponse
from app.services.ai_exceptions import (
    AIAuthError,
    AIConfigurationError,
    AIServiceUnavailableError,
    AITimeoutError,
)
from app.services.customer_context_service import get_customer_context
from app.services.hindsight_service import retain_memory
from app.services.resolvers import resolve_customer
from app.services.support_ai_service import generate_support_response

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/support", response_model=AISupportResponse)
def ai_support(
    request: AISupportRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer = resolve_customer(db, request.customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    ensure_record_access(customer.owner_user_id, user)

    cleaned_message = request.message.strip()
    if not cleaned_message:
        raise HTTPException(status_code=422, detail="Customer message cannot be blank.")

    try:
        database_context = get_customer_context(customer_id=customer.id, db=db)
        response = generate_support_response(
            customer_id=customer.public_id,
            customer_message=cleaned_message,
            database_context=database_context,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except AIConfigurationError:
        raise HTTPException(status_code=503, detail="AI support service is not configured.")
    except AIAuthError:
        logger.error("External AI provider authentication failed for customer %s", customer.public_id)
        raise HTTPException(status_code=502, detail="AI provider authentication failed.")
    except AITimeoutError:
        raise HTTPException(status_code=504, detail="AI support request timed out.")
    except AIServiceUnavailableError:
        raise HTTPException(status_code=503, detail="AI support service is temporarily unavailable.")
    except Exception:
        logger.exception("Unexpected AI response failure for customer %s", customer.public_id)
        raise HTTPException(status_code=503, detail="AI support service is temporarily unavailable.")

    memory_attempted = False
    try:
        retain_memory(
            customer_id=customer.public_id,
            content=f"Customer asked: {cleaned_message}\nPromiseKeeper AI responded: {response}",
            context=f"Customer support interaction for customer {customer.public_id}",
        )
        memory_attempted = True
    except Exception as exc:
        logger.warning(
            "Hindsight retention skipped for customer %s (%s)",
            customer.public_id,
            type(exc).__name__,
        )

    try:
        db.add(
            AuditRecord(
                entity_type="customer",
                entity_id=customer.id,
                action="ai_support_interaction",
                description="AI support response generated",
                actor=user.email,
                details={
                    "customer_id": customer.id,
                    "customer_public_id": customer.public_id,
                    "message_length": len(cleaned_message),
                    "response_generated": True,
                    "memory_retention_attempted": memory_attempted,
                },
            )
        )
        db.commit()
    except Exception:
        db.rollback()
        logger.error("Audit logging failed for customer %s", customer.public_id)

    return AISupportResponse(
        customer_id=customer.id,
        customer_public_id=customer.public_id,
        customer_name=customer.name,
        customer_message=cleaned_message,
        ai_response=response,
    )
