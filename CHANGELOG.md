# Changelog

## Unreleased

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
