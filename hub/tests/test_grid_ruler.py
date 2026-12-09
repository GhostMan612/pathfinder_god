# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Grid measurement + ruler tests (REA pass-1 §5.1a / §5.1c / §5.6b).

Owlbear SDK (MIT) vocabulary adapted natively: scale string, measurement
enum, layer tags, Ruler type. All values here are synthetic.
"""

import pytest

from app.agents.map_maker import (
    LAYER_ORDER,
    LAYERS,
    MapGrid,
    MapLayout,
    MapMakerAgent,
    MapPoint,
    MapProp,
    MapRoom,
    MapRuler,
    MapScene,
    MapToken,
    distance_cells,
    ruler_distance,
    scale_feet,
)


class TestMeasurementValidation:
    def test_unknown_measurement_rejected_loudly(self):
        with pytest.raises(ValueError, match="unknown grid measurement"):
            MapGrid(w=4, h=4, tile_m=1.0, measurement="diagonal-ish")

    def test_measurement_case_normalized(self):
        grid = MapGrid(w=4, h=4, tile_m=1.0, measurement="ALTERNATING")
        assert grid.measurement == "alternating"

    def test_grid_defaults_are_pf2e(self):
        grid = MapGrid(w=4, h=4, tile_m=1.0)
        assert grid.scale == "5ft"
        assert grid.measurement == "alternating"

    def test_unknown_layer_rejected_loudly(self):
        with pytest.raises(ValueError, match="unknown layer"):
            MapToken(id="t-1", name="SAMPLE", kind="hero", x=0, y=0, layer="NOPE")

    def test_layer_case_normalized(self):
        token = MapToken(id="t-1", name="SAMPLE", kind="hero", x=0, y=0, layer="character")
        assert token.layer == "CHARACTER"

    def test_unknown_ruler_style_rejected_loudly(self):
        with pytest.raises(ValueError, match="unknown ruler style"):
            MapRuler(start=MapPoint(0, 0), end=MapPoint(1, 1), style="WAVY")

    def test_ruler_measurement_validated_when_set(self):
        with pytest.raises(ValueError, match="unknown grid measurement"):
            MapRuler(start=MapPoint(0, 0), end=MapPoint(1, 1), measurement="weird")
        ruler = MapRuler(start=MapPoint(0, 0), end=MapPoint(1, 1), measurement="")
        assert ruler.measurement == ""


class TestDistanceCells:
    def test_chebyshev(self):
        assert distance_cells((0, 0), (3, 1), "chebyshev") == 3
        assert distance_cells((0, 0), (2, 2), "chebyshev") == 2

    def test_manhattan(self):
        assert distance_cells((0, 0), (3, 1), "manhattan") == 4
        assert distance_cells((1, 2), (4, 6), "manhattan") == 7

    def test_euclidean(self):
        assert distance_cells((0, 0), (3, 4), "euclidean") == pytest.approx(5.0)
        assert distance_cells((0, 0), (1, 1), "euclidean") == pytest.approx(2**0.5)

    def test_alternating_diagonal_sequence(self):
        # PF2e: the 1st diagonal costs 5 ft, the 2nd 10 ft, then 5, 10, ...
        # In cells: 1, 3, 4, 6, 7, 9, ... — each extra diagonal alternates
        # +1 / +2 cells.
        expected_cells = [1, 3, 4, 6, 7, 9]
        for n, expected in enumerate(expected_cells, start=1):
            assert distance_cells((0, 0), (n, n), "alternating") == expected

    def test_alternating_mixed_straight_and_diagonal(self):
        # (0,0) -> (3,1): 1 diagonal (1 cell) + 2 straight = 3 cells.
        assert distance_cells((0, 0), (3, 1), "alternating") == 3
        # (0,0) -> (4,2): 2 diagonals (3 cells) + 2 straight = 5 cells.
        assert distance_cells((0, 0), (4, 2), "alternating") == 5

    def test_alternating_is_default(self):
        assert distance_cells((0, 0), (2, 2)) == 3

    def test_distance_is_symmetric_and_zero_for_same_cell(self):
        assert distance_cells((2, 3), (2, 3), "alternating") == 0
        assert distance_cells((0, 0), (3, 4), "manhattan") == distance_cells(
            (3, 4), (0, 0), "manhattan"
        )

    def test_unknown_metric_rejected(self):
        with pytest.raises(ValueError, match="unknown grid measurement"):
            distance_cells((0, 0), (1, 1), "taxicab")


class TestScaleFeet:
    def test_parses_5ft_and_10ft(self):
        assert scale_feet("5ft") == 5.0
        assert scale_feet("10ft") == 10.0
        assert scale_feet("1.5m") == 1.5

    def test_unparseable_scale_rejected(self):
        with pytest.raises(ValueError, match="cannot parse grid scale"):
            scale_feet("five feet")


class TestRulerDistance:
    def test_feet_and_cells_with_grid_measurement(self):
        grid = MapGrid(w=10, h=10, tile_m=1.0)
        ruler = MapRuler(start=MapPoint(0, 0), end=MapPoint(2, 2))
        feet, cells = ruler_distance(ruler, grid)
        assert cells == 3
        assert feet == 15.0

    def test_ruler_measurement_overrides_grid(self):
        grid = MapGrid(w=10, h=10, tile_m=1.0, measurement="alternating")
        ruler = MapRuler(
            start=MapPoint(0, 0), end=MapPoint(2, 2), measurement="chebyshev"
        )
        feet, cells = ruler_distance(ruler, grid)
        assert cells == 2
        assert feet == 10.0

    def test_scale_applies(self):
        grid = MapGrid(w=10, h=10, tile_m=1.0, scale="10ft")
        ruler = MapRuler(start=MapPoint(0, 0), end=MapPoint(1, 0))
        feet, cells = ruler_distance(ruler, grid)
        assert cells == 1
        assert feet == 10.0


class TestLayerDefaultsAndRoundTrip:
    def test_token_defaults(self):
        token = MapToken(id="t-1", name="SAMPLE", kind="hero", x=1, y=2)
        assert token.layer == "CHARACTER"
        assert token.rotation == 0.0

    def test_prop_defaults(self):
        prop = MapProp(type="crate", x=1, y=1, rot=90)
        assert prop.layer == "PROP"

    def test_ruler_defaults(self):
        ruler = MapRuler(start=MapPoint(0, 0), end=MapPoint(3, 0))
        assert ruler.style == "FILLED"
        assert ruler.layer == "RULER"

    def test_layer_order_is_total_and_fog_last(self):
        assert sorted(LAYERS, key=LAYER_ORDER.__getitem__) == [
            "MAP",
            "GRID",
            "DRAWING",
            "PROP",
            "CHARACTER",
            "RULER",
            "FOG",
        ]

    def test_scene_round_trip_carries_new_fields(self):
        scene = MapScene(
            grid=MapGrid(w=4, h=4, tile_m=1.0),
            heightmap=[[0] * 4 for _ in range(4)],
            zones=[],
            props=[MapProp(type="crate", x=1, y=1, rot=0)],
            lights=[],
            fog=None,
            tokens=[
                MapToken(id="hero-1", name="SAMPLE", kind="hero", x=1, y=1, rotation=90.0)
            ],
            rulers=[MapRuler(start=MapPoint(0, 0), end=MapPoint(2, 2), style="DASHED")],
        )
        data = scene.to_dict()
        assert data["grid"] == {
            "w": 4,
            "h": 4,
            "tile_m": 1.0,
            "scale": "5ft",
            "measurement": "alternating",
        }
        assert data["tokens"][0]["layer"] == "CHARACTER"
        assert data["tokens"][0]["rotation"] == 90.0
        assert data["props"][0]["layer"] == "PROP"
        assert data["rulers"] == [
            {
                "start": {"x": 0, "y": 0},
                "end": {"x": 2, "y": 2},
                "measurement": "",
                "style": "DASHED",
                "layer": "RULER",
            }
        ]

    def test_existing_scenes_serialize_with_defaults(self):
        layout = MapLayout(
            width=6,
            height=5,
            rooms=[MapRoom(x=1, y=1, w=4, h=3, name="SAMPLE HALL")],
            secret_features=[],
        )
        scene = MapMakerAgent.derive_scene(layout)
        data = scene.to_dict()
        assert data["grid"]["scale"] == "5ft"
        assert data["grid"]["measurement"] == "alternating"
        assert data["rulers"] == []
        kinds_to_layers = {t["kind"]: t["layer"] for t in data["tokens"]}
        assert kinds_to_layers["hero"] == "CHARACTER"
        assert kinds_to_layers["monster"] == "CHARACTER"
        assert kinds_to_layers["loot"] == "PROP"
        assert kinds_to_layers["door"] == "PROP"
        assert all(t["rotation"] == 0.0 for t in data["tokens"])
