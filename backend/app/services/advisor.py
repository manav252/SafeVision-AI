from ..models import SafetyEvent

GAS_SIGNALS = ("gas", "methane", "h2s", "co_elevated", "oxygen")
ZONE_SIGNALS = ("zone", "entry")
PPE_SIGNALS = ("ppe", "helmet", "vest")


def _signals(event: SafetyEvent) -> list[str]:
    """Event type plus any risk factors recorded by the detection endpoint.

    Detections are all stored with event_type "detection", so the factors
    (missing_helmet, methane_elevated, ...) are what says what went wrong.
    """
    factors = (event.metadata_json or {}).get("risk_factors") or []
    return [str(event.event_type).lower(), *(str(factor).lower() for factor in factors)]


def _mentions(signals: set[str], keywords: tuple[str, ...]) -> bool:
    return any(keyword in signal for signal in signals for keyword in keywords)


def generate_advisor_summary(events: list[SafetyEvent]) -> dict:
    if not events:
        return {
            "risk_level": "LOW",
            "risk_score": 0,
            "summary": "No active safety events. Continue monitoring configured cameras.",
            "recommended_actions": ["Keep CCTV feeds online", "Maintain gas sensor polling", "Review permits before shift handover"],
            "confidence": 0,
        }

    max_score = max(event.risk_score for event in events)
    recent = {signal for event in events[:10] for signal in _signals(event)}
    actions = []
    if _mentions(recent, GAS_SIGNALS):
        actions.extend(["Verify gas reading", "Increase ventilation", "Pause hot work"])
    if _mentions(recent, ZONE_SIGNALS):
        actions.extend(["Clear restricted zone", "Notify area supervisor", "Preserve CCTV evidence"])
    if _mentions(recent, PPE_SIGNALS):
        actions.extend(["Recheck PPE compliance", "Issue worker warning"])
    actions = list(dict.fromkeys(actions))[:5] or ["Notify safety administrator", "Review latest events"]
    return {
        "risk_level": "CRITICAL" if max_score >= 85 else "HIGH" if max_score >= 65 else "MEDIUM" if max_score >= 35 else "LOW",
        "risk_score": max_score,
        "summary": "SafeVision AI detected correlated safety signals across CCTV, plant context, and operating permits.",
        "recommended_actions": actions,
        "confidence": min(98, 55 + len(events[:10]) * 4),
    }

