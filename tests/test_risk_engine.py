import pytest

pytest.importorskip("cv2")

from detector import Detection  # noqa: E402
from risk_engine import RiskEngine  # noqa: E402

ZONE = [(0, 0), (100, 0), (100, 100), (0, 100)]


def _gas(**overrides):
    context = {"enabled": True, "readings": {"methane_lel": 12}, "permit_type": "None"}
    context.update(overrides)
    return context


def test_missing_permit_is_not_treated_as_active_work():
    context = _gas()
    del context["permit_type"]
    result = RiskEngine().evaluate_gas_context(1, 0.0, context)
    assert [v["violation_type"] for v in result.violations] == ["hazardous_gas_accumulation"]
    assert result.score == RiskEngine.GAS_ACCUMULATION_POINTS


def test_active_permit_with_elevated_gas_adds_compound_risk():
    result = RiskEngine().evaluate_gas_context(1, 0.0, _gas(permit_type="Hot Work Permit"))
    types = [v["violation_type"] for v in result.violations]
    assert "compound_gas_work_permit_risk" in types
    assert result.score == RiskEngine.GAS_ACCUMULATION_POINTS + RiskEngine.COMPOUND_GAS_WORK_POINTS


def test_disabled_gas_context_scores_zero():
    result = RiskEngine().evaluate_gas_context(1, 0.0, {"enabled": False, "readings": {"methane_lel": 50}})
    assert result.score == 0 and result.violations == []


def test_critical_gas_marks_alert_high():
    result = RiskEngine().evaluate_gas_context(1, 0.0, _gas(readings={"co_ppm": 150}))
    assert result.violations[0]["severity"] == "HIGH"


def test_normal_oxygen_is_not_flagged():
    result = RiskEngine().evaluate_gas_context(1, 0.0, _gas(readings={"oxygen_pct": 20.9}))
    assert result.violations == []


def test_frame_score_is_capped_and_levelled():
    people = [
        Detection("person", 0.9, (10, 10, 50, 90), missing_helmet=True, missing_vest=True),
        Detection("person", 0.9, (20, 20, 60, 95), missing_helmet=True, missing_vest=True),
    ]
    result = RiskEngine().evaluate_frame(3, 1.5, people, ZONE, fallback_mode=False)
    assert result.score == 100
    assert result.level == "HIGH"
    assert {v["violation_type"] for v in result.violations} == {"restricted_zone_breach", "no_helmet", "no_vest"}


def test_person_outside_zone_has_no_zone_violation():
    person = Detection("person", 0.9, (300, 300, 340, 400))
    result = RiskEngine().evaluate_frame(1, 0.0, [person], ZONE, fallback_mode=False)
    assert result.score == 0 and result.level == "LOW"


def test_gas_elevated_reasons_lists_each_reading_over_its_alarm_level():
    from risk_engine import gas_elevated_reasons

    assert gas_elevated_reasons({"methane_lel": 2, "co_ppm": 8, "h2s_ppm": 1, "oxygen_pct": 20.9}) == []
    assert gas_elevated_reasons({"methane_lel": 14, "oxygen_pct": 18.7}) == ["CH4 14% LEL", "O2 18.7%"]
    assert gas_elevated_reasons({"oxygen_pct": 24.0}) == ["O2 24.0%"]
    assert gas_elevated_reasons({"co_ppm": 35, "h2s_ppm": 10}) == ["CO 35 ppm", "H2S 10 ppm"]
