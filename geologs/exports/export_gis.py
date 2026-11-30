"""Exportadores geoespaciales GeoJSON y KML para integración GIS."""

from __future__ import annotations

import html
import json
from typing import Any


def export_geojson(project: dict[str, Any], analyses: dict[str, dict[str, Any]]) -> str:
    features = []
    for b in project.get("boreholes") or []:
        if b.get("lat") is None or b.get("lon") is None:
            continue
        an = analyses.get(str(b.get("id")), {})
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [float(b["lon"]), float(b["lat"]), float(b.get("elevation_m") or 0.0)]},
                "properties": {
                    "name": b.get("name"),
                    "depth_total_m": b.get("depth_total_m"),
                    "elevation_m": b.get("elevation_m"),
                    "easting": b.get("easting"),
                    "northing": b.get("northing"),
                    "crs": project.get("crs"),
                    "water_table_m": an.get("water_table_m"),
                    "n60_mean": an.get("n60_mean"),
                    "nsr10_profile": an.get("nsr10_profile"),
                },
            }
        )
    return json.dumps({"type": "FeatureCollection", "name": project.get("name", "Logs"), "features": features}, ensure_ascii=False, indent=2)


def export_kml(project: dict[str, Any], analyses: dict[str, dict[str, Any]]) -> str:
    pms = []
    for b in project.get("boreholes") or []:
        if b.get("lat") is None or b.get("lon") is None:
            continue
        an = analyses.get(str(b.get("id")), {})
        desc = f"Prof: {b.get('depth_total_m')} m | Cota: {b.get('elevation_m')} m | Perfil NSR-10: {an.get('nsr10_profile', '-')}"
        pms.append(
            f"<Placemark><name>{html.escape(str(b.get('name', '')))}</name>"
            f"<description>{html.escape(desc)}</description>"
            f"<Point><coordinates>{float(b['lon']):.6f},{float(b['lat']):.6f},{float(b.get('elevation_m') or 0):.2f}</coordinates></Point></Placemark>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
        f'<name>{html.escape(str(project.get("name", "Logs")))}</name>'
        + "".join(pms)
        + "</Document></kml>"
    )
