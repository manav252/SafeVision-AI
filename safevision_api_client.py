from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import requests


@dataclass
class SyncResult:
    attempted: int = 0
    synced: int = 0
    error: str | None = None


class SafeVisionApiClient:
    def __init__(
        self,
        base_url: str | None = None,
        email: str | None = None,
        password: str | None = None,
        timeout_seconds: float = 3.0,
    ) -> None:
        self.base_url = (base_url or os.getenv("SAFEVISION_API_URL") or "http://localhost:8000").rstrip("/")
        self.email = email or os.getenv("SAFEVISION_API_EMAIL") or "streamlit@safevision.ai"
        self.password = password or os.getenv("SAFEVISION_API_PASSWORD")
        self.timeout_seconds = timeout_seconds
        self._token: str | None = None

    def enabled(self) -> bool:
        return os.getenv("SAFEVISION_BACKEND_SYNC", "true").lower() in {"1", "true", "yes", "on"}

    def sync_events(self, rows: list[dict], gas_context: dict | None = None) -> SyncResult:
        if not self.enabled() or not rows:
            return SyncResult()

        result = SyncResult(attempted=len(rows))
        for row in rows:
            payload = build_detection_payload(row, gas_context)
            try:
                response = self._post_detection(payload)
                if response.status_code == 401:
                    # Tokens expire (60 minutes by default) but the dashboard keeps one client for
                    # its whole run: log in again once instead of failing every sync from then on.
                    self._token = None
                    response = self._post_detection(payload)
                response.raise_for_status()
            except Exception as exc:
                # Stop at the first failure but report the rows already sent: the caller only
                # resends rows after `synced`, so raising here would send those again.
                result.error = f"Backend sync paused: {exc}"
                break
            result.synced += 1
        return result

    def _post_detection(self, payload: dict) -> requests.Response:
        return requests.post(
            f"{self.base_url}/api/v1/detection/",
            json=payload,
            headers={"Authorization": f"Bearer {self._ensure_token()}"},
            timeout=self.timeout_seconds,
        )

    def _ensure_token(self) -> str:
        if not self.password:
            raise RuntimeError("SAFEVISION_API_PASSWORD is required when backend sync is enabled")
        if self._token:
            return self._token
        self._register_service_user()
        response = requests.post(
            f"{self.base_url}/api/v1/auth/login",
            data={"username": self.email, "password": self.password},
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        self._token = response.json()["access_token"]
        return self._token

    def _register_service_user(self) -> None:
        response = requests.post(
            f"{self.base_url}/api/v1/auth/register",
            json={
                "email": self.email,
                "full_name": "Streamlit Sync User",
                "password": self.password,
                "role": "operator",
            },
            timeout=self.timeout_seconds,
        )
        if response.status_code == 403:
            raise RuntimeError(
                f"The backend refused to create the sync user {self.email} with the operator role. "
                "Ask an admin to create it (POST /api/v1/auth/register with an admin token), "
                "then set SAFEVISION_API_EMAIL and SAFEVISION_API_PASSWORD to its credentials."
            )
        if response.status_code not in {200, 409}:
            response.raise_for_status()


def build_detection_payload(row: dict[str, Any], gas_context: dict | None = None) -> dict[str, Any]:
    violation_type = str(row.get("violation_type") or "streamlit_event")
    zone_name = str(row.get("zone_name") or "Plant")
    readings = (gas_context or {}).get("readings", {})

    return {
        "worker_id": row.get("worker_id"),
        "detection_type": violation_type,
        "confidence_score": _confidence_score(row),
        "ppe_status": {
            "helmet": violation_type != "no_helmet",
            "vest": violation_type != "no_vest",
        },
        "gas_readings": {
            "methane_lel": _reading(readings, "methane_lel", default=0.0),
            "co_ppm": _reading(readings, "co_ppm", default=0.0),
            "h2s_ppm": _reading(readings, "h2s_ppm", default=0.0),
            "oxygen_percent": _reading(readings, "oxygen_pct", "oxygen_percent", default=20.9),
        },
        "zone_status": {
            "zone_name": zone_name,
            "restricted_zone_breach": violation_type in {"restricted_zone_entry", "restricted_zone_breach"},
        },
        "metadata": {
            "source": "streamlit",
            "frame": row.get("frame"),
            "timestamp": row.get("timestamp"),
            "severity": row.get("severity"),
            "risk_points": int(row.get("risk_points") or 0),
            "estimated": bool(row.get("estimated", False)),
            "message": row.get("message"),
        },
    }


def _reading(readings: dict[str, Any], *keys: str, default: float) -> float:
    """First reading present under `keys`. A real 0 is kept: 0 % oxygen must not become 20.9 %."""
    for key in keys:
        value = readings.get(key)
        if value is not None and value != "":
            return float(value)
    return default


def _confidence_score(row: dict[str, Any]) -> float:
    raw_value = row.get("confidence")
    if raw_value is None:
        raw_value = row.get("confidence_score")
    if raw_value is not None:
        try:
            return max(0.0, min(1.0, float(raw_value)))
        except (TypeError, ValueError):
            pass
    return 0.55 if row.get("estimated") else 0.75
