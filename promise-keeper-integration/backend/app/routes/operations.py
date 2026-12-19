from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import Activity, Commitment, Memory, Notification, Preference, Ticket, User
from app.schemas import ActivityOut, NotificationOut, PreferenceOut, PreferenceUpdate

router_v1 = APIRouter()


@router_v1.get("/analytics/overview")
def analytics_overview(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    commitments = db.query(Commitment).all()
    tickets = db.query(Ticket).all()
    fulfilled = sum(1 for c in commitments if c.status.lower() == "fulfilled")
    failed = sum(1 for c in commitments if c.status.lower() == "failed")
    pending = sum(1 for c in commitments if c.status.lower() == "pending")
    overdue = sum(1 for c in commitments if c.status.lower() == "overdue")
    return {
        "totalCommitments": len(commitments),
        "fulfilled": fulfilled,
        "pending": pending,
        "failed": failed,
        "overdue": overdue,
        "activeTickets": sum(1 for t in tickets if t.status.lower() != "resolved"),
        "successRate": round(fulfilled / len(commitments) * 100) if commitments else 0,
        "memoryCount": db.query(Memory).count(),
    }


@router_v1.get("/activities", response_model=list[ActivityOut])
def list_activities(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    items = db.query(Activity).order_by(Activity.id.desc()).all()
    return [
        {
            "id": item.public_id,
            "title": item.title,
            "detail": item.detail,
            "time": item.time_label,
            "tone": item.tone,
        }
        for item in items
    ]


@router_v1.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    items = db.query(Notification).order_by(Notification.id.desc()).all()
    return [
        {
            "id": item.public_id,
            "title": item.title,
            "detail": item.detail,
            "time": item.time_label,
            "unread": item.unread,
        }
        for item in items
    ]


@router_v1.get("/settings/preferences", response_model=PreferenceOut)
def get_preferences(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    item = db.query(Preference).filter(Preference.user_id == user.id).first()
    if not item:
        item = Preference(user_id=user.id, display_name=user.name, email=user.email)
        db.add(item)
        db.commit()
        db.refresh(item)
    return item


@router_v1.put("/settings/preferences", response_model=PreferenceOut)
def update_preferences(
    payload: PreferenceUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    item = db.query(Preference).filter(Preference.user_id == user.id).first()
    if not item:
        item = Preference(user_id=user.id, display_name=user.name, email=user.email)
        db.add(item)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item
