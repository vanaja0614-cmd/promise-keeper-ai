from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import require_admin, require_roles
from app.database import get_db
from app.models import AuditRecord, User
from app.schemas import AuditCreate, AuditResponse

router = APIRouter()


@router.post("/", response_model=AuditResponse, status_code=status.HTTP_201_CREATED)
@router.post("", response_model=AuditResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_audit_record(
    data: AuditCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    record = AuditRecord(**data.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("/", response_model=list[AuditResponse])
@router.get("", response_model=list[AuditResponse], include_in_schema=False)
def get_audit_records(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("supervisor", "admin")),
):
    return db.query(AuditRecord).order_by(AuditRecord.id.desc()).offset(offset).limit(limit).all()


@router.get("/{audit_id}", response_model=AuditResponse)
def get_audit_record(
    audit_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("supervisor", "admin")),
):
    record = db.query(AuditRecord).filter(AuditRecord.id == audit_id).first()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit record not found.")
    return record
