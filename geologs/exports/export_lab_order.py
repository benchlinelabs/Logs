"""Exportación de Órdenes de Ensayo de Laboratorio (Suelos y Pavimentos) a PDF, Excel (.xlsx) y puente .georder."""

from __future__ import annotations

import base64
import io
import json
from typing import Any

import openpyxl
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from fpdf import FPDF, XPos, YPos
from PIL import Image

# Catálogo oficial de ensayos actualizado a INVIAS 2022 y ASTM vigentes
LAB_TEST_CATALOG: dict[str, list[dict[str, str]]] = {
    "suelos": [
        {"key": "w_nat", "short": "Hum. Nat.", "std": "INV E-122-22", "astm": "ASTM D2216-19", "name": "Contenido de Humedad Natural"},
        {"key": "gran_lav", "short": "Granulom. #200", "std": "INV E-123/214-22", "astm": "ASTM D6913-17", "name": "Granulometría por Tamizado y Lavado #200"},
        {"key": "atterberg", "short": "Límites LL/LP", "std": "INV E-125/126-22", "astm": "ASTM D4318-17e1", "name": "Límites de Atterberg (LL, LP, IP)"},
        {"key": "peso_unit", "short": "Peso Unit.", "std": "INV E-733-22", "astm": "ASTM D7263-21", "name": "Densidad / Peso Unitario"},
        {"key": "gs", "short": "Grav. Esp. Gs", "std": "INV E-128-22", "astm": "ASTM D854-23", "name": "Gravedad Específica de Sólidos"},
        {"key": "mat_org", "short": "Mat. Org.", "std": "INV E-121-22", "astm": "ASTM D2974-20", "name": "Contenido de Materia Orgánica"},
        {"key": "qu", "short": "Comp. Inconf.", "std": "INV E-152-22", "astm": "ASTM D2166-16", "name": "Compresión Inconfinada (qu)"},
        {"key": "corte_dir", "short": "Corte Directo", "std": "INV E-154-22", "astm": "ASTM D3080-11", "name": "Corte Directo CD/CU"},
        {"key": "triaxial", "short": "Triaxial CU/CD", "std": "INV E-153-22", "astm": "ASTM D4767-20", "name": "Compresión Triaxial CU / CD"},
        {"key": "consolidacion", "short": "Consolid. 1D", "std": "INV E-151-22", "astm": "ASTM D2435-20", "name": "Consolidación Unidimensional 1D"},
        {"key": "expansion", "short": "Expansión", "std": "INV E-132-22", "astm": "ASTM D4546-21", "name": "Potencial de Expansión Libre"},
    ],
    "pavimentos": [
        {"key": "w_nat", "short": "Hum. Nat.", "std": "INV E-122-22", "astm": "ASTM D2216-19", "name": "Contenido de Humedad Natural"},
        {"key": "gran_lav", "short": "Granulom. #200", "std": "INV E-123/214-22", "astm": "ASTM D6913-17", "name": "Granulometría con Lavado #200"},
        {"key": "atterberg", "short": "Límites LL/LP", "std": "INV E-125/126-22", "astm": "ASTM D4318-17e1", "name": "Límites de Consistencia (LL, LP, IP)"},
        {"key": "proctor_est", "short": "Proctor Est.", "std": "INV E-141-22", "astm": "ASTM D698-12(21)", "name": "Compactación Proctor Estándar"},
        {"key": "proctor_mod", "short": "Proctor Mod.", "std": "INV E-142-22", "astm": "ASTM D1557-12(21)", "name": "Compactación Proctor Modificado"},
        {"key": "cbr", "short": "CBR Lab.", "std": "INV E-148-22", "astm": "ASTM D1883-21", "name": "Relación de Soporte CBR (Inmersión 96 h)"},
        {"key": "eq_arena", "short": "Eq. Arena", "std": "INV E-133-22", "astm": "ASTM D2419-22", "name": "Equivalente de Arena"},
        {"key": "desgaste_la", "short": "Desg. Ángeles", "std": "INV E-218-22", "astm": "ASTM C131-20", "name": "Desgaste Máquina de Los Ángeles"},
        {"key": "caras_frac", "short": "Caras Frac.", "std": "INV E-227-22", "astm": "ASTM D5821-13(17)", "name": "Porcentaje de Caras Fracturadas"},
        {"key": "alarg_aplan", "short": "Alarg./Aplan.", "std": "INV E-230-22", "astm": "ASTM D4791-19", "name": "Índices de Alargamiento y Aplanamiento"},
        {"key": "gs", "short": "Grav. Esp. Gs", "std": "INV E-128-22", "astm": "ASTM D854-23", "name": "Gravedad Específica y Absorción"},
    ],
}

SAMPLE_TYPE_LEGEND = "Tipo de Muestra: B = Bolsa  |  SS = Cuchara Partida SPT  |  SH = Tubo Shelby (Inalterada)  |  L = Lona / Saco  |  BL = Bloque Tallado  |  N = Núcleo de Roca"


def _pdf_safe(txt: Any) -> str:
    if txt is None:
        return ""
    s = str(txt)
    for k, v in {
        "–": "-", "—": "-", "’": "'", "‘": "'", "“": '"', "”": '"',
        "•": "*", "≥": ">=", "≤": "<=", "°": " deg", "±": "+/-",
    }.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


def decode_data_uri_image(uri: str | None) -> tuple[bytes, int, int] | None:
    """Decodifica un data URI base64 (o PNG/JPG puro en base64) y devuelve bytes PNG validados + (w, h)."""
    if not uri or not isinstance(uri, str):
        return None
    raw_b64 = uri.split(",", 1)[1] if "," in uri else uri.strip()
    if len(raw_b64) < 32:
        return None
    try:
        raw = base64.b64decode(raw_b64)
        with Image.open(io.BytesIO(raw)) as im:
            im = im.convert("RGBA")
            # Componer sobre fondo blanco para evitar transparencias negras en PDF/Excel
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[3])
            out = io.BytesIO()
            bg.save(out, format="PNG")
            return out.getvalue(), bg.width, bg.height
    except Exception:
        return None


def _place_pdf_image_fit(pdf: FPDF, uri: str | None, x: float, y: float, max_w: float, max_h: float) -> bool:
    dec = decode_data_uri_image(uri)
    if not dec:
        return False
    img_bytes, w, h = dec
    ratio = min(max_w / max(w, 1), max_h / max(h, 1))
    dw = w * ratio
    dh = h * ratio
    dx = x + (max_w - dw) * 0.5
    dy = y + (max_h - dh) * 0.5
    pdf.image(io.BytesIO(img_bytes), x=dx, y=dy, w=dw, h=dh)
    return True


def build_default_order_items_from_project(project: dict[str, Any], order_type: str = "suelos") -> list[dict[str, Any]]:
    """Construye automáticamente filas de orden de ensayo desde los sondeos y muestras del proyecto."""
    items: list[dict[str, Any]] = []
    for bh in project.get("boreholes") or []:
        bname = bh.get("name", "P-01")
        strata = bh.get("strata") or []

        def _uscs_at(z: float) -> tuple[str, str]:
            for st in strata:
                if float(st.get("depth_from_m", 0)) <= z <= float(st.get("depth_to_m", 999)):
                    return str(st.get("uscs", "")), str(st.get("description", ""))
            return "", ""

        samples = bh.get("samples") or []
        if samples:
            for smp in samples:
                z0 = float(smp.get("depth_from_m", 0.0))
                z1 = float(smp.get("depth_to_m", z0 + 0.45))
                stype_raw = str(smp.get("type", "SS")).lower()
                if "shelby" in stype_raw or "inalter" in stype_raw:
                    stype = "SH"
                elif "núcleo" in stype_raw or "nucleo" in stype_raw or "roca" in stype_raw:
                    stype = "N"
                elif "bolsa" in stype_raw:
                    stype = "B"
                elif "bloque" in stype_raw:
                    stype = "BL"
                else:
                    stype = "SS"
                uscs, desc = _uscs_at(0.5 * (z0 + z1))
                tests = {"w_nat": True, "gran_lav": True, "atterberg": uscs in ("CL", "CH", "ML", "MH", "SC", "GC", "")}
                if stype == "SH" and order_type == "suelos":
                    tests.update({"peso_unit": True, "qu": True, "consolidacion": True})
                if order_type == "pavimentos":
                    tests.update({"proctor_mod": True, "cbr": True})
                items.append({
                    "borehole": bname,
                    "sample_code": smp.get("code") or f"M-{len(items)+1:02d}",
                    "sample_type": stype,
                    "depth_from_m": round(z0, 2),
                    "depth_to_m": round(z1, 2),
                    "uscs": uscs,
                    "description": desc[:60],
                    "tests": tests,
                })
        else:
            for idx, spt in enumerate((bh.get("spt_tests") or [])[:3]):
                z0 = float(spt.get("depth_m", 1.5))
                uscs, desc = _uscs_at(z0)
                tests = {"w_nat": True, "gran_lav": True, "atterberg": True}
                if order_type == "pavimentos":
                    tests["proctor_mod"] = True
                    tests["cbr"] = True
                items.append({
                    "borehole": bname,
                    "sample_code": spt.get("sample_code") or f"M-{idx+1:02d}",
                    "sample_type": "SS",
                    "depth_from_m": round(z0, 2),
                    "depth_to_m": round(z0 + 0.45, 2),
                    "uscs": uscs,
                    "description": desc[:60],
                    "tests": tests,
                })
    return items


def export_lab_order_pdf(project: dict[str, Any], order: dict[str, Any]) -> bytes:
    """Genera PDF corporativo en Carta Apaisada (279.4 x 215.9 mm) de Orden de Ensayos de Laboratorio."""
    cfg = project.get("report_config") or {}
    otype = order.get("order_type", "suelos")
    if otype not in LAB_TEST_CATALOG:
        otype = "suelos"
    cols_def = LAB_TEST_CATALOG[otype]
    items = order.get("items") or []

    pdf = FPDF(orientation="L", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    # Marco exterior técnico
    m = 9.0
    pw = 279.4 - 2 * m  # 261.4 mm
    pdf.set_draw_color(30, 41, 59)
    pdf.set_line_width(0.35)
    pdf.rect(m, m, pw, 215.9 - 2 * m)

    # Encabezado corporativo (3 columnas: Logo Consultor | Título | Control/Logo Cliente)
    y = m
    h_hdr = 22.0
    w_logo_l = 44.0
    w_ctrl = 58.0
    w_mid = pw - w_logo_l - w_ctrl

    pdf.rect(m, y, w_logo_l, h_hdr)
    if not _place_pdf_image_fit(pdf, cfg.get("logo_company_b64"), m + 2, y + 2, w_logo_l - 4, h_hdr - 4):
        pdf.set_xy(m + 2, y + 5)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.set_text_color(20, 83, 136)
        pdf.multi_cell(w_logo_l - 4, 4, _pdf_safe(project.get("company_name", "BENCHLINE GEOTECNIA")), align="C")

    pdf.rect(m + w_logo_l, y, w_mid, h_hdr)
    pdf.set_xy(m + w_logo_l, y + 3)
    pdf.set_text_color(17, 24, 39)
    pdf.set_font("Helvetica", "B", 11)
    title_kind = "SUELOS Y GEOTECNIA" if otype == "suelos" else "PAVIMENTOS Y MATERIALES GRANULARES"
    pdf.cell(w_mid, 6, _pdf_safe(f"ORDEN DE ENSAYOS DE LABORATORIO - {title_kind}"), align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
    pdf.set_x(m + w_logo_l)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(w_mid, 4.5, _pdf_safe(f"{project.get('company_name', '')}  |  {cfg.get('company_subtitle', '')}"), align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
    pdf.set_x(m + w_logo_l)
    pdf.set_font("Helvetica", "I", 7.2)
    pdf.cell(w_mid, 4.5, "Normativa de referencia: INVIAS 2022 (INV E-22) y ASTM Vigentes", align="C")

    x_c = m + w_logo_l + w_mid
    pdf.rect(x_c, y, w_ctrl, h_hdr)
    has_cli_logo = _place_pdf_image_fit(pdf, cfg.get("logo_client_b64"), x_c + 2, y + 1.5, w_ctrl - 4, 9.5)
    meta_y = y + (11.5 if has_cli_logo else 2.5)
    pdf.set_text_color(17, 24, 39)
    pdf.set_font("Helvetica", "B", 7.5)
    pdf.set_xy(x_c + 2, meta_y)
    pdf.cell(w_ctrl - 4, 4, _pdf_safe(f"ORDEN No.: {order.get('order_number', 'OE-001')}"), new_x=XPos.LEFT, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 7.2)
    pdf.set_x(x_c + 2)
    pdf.cell(w_ctrl - 4, 3.8, _pdf_safe(f"Fecha: {order.get('order_date', '')}  |  {cfg.get('revision', 'Rev. 0')}"), new_x=XPos.LEFT, new_y=YPos.NEXT)
    if not has_cli_logo:
        pdf.set_x(x_c + 2)
        pdf.cell(w_ctrl - 4, 3.8, _pdf_safe(f"Codigo: {cfg.get('project_code', '')}"), new_x=XPos.LEFT, new_y=YPos.NEXT)

    # Bloque de datos del proyecto y solicitud
    y += h_hdr
    pdf.set_fill_color(241, 245, 249)
    pdf.set_font("Helvetica", "B", 7.3)
    rows_meta = [
        ("PROYECTO:", project.get("name", ""), "CLIENTE / ENTIDAD:", project.get("client", "")),
        ("CONTRATO / REF.:", order.get("contract_ref") or cfg.get("contract_ref") or cfg.get("project_code", ""), "UBICACION:", project.get("location", "")),
        ("SOLICITANTE:", order.get("requester") or project.get("responsible", ""), "LABORATORIO:", order.get("lab_name", "")),
        ("ASIGNADO A:", order.get("assigned_to", ""), "ENTREGA ESTIMADA:", f"Asig: {order.get('date_assigned', '-')}  |  Entr: {order.get('date_delivery', '-')}"),
    ]
    for l1, v1, l2, v2 in rows_meta:
        pdf.set_xy(m, y)
        pdf.set_font("Helvetica", "B", 7.2)
        pdf.cell(30, 5.2, _pdf_safe(l1), border=1, fill=True)
        pdf.set_font("Helvetica", "", 7.4)
        pdf.cell(105, 5.2, _pdf_safe(str(v1)[:68]), border=1)
        pdf.set_font("Helvetica", "B", 7.2)
        pdf.cell(31, 5.2, _pdf_safe(l2), border=1, fill=True)
        pdf.set_font("Helvetica", "", 7.4)
        pdf.cell(pw - 166, 5.2, _pdf_safe(str(v2)[:56]), border=1)
        y += 5.2

    y += 2.5
    # Tabla matriz de ensayos
    w_bh = 18.0
    w_smp = 16.0
    w_tp = 11.0
    w_z0 = 13.0
    w_z1 = 13.0
    w_uscs = 12.0
    w_fixed = w_bh + w_smp + w_tp + w_z0 + w_z1 + w_uscs  # 83 mm
    w_test = (pw - w_fixed) / len(cols_def)

    # Encabezado de matriz
    h_th = 16.0
    pdf.set_fill_color(20, 52, 82)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 6.8)
    fixed_hdrs = [
        ("Sondeo /\nApique", w_bh),
        ("Muestra\nNo.", w_smp),
        ("Tipo", w_tp),
        ("Prof. De\n(m)", w_z0),
        ("Prof. A\n(m)", w_z1),
        ("SUCS", w_uscs),
    ]
    cx = m
    for txt, wc in fixed_hdrs:
        pdf.rect(cx, y, wc, h_th, style="FD")
        pdf.set_xy(cx, y + 3.5)
        pdf.multi_cell(wc, 3.6, _pdf_safe(txt), align="C")
        cx += wc

    for col in cols_def:
        pdf.rect(cx, y, w_test, h_th, style="FD")
        pdf.set_xy(cx + 0.3, y + 2.0)
        pdf.set_font("Helvetica", "B", 6.1)
        pdf.multi_cell(w_test - 0.6, 3.2, _pdf_safe(col["short"]), align="C")
        pdf.set_xy(cx + 0.3, y + 10.0)
        pdf.set_font("Helvetica", "", 5.4)
        pdf.multi_cell(w_test - 0.6, 2.8, _pdf_safe(col["std"]), align="C")
        cx += w_test

    y += h_th
    pdf.set_text_color(17, 24, 39)
    max_rows = min(max(len(items), 10), 16)
    row_h = 5.6
    totals = {c["key"]: 0 for c in cols_def}

    for i in range(max_rows):
        item = items[i] if i < len(items) else None
        fill_row = i % 2 == 1
        pdf.set_fill_color(248, 250, 252) if fill_row else pdf.set_fill_color(255, 255, 255)
        cx = m
        if item:
            vals = [
                (item.get("borehole", ""), w_bh, "C"),
                (item.get("sample_code", ""), w_smp, "C"),
                (item.get("sample_type", "SS"), w_tp, "C"),
                (f"{float(item.get('depth_from_m', 0)):.2f}", w_z0, "R"),
                (f"{float(item.get('depth_to_m', 0)):.2f}", w_z1, "R"),
                (item.get("uscs", ""), w_uscs, "C"),
            ]
        else:
            vals = [("", w_bh, "C"), ("", w_smp, "C"), ("", w_tp, "C"), ("", w_z0, "R"), ("", w_z1, "R"), ("", w_uscs, "C")]

        pdf.set_font("Helvetica", "", 7.2)
        for v, wc, al in vals:
            pdf.set_xy(cx, y)
            pdf.cell(wc, row_h, _pdf_safe(v), border=1, align=al, fill=fill_row)
            cx += wc

        tests_map = (item.get("tests") or {}) if item else {}
        for col in cols_def:
            checked = bool(tests_map.get(col["key"]))
            if checked:
                totals[col["key"]] += 1
            pdf.set_xy(cx, y)
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.set_text_color(13, 79, 67) if checked else pdf.set_text_color(148, 163, 184)
            pdf.cell(w_test, row_h, "X" if checked else "", border=1, align="C", fill=fill_row)
            cx += w_test
        pdf.set_text_color(17, 24, 39)
        y += row_h

    # Fila TOTALES
    pdf.set_fill_color(226, 232, 240)
    pdf.set_font("Helvetica", "B", 7.4)
    pdf.set_xy(m, y)
    grand_total = sum(totals.values())
    pdf.cell(w_fixed, 6.0, _pdf_safe(f"TOTAL ENSAYOS SOLICITADOS ({len(items)} muestras  |  {grand_total} ensayos)"), border=1, align="R", fill=True)
    cx = m + w_fixed
    for col in cols_def:
        pdf.set_xy(cx, y)
        pdf.cell(w_test, 6.0, str(totals[col["key"]]), border=1, align="C", fill=True)
        cx += w_test
    y += 7.0

    # Convenciones de tipo de muestra
    pdf.set_xy(m + 1, y)
    pdf.set_font("Helvetica", "I", 6.8)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(pw - 2, 4.0, _pdf_safe(SAMPLE_TYPE_LEGEND), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    y += 4.8

    # Notas y Firmas en la franja inferior fija
    y_bot = 215.9 - m - 25.0
    notes_y = max(y, y_bot - 14.0)
    pdf.set_xy(m, notes_y)
    pdf.set_text_color(17, 24, 39)
    pdf.set_font("Helvetica", "B", 7.2)
    pdf.cell(pw, 4.0, "OBSERVACIONES Y CONDICIONES DE ENSAYO:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(m)
    pdf.set_font("Helvetica", "", 6.9)
    pdf.multi_cell(pw, 3.4, _pdf_safe(order.get("notes") or ""))

    # Firmas (3 columnas: Ordenó / Revisó / Recibió Laboratorio)
    sig_y = 215.9 - m - 21.0
    sig_w = pw / 3.0
    roles = [
        ("ORDENADO POR / SOLICITANTE", order.get("requester") or cfg.get("inspector_name") or project.get("responsible", ""), cfg.get("sig_operator_b64")),
        ("REVISADO / GEOTECNIA", cfg.get("reviewer_name") or cfg.get("approver_name", ""), cfg.get("sig_reviewer_b64")),
        ("RECIBIDO LABORATORIO / FECHA", order.get("assigned_to") or order.get("lab_name", ""), cfg.get("sig_approver_b64")),
    ]
    for idx, (lbl, name, sig_b64) in enumerate(roles):
        sx = m + idx * sig_w
        pdf.rect(sx, sig_y, sig_w, 21.0)
        pdf.set_fill_color(241, 245, 249)
        pdf.set_xy(sx, sig_y)
        pdf.set_font("Helvetica", "B", 6.8)
        pdf.cell(sig_w, 4.2, _pdf_safe(lbl), border=1, align="C", fill=True)
        _place_pdf_image_fit(pdf, sig_b64, sx + 12, sig_y + 4.8, sig_w - 24, 10.2)
        pdf.set_xy(sx + 2, sig_y + 16.0)
        pdf.set_font("Helvetica", "", 7.0)
        pdf.cell(sig_w - 4, 4.0, _pdf_safe(name[:46]), align="C")

    return bytes(pdf.output())


def export_lab_order_xlsx(project: dict[str, Any], order: dict[str, Any]) -> bytes:
    """Genera libro Excel corporativo de Orden de Ensayos con logos, fórmulas vivas de conteo y formato de impresión."""
    cfg = project.get("report_config") or {}
    otype = order.get("order_type", "suelos")
    if otype not in LAB_TEST_CATALOG:
        otype = "suelos"
    cols_def = LAB_TEST_CATALOG[otype]
    items = order.get("items") or []

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Orden_de_Ensayos"
    ws.views.sheetView[0].showGridLines = True

    thin = Side(style="thin", color="475569")
    med = Side(style="medium", color="1E293B")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr_fill = PatternFill("solid", fgColor="143452")
    sub_fill = PatternFill("solid", fgColor="E2E8F0")
    zebra_fill = PatternFill("solid", fgColor="F8FAFC")
    ok_fill = PatternFill("solid", fgColor="DCFCE7")

    total_cols = 6 + len(cols_def)  # A..F fixed + tests
    last_col_ltr = get_column_letter(total_cols)

    # Encabezado filas 1-3
    ws.merge_cells("A1:C3")
    ws.merge_cells(f"D1:{get_column_letter(total_cols - 3)}2")
    ws.merge_cells(f"D3:{get_column_letter(total_cols - 3)}3")
    ws.merge_cells(f"{get_column_letter(total_cols - 2)}1:{last_col_ltr}1")
    ws.merge_cells(f"{get_column_letter(total_cols - 2)}2:{last_col_ltr}2")
    ws.merge_cells(f"{get_column_letter(total_cols - 2)}3:{last_col_ltr}3")

    title_kind = "SUELOS Y GEOTECNIA" if otype == "suelos" else "PAVIMENTOS Y MATERIALES"
    ws["A1"] = project.get("company_name", "BENCHLINE")
    ws["A1"].font = Font(name="Calibri", size=10, bold=True, color="143452")
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    ws["D1"] = f"ORDEN DE ENSAYOS DE LABORATORIO — {title_kind}"
    ws["D1"].font = Font(name="Calibri", size=13, bold=True, color="143452")
    ws["D1"].alignment = Alignment(horizontal="center", vertical="center")
    ws["D3"] = "Normativa vigente: Especificaciones INVIAS 2022 (INV E-22) y normas ASTM actualizadas"
    ws["D3"].font = Font(name="Calibri", size=9, italic=True, color="475569")
    ws["D3"].alignment = Alignment(horizontal="center", vertical="center")

    c_ctrl = get_column_letter(total_cols - 2)
    ws[f"{c_ctrl}1"] = f"ORDEN No.: {order.get('order_number', 'OE-001')}"
    ws[f"{c_ctrl}2"] = f"FECHA: {order.get('order_date', '')}"
    ws[f"{c_ctrl}3"] = f"CÓDIGO: {cfg.get('project_code', '')} | {cfg.get('revision', 'Rev. 0')}"
    for r_i in (1, 2, 3):
        ws[f"{c_ctrl}{r_i}"].font = Font(name="Calibri", size=9, bold=(r_i == 1))
        ws[f"{c_ctrl}{r_i}"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 20
    ws.row_dimensions[2].height = 20
    ws.row_dimensions[3].height = 18

    # Logos si existen
    dec_co = decode_data_uri_image(cfg.get("logo_company_b64"))
    if dec_co:
        im = XLImage(io.BytesIO(dec_co[0]))
        ratio = min(135 / max(dec_co[1], 1), 54 / max(dec_co[2], 1))
        im.width, im.height = dec_co[1] * ratio, dec_co[2] * ratio
        ws["A1"] = ""
        ws.add_image(im, "A1")

    # Metadatos filas 5-8
    meta_rows = [
        (5, "PROYECTO:", project.get("name", ""), "CLIENTE:", project.get("client", "")),
        (6, "CONTRATO / REF.:", order.get("contract_ref") or cfg.get("contract_ref", ""), "UBICACIÓN:", project.get("location", "")),
        (7, "SOLICITANTE:", order.get("requester") or project.get("responsible", ""), "LABORATORIO:", order.get("lab_name", "")),
        (8, "ASIGNADO A:", order.get("assigned_to", ""), "FECHA ENTREGA:", order.get("date_delivery", "")),
    ]
    mid_c = 10
    for r_i, l1, v1, l2, v2 in meta_rows:
        ws.merge_cells(f"A{r_i}:B{r_i}")
        ws.merge_cells(f"C{r_i}:{get_column_letter(mid_c - 1)}{r_i}")
        ws.merge_cells(f"{get_column_letter(mid_c)}{r_i}:{get_column_letter(mid_c + 1)}{r_i}")
        ws.merge_cells(f"{get_column_letter(mid_c + 2)}{r_i}:{last_col_ltr}{r_i}")
        ws[f"A{r_i}"] = l1
        ws[f"A{r_i}"].font = Font(bold=True, size=9)
        ws[f"A{r_i}"].fill = sub_fill
        ws[f"C{r_i}"] = v1
        ws[f"C{r_i}"].font = Font(size=9.5)
        ws[f"{get_column_letter(mid_c)}{r_i}"] = l2
        ws[f"{get_column_letter(mid_c)}{r_i}"].font = Font(bold=True, size=9)
        ws[f"{get_column_letter(mid_c)}{r_i}"].fill = sub_fill
        ws[f"{get_column_letter(mid_c + 2)}{r_i}"] = v2
        ws[f"{get_column_letter(mid_c + 2)}{r_i}"].font = Font(size=9.5)
        ws.row_dimensions[r_i].height = 18

    # Encabezado de matriz (fila 10)
    hdr_row = 10
    ws.row_dimensions[hdr_row].height = 40
    fixed_titles = ["Sondeo / Apique", "Muestra No.", "Tipo", "Prof. De (m)", "Prof. A (m)", "SUCS"]
    for idx, t in enumerate(fixed_titles, start=1):
        c = ws.cell(row=hdr_row, column=idx, value=t)
        c.fill = hdr_fill
        c.font = Font(color="FFFFFF", bold=True, size=9)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = bdr
    for idx, col in enumerate(cols_def, start=7):
        c = ws.cell(row=hdr_row, column=idx, value=f"{col['short']}\n({col['std']})")
        c.fill = hdr_fill
        c.font = Font(color="FFFFFF", bold=True, size=8.5)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = bdr

    # Filas de muestras
    start_row = 11
    n_rows = max(len(items), 10)
    for i in range(n_rows):
        r = start_row + i
        ws.row_dimensions[r].height = 19
        item = items[i] if i < len(items) else None
        is_zebra = i % 2 == 1
        vals = [
            item.get("borehole", "") if item else "",
            item.get("sample_code", "") if item else "",
            item.get("sample_type", "SS") if item else "",
            float(item.get("depth_from_m", 0)) if item else None,
            float(item.get("depth_to_m", 0)) if item else None,
            item.get("uscs", "") if item else "",
        ]
        for ci, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=ci, value=val)
            cell.font = Font(size=9.5, bold=(ci <= 2))
            cell.alignment = Alignment(horizontal="right" if ci in (4, 5) else "center", vertical="center")
            if ci in (4, 5) and val is not None:
                cell.number_format = "0.00"
            if is_zebra:
                cell.fill = zebra_fill
            cell.border = bdr

        tmap = (item.get("tests") or {}) if item else {}
        for ci, col in enumerate(cols_def, start=7):
            checked = bool(tmap.get(col["key"]))
            cell = ws.cell(row=r, column=ci, value="X" if checked else "")
            cell.font = Font(size=10, bold=True, color="0D4F43")
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.fill = ok_fill if checked else (zebra_fill if is_zebra else PatternFill(fill_type=None))
            cell.border = bdr

    # Fila de totales con fórmulas vivas COUNTIF
    tot_row = start_row + n_rows
    ws.row_dimensions[tot_row].height = 22
    ws.merge_cells(f"A{tot_row}:E{tot_row}")
    ws[f"A{tot_row}"] = "TOTAL ENSAYOS SOLICITADOS POR PROCEDIMIENTO"
    ws[f"A{tot_row}"].font = Font(bold=True, size=9.5, color="143452")
    ws[f"A{tot_row}"].alignment = Alignment(horizontal="right", vertical="center")
    ws[f"F{tot_row}"] = f"=SUM(G{tot_row}:{last_col_ltr}{tot_row})"
    ws[f"F{tot_row}"].font = Font(bold=True, size=10, color="0D4F43")
    ws[f"F{tot_row}"].alignment = Alignment(horizontal="center", vertical="center")
    for ci in range(1, 7):
        ws.cell(row=tot_row, column=ci).fill = sub_fill
        ws.cell(row=tot_row, column=ci).border = bdr

    for ci in range(7, total_cols + 1):
        cl = get_column_letter(ci)
        cell = ws.cell(row=tot_row, column=ci, value=f'=COUNTIF({cl}{start_row}:{cl}{tot_row - 1},"X")')
        cell.font = Font(bold=True, size=10, color="143452")
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.fill = sub_fill
        cell.border = bdr

    # Leyenda y Observaciones
    leg_row = tot_row + 2
    ws.merge_cells(f"A{leg_row}:{last_col_ltr}{leg_row}")
    ws[f"A{leg_row}"] = SAMPLE_TYPE_LEGEND
    ws[f"A{leg_row}"].font = Font(size=8.5, italic=True, color="475569")

    obs_row = leg_row + 1
    ws.merge_cells(f"A{obs_row}:{last_col_ltr}{obs_row + 2}")
    ws[f"A{obs_row}"] = f"OBSERVACIONES:\n{order.get('notes', '')}"
    ws[f"A{obs_row}"].font = Font(size=8.5)
    ws[f"A{obs_row}"].alignment = Alignment(vertical="top", wrap_text=True)

    # Firmas
    sig_row = obs_row + 4
    span = total_cols // 3
    sig_blocks = [
        (1, span, "ORDENADO POR / SOLICITANTE", order.get("requester") or project.get("responsible", "")),
        (span + 1, span * 2, "REVISADO / GEOTECNIA", cfg.get("reviewer_name") or cfg.get("approver_name", "")),
        (span * 2 + 1, total_cols, "RECIBIDO LABORATORIO", order.get("assigned_to") or order.get("lab_name", "")),
    ]
    for c1, c2, lbl, name in sig_blocks:
        ws.merge_cells(start_row=sig_row, start_column=c1, end_row=sig_row, end_column=c2)
        ws.merge_cells(start_row=sig_row + 1, start_column=c1, end_row=sig_row + 3, end_column=c2)
        ws.merge_cells(start_row=sig_row + 4, start_column=c1, end_row=sig_row + 4, end_column=c2)
        ws.cell(row=sig_row, column=c1, value=lbl).font = Font(bold=True, size=8.5)
        ws.cell(row=sig_row, column=c1).fill = sub_fill
        ws.cell(row=sig_row, column=c1).alignment = Alignment(horizontal="center", vertical="center")
        ws.cell(row=sig_row + 4, column=c1, value=name).alignment = Alignment(horizontal="center", vertical="center")
        for rr in range(sig_row, sig_row + 5):
            for cc in range(c1, c2 + 1):
                ws.cell(row=rr, column=cc).border = bdr

    # Aplicar bordes al encabezado y metadatos
    for rr in list(range(1, 4)) + list(range(5, 9)):
        for cc in range(1, total_cols + 1):
            ws.cell(row=rr, column=cc).border = bdr

    # Anchos de columna y configuración de página apaisada
    widths = {1: 14, 2: 12, 3: 8, 4: 11, 5: 11, 6: 8}
    for ci in range(7, total_cols + 1):
        widths[ci] = 12.5
    for ci, wv in widths.items():
        ws.column_dimensions[get_column_letter(ci)].width = wv

    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_LETTER
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_lab_order_georder_json(project: dict[str, Any], order: dict[str, Any]) -> bytes:
    """Exporta puente interoperable .georder.json para importar directamente en Benchline GeoLab."""
    cfg = project.get("report_config") or {}
    payload = {
        "format": "benchline-lab-order",
        "schema_version": "1.0",
        "project": {
            "name": project.get("name", ""),
            "client": project.get("client", ""),
            "location": project.get("location", ""),
            "project_code": cfg.get("project_code", ""),
            "company_name": project.get("company_name", ""),
            "responsible": project.get("responsible", ""),
            "logo_company_b64": cfg.get("logo_company_b64", ""),
            "logo_client_b64": cfg.get("logo_client_b64", ""),
        },
        "order": {
            "order_number": order.get("order_number", "OE-001"),
            "order_type": order.get("order_type", "suelos"),
            "order_date": order.get("order_date", ""),
            "requester": order.get("requester", ""),
            "lab_name": order.get("lab_name", ""),
            "assigned_to": order.get("assigned_to", ""),
            "date_assigned": order.get("date_assigned", ""),
            "date_delivery": order.get("date_delivery", ""),
            "contract_ref": order.get("contract_ref", ""),
            "notes": order.get("notes", ""),
            "items": order.get("items") or [],
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
