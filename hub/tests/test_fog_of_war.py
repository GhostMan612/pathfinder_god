# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Fog of war: polygon-mask fog, boolean reveal, wire round-trip.

Synthetic data only. Covers the clean-room reimplementation of REA
pass-1 §5.3 (polygon mask with holes + difference/intersection reveal)
and the POST /map/fog/reveal seam.
"""

from __future__ import annotations

import pytest

from app.agents.fog_of_war import (
    FogMask,
    FogPolygon,
    cut,
    full_map_fog,
    intersect,
    point_visible,
    validate_polygon,
)
from app.agents.map_maker import MapFog, MapLayout, MapMakerAgent, MapRoom
from app.api.maps import SceneResponse

FULL = FogMask(
    polygons=[
        FogPolygon(points=[(0.0, 0.0), (10.0, 0.0), (10.0, 8.0), (0.0, 8.0)])
    ]
)


def _rect(x0: float, y0: float, x1: float, y1: float) -> FogPolygon:
    return FogPolygon(points=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def _ring_points(points) -> set:
    """Ring comparison ignoring Shapely's winding/start-vertex normalization."""
    return {(float(x), float(y)) for x, y in points}


class TestFullMapFog:
    def test_full_map_fog_covers_every_point(self):
        fog = full_map_fog(10, 8)
        assert len(fog.polygons) == 1
        assert fog.polygons[0].points == [
            (0.0, 0.0),
            (10.0, 0.0),
            (10.0, 8.0),
            (0.0, 8.0),
        ]
        assert not point_visible(fog, 5, 4)
        assert not point_visible(fog, 0, 0)
        assert point_visible(fog, 11, 4)
        assert point_visible(fog, 5, 9)

    def test_full_map_fog_rejects_non_positive_size(self):
        with pytest.raises(ValueError):
            full_map_fog(0, 8)
        with pytest.raises(ValueError):
            full_map_fog(10, -1)


class TestCut:
    def test_rectangle_cut_creates_a_hole_and_flips_visibility(self):
        revealed = cut(FULL, _rect(2, 2, 4, 4))
        assert len(revealed.polygons) == 1
        assert len(revealed.polygons[0].holes) == 1
        assert _ring_points(revealed.polygons[0].holes[0]) == {
            (2.0, 2.0),
            (4.0, 2.0),
            (4.0, 4.0),
            (2.0, 4.0),
        }
        assert point_visible(revealed, 3, 3)
        assert not point_visible(revealed, 1, 1)
        assert not point_visible(revealed, 5, 5)

    def test_cut_outside_the_fog_changes_nothing(self):
        revealed = cut(FULL, _rect(20, 20, 22, 22))
        assert len(revealed.polygons) == 1
        assert _ring_points(revealed.polygons[0].points) == _ring_points(
            FULL.polygons[0].points
        )
        assert not point_visible(revealed, 5, 4)

    def test_cut_covering_everything_removes_the_polygon(self):
        revealed = cut(FULL, _rect(-1, -1, 11, 9))
        assert revealed.polygons == []
        assert point_visible(revealed, 5, 4)

    def test_cut_overlapping_an_edge_trims_the_polygon(self):
        revealed = cut(FULL, _rect(8, 0, 12, 8))
        assert len(revealed.polygons) == 1
        assert not point_visible(revealed, 5, 4)
        assert point_visible(revealed, 9, 4)

    def test_second_cut_adds_a_second_hole(self):
        once = cut(FULL, _rect(2, 2, 4, 4))
        twice = cut(once, _rect(6, 2, 8, 4))
        assert len(twice.polygons[0].holes) == 2
        assert point_visible(twice, 3, 3)
        assert point_visible(twice, 7, 3)
        assert not point_visible(twice, 5, 3)

    def test_cut_preserves_fog_settings(self):
        fog = FogMask(polygons=FULL.polygons, color="#111111", stroke_width=2.0, filled=False)
        revealed = cut(fog, _rect(2, 2, 4, 4))
        assert revealed.color == "#111111"
        assert revealed.stroke_width == 2.0
        assert revealed.filled is False


class TestIntersect:
    def test_intersection_keeps_only_the_overlap(self):
        kept = intersect(FULL, _rect(2, 2, 4, 4))
        assert len(kept.polygons) == 1
        assert _ring_points(kept.polygons[0].points) == {
            (2.0, 2.0),
            (4.0, 2.0),
            (4.0, 4.0),
            (2.0, 4.0),
        }
        assert not point_visible(kept, 3, 3)
        assert point_visible(kept, 1, 1)

    def test_intersection_with_disjoint_shape_empties_the_fog(self):
        kept = intersect(FULL, _rect(20, 20, 22, 22))
        assert kept.polygons == []


class TestValidation:
    def test_rejects_too_few_points(self):
        with pytest.raises(ValueError):
            validate_polygon([(0.0, 0.0), (1.0, 1.0)])

    def test_rejects_duplicate_points(self):
        with pytest.raises(ValueError):
            validate_polygon([(0.0, 0.0), (0.0, 0.0), (1.0, 1.0)])

    def test_rejects_non_finite_coordinates(self):
        with pytest.raises(ValueError):
            validate_polygon([(0.0, 0.0), (1.0, float("inf")), (1.0, 1.0)])

    def test_rejects_out_of_bounds_when_bounds_given(self):
        with pytest.raises(ValueError):
            validate_polygon([(0.0, 0.0), (11.0, 0.0), (11.0, 8.0)], width=10, height=8)

    def test_rejects_self_intersecting_bowtie(self):
        with pytest.raises(ValueError):
            validate_polygon([(0.0, 0.0), (2.0, 2.0), (2.0, 0.0), (0.0, 2.0)])

    def test_rejects_degenerate_zero_area_ring(self):
        with pytest.raises(ValueError):
            validate_polygon([(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)])

    def test_repeated_closing_point_is_dropped(self):
        points = validate_polygon([(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 0.0)])
        assert points == [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)]

    def test_cut_rejects_an_invalid_shape(self):
        with pytest.raises(ValueError):
            cut(FULL, FogPolygon(points=[(0.0, 0.0), (1.0, 1.0)]))

    def test_point_visible_rejects_non_numeric_input(self):
        with pytest.raises(ValueError):
            point_visible(FULL, "x", 1)


class TestDeriveSceneFog:
    def test_derive_scene_emits_full_map_fog_polygon(self):
        layout = MapLayout(
            width=10,
            height=8,
            rooms=[MapRoom(x=1, y=1, w=4, h=3, name="SAMPLE TAVERN")],
            secret_features=[],
        )
        scene = MapMakerAgent.derive_scene(layout)
        assert scene.fog is not None
        assert scene.fog.color == "#0a0d14"
        assert scene.fog.density == 0.02
        assert len(scene.fog.polygons) == 1
        assert scene.fog.polygons[0].points == [
            (0.0, 0.0),
            (10.0, 0.0),
            (10.0, 8.0),
            (0.0, 8.0),
        ]

    def test_empty_layout_still_has_no_fog(self):
        scene = MapMakerAgent.derive_scene(
            MapLayout(width=10, height=8, rooms=[], secret_features=[])
        )
        assert scene.fog is None

    def test_density_only_map_fog_still_serializes(self):
        # Back-compat: a MapFog with no polygons means the old behavior.
        fog = MapFog(color="#0a0d14", density=0.02)
        assert fog.polygons == []
        assert fog.stroke_width == 1.0
        assert fog.filled is True


class TestSceneRoundTrip:
    def test_scene_to_dict_round_trip_includes_polygons(self):
        layout = MapLayout(
            width=10,
            height=8,
            rooms=[MapRoom(x=1, y=1, w=4, h=3, name="SAMPLE TAVERN")],
            secret_features=[],
        )
        scene = MapMakerAgent.derive_scene(layout)
        assert scene.fog is not None
        validated = SceneResponse.model_validate(scene.to_dict())
        assert validated.fog is not None
        assert len(validated.fog.polygons) == 1
        assert validated.fog.polygons[0].points == [
            [0.0, 0.0],
            [10.0, 0.0],
            [10.0, 8.0],
            [0.0, 8.0],
        ]
        assert validated.fog.polygons[0].holes == []
        assert validated.fog.stroke_width == 1.0
        assert validated.fog.filled is True


def _reveal_payload() -> dict:
    return {
        "fog": {
            "color": "#0a0d14",
            "density": 0.02,
            "polygons": [
                {"points": [[0, 0], [10, 0], [10, 8], [0, 8]], "holes": []}
            ],
        },
        "cut_polygon": {"points": [[2, 2], [4, 2], [4, 4], [2, 4]], "holes": []},
    }


class TestRevealEndpoint:
    def test_reveal_returns_fog_with_hole(self, authenticated_client):
        response = authenticated_client.post("/map/fog/reveal", json=_reveal_payload())
        assert response.status_code == 200, response.text
        body = response.json()
        assert len(body["polygons"]) == 1
        assert len(body["polygons"][0]["holes"]) == 1
        assert _ring_points(body["polygons"][0]["holes"][0]) == {
            (2.0, 2.0),
            (4.0, 2.0),
            (4.0, 4.0),
            (2.0, 4.0),
        }
        assert body["color"] == "#0a0d14"
        assert body["density"] == 0.02

    def test_reveal_rejects_invalid_cut_polygon(self, authenticated_client):
        payload = _reveal_payload()
        payload["cut_polygon"] = {"points": [[0, 0], [1, 1]], "holes": []}
        response = authenticated_client.post("/map/fog/reveal", json=payload)
        assert response.status_code == 400

    def test_reveal_rejects_malformed_shape(self, authenticated_client):
        payload = _reveal_payload()
        payload["cut_polygon"] = {"points": [["x", 2], [4, 2], [4, 4]], "holes": []}
        response = authenticated_client.post("/map/fog/reveal", json=payload)
        assert response.status_code == 422

    def test_reveal_is_in_openapi(self, authenticated_client):
        schema = authenticated_client.get("/openapi.json").json()
        assert "/map/fog/reveal" in schema["paths"]
        assert "post" in schema["paths"]["/map/fog/reveal"]

    def test_reveal_needs_the_key_like_every_map_route(self, client, authenticated_client):
        # WO-01: the maps router is guarded at mount time, so an anonymous
        # reveal is refused and the same call with the key succeeds.
        response = client.post("/map/fog/reveal", json=_reveal_payload())
        assert response.status_code == 401, response.text
        response = authenticated_client.post("/map/fog/reveal", json=_reveal_payload())
        assert response.status_code == 200, response.text

    def test_unknown_fog_route_is_404(self, authenticated_client):
        response = authenticated_client.post("/map/fog/banish", json=_reveal_payload())
        assert response.status_code == 404
