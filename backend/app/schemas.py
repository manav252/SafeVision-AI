from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from .models import AlertSeverity, AlertStatus, UserRole


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8)
    role: UserRole = UserRole.viewer


class UserRead(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class CameraCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    stream_url: str | None = None
    zone_name: str = Field(default="Pending Setup", max_length=120)
    restricted_zone: dict | None = None


class CameraZoneUpdate(BaseModel):
    zone_name: str = Field(min_length=1, max_length=120)
    restricted_zone: dict | None = None


class CameraRead(CameraCreate):
    id: UUID
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SafetyEventCreate(BaseModel):
    camera_id: UUID | None = None
    zone_name: str = Field(default="Plant", max_length=120)
    event_type: str = Field(min_length=1, max_length=80)
    message: str
    worker_id: str | None = Field(default=None, max_length=120)
    evidence_uri: str | None = None
    metadata_json: dict | None = None


class SafetyEventRead(SafetyEventCreate):
    id: UUID
    severity: AlertSeverity
    risk_score: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AlertResolve(BaseModel):
    response_notes: str = Field(min_length=1, max_length=2000)


class AlertRead(BaseModel):
    id: UUID
    event_id: UUID
    title: str
    severity: AlertSeverity
    status: AlertStatus
    assigned_to: str | None = None
    response_notes: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PlantSignalCreate(BaseModel):
    zone_name: str = Field(min_length=1, max_length=120)
    methane_lel: float = Field(default=0, ge=0)
    co_ppm: float = Field(default=0, ge=0)
    h2s_ppm: float = Field(default=0, ge=0)
    oxygen_percent: float = Field(default=20.9, ge=0, le=100)
    permit_type: str | None = Field(default=None, max_length=120)
    equipment_status: str | None = Field(default=None, max_length=160)
    shift_status: str | None = Field(default=None, max_length=160)


class PlantSignalRead(PlantSignalCreate):
    id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RiskSummary(BaseModel):
    risk_score: int
    risk_level: str
    factors: list[str]
    recommendation: str


class PpeStatus(BaseModel):
    helmet: bool = True
    vest: bool = True
    gloves: bool | None = None
    boots: bool | None = None


class GasReadings(BaseModel):
    methane_lel: float = Field(default=0, ge=0)
    co_ppm: float = Field(default=0, ge=0)
    h2s_ppm: float = Field(default=0, ge=0)
    oxygen_percent: float = Field(default=20.9, ge=0, le=100)


class ZoneStatus(BaseModel):
    zone_name: str = Field(default="Plant", max_length=120)
    restricted_zone_breach: bool = False


class DetectionCreate(BaseModel):
    camera_id: UUID | None = None
    worker_id: str | None = Field(default=None, max_length=120)
    detection_type: str = Field(default="person", max_length=80)
    confidence_score: float = Field(ge=0, le=1)
    ppe_status: PpeStatus = Field(default_factory=PpeStatus)
    gas_readings: GasReadings = Field(default_factory=GasReadings)
    zone_status: ZoneStatus = Field(default_factory=ZoneStatus)
    metadata: dict | None = None


class DetectionRead(BaseModel):
    event: SafetyEventRead
    calculated_risk_score: int
    alert_created: bool
    risk_factors: list[str]


class EventsSummary(BaseModel):
    total_events: int
    by_severity: dict[str, int]
    by_type: dict[str, int]


class AlertsSummary(BaseModel):
    total_alerts: int
    active_alerts: int
    by_status: dict[str, int]
    by_severity: dict[str, int]


class SafetyReport(BaseModel):
    generated_at: datetime
    events: EventsSummary
    alerts: AlertsSummary
    recent_events: list[SafetyEventRead]
    open_alerts: list[AlertRead]


class DashboardSummary(BaseModel):
    total_events: int
    active_alerts: int
    risk_distribution: dict[str, int]
    recent_incidents: list[SafetyEventRead]
    heatmap_summary: dict
