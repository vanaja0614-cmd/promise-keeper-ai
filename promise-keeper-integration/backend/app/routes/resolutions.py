from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import ResolutionRecord, Ticket, User
from app.schemas import ResolutionCreate, ResolutionResponse

router = APIRouter()


@router.post("/", response_model=ResolutionResponse, status_code=status.HTTP_201_CREATED)
@router.post("", response_model=ResolutionResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_resolution(
    data: ResolutionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ticket = db.query(Ticket).filter(Ticket.id == data.ticket_id).first()
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Support ticket not found.")

    resolution = ResolutionRecord(**data.model_dump())
    db.add(resolution)
    db.commit()
    db.refresh(resolution)
    return resolution


@router.get("/", response_model=list[ResolutionResponse])
@router.get("", response_model=list[ResolutionResponse], include_in_schema=False)
def get_resolutions(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.query(ResolutionRecord).order_by(ResolutionRecord.id).offset(offset).limit(limit).all()


@router.get("/{resolution_id}", response_model=ResolutionResponse)
def get_resolution(
    resolution_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    resolution = db.query(ResolutionRecord).filter(ResolutionRecord.id == resolution_id).first()
    if resolution is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resolution record not found.")
    return resolution
