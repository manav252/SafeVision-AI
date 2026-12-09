import pytest

pytest.importorskip("cv2")

from utils import (  # noqa: E402
    bbox_overlaps_polygon,
    bbox_polygon_overlap_ratio,
    build_preset_zone,
    extract_polygon_from_canvas,
    person_touches_zone,
    point_in_polygon,
)

SQUARE = [(0, 0), (100, 0), (100, 100), (0, 100)]


def test_preset_zones_stay_inside_the_frame():
    for placement in ["bottom_left", "bottom_center", "bottom_right"]:
        zone = build_preset_zone(640, 480, placement)
        assert all(0 <= x <= 640 and 0 <= y <= 480 for x, y in zone)
        assert len(zone) == 4


def test_point_in_polygon_counts_the_edge():
    assert point_in_polygon((50, 50), SQUARE)
    assert point_in_polygon((100, 50), SQUARE)
    assert not point_in_polygon((150, 50), SQUARE)
    assert not point_in_polygon((50, 50), [(0, 0), (10, 10)])


def test_feet_inside_zone_counts_as_touching():
    # Head outside the zone, feet inside it.
    assert person_touches_zone((40, -80, 60, 20), SQUARE)


def test_person_beside_zone_does_not_touch_it():
    assert not person_touches_zone((150, 0, 190, 90), SQUARE)
    assert not person_touches_zone((10, 10, 50, 90), None)


def test_overlap_ratio_uses_the_smaller_shape():
    assert bbox_polygon_overlap_ratio((10, 10, 30, 30), SQUARE) == pytest.approx(1.0)
    assert bbox_polygon_overlap_ratio((200, 200, 220, 220), SQUARE) == 0.0


def test_bbox_crossing_zone_edge_overlaps():
    assert bbox_overlaps_polygon((-20, 40, 20, 60), SQUARE)
    assert not bbox_overlaps_polygon((120, 120, 140, 140), SQUARE)


def test_extract_polygon_from_canvas_scales_points():
    canvas = {
        "objects": [
            {"type": "polygon", "left": 10, "top": 20, "points": [{"x": 0, "y": 0}, {"x": 50, "y": 0}, {"x": 50, "y": 40}]}
        ]
    }
    assert extract_polygon_from_canvas(canvas, 2.0, 0.5) == [(20, 10), (120, 10), (120, 30)]


def test_extract_freehand_path_closes_the_shape():
    canvas = {"objects": [{"type": "path", "path": [["M", 0, 0], ["L", 100, 0], ["Q", 50, 50, 100, 100], ["L", 0, 100]]}]}
    polygon = extract_polygon_from_canvas(canvas, 1.0, 1.0)
    assert polygon[0] == polygon[-1] == (0, 0)
    assert (100, 100) in polygon


def test_extract_polygon_ignores_empty_canvas():
    assert extract_polygon_from_canvas({"objects": []}, 1.0, 1.0) is None
    assert extract_polygon_from_canvas(None, 1.0, 1.0) is None
