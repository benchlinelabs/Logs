"""Servidor FastAPI principal de Logs (sondeos, SPT, secciones CAD, plantillas gINT/Campo/Apique y órdenes de ensayo)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from geologs import __version__
from geologs.api.schemas import (
    BoreholePayload,
    LabOrderPayload,
    ProjectCreatePayload,
    ProjectMetaUpdate,
    ReportConfigPayload,
    SectionRequest,
)
from geologs.config import DEFAULT_DB_PATH, STATIC_DIR
from geologs.core.geodesy import PROJECTIONS
from geologs.core.lithology import LITHOLOGY_CATALOG
from geologs.core.validation import validate_borehole
from geologs.db.database import LogsDatabase
from geologs.db.sample_campaign import bogota_sample_campaign
from geologs.engine.insitu import INSITU_METHOD_CATALOG, analyze_insitu_tests
from geologs.engine.sections import build_cross_section
from geologs.engine.spt_nsr10 import analyze_borehole
from geologs.exports.export_borehole_xlsx import export_borehole_template_xlsx
from geologs.exports.export_gis import export_geojson, export_kml
from geologs.exports.export_lab_order import (
    LAB_TEST_CATALOG,
    build_default_order_items_from_project,
    export_lab_order_georder_json,
    export_lab_order_pdf,
    export_lab_order_xlsx,
)
from geologs.exports.export_pdf import (
    export_borehole_log_pdf,
    export_photo_log_pdf,
    export_section_and_map_pdf,
)
from geologs.exports.svg_render import render_borehole_column_svg, render_cross_section_svg, render_template_preview_svg
from geologs.io.ags_io import export_ags4, import_ags4
from geologs.io.cad_bridge import build_project_autolisp, convert_dxf_to_dwg, detect_dwg_converters
from geologs.io.dxf_engine import build_project_dxf, parse_dxf_contours
from geologs.io.excel_io import build_blank_template_xlsx, export_campaign_xlsx, import_campaign_xlsx


def _build_project_bundle(db: LogsDatabase, project_id: int, cn_method: str = "liao_whitman", dark_svg: bool = False) -> dict[str, Any]:
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Campaña no encontrada.")

    analyses: dict[str, dict[str, Any]] = {}
    svgs: dict[str, str] = {}
    issues: list[dict[str, str]] = []
    for bh in proj["boreholes"]:
        bid = str(bh["id"])
        an = analyze_borehole(bh, cn_method=cn_method)
        an["insitu_tests"] = analyze_insitu_tests(bh.get("insitu_tests"))
        analyses[bid] = an
        svgs[bid] = render_borehole_column_svg(bh, an, dark=dark_svg)
        issues.extend(validate_borehole(bh))

    contours = parse_dxf_contours(proj.get("contour_dxf_text") or "")
    section = build_cross_section(proj["boreholes"], contour_segments=contours)
    section_svg = render_cross_section_svg(section, v_exag=2.0, dark=True)

    return {
        "project": proj,
        "analyses": analyses,
        "borehole_svgs": svgs,
        "validation_issues": issues,
        "contour_segments_count": len(contours),
        "section": section,
        "section_svg": section_svg,
    }


def create_app(db_path: Path | None = None) -> FastAPI:
    app = FastAPI(title="Logs", version=__version__)
    db = LogsDatabase(db_path or DEFAULT_DB_PATH)
    if db.count_projects() == 0:
        db.create_project(bogota_sample_campaign())
    else:
        # Migración no destructiva para usuarios que actualizan desde v1.3.0 con la campaña de muestra
        sample = bogota_sample_campaign()
        sample_by_name = {b["name"]: b for b in sample.get("boreholes") or []}
        for pmeta in db.list_projects():
            if str(pmeta.get("name", "")).startswith("Intercambiador Vial Bogotá"):
                full_p = db.get_project(int(pmeta["id"]))
                bhs = (full_p or {}).get("boreholes") or []
                if bhs and all(not b.get("insitu_tests") and not b.get("well_construction") for b in bhs):
                    for bh in bhs:
                        ref = sample_by_name.get(bh.get("name", ""))
                        if ref and (ref.get("insitu_tests") or ref.get("well_construction")):
                            bh["insitu_tests"] = ref.get("insitu_tests") or []
                            bh["well_construction"] = ref.get("well_construction") or []
                            db.upsert_borehole(int(pmeta["id"]), bh)

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index():
        idx = STATIC_DIR / "index.html"
        if not idx.exists():
            return {"app": "Logs", "version": __version__}
        return FileResponse(idx)

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "app": "Logs",
            "version": __version__,
            "projects_count": db.count_projects(),
            "projections": list(PROJECTIONS.values()),
            "lithologies": list(LITHOLOGY_CATALOG.values()),
            "cad_converter": detect_dwg_converters(probe_exec=False),
            "log_templates": ["gint_tabloid", "gint_piezo", "campo_vertical", "apique_inv101"],
            "lab_order_catalog": LAB_TEST_CATALOG,
            "insitu_catalog": INSITU_METHOD_CATALOG,
        }

    @app.get("/api/cad/status")
    def cad_status():
        return detect_dwg_converters(force_refresh=True)

    @app.get("/api/benchmarks/verify")
    def verify_benchmarks():
        ref_bh = {
            "id": 99,
            "name": "QA-SPT-ASTM-D1586",
            "water_levels": [{"depth_m": 2.0}],
            "hammer_efficiency_pct": 60.0,
            "diameter_mm": 100.0,
            "sampler_has_liner": True,
            "strata": [
                {"depth_from_m": 0.0, "depth_to_m": 6.0, "uscs": "CL", "gamma_nat": 18.0, "gamma_sat": 19.0},
                {"depth_from_m": 6.0, "depth_to_m": 15.0, "uscs": "SM", "gamma_nat": 19.0, "gamma_sat": 20.0},
            ],
            "spt_tests": [
                {"depth_m": 10.5, "n1": 5, "n2": 9, "n3": 9, "tcr_pct": 92.0, "rqd_pct": 0.0},
            ],
        }
        an = analyze_borehole(ref_bh, cn_method="liao_whitman")
        row0 = (an.get("tests") or [{}])[0]
        sig_eff = float(row0.get("sigma_eff_kpa") or 0.0)
        n60 = float(row0.get("n60") or 0.0)
        n1_60 = float(row0.get("n1_60") or 0.0)
        rows = [
            {"id": "ASTM-D1586-SigV", "case": "Esfuerzo efectivo σ'v a 10.5 m (NF = 2.0 m)", "ref": "118.62 kPa", "calc": f"{sig_eff} kPa", "pass": abs(sig_eff - 118.62) <= 0.5},
            {"id": "ASTM-D1586-N60", "case": "N60 con N=18 (CE=CB=CR=CS=1.0)", "ref": "18.0", "calc": f"{n60}", "pass": abs(n60 - 18.0) <= 0.2},
            {"id": "Liao-Whitman-N160", "case": "(N1)60 Liao & Whitman (CN = √(100/σ'v))", "ref": "16.5", "calc": f"{n1_60}", "pass": abs(n1_60 - 16.5) <= 0.4},
        ]
        return {"benchmarks": rows, "all_passed": all(r["pass"] for r in rows)}

    @app.get("/api/projects")
    def list_projects():
        return {"projects": db.list_projects()}

    @app.post("/api/projects")
    def create_project(payload: ProjectCreatePayload):
        pid = db.create_project(payload.model_dump())
        return {"id": pid, "projects": db.list_projects()}

    @app.post("/api/projects/sample-bogota")
    def create_bogota_sample():
        pid = db.create_project(bogota_sample_campaign())
        return {"id": pid}

    @app.get("/api/projects/{project_id}")
    def get_project_bundle(project_id: int, cn_method: str = "liao_whitman", dark_svg: bool = False):
        return _build_project_bundle(db, project_id, cn_method=cn_method, dark_svg=dark_svg)

    @app.put("/api/projects/{project_id}")
    def update_project_meta(project_id: int, payload: ProjectMetaUpdate):
        if not db.get_project(project_id):
            raise HTTPException(status_code=404, detail="Campaña no encontrada.")
        db.update_project_meta(project_id, payload.model_dump())
        return _build_project_bundle(db, project_id)

    @app.get("/api/projects/{project_id}/report-config")
    def get_report_config(project_id: int):
        proj = db.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Campaña no encontrada.")
        return {"report_config": proj["report_config"]}

    @app.put("/api/projects/{project_id}/report-config")
    def save_report_config(project_id: int, payload: ReportConfigPayload):
        if not db.get_project(project_id):
            raise HTTPException(status_code=404, detail="Campaña no encontrada.")
        cfg = db.update_report_config(project_id, payload.model_dump())
        return {"report_config": cfg}

    @app.post("/api/projects/{project_id}/boreholes")
    def save_borehole(project_id: int, payload: BoreholePayload, cn_method: str = "liao_whitman"):
        if not db.get_project(project_id):
            raise HTTPException(status_code=404, detail="Campaña no encontrada.")
        bid = db.upsert_borehole(project_id, payload.model_dump())
        bundle = _build_project_bundle(db, project_id, cn_method=cn_method)
        bundle["saved_borehole_id"] = bid
        return bundle

    @app.delete("/api/projects/{project_id}/boreholes/{borehole_id}")
    def remove_borehole(project_id: int, borehole_id: int):
        ok = db.delete_borehole(project_id, borehole_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Sondeo no encontrado.")
        return _build_project_bundle(db, project_id)

    @app.post("/api/projects/{project_id}/section")
    def compute_section(project_id: int, payload: SectionRequest):
        proj = db.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Campaña no encontrada.")
        contours = parse_dxf_contours(proj.get("contour_dxf_text") or "")
        sec = build_cross_section(
            proj["boreholes"],
            start_pt=payload.start_pt,
            end_pt=payload.end_pt,
            buffer_m=payload.buffer_m,
            contour_segments=contours,
            correlate=payload.correlate,
        )
        svg = render_cross_section_svg(sec, v_exag=payload.v_exag, dark=payload.dark)
        return {"section": sec, "section_svg": svg, "contour_segments_count": len(contours)}

    @app.post("/api/projects/{project_id}/upload-contours")
    async def upload_contours_dxf(project_id: int, file: UploadFile = File(...)):
        proj = db.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Campaña no encontrada.")
        raw = (await file.read()).decode("utf-8", errors="ignore")
        segs = parse_dxf_contours(raw)
        if not segs:
            raise HTTPException(status_code=400, detail="No se detectaron curvas de nivel con elevación Z (código 38/30) en el DXF.")
        proj_meta = {k: proj.get(k, "") for k in ("name", "client", "location", "crs", "responsible", "company_name", "company_logo_b64")}
        proj_meta["contour_dxf_text"] = raw
        proj_meta["report_config"] = proj.get("report_config")
        db.update_project_meta(project_id, proj_meta)
        return _build_project_bundle(db, project_id)

    # --- ÓRDENES DE ENSAYO DE LABORATORIO ---

    @app.get("/api/lab-orders/catalog")
    def get_lab_order_catalog():
        return {"catalog": LAB_TEST_CATALOG}

    @app.get("/api/projects/{project_id}/lab-orders")
    def list_lab_orders(project_id: int):
        if not db.get_project(project_id):
            raise HTTPException(status_code=404, detail="Campaña no encontrada.")
        return {"lab_orders": db.list_lab_orders(project_id), "catalog": LAB_TEST_CATALOG}

    @app.post("/api/projects/{project_id}/lab-orders")
    def save_lab_order(project_id: int, payload: LabOrderPayload):
        if not db.get_project(project_id):
            raise HTTPException(status_code=404, detail="Campaña no encontrada.")
        oid = db.upsert_lab_order(project_id, payload.model_dump())
        return {"id": oid, "order": db.get_lab_order(project_id, oid), "lab_orders": db.list_lab_orders(project_id)}

    @app.post("/api/projects/{project_id}/lab-orders/auto-fill")
    def autofill_lab_order(project_id: int, order_type: str = "suelos"):
        proj = db.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Campaña no encontrada.")
        items = build_default_order_items_from_project(proj, order_type=order_type)
        return {"items": items}

    @app.delete("/api/projects/{project_id}/lab-orders/{order_id}")
    def delete_lab_order(project_id: int, order_id: int):
        ok = db.delete_lab_order(project_id, order_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Orden de ensayo no encontrada.")
        return {"lab_orders": db.list_lab_orders(project_id)}

    @app.get("/api/projects/{project_id}/lab-orders/{order_id}/export/{fmt}")
    def export_lab_order(project_id: int, order_id: int, fmt: str):
        proj = db.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Campaña no encontrada.")
        order = db.get_lab_order(project_id, order_id)
        if not order:
            raise HTTPException(status_code=404, detail="Orden de ensayo no encontrada.")
        fmt_l = fmt.lower().strip()
        num_safe = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in (order.get("order_number") or "OE"))
        if fmt_l == "pdf":
            data = export_lab_order_pdf(proj, order)
            return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="Orden_Ensayos_{num_safe}.pdf"'})
        if fmt_l == "xlsx":
            data = export_lab_order_xlsx(proj, order)
            return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="Orden_Ensayos_{num_safe}.xlsx"'})
        if fmt_l == "georder":
            data = export_lab_order_georder_json(proj, order)
            return Response(data, media_type="application/json", headers={"Content-Disposition": f'attachment; filename="Orden_Ensayos_{num_safe}.georder.json"'})
        raise HTTPException(status_code=400, detail=f"Formato de orden no soportado: {fmt}")

    @app.post("/api/import/excel")
    async def api_import_excel(file: UploadFile = File(...)):
        raw = await file.read()
        data = import_campaign_xlsx(raw)
        if not data.get("boreholes"):
            raise HTTPException(status_code=400, detail="No se encontraron perforaciones en las hojas del Excel.")
        pid = db.create_project(data)
        return {"id": pid, "project": _build_project_bundle(db, pid)}

    @app.post("/api/import/ags")
    async def api_import_ags(file: UploadFile = File(...)):
        raw = (await file.read()).decode("utf-8", errors="ignore")
        data = import_ags4(raw)
        if not data.get("boreholes"):
            raise HTTPException(status_code=400, detail="No se detectaron grupos LOCA válidos en el archivo AGS.")
        pid = db.create_project(data)
        return {"id": pid, "project": _build_project_bundle(db, pid)}

    @app.get("/api/templates/excel")
    def download_excel_template():
        content = build_blank_template_xlsx()
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="Plantilla_Sondeos_Logs.xlsx"'},
        )

    @app.get("/api/projects/{project_id}/preview/template-svg")
    def preview_template_svg(
        project_id: int,
        template: str | None = None,
        borehole_id: int | None = None,
        page: int = 1,
        cn_method: str = "liao_whitman",
    ):
        bundle = _build_project_bundle(db, project_id, cn_method=cn_method)
        proj = bundle["project"]
        bhs = proj.get("boreholes") or []
        target = next((b for b in bhs if borehole_id is None or b["id"] == borehole_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Sondeo no encontrado.")
        an = bundle["analyses"].get(str(target["id"]), {})
        return render_template_preview_svg(proj, target, an, template=template, page=page)

    @app.get("/api/projects/{project_id}/export/{fmt}")
    def export_deliverable(
        project_id: int,
        fmt: str,
        borehole_id: int | None = None,
        cn_method: str = "liao_whitman",
        v_exag: float = 2.0,
        template: str | None = None,
        inline: bool = False,
    ):
        bundle = _build_project_bundle(db, project_id, cn_method=cn_method)
        proj = bundle["project"]
        analyses = bundle["analyses"]
        sec = bundle["section"]
        fmt_l = fmt.lower().strip()
        tpl = template or (proj.get("report_config") or {}).get("template_style") or "gint_tabloid"
        disp = "inline" if inline else "attachment"

        if fmt_l == "pdf_logs":
            data = export_borehole_log_pdf(proj, analyses, template=tpl, borehole_id=borehole_id)
            hdrs = {"Content-Disposition": f'{disp}; filename="Registros_{tpl}_{project_id}.pdf"'}
            if inline:
                hdrs["Cache-Control"] = "no-store"
            return Response(data, media_type="application/pdf", headers=hdrs)
        if fmt_l == "xlsx_logs":
            data = export_borehole_template_xlsx(proj, analyses, template=tpl, borehole_id=borehole_id)
            return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="Registros_{tpl}_{project_id}.xlsx"'})
        if fmt_l == "pdf_photos":
            data = export_photo_log_pdf(proj)
            return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="Registro_Fotografico_{project_id}.pdf"'})
        if fmt_l == "pdf_map_section":
            data = export_section_and_map_pdf(proj, sec, v_exag=v_exag)
            return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="Localizacion_y_Seccion_{project_id}.pdf"'})
        if fmt_l == "dxf":
            txt = build_project_dxf(proj, sec, analyses, v_exag=v_exag)
            return Response(txt.encode("utf-8"), media_type="application/dxf", headers={"Content-Disposition": f'attachment; filename="Campana_Sondeos_{project_id}.dxf"'})
        if fmt_l == "lsp":
            txt = build_project_autolisp(proj, sec, analyses, v_exag=v_exag)
            return Response(txt.encode("utf-8"), media_type="text/plain; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="Logs_Puente_CAD_{project_id}.lsp"'})
        if fmt_l == "dwg":
            txt = build_project_dxf(proj, sec, analyses, v_exag=v_exag)
            try:
                dwg_bytes = convert_dxf_to_dwg(txt)
            except RuntimeError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            return Response(dwg_bytes, media_type="application/acad", headers={"Content-Disposition": f'attachment; filename="Campana_Sondeos_{project_id}.dwg"'})
        if fmt_l == "xlsx":
            data = export_borehole_template_xlsx(proj, analyses, template=tpl, borehole_id=borehole_id)
            return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="Campana_Sondeos_{tpl}_{project_id}.xlsx"'})
        if fmt_l == "xlsx_raw":
            data = export_campaign_xlsx(proj, analyses)
            return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="Campana_Analitica_{project_id}.xlsx"'})
        if fmt_l == "ags":
            txt = export_ags4(proj)
            return Response(txt.encode("utf-8"), media_type="text/plain; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="Campana_Sondeos_{project_id}.ags"'})
        if fmt_l == "geojson":
            txt = export_geojson(proj, analyses)
            return Response(txt.encode("utf-8"), media_type="application/geo+json", headers={"Content-Disposition": f'attachment; filename="Sondeos_{project_id}.geojson"'})
        if fmt_l == "kml":
            txt = export_kml(proj, analyses)
            return Response(txt.encode("utf-8"), media_type="application/vnd.google-earth.kml+xml", headers={"Content-Disposition": f'attachment; filename="Sondeos_{project_id}.kml"'})
        if fmt_l == "svg_section":
            txt = render_cross_section_svg(sec, v_exag=v_exag, dark=False)
            return Response(txt.encode("utf-8"), media_type="image/svg+xml", headers={"Content-Disposition": f'attachment; filename="Seccion_Geologica_{project_id}.svg"'})
        if fmt_l == "svg_column":
            target = next((b for b in proj["boreholes"] if borehole_id is None or b["id"] == borehole_id), None)
            if not target:
                raise HTTPException(status_code=404, detail="Sondeo no encontrado.")
            txt = render_borehole_column_svg(target, analyses[str(target["id"])], dark=False)
            return Response(txt.encode("utf-8"), media_type="image/svg+xml", headers={"Content-Disposition": f'attachment; filename="Columna_{target["name"]}.svg"'})
        if fmt_l == "glogs":
            payload = {
                "format": "benchline-logs-project",
                "version": __version__,
                "project": proj,
                "analyses": analyses,
                "section": sec,
            }
            txt = json.dumps(payload, ensure_ascii=False, indent=2)
            return Response(txt.encode("utf-8"), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="Proyecto_{project_id}.glogs"'})

        raise HTTPException(status_code=400, detail=f"Formato no soportado: {fmt}")

    return app
