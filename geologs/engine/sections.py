"""Proyección de sondeos en corte 2D, muestreo topográfico desde curvas DXF y correlación estratigráfica."""

from __future__ import annotations

import math
from typing import Any

from geologs.core.lithology import resolve_lithology


def _point_to_segment_projection(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> tuple[float, float, float]:
    """Devuelve (dist_en_linea, dist_perpendicular_signed, t_clamped)."""
    dx = x2 - x1
    dy = y2 - y1
    seg_len = math.hypot(dx, dy)
    if seg_len < 1e-9:
        return 0.0, math.hypot(px - x1, py - y1), 0.0
    ux = dx / seg_len
    uy = dy / seg_len
    vx = px - x1
    vy = py - y1
    along = vx * ux + vy * uy
    perp = vx * (-uy) + vy * ux
    return along, perp, along / seg_len


def _segment_intersection_2d(
    p1: tuple[float, float],
    p2: tuple[float, float],
    q1: tuple[float, float],
    q2: tuple[float, float],
) -> float | None:
    """Devuelve parámetro t in [0, 1] sobre el segmento p1->p2 si cruza q1->q2."""
    r_x, r_y = p2[0] - p1[0], p2[1] - p1[1]
    s_x, s_y = q2[0] - q1[0], q2[1] - q1[1]
    denom = r_x * s_y - r_y * s_x
    if abs(denom) < 1e-9:
        return None
    qpx = q1[0] - p1[0]
    qpy = q1[1] - p1[1]
    t = (qpx * s_y - qpy * s_x) / denom
    u = (qpx * r_y - qpy * r_x) / denom
    if 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0:
        return t
    return None


def sample_terrain_profile(
    alignment_pts: list[tuple[float, float]],
    contour_segments: list[tuple[tuple[float, float], tuple[float, float], float]] | None = None,
    projected_boreholes: list[dict[str, Any]] | None = None,
) -> list[dict[str, float]]:
    """Genera el perfil topográfico (abscisa s [m], cota z [m]) cortando curvas DXF o cotas de sondeos."""
    if len(alignment_pts) < 2:
        return []

    total_len = 0.0
    samples: list[dict[str, float]] = []

    if contour_segments:
        cum_s = 0.0
        for i in range(len(alignment_pts) - 1):
            p1 = alignment_pts[i]
            p2 = alignment_pts[i + 1]
            seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            for q1, q2, elev in contour_segments:
                t = _segment_intersection_2d(p1, p2, q1, q2)
                if t is not None and elev is not None:
                    samples.append({"s_m": round(cum_s + t * seg_len, 3), "elev_m": round(float(elev), 3)})
            cum_s += seg_len
        total_len = cum_s

    if projected_boreholes:
        for bh in projected_boreholes:
            if bh.get("elevation_m") is not None:
                samples.append({"s_m": float(bh["chainage_m"]), "elev_m": float(bh["elevation_m"])})

    if not samples:
        return []

    samples.sort(key=lambda r: r["s_m"])
    # Deduplicar abscisas casi idénticas manteniendo media
    dedup: list[dict[str, float]] = []
    for row in samples:
        if dedup and abs(row["s_m"] - dedup[-1]["s_m"]) < 0.25:
            dedup[-1]["elev_m"] = round(0.5 * (dedup[-1]["elev_m"] + row["elev_m"]), 3)
        else:
            dedup.append(dict(row))

    if total_len > 0 and dedup[0]["s_m"] > 0.5:
        dedup.insert(0, {"s_m": 0.0, "elev_m": dedup[0]["elev_m"]})
    if total_len > 0 and dedup[-1]["s_m"] < total_len - 0.5:
        dedup.append({"s_m": round(total_len, 3), "elev_m": dedup[-1]["elev_m"]})
    return dedup


def build_cross_section(
    boreholes: list[dict[str, Any]],
    start_pt: tuple[float, float] | None = None,
    end_pt: tuple[float, float] | None = None,
    buffer_m: float = 200.0,
    contour_segments: list[tuple[tuple[float, float], tuple[float, float], float]] | None = None,
    correlate: bool = True,
) -> dict[str, Any]:
    """Construye la geometría completa de una sección geológica 2D a partir de sondeos y curvas de nivel."""
    valid_bhs = [b for b in boreholes if b.get("easting") is not None and b.get("northing") is not None]
    if not valid_bhs:
        return {"projected_boreholes": [], "terrain_profile": [], "correlations": [], "water_line": []}

    if start_pt is None or end_pt is None:
        ordered = sorted(valid_bhs, key=lambda b: (float(b["easting"]), float(b["northing"])))
        p0 = (float(ordered[0]["easting"]), float(ordered[0]["northing"]))
        p1 = (float(ordered[-1]["easting"]), float(ordered[-1]["northing"]))
        if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) < 1.0:
            p0 = (p0[0] - 25.0, p0[1])
            p1 = (p0[0] + 50.0, p0[1])
        else:
            ux = (p1[0] - p0[0]) / math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            uy = (p1[1] - p0[1]) / math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            p0 = (p0[0] - 15.0 * ux, p0[1] - 15.0 * uy)
            p1 = (p1[0] + 15.0 * ux, p1[1] + 15.0 * uy)
    else:
        p0, p1 = start_pt, end_pt

    section_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    projected: list[dict[str, Any]] = []
    for bh in valid_bhs:
        bx = float(bh["easting"])
        by = float(bh["northing"])
        along, perp, _ = _point_to_segment_projection(bx, by, p0[0], p0[1], p1[0], p1[1])
        if abs(perp) <= buffer_m and -25.0 <= along <= section_len + 25.0:
            elev = float(bh.get("elevation_m") or 2560.0)
            zw = min((float(w["depth_m"]) for w in (bh.get("water_levels") or []) if w.get("depth_m") is not None), default=None)
            strata_elev = []
            for st in sorted(bh.get("strata") or [], key=lambda r: float(r.get("depth_from_m", 0.0))):
                d0 = float(st.get("depth_from_m", 0.0))
                d1 = float(st.get("depth_to_m", 0.0))
                mat = resolve_lithology(st.get("uscs"))
                strata_elev.append(
                    {
                        "uscs": mat["code"],
                        "color": mat["color"],
                        "pattern": mat["pattern"],
                        "description": st.get("description") or mat["name"],
                        "depth_from_m": d0,
                        "depth_to_m": d1,
                        "elev_top_m": round(elev - d0, 3),
                        "elev_bot_m": round(elev - d1, 3),
                    }
                )
            projected.append(
                {
                    "id": bh.get("id"),
                    "name": bh.get("name"),
                    "chainage_m": round(along, 2),
                    "offset_m": round(perp, 2),
                    "elevation_m": round(elev, 3),
                    "depth_total_m": float(bh.get("depth_total_m") or 0.0),
                    "water_elev_m": round(elev - zw, 3) if zw is not None else None,
                    "water_depth_m": zw,
                    "strata": strata_elev,
                    "spt_tests": bh.get("spt_tests") or [],
                }
            )

    projected.sort(key=lambda b: b["chainage_m"])
    terrain = sample_terrain_profile([p0, p1], contour_segments=contour_segments, projected_boreholes=projected)

    # Correlación automática entre pares de sondeos consecutivos para unidades compatibles
    correlations: list[dict[str, Any]] = []
    if correlate and len(projected) >= 2:
        for idx in range(len(projected) - 1):
            left = projected[idx]
            right = projected[idx + 1]
            used_right: set[int] = set()
            for sl in left["strata"]:
                match_idx = None
                for jr, sr in enumerate(right["strata"]):
                    if jr in used_right:
                        continue
                    if sr["uscs"] == sl["uscs"]:
                        match_idx = jr
                        break
                if match_idx is not None:
                    sr = right["strata"][match_idx]
                    used_right.add(match_idx)
                    correlations.append(
                        {
                            "uscs": sl["uscs"],
                            "color": sl["color"],
                            "pattern": sl["pattern"],
                            "x_left": left["chainage_m"],
                            "top_left": sl["elev_top_m"],
                            "bot_left": sl["elev_bot_m"],
                            "x_right": right["chainage_m"],
                            "top_right": sr["elev_top_m"],
                            "bot_right": sr["elev_bot_m"],
                        }
                    )

    water_line = [
        {"s_m": b["chainage_m"], "elev_m": b["water_elev_m"]}
        for b in projected
        if b["water_elev_m"] is not None
    ]

    all_elevs = [t["elev_m"] for t in terrain] + [
        s["elev_bot_m"] for b in projected for s in b["strata"]
    ]
    z_min = min(all_elevs) - 2.0 if all_elevs else 2520.0
    z_max = max(all_elevs) + 3.0 if all_elevs else 2570.0

    return {
        "start_pt": p0,
        "end_pt": p1,
        "length_m": round(section_len, 2),
        "z_min": round(z_min, 2),
        "z_max": round(z_max, 2),
        "projected_boreholes": projected,
        "terrain_profile": terrain,
        "correlations": correlations,
        "water_line": water_line,
    }
