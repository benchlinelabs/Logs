"""Exportador Excel corporativo de Registros de Perforación por plantilla (gINT Tabloide, Campo Vertical, Apique INV E-101)
con logos embebidos, firmas, fotografías, gráficas de alta resolución y fórmulas SPT vivas."""

from __future__ import annotations

import io
from typing import Any

import openpyxl
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from geologs.core.lithology import resolve_lithology
from geologs.engine.insitu import analyze_insitu_tests
from geologs.exports.export_lab_order import decode_data_uri_image
from geologs.exports.export_pdf import _render_borehole_mpl_png
from geologs.io.excel_io import export_campaign_xlsx


def _safe_sheet_name(name: str, existing: set[str]) -> str:
    clean = "".join(ch if ch.isalnum() or ch in ("-", "_", " ") else "_" for ch in (name or "Sondeo")).strip()[:28]
    if not clean:
        clean = "Sondeo"
    cand = clean
    idx = 2
    while cand in existing:
        cand = f"{clean[:24]}_{idx}"
        idx += 1
    existing.add(cand)
    return cand


def _embed_img(ws, uri: str | None, anchor: str, max_w: int, max_h: int) -> bool:
    dec = decode_data_uri_image(uri)
    if not dec:
        return False
    raw, w, h = dec
    ratio = min(max_w / max(w, 1), max_h / max(h, 1))
    im = XLImage(io.BytesIO(raw))
    im.width, im.height = max(12, int(w * ratio)), max(12, int(h * ratio))
    ws.add_image(im, anchor)
    return True


def _build_borehole_sheet(
    wb: openpyxl.Workbook,
    sheet_name: str,
    project: dict[str, Any],
    bh: dict[str, Any],
    an: dict[str, Any],
    template: str,
) -> None:
    cfg = project.get("report_config") or {}
    ws = wb.create_sheet(sheet_name)
    ws.views.sheetView[0].showGridLines = True

    thin = Side(style="thin", color="475569")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr_hex = "0D4F43" if template == "apique_inv101" else "143452"
    hdr_fill = PatternFill("solid", fgColor=hdr_hex)
    sub_fill = PatternFill("solid", fgColor="E2E8F0")
    zebra_fill = PatternFill("solid", fgColor="F8FAFC")

    title_map = {
        "gint_tabloid": "REGISTRO DE PERFORACIÓN GEOTÉCNICA (PLANTILLA gINT SUELO / ROCA)",
        "gint_piezo": "REGISTRO DE PERFORACIÓN E INSTALACIÓN DE PIEZÓMETRO / POZO (gINT)",
        "campo_vertical": "REGISTRO DE PERFORACIÓN DE CAMPO (CONSULTORÍA INVIAS / SPT)",
        "apique_inv101": "INVESTIGACIÓN DEL SUBSUELO — PERFIL DE APIQUE / CALICATA (INV E-101-22)",
    }

    # Encabezado filas 1-3 (columnas A..N)
    ws.merge_cells("A1:C3")
    ws.merge_cells("D1:K2")
    ws.merge_cells("D3:K3")
    ws.merge_cells("L1:N1")
    ws.merge_cells("L2:N2")
    ws.merge_cells("L3:N3")

    ws["A1"] = project.get("company_name", "BENCHLINE GEOTECNIA")
    ws["A1"].font = Font(name="Calibri", size=10, bold=True, color=hdr_hex)
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    if _embed_img(ws, cfg.get("logo_company_b64"), "A1", 130, 52):
        ws["A1"] = ""

    ws["D1"] = title_map.get(template, title_map["gint_tabloid"])
    ws["D1"].font = Font(name="Calibri", size=12, bold=True, color=hdr_hex)
    ws["D1"].alignment = Alignment(horizontal="center", vertical="center")
    ws["D3"] = f"{project.get('company_name', '')}  |  {cfg.get('company_subtitle', '')}"
    ws["D3"].font = Font(name="Calibri", size=9, italic=True, color="475569")
    ws["D3"].alignment = Alignment(horizontal="center", vertical="center")

    ws["L1"] = f"SONDEO / APIQUE: {bh.get('name', 'P-01')}"
    ws["L1"].font = Font(name="Calibri", size=10.5, bold=True, color="FFFFFF")
    ws["L1"].fill = hdr_fill
    ws["L1"].alignment = Alignment(horizontal="center", vertical="center")
    ws["L2"] = f"CÓDIGO: {cfg.get('project_code', '')}  |  {cfg.get('revision', 'Rev. 0')}"
    ws["L2"].font = Font(name="Calibri", size=8.5, bold=True)
    ws["L2"].alignment = Alignment(horizontal="center", vertical="center")
    ws["L3"] = f"FECHA: {bh.get('drilling_date') or cfg.get('date_start', '')}"
    ws["L3"].font = Font(name="Calibri", size=8.5)
    ws["L3"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 20
    ws.row_dimensions[2].height = 19
    ws.row_dimensions[3].height = 18

    # Ficha técnica (filas 5-9)
    zw_txt = f"{an['water_table_m']:.2f} m" if an.get("water_table_m") is not None else "No detectado"
    meta_rows = [
        (5, "PROYECTO:", project.get("name", ""), "CLIENTE:", project.get("client", ""), "PERFIL NSR-10:", an.get("nsr10_profile", "-")),
        (6, "LOCALIZACIÓN:", project.get("location", ""), "ORIGEN / CRS:", project.get("crs", "EPSG:9377"), "PROF. TOTAL (m):", float(bh.get("depth_total_m") or 0)),
        (7, "COORD. ESTE (m):", bh.get("easting"), "COORD. NORTE (m):", bh.get("northing"), "COTA (msnm):", float(bh.get("elevation_m") or 0)),
        (8, "TALADRO / EQUIPO:", cfg.get("rig_equipment") or bh.get("drilling_method", ""), "MARTILLO SPT:", f"{cfg.get('hammer_weight_kg', 63.5)} kg · {cfg.get('drop_height_m', 0.76)} m · Em={bh.get('hammer_efficiency_pct', 60)}%", "NIVEL FREÁTICO:", zw_txt),
        (9, "OPERADOR:", cfg.get("operator_name") or bh.get("operator", ""), "INSPECTOR / GEÓLOGO:", f"{cfg.get('inspector_name') or project.get('responsible', '')} / {cfg.get('geologist_name', '')}", "REVESTIMIENTO:", cfg.get("casing_type", "HW / NW")),
    ]
    for r_i, l1, v1, l2, v2, l3, v3 in meta_rows:
        ws.row_dimensions[r_i].height = 18
        ws.merge_cells(f"A{r_i}:B{r_i}")
        ws.merge_cells(f"C{r_i}:E{r_i}")
        ws.merge_cells(f"F{r_i}:G{r_i}")
        ws.merge_cells(f"H{r_i}:J{r_i}")
        ws.merge_cells(f"K{r_i}:L{r_i}")
        ws.merge_cells(f"M{r_i}:N{r_i}")
        for cell_ref, lbl in [(f"A{r_i}", l1), (f"F{r_i}", l2), (f"K{r_i}", l3)]:
            ws[cell_ref] = lbl
            ws[cell_ref].font = Font(bold=True, size=8.5)
            ws[cell_ref].fill = sub_fill
        for cell_ref, val in [(f"C{r_i}", v1), (f"H{r_i}", v2), (f"M{r_i}", v3)]:
            ws[cell_ref] = val
            ws[cell_ref].font = Font(size=9)

    for rr in list(range(1, 4)) + list(range(5, 10)):
        for cc in range(1, 15):
            ws.cell(row=rr, column=cc).border = bdr

    # Sección 1: Estratigrafía (desde fila 11)
    r = 11
    ws.merge_cells(f"A{r}:N{r}")
    ws[f"A{r}"] = "1. REGISTRO ESTRATIGRÁFICO Y DESCRIPCIÓN GEOTÉCNICA"
    ws[f"A{r}"].fill = hdr_fill
    ws[f"A{r}"].font = Font(color="FFFFFF", bold=True, size=9.5)
    ws.row_dimensions[r].height = 19
    r += 1

    st_hdrs = [
        ("A", "B", "Desde (m)"), ("C", "D", "Hasta (m)"), ("E", "E", "Espesor (m)"),
        ("F", "F", "Cota Inf. (m)"), ("G", "G", "U.S.C.S."), ("H", "N", "Descripción Litológica y Observaciones"),
    ]
    for c1, c2, lbl in st_hdrs:
        if c1 != c2:
            ws.merge_cells(f"{c1}{r}:{c2}{r}")
        ws[f"{c1}{r}"] = lbl
        ws[f"{c1}{r}"].font = Font(bold=True, size=8.5)
        ws[f"{c1}{r}"].fill = sub_fill
        ws[f"{c1}{r}"].alignment = Alignment(horizontal="center", vertical="center")
    for cc in range(1, 15):
        ws.cell(row=r, column=cc).border = bdr
    r += 1

    elev_top = float(bh.get("elevation_m") or 0)
    for st in bh.get("strata") or []:
        ws.merge_cells(f"A{r}:B{r}")
        ws.merge_cells(f"C{r}:D{r}")
        ws.merge_cells(f"H{r}:N{r}")
        ws[f"A{r}"] = float(st.get("depth_from_m", 0))
        ws[f"C{r}"] = float(st.get("depth_to_m", 0))
        ws[f"E{r}"] = f"=C{r}-A{r}"
        ws[f"F{r}"] = f"={elev_top}-C{r}"
        ws[f"G{r}"] = st.get("uscs", "")
        ws[f"H{r}"] = st.get("description", "")
        mat = resolve_lithology(st.get("uscs"))
        hex_c = mat["color"].lstrip("#")
        ws[f"G{r}"].fill = PatternFill("solid", fgColor=hex_c if len(hex_c) == 6 else "CBD5E1")
        ws[f"G{r}"].font = Font(bold=True, size=9)
        ws[f"G{r}"].alignment = Alignment(horizontal="center", vertical="center")
        for ref in (f"A{r}", f"C{r}", f"E{r}", f"F{r}"):
            ws[ref].number_format = "0.00"
            ws[ref].alignment = Alignment(horizontal="right", vertical="center")
        ws[f"H{r}"].alignment = Alignment(wrap_text=True, vertical="center")
        ws.row_dimensions[r].height = 22
        for cc in range(1, 15):
            ws.cell(row=r, column=cc).border = bdr
        r += 1

    r += 1
    # Sección 2: SPT, RQD y Parámetros Corregidos con fórmulas vivas
    ws.merge_cells(f"A{r}:N{r}")
    ws[f"A{r}"] = "2. ENSAYOS IN-SITU SPT (INV E-111-22 / ASTM D1586), RECUPERACIÓN, RQD Y LABORATORIO"
    ws[f"A{r}"].fill = hdr_fill
    ws[f"A{r}"].font = Font(color="FFFFFF", bold=True, size=9.5)
    ws.row_dimensions[r].height = 19
    r += 1

    spt_cols = [
        "Prof (m)", "Muestra", "USCS", "N1 (6\")", "N2 (12\")", "N3 (18\")", "N campo",
        "σ'v (kPa)", "N60", "(N1)60", "Recup (%)", "RQD (%)", "w Nat (%)", "LL / LP / qu",
    ]
    for ci, lbl in enumerate(spt_cols, start=1):
        c = ws.cell(row=r, column=ci, value=lbl)
        c.font = Font(bold=True, size=8.5)
        c.fill = sub_fill
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = bdr
    ws.row_dimensions[r].height = 24
    r += 1

    raw_by_z = {round(float(x.get("depth_m", 0)), 2): x for x in (bh.get("spt_tests") or [])}
    for idx_t, t in enumerate(an.get("tests") or []):
        rt = raw_by_z.get(round(float(t["depth_m"]), 2), {})
        ce = float(t.get("ce") or 1.0)
        cb = float(t.get("cb") or 1.0)
        cs = float(t.get("cs") or 1.0)
        cr = float(t.get("cr") or 1.0)
        fac = round(ce * cb * cs * cr, 4)
        lab_str = " ".join(
            p for p in [
                f"LL={rt['ll_pct']}" if rt.get("ll_pct") is not None else "",
                f"LP={rt['lp_pct']}" if rt.get("lp_pct") is not None else "",
                f"qu={rt['qu_kpa']}kPa" if rt.get("qu_kpa") is not None else "",
            ] if p
        )
        row_vals = [
            float(t["depth_m"]),
            rt.get("sample_code", f"M-{idx_t+1:02d}"),
            t.get("uscs", ""),
            t.get("n1"),
            t.get("n2"),
            t.get("n3"),
            f'=IF(OR(UPPER(E{r}&"")="R",UPPER(F{r}&"")="R"),50,E{r}+F{r})',
            float(t.get("sigma_eff_kpa") or 0),
            f"=ROUND(G{r}*{fac},1)",
            f"=ROUND(I{r}*MIN(1.7,SQRT(100/MAX(H{r},8))),1)",
            t.get("tcr_pct"),
            t.get("rqd_pct"),
            rt.get("moisture_pct"),
            lab_str or "-",
        ]
        for ci, val in enumerate(row_vals, start=1):
            c = ws.cell(row=r, column=ci, value=val)
            c.font = Font(size=8.8, bold=(ci in (7, 9, 10)))
            c.alignment = Alignment(horizontal="center", vertical="center")
            if ci in (1, 8, 9, 10, 13) and val is not None:
                c.number_format = "0.0"
            if idx_t % 2 == 1:
                c.fill = zebra_fill
            c.border = bdr
        ws.row_dimensions[r].height = 18
        r += 1

    # Sección 2B: Ensayos In-Situ Complementarios (si existen)
    insitu_rows = an.get("insitu_tests") or analyze_insitu_tests(bh.get("insitu_tests"))
    if insitu_rows:
        r += 1
        ws.merge_cells(f"A{r}:N{r}")
        ws[f"A{r}"] = "2B. ENSAYOS IN-SITU COMPLEMENTARIOS (CPTu / VELETA / DCP / PERMEABILIDAD / PMT / Is50)"
        ws[f"A{r}"].fill = PatternFill("solid", fgColor="0D4F43")
        ws[f"A{r}"].font = Font(color="FFFFFF", bold=True, size=9.2)
        ws.row_dimensions[r].height = 18
        r += 1
        i_hdrs = [
            ("A", "B", "Prof (m)"), ("C", "D", "Método"), ("E", "F", "Norma"),
            ("G", "I", "Lectura Campo"), ("J", "L", "Parámetro Derivado"), ("M", "N", "Clasificación"),
        ]
        for c1, c2, lbl in i_hdrs:
            ws.merge_cells(f"{c1}{r}:{c2}{r}")
            ws[f"{c1}{r}"] = lbl
            ws[f"{c1}{r}"].font = Font(bold=True, size=8.5)
            ws[f"{c1}{r}"].fill = sub_fill
            ws[f"{c1}{r}"].alignment = Alignment(horizontal="center", vertical="center")
        for cc in range(1, 15):
            ws.cell(row=r, column=cc).border = bdr
        r += 1
        for isr in insitu_rows:
            for c1, c2, val in [
                ("A", "B", float(isr["depth_m"])),
                ("C", "D", isr["method_label"]),
                ("E", "F", isr["standard"]),
                ("G", "I", isr["primary_reading"]),
                ("J", "L", isr["derived_summary"]),
                ("M", "N", isr["classification"]),
            ]:
                ws.merge_cells(f"{c1}{r}:{c2}{r}")
                ws[f"{c1}{r}"] = val
                ws[f"{c1}{r}"].font = Font(size=8.6)
                ws[f"{c1}{r}"].alignment = Alignment(horizontal="center" if c1 in ("A", "C", "E") else "left", vertical="center")
            ws[f"A{r}"].number_format = "0.00"
            for cc in range(1, 15):
                ws.cell(row=r, column=cc).border = bdr
            ws.row_dimensions[r].height = 17
            r += 1

    # Sección 2C: Construcción de Pozo / Piezómetro (si existe)
    well_ivs = bh.get("well_construction") or []
    if well_ivs:
        r += 1
        ws.merge_cells(f"A{r}:N{r}")
        ws[f"A{r}"] = "2C. CONSTRUCCIÓN DE POZO / INSTALACIÓN DE PIEZÓMETRO"
        ws[f"A{r}"].fill = hdr_fill
        ws[f"A{r}"].font = Font(color="FFFFFF", bold=True, size=9.2)
        ws.row_dimensions[r].height = 18
        r += 1
        w_hdrs = [
            ("A", "B", "Desde (m)"), ("C", "D", "Hasta (m)"), ("E", "G", "Tubería / Filtro"),
            ("H", "J", "Relleno Anular / Sello"), ("K", "L", "Diám. (mm)"), ("M", "N", "Observación"),
        ]
        for c1, c2, lbl in w_hdrs:
            ws.merge_cells(f"{c1}{r}:{c2}{r}")
            ws[f"{c1}{r}"] = lbl
            ws[f"{c1}{r}"].font = Font(bold=True, size=8.5)
            ws[f"{c1}{r}"].fill = sub_fill
            ws[f"{c1}{r}"].alignment = Alignment(horizontal="center", vertical="center")
        for cc in range(1, 15):
            ws.cell(row=r, column=cc).border = bdr
        r += 1
        for iv in well_ivs:
            for c1, c2, val in [
                ("A", "B", float(iv.get("depth_from_m", 0))),
                ("C", "D", float(iv.get("depth_to_m", 0))),
                ("E", "G", iv.get("pipe_type", "")),
                ("H", "J", iv.get("backfill_type", "")),
                ("K", "L", iv.get("diameter_mm", 50.8)),
                ("M", "N", iv.get("note", "")),
            ]:
                ws.merge_cells(f"{c1}{r}:{c2}{r}")
                ws[f"{c1}{r}"] = val
                ws[f"{c1}{r}"].font = Font(size=8.6)
            for cc in range(1, 15):
                ws.cell(row=r, column=cc).border = bdr
            ws.row_dimensions[r].height = 17
            r += 1

    # Sección 3: Gráfico compuesto SPT/RQD + Fotografías de Caja
    r += 1
    chart_anchor_row = r
    chart_png = _render_borehole_mpl_png(bh, an)
    im_ch = XLImage(io.BytesIO(chart_png))
    im_ch.width, im_ch.height = 510, 310
    ws.add_image(im_ch, f"A{chart_anchor_row}")

    # Insertar hasta 2 fotos de caja al lado derecho (columnas I..N)
    photos = (bh.get("photos") or [])[:2]
    for idx_p, ph in enumerate(photos):
        prow = chart_anchor_row + idx_p * 9
        ws.merge_cells(f"I{prow}:N{prow}")
        ws[f"I{prow}"] = f"FOTO: {ph.get('title', '')} (Prof: {ph.get('depth_m', 0)} m)"
        ws[f"I{prow}"].font = Font(bold=True, size=8.5, color=hdr_hex)
        _embed_img(ws, ph.get("data_uri"), f"I{prow + 1}", 255, 130)

    # Firmas debajo de la gráfica
    sig_r = chart_anchor_row + 18
    ws.merge_cells(f"A{sig_r}:N{sig_r}")
    ws[f"A{sig_r}"] = f"OBSERVACIONES: {bh.get('observations') or 'Sin observaciones adicionales.'}"
    ws[f"A{sig_r}"].font = Font(size=8.5, italic=True)
    sig_r += 2

    sig_blocks = [
        (1, 3, "OPERADOR", cfg.get("operator_name") or bh.get("operator", ""), cfg.get("sig_operator_b64")),
        (4, 6, "DIGITALIZÓ / INSPECTOR", cfg.get("digitizer_name") or cfg.get("inspector_name", ""), None),
        (7, 10, "REVISÓ", cfg.get("reviewer_name") or project.get("responsible", ""), cfg.get("sig_reviewer_b64")),
        (11, 14, "APROBÓ", cfg.get("approver_name") or project.get("responsible", ""), cfg.get("sig_approver_b64")),
    ]
    for c1, c2, lbl, name, sig_b64 in sig_blocks:
        ws.merge_cells(start_row=sig_r, start_column=c1, end_row=sig_r, end_column=c2)
        ws.merge_cells(start_row=sig_r + 1, start_column=c1, end_row=sig_r + 3, end_column=c2)
        ws.merge_cells(start_row=sig_r + 4, start_column=c1, end_row=sig_r + 4, end_column=c2)
        ws.cell(row=sig_r, column=c1, value=lbl).font = Font(bold=True, size=8.5)
        ws.cell(row=sig_r, column=c1).fill = sub_fill
        ws.cell(row=sig_r, column=c1).alignment = Alignment(horizontal="center", vertical="center")
        ws.cell(row=sig_r + 4, column=c1, value=name or "-").alignment = Alignment(horizontal="center", vertical="center")
        _embed_img(ws, sig_b64, f"{get_column_letter(c1)}{sig_r + 1}", 120, 44)
        for rr in range(sig_r, sig_r + 5):
            for cc in range(c1, c2 + 1):
                ws.cell(row=rr, column=cc).border = bdr

    # Anchos de columna y configuración de impresión
    col_widths = {1: 10, 2: 10, 3: 9, 4: 9, 5: 10, 6: 10, 7: 10, 8: 11, 9: 9, 10: 10, 11: 10, 12: 10, 13: 10, 14: 18}
    for ci, wv in col_widths.items():
        ws.column_dimensions[get_column_letter(ci)].width = wv

    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE if template in ("gint_tabloid", "gint_piezo") else ws.ORIENTATION_PORTRAIT
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID if template in ("gint_tabloid", "gint_piezo") else ws.PAPERSIZE_LETTER
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0


def export_borehole_template_xlsx(
    project: dict[str, Any],
    analyses: dict[str, dict[str, Any]],
    template: str | None = None,
    borehole_id: int | None = None,
) -> bytes:
    """Genera libro Excel con registros formateados por plantilla + hojas analíticas de campaña."""
    cfg = project.get("report_config") or {}
    style = (template or cfg.get("template_style") or "gint_tabloid").strip().lower()
    base_bytes = export_campaign_xlsx(project, analyses)
    wb = openpyxl.load_workbook(io.BytesIO(base_bytes))

    bhs = project.get("boreholes") or []
    if borehole_id is not None:
        bhs = [b for b in bhs if b.get("id") == borehole_id] or bhs

    used_names = set(wb.sheetnames)
    created_sheets = []
    for bh in bhs:
        sname = _safe_sheet_name(f"Log_{bh.get('name', 'P01')}", used_names)
        _build_borehole_sheet(wb, sname, project, bh, analyses.get(str(bh.get("id")), {}), style)
        created_sheets.append(sname)

    # Mover los registros imprimibles al inicio del libro
    if created_sheets:
        rest = [s for s in wb.sheetnames if s not in created_sheets]
        wb._sheets = [wb[s] for s in created_sheets] + [wb[s] for s in rest]

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
