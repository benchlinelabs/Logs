"""Base de datos SQLite para campañas geotécnicas, perforaciones, plantillas de informe y órdenes de ensayo."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from geologs.core.geodesy import latlon_to_planar

DEFAULT_REPORT_CONFIG: dict[str, Any] = {
    "template_style": "gint_tabloid",  # gint_tabloid | gint_piezo | campo_vertical | apique_inv101
    "project_code": "GEO-2026-001",
    "contract_ref": "",
    "revision": "Rev. 0",
    "company_subtitle": "Estudios y Diseños Geotécnicos",
    "company_contact": "Bogotá D.C., Colombia",
    "logo_company_b64": "",
    "logo_client_b64": "",
    "operator_name": "",
    "inspector_name": "",
    "geologist_name": "",
    "digitizer_name": "",
    "reviewer_name": "",
    "approver_name": "",
    "sig_operator_b64": "",
    "sig_reviewer_b64": "",
    "sig_approver_b64": "",
    "rig_equipment": "Perforadora Rotatoria / Percusión SPT",
    "hammer_weight_kg": 63.5,
    "drop_height_m": 0.76,
    "casing_type": "HW / NW",
    "diameter_system": "HQ / NQ / SPT",
    "orientation": "Vertical (-90°)",
    "gps_instrument": "GNSS RTK / Estación Total",
    "date_start": "",
    "date_end": "",
    "water_level_am": "",
    "water_level_pm": "",
    "abscissa": "",
    "department": "Cundinamarca",
    "municipality": "Bogotá D.C.",
    "meters_per_page": 10.0,
    "show_elevation_col": True,
    "show_photos_col": True,
    "show_well_col": True,
    "show_insitu_table": True,
}


def merge_report_config(raw: dict[str, Any] | None, fallback_logo: str = "") -> dict[str, Any]:
    cfg = dict(DEFAULT_REPORT_CONFIG)
    if isinstance(raw, dict):
        for k, v in raw.items():
            if v is not None:
                cfg[k] = v
    if not cfg.get("logo_company_b64") and fallback_logo:
        cfg["logo_company_b64"] = fallback_logo
    return cfg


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
                    report_config_json TEXT DEFAULT '{}',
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
                    insitu_tests_json TEXT DEFAULT '[]',
                    well_construction_json TEXT DEFAULT '[]',
                    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS lab_orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER NOT NULL,
                    order_number TEXT NOT NULL DEFAULT 'OE-001',
                    order_type TEXT NOT NULL DEFAULT 'suelos',
                    order_date TEXT DEFAULT '',
                    requester TEXT DEFAULT '',
                    lab_name TEXT DEFAULT '',
                    assigned_to TEXT DEFAULT '',
                    date_assigned TEXT DEFAULT '',
                    date_delivery TEXT DEFAULT '',
                    contract_ref TEXT DEFAULT '',
                    notes TEXT DEFAULT '',
                    items_json TEXT DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
                );
                """
            )
            # Migración segura para bases de datos anteriores a v1.3.0 / v1.4.0
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(projects)").fetchall()}
            if "report_config_json" not in cols:
                conn.execute("ALTER TABLE projects ADD COLUMN report_config_json TEXT DEFAULT '{}'")
            bh_cols = {r["name"] for r in conn.execute("PRAGMA table_info(boreholes)").fetchall()}
            if "insitu_tests_json" not in bh_cols:
                conn.execute("ALTER TABLE boreholes ADD COLUMN insitu_tests_json TEXT DEFAULT '[]'")
            if "well_construction_json" not in bh_cols:
                conn.execute("ALTER TABLE boreholes ADD COLUMN well_construction_json TEXT DEFAULT '[]'")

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
            out = []
            for r in rows:
                d = dict(r)
                raw_cfg = json.loads(d.pop("report_config_json", "{}") or "{}")
                d["report_config"] = merge_report_config(raw_cfg, d.get("company_logo_b64") or "")
                out.append(d)
            return out

    def get_project(self, project_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            p = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            if not p:
                return None
            proj = dict(p)
            raw_cfg = json.loads(proj.pop("report_config_json", "{}") or "{}")
            proj["report_config"] = merge_report_config(raw_cfg, proj.get("company_logo_b64") or "")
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
                d["insitu_tests"] = json.loads(d.pop("insitu_tests_json", "[]") or "[]")
                d["well_construction"] = json.loads(d.pop("well_construction_json", "[]") or "[]")
                out_bhs.append(d)
            proj["boreholes"] = out_bhs
            orders = conn.execute("SELECT * FROM lab_orders WHERE project_id = ? ORDER BY id DESC", (project_id,)).fetchall()
            out_orders = []
            for o in orders:
                od = dict(o)
                od["items"] = json.loads(od.pop("items_json") or "[]")
                out_orders.append(od)
            proj["lab_orders"] = out_orders
            return proj

    def create_project(self, payload: dict[str, Any]) -> int:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        crs = payload.get("crs") or "EPSG:9377"
        logo = payload.get("company_logo_b64", "")
        rcfg = merge_report_config(payload.get("report_config"), fallback_logo=logo)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO projects (
                    name, client, location, crs, responsible, company_name,
                    company_logo_b64, contour_dxf_text, report_config_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.get("name", "Nuevo Estudio Geotécnico"),
                    payload.get("client", ""),
                    payload.get("location", ""),
                    crs,
                    payload.get("responsible", ""),
                    payload.get("company_name", "Benchline Ingeniería Geotécnica"),
                    rcfg.get("logo_company_b64", logo),
                    payload.get("contour_dxf_text", ""),
                    json.dumps(rcfg, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            pid = int(cur.lastrowid)
            for bh in payload.get("boreholes") or []:
                self._insert_borehole(conn, pid, crs, bh)
            for lo in payload.get("lab_orders") or []:
                self._insert_lab_order(conn, pid, lo, now)
            return pid

    def update_project_meta(self, project_id: int, payload: dict[str, Any]) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        crs = payload.get("crs") or "EPSG:9377"
        existing = self.get_project(project_id)
        existing_cfg = existing.get("report_config", {}) if existing else {}
        incoming_cfg = payload.get("report_config")
        if isinstance(incoming_cfg, dict):
            merged_cfg = merge_report_config({**existing_cfg, **incoming_cfg}, fallback_logo=payload.get("company_logo_b64", ""))
        else:
            merged_cfg = merge_report_config(existing_cfg, fallback_logo=payload.get("company_logo_b64", ""))

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE projects
                SET name=?, client=?, location=?, crs=?, responsible=?, company_name=?,
                    company_logo_b64=?, contour_dxf_text=?, report_config_json=?, updated_at=?
                WHERE id=?
                """,
                (
                    payload.get("name", "Proyecto"),
                    payload.get("client", ""),
                    payload.get("location", ""),
                    crs,
                    payload.get("responsible", ""),
                    payload.get("company_name", "Benchline Ingeniería Geotécnica"),
                    merged_cfg.get("logo_company_b64", payload.get("company_logo_b64", "")),
                    payload.get("contour_dxf_text", ""),
                    json.dumps(merged_cfg, ensure_ascii=False),
                    now,
                    project_id,
                ),
            )
            rows = conn.execute("SELECT id, lat, lon FROM boreholes WHERE project_id=?", (project_id,)).fetchall()
            for r in rows:
                if r["lat"] is not None and r["lon"] is not None:
                    e, n = latlon_to_planar(float(r["lat"]), float(r["lon"]), crs=crs)
                    conn.execute("UPDATE boreholes SET easting=?, northing=? WHERE id=?", (e, n, r["id"]))

    def update_report_config(self, project_id: int, cfg_update: dict[str, Any]) -> dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            raise KeyError("Proyecto no encontrado")
        merged = merge_report_config({**proj.get("report_config", {}), **(cfg_update or {})})
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                "UPDATE projects SET report_config_json=?, company_logo_b64=?, updated_at=? WHERE id=?",
                (json.dumps(merged, ensure_ascii=False), merged.get("logo_company_b64", ""), now, project_id),
            )
        return merged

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
                spt_tests_json, samples_json, photos_json, insitu_tests_json, well_construction_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                json.dumps(bh.get("insitu_tests") or [], ensure_ascii=False),
                json.dumps(bh.get("well_construction") or [], ensure_ascii=False),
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
                        strata_json=?, water_levels_json=?, spt_tests_json=?, samples_json=?, photos_json=?,
                        insitu_tests_json=?, well_construction_json=?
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
                        json.dumps(bh.get("insitu_tests") or [], ensure_ascii=False),
                        json.dumps(bh.get("well_construction") or [], ensure_ascii=False),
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

    # --- Órdenes de Ensayo de Laboratorio ---

    def _insert_lab_order(self, conn: sqlite3.Connection, project_id: int, order: dict[str, Any], now: str) -> int:
        cur = conn.execute(
            """
            INSERT INTO lab_orders (
                project_id, order_number, order_type, order_date, requester, lab_name,
                assigned_to, date_assigned, date_delivery, contract_ref, notes, items_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                order.get("order_number", "OE-001"),
                order.get("order_type", "suelos"),
                order.get("order_date", now[:10]),
                order.get("requester", ""),
                order.get("lab_name", "Laboratorio de Suelos y Materiales"),
                order.get("assigned_to", ""),
                order.get("date_assigned", now[:10]),
                order.get("date_delivery", ""),
                order.get("contract_ref", ""),
                order.get("notes", ""),
                json.dumps(order.get("items") or [], ensure_ascii=False),
                now,
                now,
            ),
        )
        return int(cur.lastrowid)

    def list_lab_orders(self, project_id: int) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM lab_orders WHERE project_id=? ORDER BY id DESC", (project_id,)
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["items"] = json.loads(d.pop("items_json") or "[]")
                out.append(d)
            return out

    def get_lab_order(self, project_id: int, order_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            r = conn.execute(
                "SELECT * FROM lab_orders WHERE id=? AND project_id=?", (order_id, project_id)
            ).fetchone()
            if not r:
                return None
            d = dict(r)
            d["items"] = json.loads(d.pop("items_json") or "[]")
            return d

    def upsert_lab_order(self, project_id: int, order: dict[str, Any]) -> int:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._connect() as conn:
            oid = order.get("id")
            if oid:
                conn.execute(
                    """
                    UPDATE lab_orders
                    SET order_number=?, order_type=?, order_date=?, requester=?, lab_name=?,
                        assigned_to=?, date_assigned=?, date_delivery=?, contract_ref=?,
                        notes=?, items_json=?, updated_at=?
                    WHERE id=? AND project_id=?
                    """,
                    (
                        order.get("order_number", "OE-001"),
                        order.get("order_type", "suelos"),
                        order.get("order_date", now[:10]),
                        order.get("requester", ""),
                        order.get("lab_name", ""),
                        order.get("assigned_to", ""),
                        order.get("date_assigned", ""),
                        order.get("date_delivery", ""),
                        order.get("contract_ref", ""),
                        order.get("notes", ""),
                        json.dumps(order.get("items") or [], ensure_ascii=False),
                        now,
                        int(oid),
                        project_id,
                    ),
                )
                return int(oid)
            return self._insert_lab_order(conn, project_id, order, now)

    def delete_lab_order(self, project_id: int, order_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM lab_orders WHERE id=? AND project_id=?", (order_id, project_id))
            return cur.rowcount > 0
