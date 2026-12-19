import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import Lesson, User
from app.schemas import LessonCreate, LessonOut
from app.services.resolvers import safe_json_list

router_v1 = APIRouter()


def _lesson_to_v1(item: Lesson) -> dict:
    return {
        "id": item.public_id,
        "title": item.title,
        "observation": item.observation,
        "supporting_memory_ids": safe_json_list(item.supporting_memory_ids),
        "pattern": item.pattern,
        "improvement": item.improvement,
        "created": item.created_label,
    }


@router_v1.get("", response_model=list[LessonOut])
@router_v1.get("/", response_model=list[LessonOut], include_in_schema=False)
def list_lessons(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return [_lesson_to_v1(item) for item in db.query(Lesson).order_by(Lesson.id).all()]


@router_v1.post("", response_model=LessonOut, status_code=201)
@router_v1.post("/", response_model=LessonOut, status_code=201, include_in_schema=False)
def create_lesson(
    payload: LessonCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    item = Lesson(
        public_id=f"LES-{100 + db.query(Lesson).count()}",
        title=payload.title,
        observation=payload.observation,
        supporting_memory_ids=json.dumps(payload.supporting_memory_ids),
        pattern=payload.pattern,
        improvement=payload.improvement,
        created_label=datetime.now(timezone.utc).strftime("%b %d, %Y"),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _lesson_to_v1(item)
