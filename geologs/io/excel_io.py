"""Importación/Exportación de libros Excel geotécnicos con fórmulas vivas y plantilla de campo."""

from __future__ import annotations

import io
from typing import Any

import openpyxl
from openpyxl.chart import ScatterChart, Reference, Series
from openpyxl.styles import Alignment, Font, PatternFill

from geologs.core.geodesy import latlon_to_planar, planar_to_latlon


def _sheet_rows(wb: openpyxl.Workbook, candidates: list[str]) -> list[dict[str, Any]]:
    names_lower = {s.lower(): s for s in wb.sheetnames}
    target = None
    for cand in candidates:
        if cand.lower() in names_lower:
            target = names_lower[cand.lower()]
            break
    if not target:
        return []
    ws = wb[target]
    rows_iter = list(ws.iter_rows(values_only=True))
    if len(rows_iter) < 2:
        return []
    headers = [str(h or "").strip().lower() for h in rows_iter[0]]
    out: list[dict[str, Any]] = []
    for row in rows_iter[1:]:
        if not any(v is not None and str(v).strip() != "" for v in row):
            continue
        out.append({headers[i]: row[i] for i in range(min(len(headers), len(row))) if headers[i]})
    return out


def import_campaign_xlsx(raw_bytes: bytes) -> dict[str, Any]:
    """Importa libro Excel geotécnico multi-hoja (compatible con formato estándar Logs o 4.x)."""
    wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True)
    info_rows = _sheet_rows(wb, ["info", "proyecto"])
    info_kv = {}
    for r in info_rows:
        k = r.get("key") or r.get("parametro") or r.get("campo")
        v = r.get("value") or r.get("valor")
        if k:
            info_kv[str(k).strip().lower()] = v
        for key_col in ("project_name", "location", "client", "projection", "crs"):
            if r.get(key_col) is not None:
                info_kv[key_col] = r[key_col]

    crs = str(info_kv.get("crs") or info_kv.get("projection") or "EPSG:9377")
    if not crs.startswith("EPSG:"):
        crs = "EPSG:9377"

    bh_rows = _sheet_rows(wb, ["boreholes", "sondeos", "localizacion_crs"])
    bh_map: dict[str, dict[str, Any]] = {}
    for r in bh_rows:
        name = str(r.get("name") or r.get("sondeo") or r.get("borehole") or f"P-{len(bh_map) + 1:02d}").strip()
        lat = float(r["latitude"]) if r.get("latitude") is not None else (float(r["lat"]) if r.get("lat") is not None else None)
        lon = float(r["longitude"]) if r.get("longitude") is not None else (float(r["lon"]) if r.get("lon") is not None else None)
        east = float(r["easting"]) if r.get("easting") is not None else (float(r["este_m"]) if r.get("este_m") is not None else None)
        north = float(r["northing"]) if r.get("northing") is not None else (float(r["norte_m"]) if r.get("norte_m") is not None else None)
        if (lat is None or lon is None) and east is not None and north is not None:
            lat, lon = planar_to_latlon(east, north, crs=crs)
        elif (east is None or north is None) and lat is not None and lon is not None:
            east, north = latlon_to_planar(lat, lon, crs=crs)

        bh_map[name] = {
            "name": name,
            "elevation_m": float(r.get("elevation") or r.get("elevation_m") or r.get("cota_m") or 2560.0),
            "depth_total_m": float(r.get("depth_total") or r.get("depth_total_m") or r.get("prof_m") or 15.0),
            "lat": lat,
            "lon": lon,
            "easting": east,
            "northing": north,
            "hammer_efficiency_pct": float(r.get("hammer_efficiency_pct") or 60.0),
            "strata": [],
            "water_levels": [],
            "spt_tests": [],
            "samples": [],
            "photos": [],
        }

    for r in _sheet_rows(wb, ["stratigraphy", "estratigrafia"]):
        bname = str(r.get("borehole") or r.get("sondeo") or "").strip()
        if bname in bh_map:
            bh_map[bname]["strata"].append(
                {
                    "depth_from_m": float(r.get("depth_from") or r.get("desde_m") or 0.0),
                    "depth_to_m": float(r.get("depth_to") or r.get("hasta_m") or 1.0),
                    "uscs": str(r.get("material") or r.get("uscs") or "CL").strip(),
                    "description": str(r.get("description") or r.get("descripcion") or "").strip(),
                }
            )

    for r in _sheet_rows(wb, ["water_tables", "niveles_freaticos"]):
        bname = str(r.get("borehole") or r.get("sondeo") or "").strip()
        if bname in bh_map and (r.get("depth") is not None or r.get("depth_m") is not None):
            bh_map[bname]["water_levels"].append(
                {
                    "depth_m": float(r.get("depth") if r.get("depth") is not None else r.get("depth_m")),
                    "note": str(r.get("note") or r.get("nota") or "Freático"),
                }
            )

    for r in _sheet_rows(wb, ["insitu_tests", "spt_tests", "spt_calculos_formulas", "ensayos"]):
        bname = str(r.get("borehole") or r.get("sondeo") or "").strip()
        if bname in bh_map and (r.get("depth") is not None or r.get("depth_m") is not None or r.get("prof_m") is not None):
            z = float(r.get("depth") if r.get("depth") is not None else (r.get("depth_m") if r.get("depth_m") is not None else r.get("prof_m")))
            bh_map[bname]["spt_tests"].append(
                {
                    "depth_m": z,
                    "n1": r.get("n1"),
                    "n2": r.get("n2"),
                    "n3": r.get("n3"),
                    "n_field": r.get("n") or r.get("n_field"),
                    "rqd_pct": float(r["rqd"]) if r.get("rqd") is not None else (float(r["rqd_pct"]) if r.get("rqd_pct") is not None else None),
                    "tcr_pct": float(r["recovery"]) if r.get("recovery") is not None else (float(r["tcr_pct"]) if r.get("tcr_pct") is not None else None),
                    "qu_kpa": float(r["cu"]) if r.get("cu") is not None else None,
                    "moisture_pct": float(r["w_pct"]) if r.get("w_pct") is not None else None,
                }
            )

    return {
        "name": str(info_kv.get("project_name") or info_kv.get("proyecto") or "Campaña Excel Importada"),
        "client": str(info_kv.get("client") or ""),
        "location": str(info_kv.get("location") or ""),
        "crs": crs,
        "boreholes": list(bh_map.values()),
    }


def export_campaign_xlsx(project: dict[str, Any], analyses: dict[str, dict[str, Any]]) -> bytes:
    """Genera libro Excel técnico formulado con 4 hojas y gráfica de SPT N60 vs Profundidad."""
    wb = openpyxl.Workbook()
    hdr_fill = PatternFill("solid", fgColor="1E3A5F")
    hdr_font = Font(color="FFFFFF", bold=True, size=10)

    def style_header(ws, row_idx: int = 1) -> None:
        for cell in ws[row_idx]:
            cell.fill = hdr_fill
            cell.font = hdr_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

    # Hoja 1: Resumen NSR-10
    ws_sum = wb.active
    ws_sum.title = "Resumen_NSR10"
    ws_sum.append(["Sondeo", "Este (m)", "Norte (m)", "Cota (m)", "Profundidad (m)", "Nivel Freático (m)", "N60 Medio", "N60 Máx", "RQD Medio (%)", "N_ponderado NSR-10", "Perfil Sísmico NSR-10"])
    style_header(ws_sum)
    bhs = project.get("boreholes") or []
    for b in bhs:
        an = analyses.get(str(b.get("id")), {})
        ws_sum.append(
            [
                b.get("name"),
                b.get("easting"),
                b.get("northing"),
                b.get("elevation_m"),
                b.get("depth_total_m"),
                an.get("water_table_m"),
                an.get("n60_mean"),
                an.get("n60_max"),
                an.get("rqd_mean"),
                an.get("nsr10_n_bar"),
                an.get("nsr10_profile"),
            ]
        )
    last_r = len(bhs) + 1
    if bhs:
        ws_sum.append(["TOTAL / PROMEDIO", "", "", f"=AVERAGE(D2:D{last_r})", f"=SUM(E2:E{last_r})", f"=AVERAGE(F2:F{last_r})", f"=AVERAGE(G2:G{last_r})", f"=MAX(H2:H{last_r})", f"=AVERAGE(I2:I{last_r})", f"=AVERAGE(J2:J{last_r})", ""])

    # Hoja 2: Estratigrafía
    ws_st = wb.create_sheet("Estratigrafia")
    ws_st.append(["Sondeo", "Desde (m)", "Hasta (m)", "Espesor (m)", "USCS / Litología", "Descripción"])
    style_header(ws_st)
    r_st = 2
    for b in bhs:
        for st in b.get("strata") or []:
            ws_st.append([b.get("name"), st.get("depth_from_m"), st.get("depth_to_m"), f"=C{r_st}-B{r_st}", st.get("uscs"), st.get("description")])
            r_st += 1

    # Hoja 3: Cálculos SPT con fórmulas vivas
    ws_spt = wb.create_sheet("SPT_Formulas")
    ws_spt.append([
        "Sondeo", "Prof (m)", "USCS", "N1", "N2", "N3",
        "N_campo", "Esf. Efec. sigma'_v (kPa)", "CN (Liao-Whitman)",
        "CE", "CB", "CS", "CR", "N60", "(N1)60", "TCR (%)", "RQD (%)", "Phi est (°)", "Cu est (kPa)"
    ])
    style_header(ws_spt)
    r_idx = 2
    for b in bhs:
        an = analyses.get(str(b.get("id")), {})
        for t in an.get("tests") or []:
            ws_spt.append([
                b.get("name"),
                t.get("depth_m"),
                t.get("uscs"),
                t.get("n1"),
                t.get("n2"),
                t.get("n3"),
                f'=IF(OR(UPPER(E{r_idx}&"")="R",UPPER(F{r_idx}&"")="R"),50,E{r_idx}+F{r_idx})',
                t.get("sigma_eff_kpa"),
                f"=MIN(1.7,SQRT(100/MAX(H{r_idx},8)))",
                t.get("ce"),
                t.get("cb"),
                t.get("cs"),
                t.get("cr"),
                f"=G{r_idx}*J{r_idx}*K{r_idx}*L{r_idx}*M{r_idx}",
                f"=N{r_idx}*I{r_idx}",
                t.get("tcr_pct"),
                t.get("rqd_pct"),
                t.get("phi_est_deg"),
                t.get("cu_est_kpa"),
            ])
            r_idx += 1

    if r_idx > 2:
        ch = ScatterChart()
        ch.title = "Perfil de Resistencia SPT (N60) vs Profundidad"
        ch.x_axis.title = "N60 [golpes/pie]"
        ch.y_axis.title = "Profundidad [m]"
        ch.y_axis.scaling.orientation = "maxMin"
        xvals = Reference(ws_spt, min_col=14, min_row=2, max_row=r_idx - 1)
        yvals = Reference(ws_spt, min_col=2, min_row=2, max_row=r_idx - 1)
        s = Series(yvals, xvals, title="N60")
        ch.series.append(s)
        ch.width = 14
        ch.height = 11
        ws_spt.add_chart(ch, "U2")

    # Autoajuste básico de anchos
    for ws in wb.worksheets:
        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col if not str(c.value or "").startswith("=")), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 3, 12), 44)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_blank_template_xlsx() -> bytes:
    """Genera una plantilla Excel multipestaña limpia lista para captura de campaña en campo."""
    wb = openpyxl.Workbook()
    ws_i = wb.active
    ws_i.title = "info"
    ws_i.append(["key", "value"])
    ws_i.append(["project_name", "Nuevo Estudio Geotécnico"])
    ws_i.append(["client", "Cliente / Entidad"])
    ws_i.append(["location", "Bogotá D.C., Colombia"])
    ws_i.append(["crs", "EPSG:9377"])

    ws_b = wb.create_sheet("boreholes")
    ws_b.append(["name", "easting", "northing", "latitude", "longitude", "elevation", "depth_total", "hammer_efficiency_pct"])
    ws_b.append(["P-01", 4880000.0, 2075000.0, "", "", 2560.0, 15.0, 60.0])

    ws_s = wb.create_sheet("stratigraphy")
    ws_s.append(["borehole", "depth_from", "depth_to", "material", "description"])
    ws_s.append(["P-01", 0.0, 2.0, "FILL", "Relleno antrópico y cobertura orgánica"])
    ws_s.append(["P-01", 2.0, 10.0, "CH", "Arcilla gris plástica blanda a media"])
    ws_s.append(["P-01", 10.0, 15.0, "SM", "Arena limosa fina compacta"])

    ws_w = wb.create_sheet("water_tables")
    ws_w.append(["borehole", "depth", "note"])
    ws_w.append(["P-01", 2.5, "Nivel freático estabilizado"])

    ws_t = wb.create_sheet("insitu_tests")
    ws_t.append(["borehole", "depth", "n1", "n2", "n3", "recovery", "rqd", "cu", "w_pct"])
    ws_t.append(["P-01", 1.5, 4, 5, 6, 85, "", 80, 28.5])
    ws_t.append(["P-01", 4.5, 3, 4, 4, 90, "", 60, 52.0])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
