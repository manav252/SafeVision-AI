from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import current_user, ensure_camera_exists, require_roles
from ..models import Alert, AlertSeverity, SafetyEvent, User, UserRole
from ..schemas import SafetyEventCreate, SafetyEventRead
from ..services.risk_engine import classify_severity, score_event

router = APIRouter()


@router.post("/", response_model=SafetyEventRead)
def create_event(
    payload: SafetyEventCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.admin, UserRole.safety_officer, UserRole.operator)),
) -> SafetyEvent:
    ensure_camera_exists(db, payload.camera_id)
    risk_score = score_event(payload.model_dump())
    event = SafetyEvent(
        **payload.model_dump(),
        risk_score=risk_score,
        severity=classify_severity(risk_score),
    )
    db.add(event)
    db.flush()
    if risk_score >= 35:
        db.add(Alert(event_id=event.id, title=payload.message[:150], severity=event.severity))
    db.commit()
    db.refresh(event)
    return event


@router.get("/", response_model=list[SafetyEventRead])
def list_events(
    camera_id: UUID | None = None,
    severity: AlertSeverity | None = None,
    event_type: str | None = None,
    since: datetime | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(current_user),
) -> list[SafetyEvent]:
    query = db.query(SafetyEvent)
    if camera_id:
        query = query.filter(SafetyEvent.camera_id == camera_id)
    if severity:
        query = query.filter(SafetyEvent.severity == severity)
    if event_type:
        query = query.filter(SafetyEvent.event_type == event_type)
    if since:
        if since.tzinfo is not None:
            # Stored times are naive UTC.
            since = since.astimezone(timezone.utc).replace(tzinfo=None)
        query = query.filter(SafetyEvent.created_at >= since)
    return query.order_by(SafetyEvent.created_at.desc(), SafetyEvent.id).offset(offset).limit(limit).all()

