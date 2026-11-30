"""Pruebas unitarias de geodesia EPSG:9377, correcciones SPT (ASTM D1586), RQD y validación."""

from __future__ import annotations

from geologs.core.geodesy import latlon_to_planar, planar_to_latlon
from geologs.core.validation import validate_borehole
from geologs.engine.spt_nsr10 import analyze_borehole, compute_cn, overburden_stress_at_depth


def test_magna_sirgas_roundtrip_submillimeter():
    lat0, lon0 = 4.6884, -74.0848
    for crs in ("EPSG:9377", "EPSG:3116", "EPSG:3115", "EPSG:3117"):
        e, n = latlon_to_planar(lat0, lon0, crs=crs)
        lat1, lon1 = planar_to_latlon(e, n, crs=crs)
        assert abs(lat1 - lat0) < 1e-6
        assert abs(lon1 - lon0) < 1e-6

    # Verificar rango real Origen Nacional en Bogotá (alrededor E=4.88M, N=2.07M)
    e9377, n9377 = latlon_to_planar(lat0, lon0, crs="EPSG:9377")
    assert 4_850_000 < e9377 < 4_920_000
    assert 2_050_000 < n9377 < 2_100_000


def test_spt_corrections_refusal_and_nsr10_profile():
    bh = {
        "id": 1,
        "name": "P-TEST",
        "hammer_efficiency_pct": 60.0,
        "diameter_mm": 100.0,
        "sampler_has_liner": True,
        "depth_total_m": 12.0,
        "water_levels": [{"depth_m": 2.0}],
        "strata": [
            {"depth_from_m": 0.0, "depth_to_m": 4.0, "uscs": "CH", "description": "Arcilla blanda"},
            {"depth_from_m": 4.0, "depth_to_m": 12.0, "uscs": "SM", "description": "Arena densa"},
        ],
        "spt_tests": [
            {"depth_m": 2.0, "n1": 2, "n2": 1, "n3": 2},
            {"depth_m": 6.0, "n1": 10, "n2": 15, "n3": 20},
            {"depth_m": 10.5, "n1": 24, "n2": 31, "n3": "R", "tcr_pct": 92.0, "rqd_pct": 78.0},
        ],
    }

    sv, u, se = overburden_stress_at_depth(bh["strata"], 6.0, water_table_m=2.0)
    assert sv > u > 0
    assert abs((sv - u) - se) < 0.05

    an = analyze_borehole(bh, cn_method="liao_whitman")
    assert an["tests"][0]["n_field"] == 3.0
    assert an["tests"][0]["refusal"] is False
    assert an["tests"][1]["n_field"] == 35.0
    assert an["tests"][1]["phi_est_deg"] is not None
    assert an["tests"][2]["refusal"] is True
    assert an["tests"][2]["n_display"] == "R"
    assert an["tests"][2]["rqd_class"] == "Buena"
    assert compute_cn(25.0, "liao_whitman") == 1.7
    assert "E" in an["nsr10_profile"]


def test_borehole_validation_flags_errors():
    bad_bh = {
        "name": "BAD-1",
        "depth_total_m": 10.0,
        "strata": [
            {"depth_from_m": 3.0, "depth_to_m": 2.0, "uscs": "CL"},
            {"depth_from_m": 1.5, "depth_to_m": 6.0, "uscs": "SM"},
        ],
        "spt_tests": [
            {"depth_m": 5.0, "n1": 5, "n2": 6, "n3": 7, "tcr_pct": 60.0, "rqd_pct": 85.0},
        ],
    }
    issues = validate_borehole(bad_bh)
    msgs = " | ".join(i["msg"] for i in issues)
    assert "invertida" in msgs
    assert "RQD" in msgs
