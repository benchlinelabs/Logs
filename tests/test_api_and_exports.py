"""Pruebas integrales FastAPI de Logs v1.4.0: 4 plantillas gINT/Campo/Apique/Piezo, vistas previas, ensayos In-Situ, órdenes y DXF."""

from __future__ import annotations

import base64
import io
import json

import openpyxl
from fastapi.routing import APIRoute
from PIL import Image
from pypdf import PdfReader

from geologs.api.schemas import LabOrderItem, LabOrderPayload, ProjectMetaUpdate, ReportConfigPayload, SectionRequest
from geologs.api.server import create_app
from geologs.io.excel_io import build_blank_template_xlsx


def _ep(app, path: str, method: str = "GET"):
    for r in app.routes:
        if isinstance(r, APIRoute) and r.path == path and method.upper() in r.methods:
            return r.endpoint
    raise AssertionError(f"Ruta no encontrada: {method} {path}")


def _dummy_png_b64(color: tuple[int, int, int]) -> str:
    img = Image.new("RGB", (120, 48), color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def test_full_logs_api_workflow(tmp_path):
    app = create_app(db_path=tmp_path / "logs_test.db")
    health = _ep(app, "/api/health", "GET")()
    assert health["status"] == "ok" and health["projects_count"] == 1
    assert set(health["log_templates"]) == {"gint_tabloid", "gint_piezo", "campo_vertical", "apique_inv101"}
    assert "cptu" in health["insitu_catalog"] and "veleta" in health["insitu_catalog"]

    projs = _ep(app, "/api/projects", "GET")()
    pid = projs["projects"][0]["id"]
    bundle = _ep(app, "/api/projects/{project_id}", "GET")(pid)
    assert len(bundle["project"]["boreholes"]) == 4
    assert "<svg" in bundle["section_svg"]
    assert "<svg" in next(iter(bundle["borehole_svgs"].values()))
    bh0_id = str(bundle["project"]["boreholes"][0]["id"])
    assert len(bundle["analyses"][bh0_id]["insitu_tests"]) >= 4
    assert len(bundle["project"]["boreholes"][0]["well_construction"]) >= 4

    # Vista previa vectorial instantánea para las 4 plantillas (gINT Output Preview)
    prev_ep = _ep(app, "/api/projects/{project_id}/preview/template-svg", "GET")
    for tpl_name in ("gint_tabloid", "gint_piezo", "campo_vertical", "apique_inv101"):
        pr = prev_ep(pid, template=tpl_name, borehole_id=int(bh0_id), page=1)
        assert "<svg" in pr["svg"] and pr["template"] == tpl_name and pr["pages"] >= 1

    # Guardar logos, firmas y configuración de plantilla
    cfg_resp = _ep(app, "/api/projects/{project_id}/report-config", "PUT")(
        pid,
        ReportConfigPayload(
            template_style="gint_tabloid",
            project_code="PRY-2026-QA",
            operator_name="C. Ramírez",
            reviewer_name="Ing. Revisora",
            approver_name="Director Geotecnia",
            logo_company_b64=_dummy_png_b64((20, 52, 82)),
            logo_client_b64=_dummy_png_b64((13, 79, 67)),
            sig_operator_b64=_dummy_png_b64((40, 40, 40)),
            sig_reviewer_b64=_dummy_png_b64((30, 30, 30)),
            sig_approver_b64=_dummy_png_b64((20, 20, 20)),
        ),
    )
    assert cfg_resp["report_config"]["project_code"] == "PRY-2026-QA"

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

    # Exportaciones PDF y Excel para las 4 plantillas de registro de perforación + inline preview
    exp = _ep(app, "/api/projects/{project_id}/export/{fmt}", "GET")
    for tpl_name in ("gint_tabloid", "gint_piezo", "campo_vertical", "apique_inv101"):
        pdf_resp = exp(pid, "pdf_logs", template=tpl_name)
        assert pdf_resp.body.startswith(b"%PDF")
        reader = PdfReader(io.BytesIO(pdf_resp.body))
        assert len(reader.pages) >= 4

        inline_resp = exp(pid, "pdf_logs", template=tpl_name, borehole_id=int(bh0_id), inline=True)
        assert "inline;" in inline_resp.headers.get("content-disposition", "")

        xlsx_resp = exp(pid, "xlsx", template=tpl_name)
        assert xlsx_resp.body[:2] == b"PK"
        wb = openpyxl.load_workbook(io.BytesIO(xlsx_resp.body))
        assert any(s.startswith("Log_") for s in wb.sheetnames)
        assert "SPT_Formulas" in wb.sheetnames

    for fmt in ("pdf_photos", "pdf_map_section"):
        resp = exp(pid, fmt)
        assert resp.body.startswith(b"%PDF")
        reader = PdfReader(io.BytesIO(resp.body))
        assert len(reader.pages) >= 1

    # Órdenes de Ensayo (auto-llenado, guardado, exportación PDF, Excel y .georder.json)
    auto = _ep(app, "/api/projects/{project_id}/lab-orders/auto-fill", "POST")(pid, order_type="pavimentos")
    assert len(auto["items"]) >= 3
    saved_ord = _ep(app, "/api/projects/{project_id}/lab-orders", "POST")(
        pid,
        LabOrderPayload(
            order_number="OE-PAV-009",
            order_type="pavimentos",
            order_date="2026-10-22",
            requester="Ing. Pavimentos",
            lab_name="Laboratorio Acreditado",
            items=[LabOrderItem(**it) for it in auto["items"]],
        ),
    )
    oid = saved_ord["id"]
    exp_ord = _ep(app, "/api/projects/{project_id}/lab-orders/{order_id}/export/{fmt}", "GET")
    ord_pdf = exp_ord(pid, oid, "pdf")
    assert ord_pdf.body.startswith(b"%PDF")
    assert len(PdfReader(io.BytesIO(ord_pdf.body)).pages) == 1
    ord_xlsx = exp_ord(pid, oid, "xlsx")
    assert ord_xlsx.body[:2] == b"PK"
    wb_ord = openpyxl.load_workbook(io.BytesIO(ord_xlsx.body))
    assert "Orden_de_Ensayos" in wb_ord.sheetnames
    georder = json.loads(exp_ord(pid, oid, "georder").body.decode("utf-8"))
    assert georder["format"] == "benchline-lab-order" and len(georder["order"]["items"]) >= 3

    # DXF, LSP, AGS, GeoJSON, KML, GLOGS
    dxf_resp = exp(pid, "dxf")
    assert "GEOL-SEC-TERRENO" in dxf_resp.body.decode("utf-8")
    lsp_resp = exp(pid, "lsp")
    assert "(defun c:LOGSDRAW" in lsp_resp.body.decode("utf-8")
    cad_st = _ep(app, "/api/cad/status", "GET")()
    assert "available" in cad_st and "note" in cad_st
    gj = json.loads(exp(pid, "geojson").body.decode("utf-8"))
    assert len(gj["features"]) == 4
    assert "<kml" in exp(pid, "kml").body.decode("utf-8")
    glogs = json.loads(exp(pid, "glogs").body.decode("utf-8"))
    assert glogs["format"] == "benchline-logs-project"

    # Plantilla Excel y HTML
    tpl = _ep(app, "/api/templates/excel", "GET")()
    assert len(tpl.body) > 2000
    assert build_blank_template_xlsx()[:2] == b"PK"
    idx = _ep(app, "/", "GET")()
    html = idx.path.read_text(encoding="utf-8")
    assert "desktopMenubar" in html and "tab-orders" in html and "templateCards" in html and "templatePreviewStage" in html and "insituEditTable" in html and "wellEditTable" in html
    qa = _ep(app, "/api/benchmarks/verify", "GET")()
    assert qa["all_passed"] is True, f"Logs QA benchmark failed: {qa}"
