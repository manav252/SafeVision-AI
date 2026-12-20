# SafeVision AI API Documentation

Base URL:

```text
http://localhost:8000/api/v1
```

Interactive documentation is available at:

```text
http://localhost:8000/docs
```

## Authentication

### Register User

`POST /auth/register`

```json
{
  "email": "admin@safevision.ai",
  "full_name": "Plant Safety Admin",
  "password": "ChangeMe123",
  "role": "admin"
}
```

### Login

`POST /auth/login`

Form fields:

```text
username=admin@safevision.ai
password=ChangeMe123
```

Response:

```json
{
  "access_token": "jwt-token",
  "token_type": "bearer"
}
```

## Cameras

### Create Camera

`POST /cameras/`

```json
{
  "name": "CCTV-1",
  "stream_url": "rtsp://camera.local/zone-a",
  "zone_name": "Zone A",
  "restricted_zone": {
    "type": "polygon",
    "points": [[120, 260], [420, 260], [420, 520], [120, 520]]
  }
}
```

A camera with a `restricted_zone` is created with status `Configured`, otherwise `Pending Setup`.
Admins and safety officers only.

### List Cameras

`GET /cameras/`

Newest first. Any signed-in user.

### Update Camera Zone

`PATCH /cameras/{camera_id}/zone`

```json
{
  "zone_name": "Zone A",
  "restricted_zone": {
    "type": "polygon",
    "points": [[120, 260], [420, 260], [420, 520], [120, 520]]
  }
}
```

Only the zone changes; the camera's name and stream URL are kept. Leaving out
`restricted_zone` clears it and sets the status back to `Pending Setup`. Admins and safety
officers only; `404` if the camera does not exist.

## Safety Events

### Create Safety Event

`POST /events/` (admin, safety officer or operator; viewers get `403`)

```json
{
  "camera_id": "00000000-0000-0000-0000-000000000000",
  "zone_name": "Zone A",
  "event_type": "no_helmet",
  "message": "Helmet not detected for worker in Zone A",
  "worker_id": "WKR-204",
  "evidence_uri": "outputs/evidence/frame_001.jpg",
  "metadata_json": {
    "bbox": [180, 90, 410, 620],
    "confidence": 0.86,
    "permit": "Maintenance Permit"
  }
}
```

### List Safety Events

`GET /events/`, newest first. Optional query parameters:

- `camera_id`, `event_type`, `severity` (`LOW|MEDIUM|HIGH|CRITICAL`)
- `since`: ISO 8601 time; only events at or after it. A time without an offset is read as UTC.
- `limit` (1-500, default 100) and `offset` (default 0) to page through older events

## Alerts

`GET /alerts/`, newest first. Optional `status` (`OPEN|ACKNOWLEDGED|RESOLVED`), `severity`, `camera_id` (the camera of the alert's event), and `limit` (1-500, default 100) / `offset` for paging.

`PATCH /alerts/{alert_id}/acknowledge` (admin, safety officer or operator; `409` if the alert is already resolved)

`PATCH /alerts/{alert_id}/resolve` (admin or safety officer)

```json
{
  "response_notes": "Ventilation increased, permit paused, area re-tested at 4% LEL."
}
```

Returns `409` if the alert is already resolved.

Events and detections that name a `camera_id` that does not exist are refused with `422`, as are text fields longer than their database columns (zone and camera names 120 characters, event types 80).

## Detection

### Create Detection Event

`POST /detection/` (admin, safety officer or operator; viewers get `403`)

```json
{
  "camera_id": "00000000-0000-0000-0000-000000000000",
  "worker_id": "WKR-204",
  "detection_type": "person",
  "confidence_score": 0.87,
  "ppe_status": {
    "helmet": false,
    "vest": true
  },
  "gas_readings": {
    "methane_lel": 12,
    "co_ppm": 10,
    "h2s_ppm": 0,
    "oxygen_percent": 20.9
  },
  "zone_status": {
    "zone_name": "Zone B",
    "restricted_zone_breach": true
  },
  "metadata": {
    "bbox": [10, 20, 100, 220]
  }
}
```

The endpoint calculates a risk score, creates a safety event, and opens an alert when the calculated score is medium or higher.

## Reports

`GET /reports/events-summary`

`GET /reports/alerts-summary`

`GET /reports/safety-report`

The safety report response is export-ready JSON containing event counts, alert counts, the 20 most recent events, and the 20 newest open alerts. Counts cover every stored event and alert. `active_alerts` counts alerts that are not resolved yet (open or acknowledged), the same as `GET /dashboard/summary`.

## Dashboard

`GET /dashboard/summary`

Returns total events, active alerts, risk distribution, recent incidents, and heatmap summary.

## Plant Signals

`POST /plant-signals/` (admin, safety officer or operator)

```json
{
  "zone_name": "Tank Farm",
  "methane_lel": 14,
  "co_ppm": 8,
  "h2s_ppm": 1,
  "oxygen_percent": 20.4,
  "permit_type": "Hot Work",
  "equipment_status": "Compressor maintenance",
  "shift_status": "Handover in progress"
}
```

Gas values must be 0 or more, and `oxygen_percent` between 0 and 100. Every field except `zone_name` is optional.

`GET /plant-signals/?zone_name=Tank%20Farm&limit=100` returns the newest readings first (default 100, at most 500).

## Heatmap

`GET /heatmap/`

```json
{
  "zones": [
    {
      "zone": "Zone A",
      "risk_score": 86,
      "risk_level": "CRITICAL",
      "event_count": 4,
      "factors": ["restricted_zone_entry", "gas", "permit"]
    }
  ]
}
```

Each zone's score comes from its newest 250 safety events and from its latest plant signal: a zone
whose most recent gas reading is past an alarm level (CH4 >= 10% LEL, CO >= 35 ppm, H2S >= 10 ppm,
O2 outside 19.5-23.5%) is listed even with no events, with factors such as `methane_elevated`.
A newer normal reading clears it. The dashboard's `heatmap_summary` is built the same way.

## AI Safety Advisor

`GET /advisor/summary`

```json
{
  "risk_level": "HIGH",
  "risk_score": 72,
  "summary": "SafeVision AI detected correlated safety signals across CCTV, plant context, and operating permits.",
  "recommended_actions": [
    "Verify gas reading",
    "Increase ventilation",
    "Pause hot work"
  ],
  "confidence": 83
}
```
