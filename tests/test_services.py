from backend.app.models import AlertSeverity, SafetyEvent
from backend.app.services.advisor import generate_advisor_summary
from backend.app.services.risk_engine import classify_severity, score_detection, score_event, score_gas


def test_risk_engine_scores_detection_context():
    score, factors = score_detection(
        {
            "confidence_score": 0.92,
            "ppe_status": {"helmet": False, "vest": False},
            "gas_readings": {"methane_lel": 15, "co_ppm": 5, "h2s_ppm": 0, "oxygen_percent": 20.9},
            "zone_status": {"restricted_zone_breach": True},
        }
    )

    assert score == 95
    assert factors == ["missing_helmet", "missing_vest", "restricted_zone_breach", "methane_elevated"]
    assert classify_severity(score) == AlertSeverity.critical


def test_score_gas_flags_each_reading_at_its_alarm_level():
    assert score_gas({}) == (0, [])
    assert score_gas({"methane_lel": 9.9, "co_ppm": 34, "h2s_ppm": 9, "oxygen_percent": 19.5}) == (0, [])
    assert score_gas({"methane_lel": 10, "co_ppm": 35, "h2s_ppm": 10, "oxygen_percent": 18}) == (
        95,
        ["methane_elevated", "co_elevated", "h2s_elevated", "oxygen_out_of_range"],
    )
    assert score_gas({"oxygen_percent": 24})[1] == ["oxygen_out_of_range"]


def test_risk_engine_scores_event_text():
    score = score_event({"event_type": "gas_permit_risk", "message": "H2S elevated during permit"})

    assert score >= 65
    assert classify_severity(score) == AlertSeverity.high


def test_advisor_logic_empty_and_active_events():
    empty = generate_advisor_summary([])
    assert empty["risk_level"] == "LOW"
    assert empty["confidence"] == 0

    event = SafetyEvent(
        event_type="gas_permit_risk",
        message="Gas elevated during permit",
        risk_score=75,
        severity=AlertSeverity.high,
    )
    summary = generate_advisor_summary([event])

    assert summary["risk_level"] == "HIGH"
    assert "Verify gas reading" in summary["recommended_actions"]


def test_advisor_uses_risk_factors_of_detection_events():
    event = SafetyEvent(
        event_type="detection",
        message="Detection recorded for W-17: missing_helmet, h2s_elevated.",
        risk_score=45,
        severity=AlertSeverity.medium,
        metadata_json={"risk_factors": ["missing_helmet", "h2s_elevated"]},
    )
    actions = generate_advisor_summary([event])["recommended_actions"]

    assert actions[:3] == ["Verify gas reading", "Increase ventilation", "Pause hot work"]
    assert "Recheck PPE compliance" in actions
    assert "Notify safety administrator" not in actions


def test_advisor_handles_events_without_metadata():
    event = SafetyEvent(event_type="restricted_zone_breach", message="m", risk_score=30, severity=AlertSeverity.low)
    actions = generate_advisor_summary([event])["recommended_actions"]
    assert actions[0] == "Clear restricted zone"


def test_tokens_round_trip_and_reject_tampering_and_expiry(monkeypatch):
    from datetime import datetime, timedelta, timezone

    import jwt
    import pytest

    from backend.app.config import get_settings
    from backend.app.security import create_access_token, decode_token

    token = create_access_token("user@plant.com", "operator")
    claims = decode_token(token)
    assert (claims["sub"], claims["role"]) == ("user@plant.com", "operator")

    with pytest.raises(ValueError):
        decode_token(token[:-2] + ("AA" if not token.endswith("AA") else "BB"))
    with pytest.raises(ValueError):
        decode_token(jwt.encode({"sub": "x", "role": "admin"}, "a-different-secret-that-is-long-enough-for-hs256", algorithm="HS256"))
    expired = {"sub": "x", "role": "admin", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)}
    with pytest.raises(ValueError):
        decode_token(jwt.encode(expired, get_settings().secret_key, algorithm="HS256"))
    with pytest.raises(ValueError):  # "none" algorithm must not be accepted
        decode_token(jwt.encode({"sub": "x", "role": "admin"}, None, algorithm="none"))


def test_password_hashes_from_passlib_still_verify():
    from backend.app.security import hash_password, verify_password

    # Made by passlib's CryptContext(schemes=["bcrypt"]), which this app used before.
    old = "$2b$12$EXNiEC.ILUfRrc9w8ZKGO.o/T5qsnBwArMjeBtuYtw9yqAoU2/M1y"
    assert verify_password("ChangeMe123", old)
    assert not verify_password("ChangeMe124", old)
    # passlib cut passwords at bcrypt's 72-byte limit; an 80-character one must still work.
    old_long = "$2b$12$Vwz/QgEAg1gItmiRcm2gsexIhyFkqxE7i4L0fI6NNTu/sZP2FIcU2"
    assert verify_password("x" * 80, old_long)

    new = hash_password("ChangeMe123")
    assert new.startswith("$2b$12$") and verify_password("ChangeMe123", new)
    assert verify_password("é" * 100, hash_password("é" * 100))
    assert not verify_password("ChangeMe123", "not-a-hash")
