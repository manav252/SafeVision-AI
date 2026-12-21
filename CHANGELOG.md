# Changelog

## Unreleased

- Two registrations for the same email at the same moment no longer end in a 500 for the second one; it gets the usual 409.
- Viewers can no longer create safety events or detections (and with them alerts). Anyone can self-register as a viewer, so `POST /events/` and `POST /detection/` now need an admin, safety officer or operator, like `POST /plant-signals/`.
- Indexes on `safety_events.camera_id` and on `alerts.event_id`, `status` and `created_at`, which the event and alert lists, the dashboard and the reports filter or sort by, and on `plant_signals.created_at` in `database/schema.sql` to match the models. New databases get them automatically; for an existing one, run the five `CREATE INDEX IF NOT EXISTS` lines added to `database/schema.sql`.
- `GET /events/` and `GET /alerts/` take `limit` and `offset`, so events and alerts older than the newest 100 can be read, and filters: events by camera, type, severity and `since`; alerts by severity and camera as well as status.
- Passwords are hashed with the `bcrypt` package directly instead of the unmaintained passlib, which also lets `bcrypt` move from 4.0.1 to 5.1.0. Existing password hashes keep working, including passwords longer than bcrypt's 72-byte limit.
- Backend dependencies updated for known vulnerabilities reported by pip-audit: FastAPI 0.115.6 to 0.168.1 (Starlette 0.41.3 to 1.10), python-multipart 0.0.20 to 0.0.34 and PyJWT to 2.15.1. `pip-audit -r requirements-backend.txt` now reports none.
- Login tokens are signed and checked with PyJWT instead of python-jose, which is barely maintained and had two 2024 security advisories (CVE-2024-33663, CVE-2024-33664). Existing tokens stay valid: both libraries produce the same HS256 JWTs.
- Added `POST /plant-signals/` and `GET /plant-signals/` for the zone gas readings and plant context that already had a table but no API.
- The plant heatmap (and the dashboard heatmap summary) now includes each zone's latest plant signal, so a zone with a gas reading in alarm shows up even without safety events.
- A resolved alert can no longer be acknowledged (which reopened it); the endpoint answers 409.
- Events and detections with an unknown `camera_id`, and text longer than its database column, now get a 422 instead of a 500 on PostgreSQL.
- The dashboard risk distribution now covers all events, so it adds up to `total_events`.
- Email addresses are case-insensitive at registration and login.
- Disabled accounts can no longer log in, and login takes the same time whether or not an email is registered.
- The Streamlit app and the risk engine share one set of gas alarm levels.
- Safety report and `/reports/*-summary` counts now cover every event and alert instead of the newest 100, older open alerts are no longer dropped from the report, and `active_alerts` includes acknowledged alerts like the dashboard does.
- The AI advisor now recommends gas, zone and PPE actions for events created by `POST /detection`, using their stored risk factors.
- Fixed a 0 % oxygen (or any zero gas) reading being synced to the backend as normal air (20.9 %).
- Backend sync now logs in again when its token expires instead of pausing until restart, and no longer resends detections that were already accepted when a later one fails.
- `PATCH /cameras/{id}/zone` takes only `zone_name` and `restricted_zone`; it no longer requires a camera name it ignored. Added camera API tests and docs.
- Self-registration now creates viewer accounts only; elevated roles need an admin token (the first account on a new install can still choose its role).
- Added `PATCH /alerts/{id}/resolve`; acknowledged alerts count as active until resolved.
- Fixed the dashboard event total stopping at 250 and `updated_at` never changing on cameras and alerts.
- Fixed the risk engine adding a permit-conflict penalty when no permit was set.
- The dashboard now says when detection is unavailable; added optional `requirements-vision.txt` for YOLO.
- Replaced deprecated `datetime.utcnow` and Pydantic `class Config` usage.
- Added tests for risk scoring, zone geometry, detector modes and alert workflows.
- Fixed FastAPI backend dependency packaging with a dedicated backend requirements file.
- Added detection, reports, and dashboard summary APIs.
- Added practical pytest coverage for backend endpoints and services.
- Hardened backend configuration by requiring `JWT_SECRET_KEY`.
- Added Docker, quickstart, and model-card documentation.
- Expanded CI to run backend import checks, Python tests, React build, and Docker image builds.
