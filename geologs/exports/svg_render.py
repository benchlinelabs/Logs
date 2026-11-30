"""Renderizador vectorial SVG para columna estratigráfica 1D y sección geológica 2D."""

from __future__ import annotations

import html
from typing import Any

from geologs.core.lithology import LITHOLOGY_CATALOG, resolve_lithology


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

    parts.append("</svg>")
    return "".join(parts)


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
