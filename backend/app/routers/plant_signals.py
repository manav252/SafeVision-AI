"""Gas readings and plant context (permits, equipment, shift) per zone."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import current_user, require_roles
from ..models import PlantSignal, User, UserRole
from ..schemas import PlantSignalCreate, PlantSignalRead

router = APIRouter()


@router.post("/", response_model=PlantSignalRead)
def record_plant_signal(
    payload: PlantSignalCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.admin, UserRole.safety_officer, UserRole.operator)),
) -> PlantSignal:
    signal = PlantSignal(**payload.model_dump())
    db.add(signal)
    db.commit()
    db.refresh(signal)
    return signal


@router.get("/", response_model=list[PlantSignalRead])
def list_plant_signals(
    zone_name: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(current_user),
) -> list[PlantSignal]:
    """Newest readings first, optionally for one zone."""
    query = db.query(PlantSignal)
    if zone_name:
        query = query.filter(PlantSignal.zone_name == zone_name)
    return query.order_by(PlantSignal.created_at.desc()).limit(limit).all()
