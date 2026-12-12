from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import current_user
from ..models import Alert, AlertStatus, SafetyEvent, User
from ..schemas import AlertsSummary, EventsSummary, SafetyReport

router = APIRouter()


@router.get("/events-summary", response_model=EventsSummary)
def events_summary(db: Session = Depends(get_db), _: User = Depends(current_user)) -> EventsSummary:
    return count_events(db)


@router.get("/alerts-summary", response_model=AlertsSummary)
def alerts_summary(db: Session = Depends(get_db), _: User = Depends(current_user)) -> AlertsSummary:
    return count_alerts(db)


@router.get("/safety-report", response_model=SafetyReport)
def safety_report(db: Session = Depends(get_db), _: User = Depends(current_user)) -> SafetyReport:
    recent_events = db.query(SafetyEvent).order_by(SafetyEvent.created_at.desc()).limit(20).all()
    open_alerts = (
        db.query(Alert)
        .filter(Alert.status == AlertStatus.open)
        .order_by(Alert.created_at.desc())
        .limit(20)
        .all()
    )
    return SafetyReport(
        generated_at=datetime.now(timezone.utc),
        events=count_events(db),
        alerts=count_alerts(db),
        recent_events=recent_events,
        open_alerts=open_alerts,
    )


def _counts(db: Session, column) -> dict[str, int]:
    rows = db.query(column, func.count()).group_by(column).all()
    return {getattr(value, "value", value): count for value, count in rows}


def count_events(db: Session) -> EventsSummary:
    """Totals over every stored event, not just the newest page."""
    by_severity = _counts(db, SafetyEvent.severity)
    return EventsSummary(
        total_events=sum(by_severity.values()),
        by_severity=by_severity,
        by_type=_counts(db, SafetyEvent.event_type),
    )


def count_alerts(db: Session) -> AlertsSummary:
    """Totals over every stored alert. Active means not yet resolved, as on the dashboard."""
    by_status = _counts(db, Alert.status)
    return AlertsSummary(
        total_alerts=sum(by_status.values()),
        active_alerts=sum(count for status, count in by_status.items() if status != AlertStatus.resolved.value),
        by_status=by_status,
        by_severity=_counts(db, Alert.severity),
    )
