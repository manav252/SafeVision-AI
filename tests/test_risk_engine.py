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
