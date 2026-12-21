"""Pruebas integrales FastAPI de Logs, subida de archivos, SVG, DXF y validación PDF."""

from __future__ import annotations

import io
import json

from fastapi.routing import APIRoute
from pypdf import PdfReader

from geologs.api.schemas import ProjectMetaUpdate, SectionRequest
from geologs.api.server import create_app
from geologs.io.excel_io import build_blank_template_xlsx


def _ep(app, path: str, method: str = "GET"):
    for r in app.routes:
        if isinstance(r, APIRoute) and r.path == path and method.upper() in r.methods:
            return r.endpoint
    raise AssertionError(f"Ruta no encontrada: {method} {path}")


def test_full_logs_api_workflow(tmp_path):
    app = create_app(db_path=tmp_path / "logs_test.db")
    health = _ep(app, "/api/health", "GET")()
    assert health["status"] == "ok" and health["projects_count"] == 1

    projs = _ep(app, "/api/projects", "GET")()
    pid = projs["projects"][0]["id"]
    bundle = _ep(app, "/api/projects/{project_id}", "GET")(pid)
    assert len(bundle["project"]["boreholes"]) == 4
    assert "<svg" in bundle["section_svg"]
    assert "<svg" in next(iter(bundle["borehole_svgs"].values()))

    # Reproyección EPSG:9377 -> EPSG:3116
    p0 = bundle["project"]
    e_before = p0["boreholes"][0]["easting"]
    updated = _ep(app, "/api/projects/{project_id}", "PUT")(
        pid,
        ProjectMetaUpdate(
            name=p0["name"], client=p0["client"], location=p0["location"],
            crs="EPSG:3116", responsible=p0["responsible"], company_name=p0["company_name"],
            contour_dxf_text=p0["contour_dxf_text"],
        ),
    )
    e_after = updated["project"]["boreholes"][0]["easting"]
    assert abs(e_before - e_after) > 100_000.0

    # Sección 2D
    sec_res = _ep(app, "/api/projects/{project_id}/section", "POST")(pid, SectionRequest(v_exag=2.5, dark=False))
    assert "<svg" in sec_res["section_svg"]

    # Exportaciones PDF reales
    exp = _ep(app, "/api/projects/{project_id}/export/{fmt}", "GET")
    for fmt in ("pdf_logs", "pdf_photos", "pdf_map_section"):
        resp = exp(pid, fmt)
        assert resp.body.startswith(b"%PDF")
        reader = PdfReader(io.BytesIO(resp.body))
        assert len(reader.pages) >= 1

    # DXF, LSP, AGS, GeoJSON, KML, GLOGS, SVG, XLSX
    dxf_resp = exp(pid, "dxf")
    assert "GEOL-SEC-TERRENO" in dxf_resp.body.decode("utf-8")
    lsp_resp = exp(pid, "lsp")
    lsp_txt = lsp_resp.body.decode("utf-8")
    assert "(defun c:LOGSDRAW" in lsp_txt
    cad_st = _ep(app, "/api/cad/status", "GET")()
    assert "available" in cad_st and "note" in cad_st
    gj = json.loads(exp(pid, "geojson").body.decode("utf-8"))
    assert len(gj["features"]) == 4
    assert "<kml" in exp(pid, "kml").body.decode("utf-8")
    glogs = json.loads(exp(pid, "glogs").body.decode("utf-8"))
    assert glogs["format"] == "benchline-logs-project"

    # Plantilla Excel
    tpl = _ep(app, "/api/templates/excel", "GET")()
    assert len(tpl.body) > 2000
    assert build_blank_template_xlsx()[:2] == b"PK"

    # HTML servido con marcadores principales
    idx = _ep(app, "/", "GET")()
    html = idx.path.read_text(encoding="utf-8")
    assert "desktopMenubar" in html and "helpModal" in html and "logsMap" in html
    qa = _ep(app, "/api/benchmarks/verify", "GET")()
    assert qa["all_passed"] is True, f"Logs QA benchmark failed: {qa}"
