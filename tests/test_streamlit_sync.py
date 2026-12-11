from safevision_api_client import build_detection_payload


def test_streamlit_violation_maps_to_detection_payload():
    payload = build_detection_payload(
        {
            "frame": 42,
            "timestamp": "1.68s",
            "violation_type": "restricted_zone_breach",
            "severity": "HIGH",
            "risk_points": 40,
            "zone_name": "Zone A",
            "message": "Worker entered Zone A",
        },
        {
            "readings": {
                "methane_lel": 12,
                "co_ppm": 4,
                "h2s_ppm": 0,
                "oxygen_pct": 20.9,
            }
        },
    )

    assert payload["detection_type"] == "restricted_zone_breach"
    assert payload["zone_status"]["zone_name"] == "Zone A"
    assert payload["zone_status"]["restricted_zone_breach"] is True
    assert payload["gas_readings"]["methane_lel"] == 12
    assert payload["metadata"]["source"] == "streamlit"


def test_zero_readings_are_sent_as_zero_not_as_defaults():
    payload = build_detection_payload(
        {"violation_type": "gas_risk", "confidence": 0},
        {"readings": {"oxygen_pct": 0, "methane_lel": 0}},
    )

    # 0 % oxygen is the most dangerous reading there is; it must not turn into a normal 20.9 %.
    assert payload["gas_readings"]["oxygen_percent"] == 0
    assert payload["gas_readings"]["methane_lel"] == 0
    assert payload["confidence_score"] == 0


def test_missing_readings_fall_back_to_normal_air():
    payload = build_detection_payload({"violation_type": "no_helmet"}, {"readings": {"oxygen_percent": 18.2}})
    assert payload["gas_readings"]["oxygen_percent"] == 18.2
    assert build_detection_payload({})["gas_readings"]["oxygen_percent"] == 20.9


def test_ppe_violation_maps_to_ppe_status():
    helmet_payload = build_detection_payload({"violation_type": "no_helmet"})
    vest_payload = build_detection_payload({"violation_type": "no_vest"})

    assert helmet_payload["ppe_status"]["helmet"] is False
    assert helmet_payload["ppe_status"]["vest"] is True
    assert vest_payload["ppe_status"]["helmet"] is True
    assert vest_payload["ppe_status"]["vest"] is False


def test_sync_client_explains_refused_registration(monkeypatch):
    import pytest

    import safevision_api_client as client_module

    class Refused:
        status_code = 403

    monkeypatch.setattr(client_module.requests, "post", lambda *args, **kwargs: Refused())
    client = client_module.SafeVisionApiClient.__new__(client_module.SafeVisionApiClient)
    client.base_url, client.email, client.password, client.timeout_seconds = "http://api", "sync@x.io", "pw", 5

    with pytest.raises(RuntimeError, match="admin"):
        client._register_service_user()
