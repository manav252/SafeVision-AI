def test_health_endpoint(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_auth_register_and_login(client):
    payload = {
        "email": "operator@safevision.ai",
        "full_name": "Plant Operator",
        "password": "ChangeMe123",
        "role": "operator",
    }

    register = client.post("/api/v1/auth/register", json=payload)
    assert register.status_code == 200
    assert register.json()["email"] == payload["email"]

    login = client.post(
        "/api/v1/auth/login",
        data={"username": payload["email"], "password": payload["password"]},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"
    assert login.json()["access_token"]


def test_events_api_creates_event_and_alert(client, auth_headers):
    payload = {
        "zone_name": "Zone A",
        "event_type": "restricted_zone_breach",
        "message": "Worker entered restricted zone with gas warning",
    }

    created = client.post("/api/v1/events/", json=payload, headers=auth_headers)
    assert created.status_code == 200
    assert created.json()["risk_score"] >= 35

    events = client.get("/api/v1/events/", headers=auth_headers)
    assert events.status_code == 200
    assert len(events.json()) == 1


def test_alerts_api_lists_and_acknowledges_alert(client, auth_headers):
    client.post(
        "/api/v1/events/",
        json={
            "zone_name": "Zone A",
            "event_type": "gas_permit_risk",
            "message": "Gas elevated during active permit",
        },
        headers=auth_headers,
    )

    alerts = client.get("/api/v1/alerts/", headers=auth_headers)
    assert alerts.status_code == 200
    alert_id = alerts.json()[0]["id"]

    acknowledged = client.patch(f"/api/v1/alerts/{alert_id}/acknowledge", headers=auth_headers)
    assert acknowledged.status_code == 200
    assert acknowledged.json()["status"] == "ACKNOWLEDGED"


def test_detection_api_records_detection_event(client, auth_headers):
    payload = {
        "detection_type": "person",
        "confidence_score": 0.87,
        "worker_id": "WKR-204",
        "ppe_status": {"helmet": False, "vest": True},
        "gas_readings": {"methane_lel": 12, "co_ppm": 10, "h2s_ppm": 0, "oxygen_percent": 20.9},
        "zone_status": {"zone_name": "Zone B", "restricted_zone_breach": True},
        "metadata": {"bbox": [10, 20, 100, 220]},
    }

    response = client.post("/api/v1/detection/", json=payload, headers=auth_headers)
    body = response.json()

    assert response.status_code == 200
    assert body["calculated_risk_score"] >= 35
    assert body["alert_created"] is True
    assert "missing_helmet" in body["risk_factors"]
    assert body["event"]["zone_name"] == "Zone B"


def test_dashboard_summary(client, auth_headers):
    client.post(
        "/api/v1/detection/",
        json={
            "confidence_score": 0.91,
            "ppe_status": {"helmet": False, "vest": False},
            "zone_status": {"zone_name": "Zone C", "restricted_zone_breach": False},
        },
        headers=auth_headers,
    )

    response = client.get("/api/v1/dashboard/summary", headers=auth_headers)
    body = response.json()

    assert response.status_code == 200
    assert body["total_events"] == 1
    assert body["active_alerts"] == 1
    assert body["recent_incidents"][0]["zone_name"] == "Zone C"
    assert body["heatmap_summary"]["zones"]


def test_reports_api_returns_export_ready_json(client, auth_headers):
    client.post(
        "/api/v1/events/",
        json={"zone_name": "Zone A", "event_type": "gas_permit_risk", "message": "Gas elevated during active permit"},
        headers=auth_headers,
    )

    response = client.get("/api/v1/reports/safety-report", headers=auth_headers)
    body = response.json()

    assert response.status_code == 200
    assert body["events"]["total_events"] == 1
    assert body["alerts"]["total_alerts"] == 1
    assert body["recent_events"]


def _register(client, email, role, headers=None):
    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Test User", "password": "ChangeMe123", "role": role},
        headers=headers or {},
    )


def test_self_registration_cannot_claim_admin(client, auth_headers):
    response = _register(client, "intruder@example.com", "admin")
    assert response.status_code == 403


def test_self_registration_as_viewer_is_allowed(client, auth_headers):
    response = _register(client, "viewer@example.com", "viewer")
    assert response.status_code == 200
    assert response.json()["role"] == "viewer"


def test_admin_can_create_safety_officer(client, auth_headers):
    response = _register(client, "officer@example.com", "safety_officer", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["role"] == "safety_officer"


def test_non_admin_cannot_create_elevated_users(client, auth_headers):
    _register(client, "viewer2@example.com", "viewer")
    login = client.post("/api/v1/auth/login", data={"username": "viewer2@example.com", "password": "ChangeMe123"})
    viewer_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    response = _register(client, "sneaky@example.com", "operator", headers=viewer_headers)
    assert response.status_code == 403


def _open_alert(client, headers):
    client.post(
        "/api/v1/events/",
        json={"zone_name": "Zone B", "event_type": "gas_permit_risk", "message": "Gas elevated during permit"},
        headers=headers,
    )
    return client.get("/api/v1/alerts/", headers=headers).json()[0]["id"]


def test_safety_officer_can_resolve_alert_with_notes(client, auth_headers):
    alert_id = _open_alert(client, auth_headers)

    resolved = client.patch(
        f"/api/v1/alerts/{alert_id}/resolve",
        json={"response_notes": "Area ventilated and re-tested"},
        headers=auth_headers,
    )

    assert resolved.status_code == 200
    assert resolved.json()["status"] == "RESOLVED"
    assert resolved.json()["response_notes"] == "Area ventilated and re-tested"
    open_alerts = client.get("/api/v1/alerts/?status=OPEN", headers=auth_headers).json()
    assert alert_id not in {alert["id"] for alert in open_alerts}


def test_resolving_twice_or_without_notes_is_rejected(client, auth_headers):
    alert_id = _open_alert(client, auth_headers)

    assert client.patch(f"/api/v1/alerts/{alert_id}/resolve", json={"response_notes": ""}, headers=auth_headers).status_code == 422
    assert client.patch(f"/api/v1/alerts/{alert_id}/resolve", json={"response_notes": "done"}, headers=auth_headers).status_code == 200
    assert client.patch(f"/api/v1/alerts/{alert_id}/resolve", json={"response_notes": "again"}, headers=auth_headers).status_code == 409


def test_viewer_cannot_resolve_alerts(client, auth_headers):
    alert_id = _open_alert(client, auth_headers)
    _register(client, "watcher@example.com", "viewer")
    login = client.post("/api/v1/auth/login", data={"username": "watcher@example.com", "password": "ChangeMe123"})
    viewer_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    response = client.patch(f"/api/v1/alerts/{alert_id}/resolve", json={"response_notes": "x"}, headers=viewer_headers)
    assert response.status_code == 403


def test_dashboard_total_events_is_not_capped(client, auth_headers):
    from backend.app.database import SessionLocal
    from backend.app.models import AlertSeverity, SafetyEvent

    with SessionLocal() as db:
        db.add_all(
            SafetyEvent(zone_name="Zone A", event_type="test", message="m", severity=AlertSeverity.low, risk_score=5)
            for _ in range(260)
        )
        db.commit()

    body = client.get("/api/v1/dashboard/summary", headers=auth_headers).json()
    assert body["total_events"] == 260
    assert len(body["recent_incidents"]) == 10
    assert body["risk_distribution"] == {"LOW": 260, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}


def test_acknowledged_alerts_stay_active_until_resolved(client, auth_headers):
    alert_id = _open_alert(client, auth_headers)

    client.patch(f"/api/v1/alerts/{alert_id}/acknowledge", headers=auth_headers)
    assert client.get("/api/v1/dashboard/summary", headers=auth_headers).json()["active_alerts"] == 1

    client.patch(f"/api/v1/alerts/{alert_id}/resolve", json={"response_notes": "Cleared"}, headers=auth_headers)
    assert client.get("/api/v1/dashboard/summary", headers=auth_headers).json()["active_alerts"] == 0


def test_safety_report_counts_every_event_and_keeps_old_open_alerts(client, auth_headers):
    from backend.app.database import SessionLocal
    from backend.app.models import Alert, AlertSeverity, AlertStatus, SafetyEvent

    with SessionLocal() as db:
        old = SafetyEvent(zone_name="Zone A", event_type="gas", message="old", severity=AlertSeverity.high, risk_score=70)
        db.add(old)
        db.flush()
        db.add(Alert(event_id=old.id, title="old open alert", severity=AlertSeverity.high))
        for _ in range(120):
            event = SafetyEvent(zone_name="Zone B", event_type="ppe", message="m", severity=AlertSeverity.medium, risk_score=40)
            db.add(event)
            db.flush()
            db.add(Alert(event_id=event.id, title="handled", severity=AlertSeverity.medium, status=AlertStatus.resolved))
        db.commit()

    body = client.get("/api/v1/reports/safety-report", headers=auth_headers).json()
    assert body["events"]["total_events"] == 121
    assert body["events"]["by_type"] == {"gas": 1, "ppe": 120}
    assert body["alerts"]["total_alerts"] == 121
    assert body["alerts"]["by_status"] == {"OPEN": 1, "RESOLVED": 120}
    assert [alert["title"] for alert in body["open_alerts"]] == ["old open alert"]
    assert len(body["recent_events"]) == 20


def test_report_and_dashboard_agree_on_active_alerts(client, auth_headers):
    alert_id = _open_alert(client, auth_headers)
    client.patch(f"/api/v1/alerts/{alert_id}/acknowledge", headers=auth_headers)

    report = client.get("/api/v1/reports/alerts-summary", headers=auth_headers).json()
    dashboard = client.get("/api/v1/dashboard/summary", headers=auth_headers).json()
    assert report["active_alerts"] == dashboard["active_alerts"] == 1
    assert report["by_status"] == {"ACKNOWLEDGED": 1}


def test_email_is_case_insensitive_for_register_and_login(client, auth_headers):
    assert _register(client, "Worker.One@Plant.com", "viewer").status_code == 200
    assert _register(client, "worker.one@plant.com", "viewer").status_code == 409

    login = client.post("/api/v1/auth/login", data={"username": "WORKER.ONE@plant.com", "password": "ChangeMe123"})
    assert login.status_code == 200


def test_disabled_accounts_cannot_log_in(client, auth_headers):
    from backend.app.database import SessionLocal
    from backend.app.models import User

    _register(client, "former@plant.com", "viewer")
    with SessionLocal() as db:
        db.query(User).filter(User.email == "former@plant.com").update({"is_active": False})
        db.commit()

    login = client.post("/api/v1/auth/login", data={"username": "former@plant.com", "password": "ChangeMe123"})
    assert login.status_code == 403
    wrong = client.post("/api/v1/auth/login", data={"username": "former@plant.com", "password": "wrong-password"})
    assert wrong.status_code == 401
    unknown = client.post("/api/v1/auth/login", data={"username": "nobody@plant.com", "password": "ChangeMe123"})
    assert unknown.status_code == 401


def test_values_longer_than_their_columns_are_422(client, auth_headers):
    long_zone = {"zone_name": "Z" * 121, "event_type": "test", "message": "m"}
    assert client.post("/api/v1/events/", json=long_zone, headers=auth_headers).status_code == 422
    long_type = {"zone_name": "Zone A", "event_type": "t" * 81, "message": "m"}
    assert client.post("/api/v1/events/", json=long_type, headers=auth_headers).status_code == 422
    camera = {"name": "C" * 121, "zone_name": "Zone A"}
    assert client.post("/api/v1/cameras/", json=camera, headers=auth_headers).status_code == 422
    detection = {"confidence_score": 0.9, "worker_id": "W" * 121}
    assert client.post("/api/v1/detection/", json=detection, headers=auth_headers).status_code == 422


def test_events_for_unknown_cameras_are_422(client, auth_headers):
    from uuid import uuid4

    event = {"camera_id": str(uuid4()), "zone_name": "Zone A", "event_type": "test", "message": "m"}
    response = client.post("/api/v1/events/", json=event, headers=auth_headers)
    assert response.status_code == 422 and response.json()["detail"] == "Unknown camera_id"
    detection = {"camera_id": str(uuid4()), "confidence_score": 0.9}
    assert client.post("/api/v1/detection/", json=detection, headers=auth_headers).status_code == 422

    camera = client.post("/api/v1/cameras/", json={"name": "Gate 1"}, headers=auth_headers).json()
    event["camera_id"] = camera["id"]
    assert client.post("/api/v1/events/", json=event, headers=auth_headers).status_code == 200


def test_resolved_alert_cannot_be_acknowledged_again(client, auth_headers):
    alert_id = _open_alert(client, auth_headers)
    client.patch(f"/api/v1/alerts/{alert_id}/resolve", json={"response_notes": "Cleared"}, headers=auth_headers)

    response = client.patch(f"/api/v1/alerts/{alert_id}/acknowledge", headers=auth_headers)
    assert response.status_code == 409
    alerts = client.get("/api/v1/alerts/", params={"status": "RESOLVED"}, headers=auth_headers).json()
    assert [alert["id"] for alert in alerts] == [alert_id]


def _post_event(client, headers, **overrides):
    payload = {"zone_name": "Zone A", "event_type": "no_helmet", "message": "Helmet missing", "metadata_json": {"confidence": 0.9}}
    payload.update(overrides)
    response = client.post("/api/v1/events/", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_events_list_filters_and_pages(client, auth_headers):
    camera = client.post("/api/v1/cameras/", json={"name": "Gate cam", "zone_name": "Gate"}, headers=auth_headers).json()
    _post_event(client, auth_headers, event_type="restricted_zone_entry", camera_id=camera["id"])
    for _ in range(3):
        _post_event(client, auth_headers)

    everything = client.get("/api/v1/events/", headers=auth_headers).json()
    assert len(everything) == 4
    by_camera = client.get(f"/api/v1/events/?camera_id={camera['id']}", headers=auth_headers).json()
    assert [event["camera_id"] for event in by_camera] == [camera["id"]]
    by_type = client.get("/api/v1/events/?event_type=no_helmet", headers=auth_headers).json()
    assert len(by_type) == 3

    first = client.get("/api/v1/events/?limit=2", headers=auth_headers).json()
    second = client.get("/api/v1/events/?limit=2&offset=2", headers=auth_headers).json()
    assert [event["id"] for event in first + second] == [event["id"] for event in everything]

    future = client.get("/api/v1/events/", params={"since": "2999-01-01T00:00:00+05:30"}, headers=auth_headers).json()
    assert future == []
    past = client.get("/api/v1/events/", params={"since": "2000-01-01T00:00:00Z"}, headers=auth_headers).json()
    assert len(past) == 4
    assert client.get("/api/v1/events/?limit=0", headers=auth_headers).status_code == 422
    assert client.get("/api/v1/events/?limit=501", headers=auth_headers).status_code == 422


def test_alerts_list_filters_by_severity_and_camera_and_pages(client, auth_headers):
    camera = client.post("/api/v1/cameras/", json={"name": "Gate cam", "zone_name": "Gate"}, headers=auth_headers).json()
    _post_event(client, auth_headers, event_type="restricted_zone_entry", camera_id=camera["id"])
    _post_event(client, auth_headers, event_type="gas_permit_risk")
    _post_event(client, auth_headers, event_type="gas_permit_risk")

    alerts = client.get("/api/v1/alerts/", headers=auth_headers).json()
    assert len(alerts) == 3
    severity = alerts[0]["severity"]
    same_severity = client.get(f"/api/v1/alerts/?severity={severity}", headers=auth_headers).json()
    assert same_severity and all(alert["severity"] == severity for alert in same_severity)
    camera_alerts = client.get(f"/api/v1/alerts/?camera_id={camera['id']}", headers=auth_headers).json()
    assert len(camera_alerts) == 1
    paged = client.get("/api/v1/alerts/?limit=1&offset=1", headers=auth_headers).json()
    assert [alert["id"] for alert in paged] == [alerts[1]["id"]]


def test_viewer_cannot_create_events_or_detections(client, auth_headers):
    _register(client, "looker@example.com", "viewer")
    login = client.post("/api/v1/auth/login", data={"username": "looker@example.com", "password": "ChangeMe123"})
    viewer_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    event = {"zone_name": "Zone A", "event_type": "gas_permit_risk", "message": "Fake alarm"}
    assert client.post("/api/v1/events/", json=event, headers=viewer_headers).status_code == 403
    detection = {"detection_type": "ppe", "confidence_score": 0.9, "ppe_status": {"helmet": False}}
    assert client.post("/api/v1/detection/", json=detection, headers=viewer_headers).status_code == 403
    assert client.get("/api/v1/alerts/", headers=auth_headers).json() == []
    assert client.get("/api/v1/events/", headers=viewer_headers).status_code == 200


def test_concurrent_duplicate_registration_gets_409(client, auth_headers, monkeypatch):
    from backend.app.routers import auth

    # Simulate a second request that passed the duplicate check before the first committed.
    monkeypatch.setattr(auth, "find_user_by_email", lambda db, email: None)
    assert _register(client, "twice@example.com", "viewer").status_code == 200
    response = _register(client, "twice@example.com", "viewer")
    assert response.status_code == 409
    assert client.get("/api/v1/events/", headers=auth_headers).status_code == 200
