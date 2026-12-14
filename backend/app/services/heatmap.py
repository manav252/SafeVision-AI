from collections import defaultdict
from collections.abc import Iterable

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import PlantSignal, SafetyEvent
from .risk_engine import risk_level, score_gas


def latest_plant_signals(db: Session) -> list[PlantSignal]:
    """The newest plant signal of each zone: the current gas reading there."""
    newest = (
        db.query(PlantSignal.zone_name, func.max(PlantSignal.created_at).label("created_at"))
        .group_by(PlantSignal.zone_name)
        .subquery()
    )
    return (
        db.query(PlantSignal)
        .join(
            newest,
            (PlantSignal.zone_name == newest.c.zone_name) & (PlantSignal.created_at == newest.c.created_at),
        )
        .all()
    )


def build_heatmap(events: list[SafetyEvent], signals: Iterable[PlantSignal] = ()) -> dict:
    """Zone risk from safety events, raised by each zone's current gas reading.

    A zone whose latest plant signal is past an alarm level appears even with no events.
    """
    zones: dict[str, dict] = defaultdict(lambda: {"risk_score": 0, "events": 0, "factors": set()})
    for event in events:
        zone = event.zone_name or "Plant"
        zones[zone]["risk_score"] = max(zones[zone]["risk_score"], event.risk_score)
        zones[zone]["events"] += 1
        zones[zone]["factors"].add(event.event_type)

    gas_scores: dict[str, int] = {}
    for signal in signals:
        score, factors = score_gas(
            {
                "methane_lel": signal.methane_lel,
                "co_ppm": signal.co_ppm,
                "h2s_ppm": signal.h2s_ppm,
                "oxygen_percent": signal.oxygen_percent,
            }
        )
        if score:
            gas_scores[signal.zone_name] = max(gas_scores.get(signal.zone_name, 0), score)
            zones[signal.zone_name]["factors"].update(factors)

    result = []
    for zone, data in zones.items():
        score = min(100, max(data["risk_score"] + min(15, data["events"]), gas_scores.get(zone, 0)))
        result.append(
            {
                "zone": zone,
                "risk_score": score,
                "risk_level": risk_level(score),
                "event_count": data["events"],
                "factors": sorted(data["factors"]),
            }
        )
    return {"zones": sorted(result, key=lambda item: item["risk_score"], reverse=True)}
