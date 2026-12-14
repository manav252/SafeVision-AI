from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import current_user
from ..models import Alert, AlertStatus, SafetyEvent, User
from ..schemas import DashboardSummary
from ..services.heatmap import build_heatmap, latest_plant_signals

router = APIRouter()


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(db: Session = Depends(get_db), _: User = Depends(current_user)) -> DashboardSummary:
    events = db.query(SafetyEvent).order_by(SafetyEvent.created_at.desc()).limit(250).all()
    active_alerts = db.query(Alert).filter(Alert.status != AlertStatus.resolved).count()
    return DashboardSummary(
        total_events=db.query(SafetyEvent).count(),
        active_alerts=active_alerts,
        risk_distribution=build_risk_distribution(db),
        recent_incidents=events[:10],
        heatmap_summary=build_heatmap(events, latest_plant_signals(db)),
    )


def build_risk_distribution(db: Session) -> dict[str, int]:
    """Events per severity over all events, so the buckets add up to total_events."""
    distribution = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    rows = db.query(SafetyEvent.severity, func.count()).group_by(SafetyEvent.severity).all()
    for severity, count in rows:
        distribution[severity.value] = count
    return distribution
