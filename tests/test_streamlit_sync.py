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


class _Response:
    def __init__(self, status_code, body=None):
        self.status_code = status_code
        self._body = body or {}

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class _FakeBackend:
    """Stands in for requests.post: issues numbered tokens and accepts only the newest one."""

    def __init__(self, fail_rows=()):
        self.tokens = 0
        self.detections = []
        self.fail_rows = set(fail_rows)

    def post(self, url, json=None, data=None, headers=None, timeout=None):
        if url.endswith("/auth/register"):
            return _Response(409)
        if url.endswith("/auth/login"):
            self.tokens += 1
            return _Response(200, {"access_token": f"token-{self.tokens}"})
        if headers["Authorization"] != f"Bearer token-{self.tokens}":
            return _Response(401)
        if json["metadata"]["frame"] in self.fail_rows:
            return _Response(500)
        self.detections.append(json["metadata"]["frame"])
        return _Response(200)


def _client(monkeypatch, backend):
    import safevision_api_client as client_module

    monkeypatch.setattr(client_module.requests, "post", backend.post)
    monkeypatch.setenv("SAFEVISION_BACKEND_SYNC", "true")
    return client_module.SafeVisionApiClient(base_url="http://api", email="sync@x.io", password="pw")


def test_sync_logs_in_again_when_the_token_has_expired(monkeypatch):
    backend = _FakeBackend()
    client = _client(monkeypatch, backend)
    assert client.sync_events([{"frame": 1}]).synced == 1

    backend.tokens += 1  # the server no longer accepts the client's token
    result = client.sync_events([{"frame": 2}, {"frame": 3}])

    assert result.synced == 2 and result.error is None
    assert backend.detections == [1, 2, 3]


def test_failed_row_does_not_lose_count_of_rows_already_sent(monkeypatch):
    backend = _FakeBackend(fail_rows={3})
    client = _client(monkeypatch, backend)

    result = client.sync_events([{"frame": 1}, {"frame": 2}, {"frame": 3}, {"frame": 4}])

    assert result.synced == 2
    assert "500" in result.error
    assert backend.detections == [1, 2]
