def _viewer_headers(client):
    client.post(
        "/api/v1/auth/register",
        json={"email": "viewer@plant.com", "full_name": "V", "password": "ChangeMe123", "role": "viewer"},
    )
    token = client.post(
        "/api/v1/auth/login", data={"username": "viewer@plant.com", "password": "ChangeMe123"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_plant_signals_are_stored_and_listed_newest_first(client, auth_headers):
    first = {"zone_name": "Tank Farm", "methane_lel": 4, "permit_type": "Hot Work"}
    second = {"zone_name": "Tank Farm", "methane_lel": 14, "oxygen_percent": 19.8}
    other = {"zone_name": "Boiler House", "co_ppm": 12}
    for body in (first, second, other):
        response = client.post("/api/v1/plant-signals/", json=body, headers=auth_headers)
        assert response.status_code == 200, response.text

    tank = client.get("/api/v1/plant-signals/", params={"zone_name": "Tank Farm"}, headers=auth_headers).json()
    assert [row["methane_lel"] for row in tank] == [14, 4]
    assert tank[1]["permit_type"] == "Hot Work"
    assert tank[0]["oxygen_percent"] == 19.8
    assert len(client.get("/api/v1/plant-signals/", headers=auth_headers).json()) == 3


def test_plant_signal_readings_are_validated(client, auth_headers):
    for bad in ({"zone_name": "Z", "co_ppm": -1}, {"zone_name": "Z", "oxygen_percent": 120}, {"zone_name": ""}):
        assert client.post("/api/v1/plant-signals/", json=bad, headers=auth_headers).status_code == 422


def test_viewers_can_read_but_not_record_plant_signals(client, auth_headers):
    headers = _viewer_headers(client)
    assert client.post("/api/v1/plant-signals/", json={"zone_name": "Z"}, headers=headers).status_code == 403
    assert client.get("/api/v1/plant-signals/", headers=headers).status_code == 200


def _heatmap_zones(client, headers):
    return {z["zone"]: z for z in client.get("/api/v1/heatmap/", headers=headers).json()["zones"]}


def test_heatmap_shows_a_zone_whose_latest_gas_reading_is_in_alarm(client, auth_headers):
    body = {"zone_name": "Tank Farm", "methane_lel": 14, "h2s_ppm": 12}
    assert client.post("/api/v1/plant-signals/", json=body, headers=auth_headers).status_code == 200

    zone = _heatmap_zones(client, auth_headers)["Tank Farm"]
    assert zone["risk_score"] == 50
    assert zone["risk_level"] == "MEDIUM"
    assert zone["event_count"] == 0
    assert zone["factors"] == ["h2s_elevated", "methane_elevated"]
    summary = client.get("/api/v1/dashboard/summary", headers=auth_headers).json()
    assert "Tank Farm" in {z["zone"] for z in summary["heatmap_summary"]["zones"]}


def test_heatmap_uses_only_the_newest_reading_of_each_zone(client, auth_headers):
    for body in ({"zone_name": "Tank Farm", "methane_lel": 14}, {"zone_name": "Tank Farm", "methane_lel": 2}):
        assert client.post("/api/v1/plant-signals/", json=body, headers=auth_headers).status_code == 200
    assert "Tank Farm" not in _heatmap_zones(client, auth_headers)
