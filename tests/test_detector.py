import pytest

pytest.importorskip("cv2")

import detector as detector_module  # noqa: E402


def test_mode_label_reports_missing_yolo(tmp_path, monkeypatch):
    monkeypatch.setattr(detector_module, "YOLO", None)
    detector = detector_module.SafetyDetector(models_dir=tmp_path)

    assert detector.mode_label == "Detection unavailable: install ultralytics"
    assert detector.detect(__import__("numpy").zeros((10, 10, 3), dtype="uint8")) == []


def test_mode_label_without_custom_ppe_model(tmp_path, monkeypatch):
    monkeypatch.setattr(detector_module, "YOLO", lambda path: object())
    detector = detector_module.SafetyDetector(models_dir=tmp_path)

    assert detector.fallback_mode
    assert detector.mode_label == "Person model + PPE heuristics"


def test_mode_label_with_custom_ppe_model(tmp_path, monkeypatch):
    (tmp_path / "ppe_yolov8.pt").write_bytes(b"")
    monkeypatch.setattr(detector_module, "YOLO", lambda path: object())
    detector = detector_module.SafetyDetector(models_dir=tmp_path)

    assert not detector.fallback_mode
    assert detector.mode_label == "PPE model active"
