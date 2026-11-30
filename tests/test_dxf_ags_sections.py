"""Pruebas de parser DXF, secciones 2D, escritor AutoCAD R12, AGS 4.1 y Excel con fórmulas."""

from __future__ import annotations

import io

import openpyxl

from geologs.db.sample_campaign import bogota_sample_campaign
from geologs.engine.sections import build_cross_section
from geologs.engine.spt_nsr10 import analyze_borehole
from geologs.io.ags_io import export_ags4, import_ags4
from geologs.io.cad_bridge import build_project_autolisp
from geologs.io.dxf_engine import build_project_dxf, parse_dxf_contours
from geologs.io.excel_io import build_blank_template_xlsx, export_campaign_xlsx, import_campaign_xlsx


def test_dxf_contour_parsing_section_and_dxf_writer():
    camp = bogota_sample_campaign()
    for idx, bh in enumerate(camp["boreholes"], start=1):
        bh["id"] = idx
    from geologs.core.geodesy import latlon_to_planar
    for bh in camp["boreholes"]:
        bh["easting"], bh["northing"] = latlon_to_planar(bh["lat"], bh["lon"], camp["crs"])

    segs = parse_dxf_contours(camp["contour_dxf_text"])
    assert len(segs) >= 10
    sec = build_cross_section(camp["boreholes"], contour_segments=segs, buffer_m=400.0)
    assert len(sec["projected_boreholes"]) == 4
    assert len(sec["terrain_profile"]) >= 4
    assert len(sec["correlations"]) >= 2

    analyses = {str(bh["id"]): analyze_borehole(bh) for bh in camp["boreholes"]}
    dxf_out = build_project_dxf(camp, sec, analyses, v_exag=2.0)
    assert "$ACADVER" in dxf_out and "AC1009" in dxf_out
    assert "SONDEO_MARK" in dxf_out and "DASHED" in dxf_out
    assert "GEOL-PLAN-SONDEOS" in dxf_out
    assert "GEOL-1D-COLUMNAS" in dxf_out
    assert "GEOL-SEC-TERRENO" in dxf_out
    assert "EOF" in dxf_out

    lsp_out = build_project_autolisp(camp, sec, analyses, v_exag=2.0)
    assert "(defun c:LOGSDRAW" in lsp_out
    assert "_.-HATCH" in lsp_out
    assert lsp_out.count("(") == lsp_out.count(")")


def test_ags4_roundtrip_and_excel_formulas():
    camp = bogota_sample_campaign()
    for idx, bh in enumerate(camp["boreholes"], start=1):
        bh["id"] = idx
    from geologs.core.geodesy import latlon_to_planar
    for bh in camp["boreholes"]:
        bh["easting"], bh["northing"] = latlon_to_planar(bh["lat"], bh["lon"], camp["crs"])

    ags_txt = export_ags4(camp)
    assert '"GROUP","LOCA"' in ags_txt and '"GROUP","ISPT"' in ags_txt
    re_camp = import_ags4(ags_txt)
    assert len(re_camp["boreholes"]) == 4
    assert len(re_camp["boreholes"][0]["strata"]) == 5

    analyses = {str(bh["id"]): analyze_borehole(bh) for bh in camp["boreholes"]}
    xlsx_bytes = export_campaign_xlsx(camp, analyses)
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=False)
    assert set(wb.sheetnames) == {"Resumen_NSR10", "Estratigrafia", "SPT_Formulas"}
    assert str(wb["SPT_Formulas"]["N2"].value).startswith("=G2*J2")
    assert str(wb["SPT_Formulas"]["I2"].value).startswith("=MIN(1.7,SQRT(")
    assert len(wb["SPT_Formulas"]._charts) == 1

    blank_bytes = build_blank_template_xlsx()
    imported = import_campaign_xlsx(blank_bytes)
    assert len(imported["boreholes"]) == 1
    assert imported["boreholes"][0]["name"] == "P-01"
