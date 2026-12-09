import time

from backend.app.database import SessionLocal
from backend.app.models import Camera


def test_camera_updated_at_changes_on_update():
    with SessionLocal() as db:
        camera = Camera(name="Gate 1")
        db.add(camera)
        db.commit()
        db.refresh(camera)
        created_at, first_updated_at = camera.created_at, camera.updated_at

        time.sleep(0.01)
        camera.zone_name = "Loading Bay"
        db.commit()
        db.refresh(camera)

        assert camera.updated_at > first_updated_at
        assert camera.created_at == created_at
