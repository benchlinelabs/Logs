"""Renderizador vectorial SVG para columna estratigráfica 1D y sección geológica 2D."""

from __future__ import annotations

import html
from typing import Any

from geologs.core.lithology import LITHOLOGY_CATALOG, resolve_lithology
from geologs.engine.insitu import analyze_insitu_tests


def _svg_pattern_defs(stroke_color: str) -> str:
    defs = []
    for code, mat in LITHOLOGY_CATALOG.items():
        bg = mat["color"]
        pat = mat["pattern"]
        pid = f"pat_{code}"
        if "clay" in pat or "shale" in pat:
            inner = f'<line x1="2" y1="4" x2="10" y2="4" stroke="{stroke_color}" stroke-width="1"/><line x1="12" y1="9" x2="20" y2="9" stroke="{stroke_color}" stroke-width="1"/>'
        elif "sand" in pat or "silt" in pat:
            inner = f'<circle cx="4" cy="4" r="1.1" fill="{stroke_color}"/><circle cx="14" cy="6" r="1.1" fill="{stroke_color}"/><circle cx="9" cy="11" r="1.1" fill="{stroke_color}"/>'
        elif "gravel" in pat:
            inner = f'<ellipse cx="6" cy="5" rx="3.2" ry="2.0" fill="none" stroke="{stroke_color}" stroke-width="1"/><circle cx="15" cy="10" r="2.2" fill="none" stroke="{stroke_color}" stroke-width="1"/>'
        elif "sandstone" in pat or "limestone" in pat:
            inner = f'<line x1="0" y1="6" x2="22" y2="6" stroke="{stroke_color}" stroke-width="0.9"/><line x1="11" y1="0" x2="11" y2="6" stroke="{stroke_color}" stroke-width="0.9"/><line x1="0" y1="12" x2="22" y2="12" stroke="{stroke_color}" stroke-width="0.9"/>'
        elif "igneous" in pat:
            inner = f'<path d="M4,4 L8,4 M6,2 L6,6 M14,9 L18,9 M16,7 L16,11" stroke="{stroke_color}" stroke-width="1"/>'
        else:
            inner = f'<path d="M2,2 L8,8 M8,2 L2,8 M13,7 L19,13 M19,7 L13,13" stroke="{stroke_color}" stroke-width="0.9"/>'
        defs.append(
            f'<pattern id="{pid}" width="22" height="14" patternUnits="userSpaceOnUse">'
            f'<rect width="22" height="14" fill="{bg}" fill-opacity="0.72"/>{inner}</pattern>'
        )
    return "<defs>" + "".join(defs) + "</defs>"


def render_borehole_column_svg(
    bh: dict[str, Any],
    analysis: dict[str, Any],
    dark: bool = False,
) -> str:
    """Genera lámina SVG vectorial limpia de la columna 1D (profundidad, estratigrafía, N60, RQD)."""
    bg = "#1b1f26" if dark else "#ffffff"
    fg = "#e5e7eb" if dark else "#1e293b"
    muted = "#9ca3af" if dark else "#475569"
    grid = "#334155" if dark else "#e2e8f0"
    pat_stroke = "#1e293b"

    depth_total = max(float(bh.get("depth_total_m") or 10.0), 1.0)
    elev = float(bh.get("elevation_m") or 0.0)
    w, h = 620, 660
    top_y, bot_y = 66, h - 30
    px_per_m = (bot_y - top_y) / depth_total

    def py(z: float) -> float:
        return top_y + z * px_per_m

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:{bg};font-family:Segoe UI,Consolas,sans-serif;">',
        _svg_pattern_defs(pat_stroke),
        f'<text x="16" y="24" font-size="13" font-weight="700" fill="{fg}">Sondeo {html.escape(str(bh.get("name", "")))} · Prof: {depth_total:.1f} m · Cota: {elev:.2f} m</text>',
        f'<text x="16" y="41" font-size="10.5" fill="{muted}">Perfil NSR-10: {html.escape(str(analysis.get("nsr10_profile", "-")))} | N60 med: {analysis.get("n60_mean") or "-"} | NF: {analysis.get("water_table_m") if analysis.get("water_table_m") is not None else "No hallado"} m</text>',
        # Encabezados columnas
        f'<text x="20" y="57" font-size="9.5" font-weight="700" fill="{muted}">Prof (m)</text>',
        f'<text x="72" y="57" font-size="9.5" font-weight="700" fill="{muted}">Litología</text>',
        f'<text x="150" y="57" font-size="9.5" font-weight="700" fill="{muted}">Descripción / USCS</text>',
        f'<text x="408" y="57" font-size="9.5" font-weight="700" fill="{muted}">N60 (SPT)</text>',
        f'<text x="536" y="57" font-size="9.5" font-weight="700" fill="{muted}">RQD %</text>',
        f'<line x1="12" y1="62" x2="{w - 12}" y2="62" stroke="{fg}" stroke-width="1"/>',
    ]

    # Regla métrica
    step = 1 if depth_total <= 14 else (2 if depth_total <= 30 else 5)
    z_cur = 0.0
    while z_cur <= depth_total + 1e-4:
        yy = py(z_cur)
        parts.append(f'<line x1="56" y1="{yy:.1f}" x2="{w - 14}" y2="{yy:.1f}" stroke="{grid}" stroke-width="0.7"/>')
        parts.append(f'<text x="48" y="{yy + 3:.1f}" text-anchor="end" font-size="9.5" fill="{muted}">{z_cur:.0f}</text>')
        z_cur += step

    # Columna litológica y descripciones
    col_x, col_w = 64, 72
    for st in sorted(bh.get("strata") or [], key=lambda r: float(r.get("depth_from_m", 0))):
        d0 = float(st.get("depth_from_m", 0))
        d1 = min(float(st.get("depth_to_m", 0)), depth_total)
        y0, y1 = py(d0), py(d1)
        if y1 <= y0:
            continue
        mat = resolve_lithology(st.get("uscs"))
        parts.append(
            f'<rect x="{col_x}" y="{y0:.1f}" width="{col_w}" height="{y1 - y0:.1f}" '
            f'fill="url(#pat_{mat["code"]})" stroke="{fg}" stroke-width="0.9"/>'
        )
        ym = 0.5 * (y0 + y1)
        desc = str(st.get("description") or mat["name"])[:38]
        parts.append(f'<text x="145" y="{ym - 2:.1f}" font-size="9.5" font-weight="700" fill="{fg}">[{mat["code"]}] {d0:.1f}–{d1:.1f} m</text>')
        parts.append(f'<text x="145" y="{ym + 10:.1f}" font-size="9" fill="{muted}">{html.escape(desc)}</text>')

    # Nivel freático
    zw = analysis.get("water_table_m")
    if zw is not None and 0 <= float(zw) <= depth_total:
        yw = py(float(zw))
        parts.append(f'<line x1="58" y1="{yw:.1f}" x2="140" y2="{yw:.1f}" stroke="#0284c7" stroke-width="1.8" stroke-dasharray="4,2"/>')
        parts.append(f'<polygon points="124,{yw - 7:.1f} 134,{yw - 7:.1f} 129,{yw:.1f}" fill="#0284c7"/>')
        parts.append(f'<text x="137" y="{yw - 2:.1f}" font-size="8.5" font-weight="700" fill="#0284c7">NF {float(zw):.2f}m</text>')

    # Gráfico de barras SPT N60 y RQD
    spt_x0 = 408
    spt_max_w = 64
    pts_n60 = []
    for t in analysis.get("tests") or []:
        yt = py(float(t["depth_m"]))
        n60 = t.get("n60")
        if n60 is not None:
            bw = min(float(n60), 85.0) / 85.0 * spt_max_w
            bar_col = "#dc2626" if t.get("refusal") else "#2563eb"
            parts.append(f'<rect x="{spt_x0}" y="{yt - 4:.1f}" width="{max(2.0, bw):.1f}" height="8" fill="{bar_col}" fill-opacity="0.78"/>')
            parts.append(f'<text x="{spt_x0 + max(2.0, bw) + 4:.1f}" y="{yt + 3:.1f}" font-size="8.5" fill="{fg}">{t["n_display"]} ({n60:.0f})</text>')
            pts_n60.append(f"{spt_x0 + bw:.1f},{yt:.1f}")
        rqd = t.get("rqd_pct")
        if rqd is not None:
            rw = min(float(rqd), 100.0) / 100.0 * 44.0
            parts.append(f'<rect x="536" y="{yt - 4:.1f}" width="{max(2.0, rw):.1f}" height="8" fill="#15803d" fill-opacity="0.8"/>')
            parts.append(f'<text x="{536 + rw + 3:.1f}" y="{yt + 3:.1f}" font-size="8.5" fill="{fg}">{rqd:.0f}%</text>')

    if len(pts_n60) >= 2:
        parts.append(f'<polyline fill="none" stroke="#1d4ed8" stroke-width="1.2" points="{" ".join(pts_n60)}"/>')

    # Marcadores de ensayos in-situ complementarios (CPTu / Veleta / DCP / Lefranc / Is50)
    insitu_rows = analysis.get("insitu_tests") or analyze_insitu_tests(bh.get("insitu_tests"))
    for isr in insitu_rows:
        yz = py(min(depth_total, float(isr.get("depth_m", 0))))
        parts.append(f'<circle cx="139" cy="{yz:.1f}" r="3.2" fill="#0d9488" stroke="#ffffff" stroke-width="0.9"/>')
        parts.append(f'<text x="398" y="{yz + 3:.1f}" text-anchor="end" font-size="8" font-weight="700" fill="#0d9488">[{html.escape(isr["short"])}] {html.escape(isr["derived_summary"][:20])}</text>')

    parts.append("</svg>")
    return "".join(parts)


def render_template_preview_svg(
    project: dict[str, Any],
    bh: dict[str, Any],
    analysis: dict[str, Any],
    template: str | None = None,
    page: int = 1,
) -> dict[str, Any]:
    """Genera una vista previa vectorial proporcional estilo Bentley gINT Output Preview
    para cualquiera de las 4 plantillas (gint_tabloid, gint_piezo, campo_vertical, apique_inv101)."""
    cfg = project.get("report_config") or {}
    style = (template or cfg.get("template_style") or "gint_tabloid").strip().lower()
    depth_tot = max(float(bh.get("depth_total_m") or 10.0), 1.0)
    elev_top = float(bh.get("elevation_m") or 0.0)
    m_per_page = max(4.0, min(25.0, float(cfg.get("meters_per_page") or 10.0)))
    is_landscape = style in ("gint_tabloid", "gint_piezo")
    n_pages = max(1, int((depth_tot - 1e-6) // m_per_page) + 1) if is_landscape else 1
    page = max(1, min(page, n_pages))

    z_top = (page - 1) * m_per_page if is_landscape else 0.0
    z_bot = min(depth_tot, page * m_per_page) if is_landscape else depth_tot
    z_span = max(0.5, (m_per_page if is_landscape else depth_tot))
    show_elev = bool(cfg.get("show_elevation_col", True))
    show_photos = bool(cfg.get("show_photos_col", True)) and style == "gint_tabloid"

    accent = "#0d4f43" if style in ("apique_inv101", "gint_piezo") else "#143452"
    w, h = (1080, 700) if is_landscape else (680, 880)
    m = 18
    uw, uh = w - 2 * m, h - 2 * m

    title_map = {
        "gint_tabloid": "PLANTILLA gINT SUELO / ROCA — TABLOIDE 17\"×11\"",
        "gint_piezo": "PLANTILLA gINT POZO / PIEZÓMETRO — TABLOIDE 17\"×11\"",
        "campo_vertical": "REGISTRO DE PERFORACIÓN DE CAMPO (CARTA INVIAS)",
        "apique_inv101": "PERFIL DE APIQUE / CALICATA — INV E-101-22 (CARTA)",
    }

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" style="background:#ffffff;font-family:Segoe UI,Helvetica,sans-serif;box-shadow:0 4px 18px rgba(15,23,42,0.14);border:1px solid #cbd5e1;">',
        _svg_pattern_defs("#1e293b"),
        f'<rect x="{m}" y="{m}" width="{uw}" height="{uh}" fill="#ffffff" stroke="#1e293b" stroke-width="1.3"/>',
    ]

    # Encabezado corporativo proporcional
    hdr_h = 84 if is_landscape else 74
    parts.append(f'<rect x="{m}" y="{m}" width="{uw}" height="{hdr_h}" fill="#f8fafc" stroke="#1e293b" stroke-width="1"/>')
    parts.append(f'<rect x="{m}" y="{m}" width="{uw}" height="7" fill="{accent}"/>')
    # Logo empresa (izquierda)
    logo_co = cfg.get("logo_company_b64") or ""
    if logo_co.startswith("data:image/"):
        parts.append(f'<image href="{html.escape(logo_co)}" x="{m + 8}" y="{m + 12}" width="92" height="54" preserveAspectRatio="xMidYMid meet"/>')
    else:
        parts.append(f'<rect x="{m + 8}" y="{m + 14}" width="88" height="48" fill="#ffffff" stroke="#cbd5e1" stroke-dasharray="3,2"/>')
        parts.append(f'<text x="{m + 52}" y="{m + 41}" text-anchor="middle" font-size="9" font-weight="700" fill="{accent}">LOGO EMPRESA</text>')

    # Título y metadatos centrales
    tx0 = m + 108
    parts.append(f'<text x="{tx0}" y="{m + 24}" font-size="{13 if is_landscape else 11.5}" font-weight="800" fill="#0f172a">{html.escape(title_map.get(style, ""))}</text>')
    parts.append(f'<text x="{tx0}" y="{m + 40}" font-size="10" fill="#334155"><tspan font-weight="700">Proyecto:</tspan> {html.escape(str(project.get("name", ""))[:58])}  |  <tspan font-weight="700">Cliente:</tspan> {html.escape(str(project.get("client", ""))[:34])}</text>')
    parts.append(f'<text x="{tx0}" y="{m + 55}" font-size="9.5" fill="#475569"><tspan font-weight="700">Empresa:</tspan> {html.escape(str(project.get("company_name", ""))[:36])}  |  <tspan font-weight="700">Operador:</tspan> {html.escape(str(cfg.get("operator_name") or bh.get("operator") or "-")[:24])}  |  <tspan font-weight="700">Equipo:</tspan> {html.escape(str(cfg.get("rig_equipment") or bh.get("drilling_method") or "-")[:28])}</text>')
    zw = analysis.get("water_table_m")
    zw_s = f"{float(zw):.2f} m" if zw is not None else "No hallado"
    parts.append(f'<text x="{tx0}" y="{m + 70}" font-size="9.2" fill="#475569">CRS: {html.escape(str(project.get("crs", "EPSG:9377")))} · Cota: {elev_top:.2f} m · Prof: {depth_tot:.1f} m · N.F.: {zw_s} · NSR-10: {html.escape(str(analysis.get("nsr10_profile", "-")))}</text>')

    # Caja derecha Sondeo + Hoja + Logo Cliente
    bx_r = m + uw - 186
    parts.append(f'<rect x="{bx_r}" y="{m + 7}" width="186" height="{hdr_h - 7}" fill="#ffffff" stroke="#1e293b" stroke-width="0.9"/>')
    parts.append(f'<rect x="{bx_r}" y="{m + 7}" width="118" height="22" fill="{accent}"/>')
    parts.append(f'<text x="{bx_r + 59}" y="{m + 22}" text-anchor="middle" font-size="11" font-weight="800" fill="#ffffff">{html.escape(str(bh.get("name", "P-01")))}</text>')
    parts.append(f'<rect x="{bx_r + 118}" y="{m + 7}" width="68" height="22" fill="#0d4f43"/>')
    parts.append(f'<text x="{bx_r + 152}" y="{m + 21}" text-anchor="middle" font-size="9.5" font-weight="700" fill="#ffffff">HOJA {page}/{n_pages}</text>')
    logo_cl = cfg.get("logo_client_b64") or ""
    if logo_cl.startswith("data:image/"):
        parts.append(f'<image href="{html.escape(logo_cl)}" x="{bx_r + 8}" y="{m + 32}" width="170" height="32" preserveAspectRatio="xMidYMid meet"/>')
    else:
        parts.append(f'<text x="{bx_r + 93}" y="{m + 47}" text-anchor="middle" font-size="9" fill="#475569">Código: {html.escape(str(cfg.get("project_code", "")))}</text>')
        parts.append(f'<text x="{bx_r + 93}" y="{m + 61}" text-anchor="middle" font-size="8.5" fill="#64748b">{html.escape(str(cfg.get("revision", "Rev. 0")))} · {m_per_page:g} m/hoja</text>')

    # Cuerpo principal de columnas
    y_th = m + hdr_h
    th_h = 26
    ft_h = 78 if is_landscape else 72
    y_body = y_th + th_h
    body_h = uh - hdr_h - th_h - ft_h

    def zy(z: float) -> float:
        return y_body + max(0.0, min(z_span, z - z_top)) / z_span * body_h

    if style == "gint_piezo":
        cols = [
            ("prof", "PROF./COTA" if show_elev else "PROF.", 58 if show_elev else 44),
            ("spt", "SPT N", 52),
            ("uscs", "SUCS", 42),
            ("lito", "LITOL.", 52),
            ("desc", "DESCRIPCIÓN ESTRATIGRÁFICA", 220 if show_elev else 234),
            ("graph", "GRÁFICO N60 / LP–w–LL", 162),
            ("lab", "LAB. / IN-SITU", 136),
            ("well", "POZO / PIEZO", 92),
            ("wdesc", "DETALLE SELLOS Y FILTRO", 148),
            ("obs", "OBS. / N.F.", 82),
        ]
    elif style == "gint_tabloid":
        dw = (224 if show_elev else 238) + (0 if show_photos else 148)
        cols = [
            ("prof", "PROF./COTA" if show_elev else "PROF.", 58 if show_elev else 44),
            ("mnum", "MUESTRA", 52),
            ("spt", "GOLPES N", 58),
            ("rqd", "RQD %", 48),
            ("uscs", "SUCS", 42),
            ("lito", "LITOL.", 52),
            ("desc", "DESCRIPCIÓN ESTRATIGRÁFICA", dw),
            ("graph", "GRÁFICO N / N60 / w%", 154),
            ("lab", "LABORATORIO / IN-SITU", 130),
        ]
        if show_photos:
            cols.append(("fotos", "FOTOS CAJAS", 148))
        cols.append(("obs", "OBS. / N.F.", 78))
    elif style == "apique_inv101":
        cols = [
            ("prof", "PROF. (m)", 48),
            ("lito", "PERFIL", 56),
            ("mnum", "MUESTRA", 64),
            ("uscs", "SUCS", 46),
            ("lab", "w% / LL-LP", 78),
            ("desc", "DESCRIPCIÓN DEL HORIZONTE (INV E-101-22)", uw - 292),
        ]
    else:  # campo_vertical
        cols = [
            ("prof", "PROF.", 44),
            ("lito", "USCS", 52),
            ("desc", "DESCRIPCIÓN ESTRATIGRÁFICA", 218),
            ("spt", "6\"/12\"/18\" · N", 86),
            ("graph", "PERFIL N60", 120),
            ("lab", "RQD / IN-SITU", uw - 520),
        ]

    # Normalizar ancho exacto a uw
    tot_cw = sum(c[2] for c in cols)
    scale_x = uw / tot_cw
    col_map: dict[str, tuple[float, float]] = {}
    cx = float(m)
    for key, label, cw in cols:
        rw = cw * scale_x
        col_map[key] = (cx, rw)
        parts.append(f'<rect x="{cx:.1f}" y="{y_th}" width="{rw:.1f}" height="{th_h}" fill="#e6edf5" stroke="#1e293b" stroke-width="0.8"/>')
        parts.append(f'<text x="{cx + rw * 0.5:.1f}" y="{y_th + 16}" text-anchor="middle" font-size="8.5" font-weight="700" fill="#0f172a">{html.escape(label)}</text>')
        parts.append(f'<rect x="{cx:.1f}" y="{y_body}" width="{rw:.1f}" height="{body_h}" fill="none" stroke="#334155" stroke-width="0.7"/>')
        cx += rw

    # Escala de profundidad y cota
    xp, wp = col_map["prof"]
    step_z = 1.0 if z_span <= 14 else 2.0
    zc = z_top
    while zc <= z_top + z_span + 1e-4:
        yy = zy(zc)
        parts.append(f'<line x1="{xp + wp - 7:.1f}" y1="{yy:.1f}" x2="{xp + wp:.1f}" y2="{yy:.1f}" stroke="#475569" stroke-width="0.8"/>')
        if zc > z_top + 0.01 and zc < z_top + z_span - 0.01:
            lbl_z = f"{zc:.1f}/{elev_top - zc:.0f}" if (show_elev and is_landscape) else f"{zc:.1f}"
            parts.append(f'<text x="{xp + wp - 9:.1f}" y="{yy + 3:.1f}" text-anchor="end" font-size="7.8" fill="#475569">{lbl_z}</text>')
        zc += step_z

    # Estratos
    xl, wl = col_map["lito"]
    xd, wd = col_map["desc"]
    xu, wu = col_map.get("uscs", (0.0, 0.0))
    for st in sorted(bh.get("strata") or [], key=lambda r: float(r.get("depth_from_m", 0))):
        d0 = float(st.get("depth_from_m", 0))
        d1 = min(float(st.get("depth_to_m", 0)), depth_tot)
        if d1 <= z_top or d0 >= z_top + z_span:
            continue
        y0, y1 = zy(max(d0, z_top)), zy(min(d1, z_top + z_span))
        sh = max(2.0, y1 - y0)
        mat = resolve_lithology(st.get("uscs"))
        parts.append(f'<rect x="{xl:.1f}" y="{y0:.1f}" width="{wl:.1f}" height="{sh:.1f}" fill="url(#pat_{mat["code"]})" stroke="#1e293b" stroke-width="0.8"/>')
        if wu > 0:
            parts.append(f'<line x1="{xu:.1f}" y1="{y1:.1f}" x2="{xu + wu:.1f}" y2="{y1:.1f}" stroke="#64748b" stroke-width="0.6"/>')
            parts.append(f'<text x="{xu + wu * 0.5:.1f}" y="{0.5 * (y0 + y1) + 3:.1f}" text-anchor="middle" font-size="8.5" font-weight="700" fill="#0f172a">{html.escape(mat["code"])}</text>')
        parts.append(f'<line x1="{xd:.1f}" y1="{y1:.1f}" x2="{xd + wd:.1f}" y2="{y1:.1f}" stroke="#94a3b8" stroke-width="0.7"/>')
        if sh >= 14:
            desc_s = str(st.get("description") or mat["name"])[:54]
            parts.append(f'<text x="{xd + 5:.1f}" y="{y0 + 11:.1f}" font-size="8.2" font-weight="700" fill="#0f172a">{d0:.1f}–{d1:.1f} m ({html.escape(mat["code"])})</text>')
            if sh >= 24:
                parts.append(f'<text x="{xd + 5:.1f}" y="{y0 + 22:.1f}" font-size="7.8" fill="#475569">{html.escape(desc_s)}</text>')

    # Nivel freático
    if zw is not None and z_top <= float(zw) <= z_top + z_span:
        yw = zy(float(zw))
        parts.append(f'<line x1="{xl:.1f}" y1="{yw:.1f}" x2="{xd + wd:.1f}" y2="{yw:.1f}" stroke="#0284c7" stroke-width="1.5" stroke-dasharray="5,3"/>')
        parts.append(f'<polygon points="{xd + 6:.1f},{yw - 7:.1f} {xd + 14:.1f},{yw - 7:.1f} {xd + 10:.1f},{yw:.1f}" fill="#0284c7"/>')
        parts.append(f'<text x="{xd + 18:.1f}" y="{yw - 2:.1f}" font-size="8" font-weight="700" fill="#0284c7">N.F. = {float(zw):.2f} m</text>')

    # SPT + Gráfico N60 + RQD + Lab + In-Situ
    g_pts = []
    raw_by_z = {round(float(r.get("depth_m", 0)), 2): r for r in (bh.get("spt_tests") or [])}
    for t in analysis.get("tests") or []:
        z = float(t["depth_m"])
        if not (z_top <= z <= z_top + z_span):
            continue
        yy = zy(z)
        rt = raw_by_z.get(round(z, 2), {})
        if "mnum" in col_map:
            xm, wm = col_map["mnum"]
            parts.append(f'<text x="{xm + wm * 0.5:.1f}" y="{yy + 3:.1f}" text-anchor="middle" font-size="7.8" font-weight="700" fill="#1e293b">{html.escape(str(rt.get("sample_code") or "SPT"))}</text>')
        if "spt" in col_map:
            xs, ws_c = col_map["spt"]
            parts.append(f'<text x="{xs + ws_c * 0.5:.1f}" y="{yy + 3:.1f}" text-anchor="middle" font-size="7.8" fill="#1e293b">{t.get("n1","-")}-{t.get("n2","-")}-{t.get("n3","-")} ({t.get("n_display","-")})</text>')
        if "rqd" in col_map and t.get("rqd_pct") is not None:
            xr, wr = col_map["rqd"]
            rv = max(0.0, min(100.0, float(t["rqd_pct"])))
            parts.append(f'<rect x="{xr + 3:.1f}" y="{yy - 4:.1f}" width="{(wr - 6) * rv / 100.0:.1f}" height="8" fill="#0d4f43" fill-opacity="0.8"/>')
            parts.append(f'<text x="{xr + wr * 0.5:.1f}" y="{yy + 3:.1f}" text-anchor="middle" font-size="7.2" fill="#0f172a">{rv:.0f}%</text>')
        if "graph" in col_map and t.get("n60") is not None:
            xg, wg = col_map["graph"]
            gx = xg + 8 + min(100.0, float(t["n60"])) / 100.0 * (wg - 16)
            g_pts.append(f"{gx:.1f},{yy:.1f}")
            parts.append(f'<circle cx="{gx:.1f}" cy="{yy:.1f}" r="3.1" fill="#145388"/>')
            if rt.get("moisture_pct") is not None:
                wx = xg + 8 + min(100.0, float(rt["moisture_pct"])) / 100.0 * (wg - 16)
                parts.append(f'<rect x="{wx - 2.5:.1f}" y="{yy - 2.5:.1f}" width="5" height="5" fill="#b45309" transform="rotate(45 {wx:.1f} {yy:.1f})"/>')
        if "lab" in col_map:
            xlb, wlb = col_map["lab"]
            bits = []
            if rt.get("moisture_pct") is not None:
                bits.append(f"w={float(rt['moisture_pct']):.0f}%")
            if rt.get("ll_pct") is not None:
                bits.append(f"LL={rt['ll_pct']}")
            if t.get("n60") is not None and style != "apique_inv101":
                bits.append(f"N60={t['n60']}")
            if bits:
                parts.append(f'<text x="{xlb + 4:.1f}" y="{yy + 3:.1f}" font-size="7.4" fill="#334155">{html.escape(" · ".join(bits)[:26])}</text>')

    if "graph" in col_map and len(g_pts) >= 2:
        parts.append(f'<polyline fill="none" stroke="#145388" stroke-width="1.6" points="{" ".join(g_pts)}"/>')

    # In-Situ complementarios en columna Lab/In-Situ
    insitu_rows = analysis.get("insitu_tests") or analyze_insitu_tests(bh.get("insitu_tests"))
    if "lab" in col_map:
        xlb, wlb = col_map["lab"]
        for isr in insitu_rows:
            iz = float(isr.get("depth_m", 0))
            if z_top <= iz <= z_top + z_span:
                iy = zy(iz)
                parts.append(f'<text x="{xlb + 4:.1f}" y="{iy + 3:.1f}" font-size="7.3" font-weight="700" fill="#0d4f43">[{html.escape(isr["short"])}] {html.escape(isr["derived_summary"][:20])}</text>')

    # Columna gráfica de Pozo / Piezómetro (gint_piezo)
    if "well" in col_map:
        xwl, wwl = col_map["well"]
        xwd, wwd = col_map["wdesc"]
        ann_w = min(wwl - 16, 48)
        ann_x = xwl + (wwl - ann_w) * 0.5
        pipe_w = ann_w * 0.36
        pipe_x = xwl + (wwl - pipe_w) * 0.5
        bf_colors = {
            "cement_grout": "#dbe2ea",
            "bentonite_seal": "#c4e3d4",
            "silica_sand": "#fae7b5",
            "gravel_pack": "#f5d790",
            "native_backfill": "#dfd6cb",
        }
        pipe_labels = {
            "blank_pvc": "Tubería ciega PVC",
            "screen_slotted": "Filtro ranurado PVC",
            "piezo_tip": "Punta Casagrande",
            "steel_casing": "Revestimiento acero",
            "none": "Sin tubería",
        }
        bf_labels = {
            "cement_grout": "Sello de cemento",
            "bentonite_seal": "Sello de bentonita",
            "silica_sand": "Arena sílice #20/40",
            "gravel_pack": "Empaque de grava",
            "native_backfill": "Material propio",
        }
        for iv in bh.get("well_construction") or []:
            d0, d1 = float(iv.get("depth_from_m", 0)), float(iv.get("depth_to_m", 0))
            if d1 <= z_top or d0 >= z_top + z_span:
                continue
            y0, y1 = zy(max(d0, z_top)), zy(min(d1, z_top + z_span))
            sh = max(4.0, y1 - y0)
            bf_key = str(iv.get("backfill_type", "")).lower()
            pt_key = str(iv.get("pipe_type", "")).lower()
            col_bf = bf_colors.get(bf_key, "#dbe2ea")
            parts.append(f'<rect x="{ann_x:.1f}" y="{y0:.1f}" width="{ann_w:.1f}" height="{sh:.1f}" fill="{col_bf}" stroke="#475569" stroke-width="0.7"/>')
            # Textura anular gINT
            if bf_key == "cement_grout":
                yy_h = y0 + 5.0
                while yy_h < y1 - 1.5:
                    parts.append(f'<line x1="{ann_x + 1:.1f}" y1="{yy_h:.1f}" x2="{ann_x + ann_w - 1:.1f}" y2="{max(y0, yy_h - 4):.1f}" stroke="#64748b" stroke-width="0.55" opacity="0.65"/>')
                    yy_h += 7.0
            elif bf_key == "bentonite_seal":
                yy_b = y0 + 4.5
                while yy_b < y1 - 2.0:
                    parts.append(f'<circle cx="{ann_x + 5.5:.1f}" cy="{yy_b:.1f}" r="1.7" fill="none" stroke="#166534" stroke-width="0.7"/>')
                    parts.append(f'<circle cx="{ann_x + ann_w - 5.5:.1f}" cy="{yy_b:.1f}" r="1.7" fill="none" stroke="#166534" stroke-width="0.7"/>')
                    yy_b += 7.0
            elif bf_key in ("silica_sand", "gravel_pack"):
                yy_s = y0 + 3.5
                while yy_s < y1 - 1.5:
                    parts.append(f'<circle cx="{ann_x + 4:.1f}" cy="{yy_s:.1f}" r="0.9" fill="#92400e"/>')
                    parts.append(f'<circle cx="{ann_x + 9:.1f}" cy="{yy_s + 2:.1f}" r="0.9" fill="#92400e"/>')
                    parts.append(f'<circle cx="{ann_x + ann_w - 4:.1f}" cy="{yy_s:.1f}" r="0.9" fill="#92400e"/>')
                    parts.append(f'<circle cx="{ann_x + ann_w - 9:.1f}" cy="{yy_s + 2:.1f}" r="0.9" fill="#92400e"/>')
                    yy_s += 6.0
            if pt_key != "none":
                parts.append(f'<rect x="{pipe_x:.1f}" y="{y0:.1f}" width="{pipe_w:.1f}" height="{sh:.1f}" fill="#ffffff" stroke="#143452" stroke-width="1.2"/>')
                if pt_key in ("screen_slotted", "piezo_tip"):
                    yy_s = y0 + 3.5
                    while yy_s < y1 - 2:
                        parts.append(f'<line x1="{pipe_x + 2:.1f}" y1="{yy_s:.1f}" x2="{pipe_x + pipe_w - 2:.1f}" y2="{yy_s:.1f}" stroke="#0284c7" stroke-width="1.05"/>')
                        yy_s += 4.2
            parts.append(f'<line x1="{xwd:.1f}" y1="{y1:.1f}" x2="{xwd + wwd:.1f}" y2="{y1:.1f}" stroke="#cbd5e1" stroke-width="0.7"/>')
            if sh >= 12:
                p_lbl = pipe_labels.get(pt_key, pt_key or "PVC")
                b_lbl = bf_labels.get(bf_key, bf_key or "Sello")
                parts.append(f'<text x="{xwd + 4:.1f}" y="{y0 + 10.5:.1f}" font-size="7.4" font-weight="700" fill="#0f172a">{d0:.1f}–{d1:.1f} m · {html.escape(p_lbl)}</text>')
                if sh >= 22:
                    parts.append(f'<text x="{xwd + 4:.1f}" y="{y0 + 20.5:.1f}" font-size="7.0" fill="#475569">{html.escape((str(iv.get("note") or b_lbl))[:36])}</text>')

    # Miniaturas fotográficas en vista previa (gint_tabloid)
    if "fotos" in col_map:
        xf, wf = col_map["fotos"]
        page_phs = [p for p in (bh.get("photos") or []) if z_top - 0.1 <= float(p.get("depth_m", 0)) < z_top + z_span][:3]
        if page_phs:
            sh_p = min(130.0, (body_h - 14) / len(page_phs))
            for i_p, ph in enumerate(page_phs):
                py_p = y_body + 6 + i_p * sh_p
                parts.append(f'<rect x="{xf + 5:.1f}" y="{py_p:.1f}" width="{wf - 10:.1f}" height="{sh_p - 6:.1f}" fill="#f8fafc" stroke="#cbd5e1"/>')
                uri = ph.get("data_uri") or ""
                if uri.startswith("data:image/"):
                    parts.append(f'<image href="{html.escape(uri)}" x="{xf + 7:.1f}" y="{py_p + 2:.1f}" width="{wf - 14:.1f}" height="{sh_p - 22:.1f}" preserveAspectRatio="xMidYMid meet"/>')
                parts.append(f'<text x="{xf + wf * 0.5:.1f}" y="{py_p + sh_p - 10:.1f}" text-anchor="middle" font-size="7.2" fill="#334155">{html.escape(str(ph.get("title", ""))[:22])}</text>')
        else:
            parts.append(f'<text x="{xf + wf * 0.5:.1f}" y="{y_body + 32:.1f}" text-anchor="middle" font-size="8" fill="#94a3b8">Sin fotos en tramo</text>')

    # Pie de página: Convenciones + Firmas corporativas
    y_ft = y_body + body_h
    parts.append(f'<rect x="{m}" y="{y_ft}" width="{uw}" height="{ft_h}" fill="#f8fafc" stroke="#1e293b" stroke-width="0.9"/>')
    sig_roles = [
        ("OPERADOR", cfg.get("operator_name") or bh.get("operator") or "-", cfg.get("sig_operator_b64") or ""),
        ("INSPECTOR / DIGIT.", cfg.get("inspector_name") or cfg.get("digitizer_name") or "-", ""),
        ("REVISÓ", cfg.get("reviewer_name") or project.get("responsible") or "-", cfg.get("sig_reviewer_b64") or ""),
        ("APROBÓ", cfg.get("approver_name") or project.get("responsible") or "-", cfg.get("sig_approver_b64") or ""),
    ]
    sw = (uw * (0.48 if is_landscape else 1.0)) / 4.0
    sx0 = m + (uw * 0.52 if is_landscape else 0.0)
    if is_landscape:
        parts.append(f'<text x="{m + 10}" y="{y_ft + 18}" font-size="8.5" font-weight="700" fill="#0f172a">CONVENCIONES Y NORMATIVA</text>')
        parts.append(f'<text x="{m + 10}" y="{y_ft + 33}" font-size="7.8" fill="#475569">SPT ASTM D1586 / INV E-111-22 · RQD ASTM D6032 · USCS ASTM D2487 · NSR-10 Título A.2.4</text>')
        parts.append(f'<text x="{m + 10}" y="{y_ft + 48}" font-size="7.8" fill="#475569">{"Pozo/Piezómetro: Cemento (gris), Bentonita (verde), Arena sílice (ámbar), Filtro ranurado PVC" if style == "gint_piezo" else "Gráfico compuesto: N60 (azul), Humedad w% (diamante ámbar), RQD % (verde), In-Situ (teal)"}</text>')
        parts.append(f'<text x="{m + 10}" y="{y_ft + 64}" font-size="7.5" fill="#64748b">Vista previa fiel a escala {m_per_page:g} m/hoja · Exporte PDF o Excel (.xlsx) para entrega oficial.</text>')

    for idx_s, (rlbl, rname, rsig) in enumerate(sig_roles):
        rx = sx0 + idx_s * sw
        parts.append(f'<rect x="{rx:.1f}" y="{y_ft}" width="{sw:.1f}" height="{ft_h}" fill="#ffffff" stroke="#334155" stroke-width="0.7"/>')
        parts.append(f'<rect x="{rx:.1f}" y="{y_ft}" width="{sw:.1f}" height="15" fill="#e6edf5" stroke="#334155" stroke-width="0.6"/>')
        parts.append(f'<text x="{rx + sw * 0.5:.1f}" y="{y_ft + 10.5}" text-anchor="middle" font-size="7.2" font-weight="700" fill="#0f172a">{rlbl}</text>')
        if rsig.startswith("data:image/"):
            parts.append(f'<image href="{html.escape(rsig)}" x="{rx + 8:.1f}" y="{y_ft + 18:.1f}" width="{sw - 16:.1f}" height="{ft_h - 36:.1f}" preserveAspectRatio="xMidYMid meet"/>')
        parts.append(f'<line x1="{rx + 8:.1f}" y1="{y_ft + ft_h - 16:.1f}" x2="{rx + sw - 8:.1f}" y2="{y_ft + ft_h - 16:.1f}" stroke="#94a3b8" stroke-width="0.7"/>')
        parts.append(f'<text x="{rx + sw * 0.5:.1f}" y="{y_ft + ft_h - 5:.1f}" text-anchor="middle" font-size="7.3" fill="#334155">{html.escape(str(rname)[:22])}</text>')

    parts.append("</svg>")
    return {
        "svg": "".join(parts),
        "template": style,
        "page": page,
        "pages": n_pages,
        "borehole_id": bh.get("id"),
        "borehole_name": bh.get("name", "P-01"),
        "is_landscape": is_landscape,
    }


def render_cross_section_svg(
    section: dict[str, Any],
    v_exag: float = 2.0,
    dark: bool = True,
) -> str:
    """Genera vista CAD vectorial SVG de la sección estratigráfica 2D correlacionada."""
    bg = "#13171e" if dark else "#ffffff"
    fg = "#e5e7eb" if dark else "#1e293b"
    muted = "#94a3b8" if dark else "#475569"
    grid = "#263040" if dark else "#e2e8f0"
    pat_stroke = "#111827"

    bhs = section.get("projected_boreholes") or []
    terrain = section.get("terrain_profile") or []
    if not bhs:
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 320" style="background:{bg};"><text x="400" y="160" text-anchor="middle" fill="{muted}" font-size="13">No hay sondeos proyectados dentro del corredor de sección.</text></svg>'

    w, h = 920, 440
    margin_l, margin_r, margin_t, margin_b = 64, 78, 56, 46
    plot_w = w - margin_l - margin_r
    plot_h = h - margin_t - margin_b

    sec_len = max(float(section.get("length_m") or 100.0), 30.0)
    z_min = float(section.get("z_min") or 2520.0)
    z_max = float(section.get("z_max") or 2570.0)
    z_span = max(z_max - z_min, 10.0)

    def sx(s_m: float) -> float:
        return margin_l + (s_m / sec_len) * plot_w

    def sy(z_m: float) -> float:
        return margin_t + (z_max - z_m) / z_span * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="background:{bg};font-family:Segoe UI,Consolas,sans-serif;">',
        _svg_pattern_defs(pat_stroke),
        f'<text x="{margin_l}" y="22" font-size="12.5" font-weight="700" fill="{fg}">SECCIÓN ESTRATIGRÁFICA A–A\' · Longitud {sec_len:.1f} m · Relación H/V ref: 1:{v_exag:g}</text>',
        f'<text x="{margin_l}" y="38" font-size="10" fill="{muted}">Terreno muestreado sobre curvas DXF / cotas reales · Sondeos proyectados: {", ".join(b["name"] for b in bhs)}</text>',
        f'<rect x="{margin_l}" y="{margin_t}" width="{plot_w}" height="{plot_h}" fill="none" stroke="{grid}" stroke-width="1"/>',
    ]

    # Grilla elevación y abscisas
    z_step = 5.0
    zt = float(int(z_min // z_step) * z_step)
    while zt <= z_max + 0.1:
        if z_min <= zt <= z_max:
            yy = sy(zt)
            parts.append(f'<line x1="{margin_l}" y1="{yy:.1f}" x2="{w - margin_r}" y2="{yy:.1f}" stroke="{grid}" stroke-width="0.7" stroke-dasharray="3,3"/>')
            parts.append(f'<text x="{margin_l - 8}" y="{yy + 3:.1f}" text-anchor="end" font-size="9.5" fill="{muted}">{zt:.0f}m</text>')
        zt += z_step

    s_step = max(25.0, round(sec_len / 6.0 / 25.0) * 25.0 or 25.0)
    sc = 0.0
    while sc <= sec_len + 0.1:
        xx = sx(sc)
        parts.append(f'<line x1="{xx:.1f}" y1="{margin_t}" x2="{xx:.1f}" y2="{h - margin_b}" stroke="{grid}" stroke-width="0.7"/>')
        parts.append(f'<text x="{xx:.1f}" y="{h - margin_b + 16}" text-anchor="middle" font-size="9.5" fill="{muted}">K0+{sc:03.0f}m</text>')
        sc += s_step

    # Lentes correlacionados
    for corr in section.get("correlations") or []:
        x0, x1 = sx(corr["x_left"]), sx(corr["x_right"])
        tl, bl = sy(corr["top_left"]), sy(corr["bot_left"])
        tr, br = sy(corr["top_right"]), sy(corr["bot_right"])
        parts.append(
            f'<polygon points="{x0:.1f},{tl:.1f} {x1:.1f},{tr:.1f} {x1:.1f},{br:.1f} {x0:.1f},{bl:.1f}" '
            f'fill="url(#pat_{corr["uscs"]})" fill-opacity="0.45" stroke="{muted}" stroke-width="0.8" stroke-dasharray="4,2"/>'
        )

    # Perfil topográfico
    if len(terrain) >= 2:
        pts_str = " ".join(f"{sx(t['s_m']):.1f},{sy(t['elev_m']):.1f}" for t in terrain)
        parts.append(f'<polyline fill="none" stroke="#22c55e" stroke-width="2" points="{pts_str}"/>')

    # Nivel freático
    wl = section.get("water_line") or []
    if len(wl) >= 2:
        wl_str = " ".join(f"{sx(p['s_m']):.1f},{sy(p['elev_m']):.1f}" for p in wl)
        parts.append(f'<polyline fill="none" stroke="#38bdf8" stroke-width="1.6" stroke-dasharray="6,3" points="{wl_str}"/>')

    # Columnas verticales proyectadas
    col_w = 24.0
    for bh in bhs:
        cx = sx(bh["chainage_m"])
        top_y = sy(bh["elevation_m"])
        parts.append(f'<text x="{cx:.1f}" y="{top_y - 16:.1f}" text-anchor="middle" font-size="10.5" font-weight="700" fill="{fg}">{html.escape(bh["name"])}</text>')
        parts.append(f'<text x="{cx:.1f}" y="{top_y - 6:.1f}" text-anchor="middle" font-size="8.5" fill="{muted}">{bh["elevation_m"]:.1f}m</text>')
        for st in bh.get("strata") or []:
            yt, yb = sy(st["elev_top_m"]), sy(st["elev_bot_m"])
            parts.append(
                f'<rect x="{cx - col_w / 2:.1f}" y="{yt:.1f}" width="{col_w}" height="{max(1.5, yb - yt):.1f}" '
                f'fill="url(#pat_{st["uscs"]})" stroke="{fg}" stroke-width="1"/>'
            )
            if yb - yt > 13:
                parts.append(f'<text x="{cx + col_w / 2 + 4:.1f}" y="{0.5 * (yt + yb) + 3:.1f}" font-size="8.5" fill="{fg}">{st["uscs"]}</text>')

    parts.append("</svg>")
    return "".join(parts)
