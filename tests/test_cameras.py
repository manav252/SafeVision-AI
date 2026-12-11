import uuid

ZONE = {"type": "polygon", "points": [[120, 260], [420, 260], [420, 520], [120, 520]]}


def _viewer_headers(client):
    client.post(
        "/api/v1/auth/register",
        json={"email": "viewer@example.com", "full_name": "Viewer", "password": "ChangeMe123", "role": "viewer"},
    )
    login = client.post("/api/v1/auth/login", data={"username": "viewer@example.com", "password": "ChangeMe123"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _create(client, headers, **fields):
    return client.post("/api/v1/cameras/", json={"name": "CCTV-1", **fields}, headers=headers)


def test_camera_status_follows_restricted_zone(client, auth_headers):
    pending = _create(client, auth_headers)
    assert pending.status_code == 200
    assert pending.json()["status"] == "Pending Setup"

    configured = _create(client, auth_headers, name="CCTV-2", zone_name="Zone A", restricted_zone=ZONE)
    assert configured.json()["status"] == "Configured"
    assert configured.json()["restricted_zone"] == ZONE


def test_cameras_are_listed_newest_first(client, auth_headers):
    _create(client, auth_headers, name="first")
    _create(client, auth_headers, name="second")
    names = [c["name"] for c in client.get("/api/v1/cameras/", headers=auth_headers).json()]
    assert names == ["second", "first"]


def test_viewers_can_list_but_not_add_cameras(client, auth_headers):
    headers = _viewer_headers(client)
    assert _create(client, headers).status_code == 403
    assert client.get("/api/v1/cameras/", headers=headers).status_code == 200
    assert client.get("/api/v1/cameras/").status_code in (401, 403)  # no token


def test_zone_update_needs_only_zone_fields(client, auth_headers):
    camera = _create(client, auth_headers, stream_url="rtsp://camera.local/a").json()
    response = client.patch(
        f"/api/v1/cameras/{camera['id']}/zone",
        json={"zone_name": "Zone A", "restricted_zone": ZONE},
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["zone_name"] == "Zone A" and body["status"] == "Configured"
    assert body["name"] == "CCTV-1" and body["stream_url"] == "rtsp://camera.local/a"

    cleared = client.patch(
        f"/api/v1/cameras/{camera['id']}/zone", json={"zone_name": "Zone A"}, headers=auth_headers
    )
    assert cleared.json()["status"] == "Pending Setup"


def test_zone_update_of_unknown_camera_is_404(client, auth_headers):
    response = client.patch(f"/api/v1/cameras/{uuid.uuid4()}/zone", json={"zone_name": "Zone A"}, headers=auth_headers)
    assert response.status_code == 404
