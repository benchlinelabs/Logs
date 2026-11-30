"""Base de datos SQLite para campañas geotécnicas, perforaciones, fotografías y secciones 2D."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from geologs.core.geodesy import latlon_to_planar


class LogsDatabase:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    client TEXT DEFAULT '',
                    location TEXT DEFAULT '',
                    crs TEXT DEFAULT 'EPSG:9377',
                    responsible TEXT DEFAULT '',
                    company_name TEXT DEFAULT 'Benchline Ingeniería Geotécnica',
                    company_logo_b64 TEXT DEFAULT '',
                    contour_dxf_text TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS boreholes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    drilling_method TEXT DEFAULT 'Rotatoria / Percusión SPT',
                    diameter_mm REAL DEFAULT 100.0,
                    hammer_efficiency_pct REAL DEFAULT 60.0,
                    sampler_has_liner INTEGER DEFAULT 1,
                    elevation_m REAL DEFAULT 2560.0,
                    depth_total_m REAL NOT NULL,
                    lat REAL,
                    lon REAL,
                    easting REAL,
                    northing REAL,
                    drilling_date TEXT DEFAULT '',
                    operator TEXT DEFAULT '',
                    observations TEXT DEFAULT '',
                    strata_json TEXT DEFAULT '[]',
                    water_levels_json TEXT DEFAULT '[]',
                    spt_tests_json TEXT DEFAULT '[]',
                    samples_json TEXT DEFAULT '[]',
                    photos_json TEXT DEFAULT '[]',
                    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
                );
                """
            )

    def count_projects(self) -> int:
        with self._connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0])

    def list_projects(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT p.*, COUNT(b.id) AS borehole_count,
                       COALESCE(SUM(b.depth_total_m), 0.0) AS total_depth_m
                FROM projects p
                LEFT JOIN boreholes b ON b.project_id = p.id
                GROUP BY p.id
                ORDER BY p.id DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def get_project(self, project_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            p = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not p:
                return None
            proj = dict(p)
            bhs = conn.execute("SELECT * FROM boreholes WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
            out_bhs: list[dict[str, Any]] = []
            for row in bhs:
                d = dict(row)
                d["sampler_has_liner"] = bool(d.get("sampler_has_liner", 1))
                d["strata"] = json.loads(d.pop("strata_json") or "[]")
                d["water_levels"] = json.loads(d.pop("water_levels_json") or "[]")
                d["spt_tests"] = json.loads(d.pop("spt_tests_json") or "[]")
                d["samples"] = json.loads(d.pop("samples_json") or "[]")
                d["photos"] = json.loads(d.pop("photos_json") or "[]")
                out_bhs.append(d)
            proj["boreholes"] = out_bhs
            return proj

    def create_project(self, payload: dict[str, Any]) -> int:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        crs = payload.get("crs") or "EPSG:9377"
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO projects (name, client, location, crs, responsible, company_name, company_logo_b64, contour_dxf_text, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.get("name", "Nuevo Estudio Geotécnico"),
                    payload.get("client", ""),
                    payload.get("location", ""),
                    crs,
                    payload.get("responsible", ""),
                    payload.get("company_name", "Benchline Ingeniería Geotécnica"),
                    payload.get("company_logo_b64", ""),
                    payload.get("contour_dxf_text", ""),
                    now,
                    now,
                ),
            )
            pid = int(cur.lastrowid)
            for bh in payload.get("boreholes") or []:
                self._insert_borehole(conn, pid, crs, bh)
            return pid

    def update_project_meta(self, project_id: int, payload: dict[str, Any]) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        crs = payload.get("crs") or "EPSG:9377"
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE projects
                SET name=?, client=?, location=?, crs=?, responsible=?, company_name=?,
                    company_logo_b64=?, contour_dxf_text=?, updated_at=?
                WHERE id=?
                """,
                (
                    payload.get("name", "Proyecto"),
                    payload.get("client", ""),
                    payload.get("location", ""),
                    crs,
                    payload.get("responsible", ""),
                    payload.get("company_name", "Benchline Ingeniería Geotécnica"),
                    payload.get("company_logo_b64", ""),
                    payload.get("contour_dxf_text", ""),
                    now,
                    project_id,
                ),
            )
            # Recalcular coordenadas planas si cambian CRS y hay lat/lon
            rows = conn.execute("SELECT id, lat, lon FROM boreholes WHERE project_id=?", (project_id,)).fetchall()
            for r in rows:
                if r["lat"] is not None and r["lon"] is not None:
                    e, n = latlon_to_planar(float(r["lat"]), float(r["lon"]), crs=crs)
                    conn.execute("UPDATE boreholes SET easting=?, northing=? WHERE id=?", (e, n, r["id"]))

    def _insert_borehole(self, conn: sqlite3.Connection, project_id: int, crs: str, bh: dict[str, Any]) -> int:
        lat = bh.get("lat")
        lon = bh.get("lon")
        easting = bh.get("easting")
        northing = bh.get("northing")
        if lat is not None and lon is not None and (easting is None or northing is None):
            easting, northing = latlon_to_planar(float(lat), float(lon), crs=crs)

        cur = conn.execute(
            """
            INSERT INTO boreholes (
                project_id, name, drilling_method, diameter_mm, hammer_efficiency_pct,
                sampler_has_liner, elevation_m, depth_total_m, lat, lon, easting, northing,
                drilling_date, operator, observations, strata_json, water_levels_json,
                spt_tests_json, samples_json, photos_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                bh.get("name", "P-01"),
                bh.get("drilling_method", "Rotatoria / Percusión SPT"),
                float(bh.get("diameter_mm") or 100.0),
                float(bh.get("hammer_efficiency_pct") or 60.0),
                1 if bh.get("sampler_has_liner", True) else 0,
                float(bh.get("elevation_m") or 2560.0),
                float(bh.get("depth_total_m") or 15.0),
                float(lat) if lat is not None else None,
                float(lon) if lon is not None else None,
                float(easting) if easting is not None else None,
                float(northing) if northing is not None else None,
                bh.get("drilling_date", ""),
                bh.get("operator", ""),
                bh.get("observations", ""),
                json.dumps(bh.get("strata") or [], ensure_ascii=False),
                json.dumps(bh.get("water_levels") or [], ensure_ascii=False),
                json.dumps(bh.get("spt_tests") or [], ensure_ascii=False),
                json.dumps(bh.get("samples") or [], ensure_ascii=False),
                json.dumps(bh.get("photos") or [], ensure_ascii=False),
            ),
        )
        return int(cur.lastrowid)

    def upsert_borehole(self, project_id: int, bh: dict[str, Any]) -> int:
        proj = self.get_project(project_id)
        crs = proj["crs"] if proj else "EPSG:9377"
        lat = bh.get("lat")
        lon = bh.get("lon")
        easting = bh.get("easting")
        northing = bh.get("northing")
        if lat is not None and lon is not None:
            easting, northing = latlon_to_planar(float(lat), float(lon), crs=crs)

        with self._connect() as conn:
            bh_id = bh.get("id")
            if bh_id:
                conn.execute(
                    """
                    UPDATE boreholes
                    SET name=?, drilling_method=?, diameter_mm=?, hammer_efficiency_pct=?,
                        sampler_has_liner=?, elevation_m=?, depth_total_m=?, lat=?, lon=?,
                        easting=?, northing=?, drilling_date=?, operator=?, observations=?,
                        strata_json=?, water_levels_json=?, spt_tests_json=?, samples_json=?, photos_json=?
                    WHERE id=? AND project_id=?
                    """,
                    (
                        bh.get("name", "P-01"),
                        bh.get("drilling_method", "Rotatoria / Percusión SPT"),
                        float(bh.get("diameter_mm") or 100.0),
                        float(bh.get("hammer_efficiency_pct") or 60.0),
                        1 if bh.get("sampler_has_liner", True) else 0,
                        float(bh.get("elevation_m") or 2560.0),
                        float(bh.get("depth_total_m") or 15.0),
                        float(lat) if lat is not None else None,
                        float(lon) if lon is not None else None,
                        float(easting) if easting is not None else None,
                        float(northing) if northing is not None else None,
                        bh.get("drilling_date", ""),
                        bh.get("operator", ""),
                        bh.get("observations", ""),
                        json.dumps(bh.get("strata") or [], ensure_ascii=False),
                        json.dumps(bh.get("water_levels") or [], ensure_ascii=False),
                        json.dumps(bh.get("spt_tests") or [], ensure_ascii=False),
                        json.dumps(bh.get("samples") or [], ensure_ascii=False),
                        json.dumps(bh.get("photos") or [], ensure_ascii=False),
                        int(bh_id),
                        project_id,
                    ),
                )
                return int(bh_id)
            return self._insert_borehole(conn, project_id, crs, bh)

    def delete_borehole(self, project_id: int, borehole_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM boreholes WHERE id=? AND project_id=?", (borehole_id, project_id))
            return cur.rowcount > 0
