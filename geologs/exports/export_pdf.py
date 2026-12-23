"""Generación de informes PDF corporativos con plantillas seleccionables:
- gint_tabloid: Plantilla Tabloide Apaisada (17"x11") estilo gINT consultoría suelo/roca con fotos de cajas.
- campo_vertical: Registro de Perforación Vertical (Carta) estilo consultoría INVIAS.
- apique_inv101: Perfil de Apique / Calicata INV E-101-22 (Carta).
Además incluye Registro Fotográfico y Plano + Sección Geológica 2D.
"""

from __future__ import annotations

import base64
import io
import math
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from fpdf import FPDF, XPos, YPos
from PIL import Image

from geologs.core.lithology import resolve_lithology
from geologs.engine.insitu import analyze_insitu_tests
from geologs.exports.export_lab_order import decode_data_uri_image


def _pdf_safe(txt: Any) -> str:
    """Normaliza caracteres fuera de Latin-1 para fuentes estándar de FPDF."""
    if txt is None:
        return "-"
    s = str(txt)
    rep = {
        "–": "-", "—": "-", "’": "'", "‘": "'", "“": '"', "”": '"',
        "•": "*", "≥": ">=", "≤": "<=", "σ": "sigma", "φ": "phi",
        "Δ": "Delta", "→": "->", "↔": "<->", "₀": "0", "₁": "1",
        "₆": "6", "±": "+/-", "×": "x", "·": "|",
    }
    for k, v in rep.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


def _hex_to_rgb(hx: str) -> tuple[int, int, int]:
    h = (hx or "#cbd5e1").lstrip("#")
    if len(h) != 6:
        return (203, 213, 225)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _place_img_fit(pdf: FPDF, uri: str | None, x: float, y: float, max_w: float, max_h: float) -> bool:
    dec = decode_data_uri_image(uri)
    if not dec:
        return False
    img_bytes, w, h = dec
    ratio = min(max_w / max(w, 1), max_h / max(h, 1))
    dw, dh = w * ratio, h * ratio
    pdf.image(io.BytesIO(img_bytes), x=x + (max_w - dw) * 0.5, y=y + (max_h - dh) * 0.5, w=dw, h=dh)
    return True


def _draw_lithology_patch_pdf(pdf: FPDF, x: float, y: float, w: float, h: float, uscs: str) -> None:
    """Dibuja celda litológica con color y patrón vectorial limpio estilo gINT."""
    mat = resolve_lithology(uscs)
    r, g, b = _hex_to_rgb(mat["color"])
    # Suavizar tono para legibilidad en impresión
    rf = int(r * 0.45 + 255 * 0.55)
    gf = int(g * 0.45 + 255 * 0.55)
    bf = int(b * 0.45 + 255 * 0.55)
    pdf.set_fill_color(rf, gf, bf)
    pdf.set_draw_color(60, 72, 88)
    pdf.set_line_width(0.2)
    pdf.rect(x, y, w, h, style="FD")

    pat = mat.get("pattern", "")
    pdf.set_draw_color(max(0, r - 65), max(0, g - 65), max(0, b - 65))
    pdf.set_line_width(0.15)
    step = 2.6
    if "clay" in pat or "shale" in pat:
        # Guiones horizontales alternos (arcilla / lutita)
        yy = y + 1.4
        row = 0
        while yy < y + h - 0.6:
            xx = x + (1.0 if row % 2 == 0 else 2.6)
            while xx + 2.0 < x + w - 0.4:
                pdf.line(xx, yy, xx + 2.0, yy)
                xx += 4.0
            yy += 2.2
            row += 1
    elif "sand" in pat or "silt" in pat:
        # Puntos finos / cruces cortas (arena / limo)
        yy = y + 1.6
        row = 0
        while yy < y + h - 0.8:
            xx = x + (1.4 if row % 2 == 0 else 2.8)
            while xx < x + w - 1.0:
                pdf.line(xx, yy, xx + 0.45, yy)
                if "silt" in pat:
                    pdf.line(xx + 0.22, yy - 0.45, xx + 0.22, yy + 0.45)
                xx += 2.8
            yy += 2.3
            row += 1
    elif "gravel" in pat:
        # Pequeños cantos / círculos (grava)
        yy = y + 2.2
        row = 0
        while yy < y + h - 1.5:
            xx = x + (2.0 if row % 2 == 0 else 3.8)
            while xx < x + w - 2.0:
                pdf.ellipse(xx - 0.9, yy - 0.65, 1.8, 1.3)
                xx += 4.2
            yy += 3.2
            row += 1
    elif "rock" in pat or "limestone" in pat or "sandstone" in pat or "igneous" in pat:
        # Bloques / ladrillo (roca sedimentaria / ígnea)
        yy = y + 3.0
        row = 0
        while yy < y + h - 0.4:
            pdf.line(x, yy, x + w, yy)
            xx = x + (w * 0.5 if row % 2 == 0 else w * 0.25)
            pdf.line(xx, yy - 3.0, xx, yy)
            if row % 2 == 1 and x + w * 0.75 < x + w:
                pdf.line(x + w * 0.75, yy - 3.0, x + w * 0.75, yy)
            yy += 3.0
            row += 1
    else:
        # Diagonal cruzada (relleno / orgánico)
        d = step
        while d < w + h:
            x1 = x + max(0.0, d - h)
            y1 = y + min(h, d)
            x2 = x + min(w, d)
            y2 = y + max(0.0, d - w)
            pdf.line(x1, y1, x2, y2)
            d += step
    pdf.set_draw_color(30, 41, 59)


def _render_gint_combined_plot_png(
    bh: dict[str, Any],
    analysis: dict[str, Any],
    z_top: float,
    z_bot: float,
    w_mm: float,
    h_mm: float,
) -> bytes:
    """Renderiza el gráfico compuesto gINT alineado exactamente al rango [z_top, z_bot]:
    - SPT N campo / N60 (eje 0–60)
    - Humedad w% y barra LP–LL (eje 0–100)
    - qu / Rp (marcador auxiliar)
    """
    fig, ax = plt.subplots(figsize=(w_mm / 25.4, h_mm / 25.4))
    fig.subplots_adjust(left=0.04, right=0.96, top=0.995, bottom=0.005)
    ax.set_xlim(0, 100)
    ax.set_ylim(z_bot, z_top)

    # Grilla vertical (cada 20) y horizontal (cada 1.0 m)
    for xv in (20, 40, 60, 80):
        ax.axvline(xv, color="#cbd5e1", linewidth=0.55, linestyle="--", zorder=1)
    z_tick = math.ceil(z_top)
    while z_tick <= z_bot:
        ax.axhline(z_tick, color="#e2e8f0", linewidth=0.5, zorder=1)
        z_tick += 1.0

    # Nivel freático
    zw = analysis.get("water_table_m")
    if zw is not None and z_top <= float(zw) <= z_bot:
        ax.axhline(float(zw), color="#0284c7", linewidth=1.3, linestyle="-.", zorder=2)

    tests_map = {round(float(t["depth_m"]), 2): t for t in (analysis.get("tests") or [])}
    raw_tests = sorted(bh.get("spt_tests") or [], key=lambda r: float(r.get("depth_m", 0)))

    zs_n, nf_vals, n60_vals = [], [], []
    for t in analysis.get("tests") or []:
        z = float(t["depth_m"])
        if z_top - 0.5 <= z <= z_bot + 0.5 and t.get("n60") is not None:
            zs_n.append(z)
            nf_vals.append(min(100.0, float(t["n_field"])))
            n60_vals.append(min(100.0, float(t["n60"])))

    if zs_n:
        ax.plot(nf_vals, zs_n, "o--", color="#64748b", markersize=3.2, linewidth=0.9, zorder=3)
        ax.plot(n60_vals, zs_n, "s-", color="#145388", markersize=3.6, linewidth=1.35, zorder=4)

    # Barras LP -- w% -- LL en el mismo eje 0–100%
    for rt in raw_tests:
        z = float(rt.get("depth_m", 0))
        if not (z_top <= z <= z_bot):
            continue
        lp = rt.get("lp_pct")
        ll = rt.get("ll_pct")
        w_pct = rt.get("moisture_pct")
        if lp is not None and ll is not None:
            ax.plot([min(100, float(lp)), min(100, float(ll))], [z, z], color="#0d4f43", linewidth=1.8, zorder=5)
            ax.plot(min(100, float(lp)), z, "|", color="#0d4f43", markersize=5.5, markeredgewidth=1.2, zorder=5)
            ax.plot(min(100, float(ll)), z, "|", color="#0d4f43", markersize=5.5, markeredgewidth=1.2, zorder=5)
        if w_pct is not None:
            ax.plot(min(100, float(w_pct)), z, "D", color="#b45309", markersize=3.4, zorder=6)

    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=240, facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def _render_borehole_mpl_png(bh: dict[str, Any], analysis: dict[str, Any]) -> bytes:
    """Figura técnica de alta resolución (240 DPI): Litología + Perfil SPT N/N60/(N1)60 + RQD."""
    depth_tot = max(float(bh.get("depth_total_m") or 10.0), 1.0)
    fig, (ax_col, ax_spt, ax_rqd) = plt.subplots(
        1, 3, figsize=(7.6, 3.85), sharey=True, gridspec_kw={"width_ratios": [1.0, 2.2, 1.15], "wspace": 0.16}
    )

    ax_col.set_xlim(0, 1)
    ax_col.set_ylim(depth_tot, 0)
    ax_col.set_xticks([])
    ax_col.set_ylabel("Profundidad [m]", fontsize=8.5, fontweight="bold")
    ax_col.set_title("Columna USCS", fontsize=8.5, fontweight="bold")

    for st in sorted(bh.get("strata") or [], key=lambda r: float(r.get("depth_from_m", 0))):
        d0 = float(st.get("depth_from_m", 0))
        d1 = min(float(st.get("depth_to_m", 0)), depth_tot)
        mat = resolve_lithology(st.get("uscs"))
        hatch = "///" if "clay" in mat["pattern"] else ("..." if "sand" in mat["pattern"] else ("ooo" if "gravel" in mat["pattern"] else "xxx"))
        rect = mpatches.Rectangle((0.05, d0), 0.9, max(0.1, d1 - d0), facecolor=mat["color"], edgecolor="#1e293b", linewidth=0.85, hatch=hatch, alpha=0.80)
        ax_col.add_patch(rect)
        if d1 - d0 >= depth_tot * 0.06:
            ax_col.text(0.5, 0.5 * (d0 + d1), mat["code"], ha="center", va="center", fontsize=7.5, fontweight="bold", bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.8))

    zw = analysis.get("water_table_m")
    if zw is not None and 0 <= float(zw) <= depth_tot:
        ax_col.axhline(float(zw), color="#0284c7", linestyle="--", linewidth=1.4)
        ax_col.text(0.95, max(0.4, float(zw) - 0.22), f"NF {float(zw):.2f}m", color="#0284c7", fontsize=7, fontweight="bold", ha="right")

    tests = analysis.get("tests") or []
    zs = [float(t["depth_m"]) for t in tests if t.get("n60") is not None]
    n_fld = [float(t["n_field"]) for t in tests if t.get("n60") is not None]
    n60s = [float(t["n60"]) for t in tests if t.get("n60") is not None]
    n160s = [float(t["n1_60"]) for t in tests if t.get("n60") is not None]

    ax_spt.set_title("Golpes SPT: N, N60 y (N1)60", fontsize=8.5, fontweight="bold")
    ax_spt.set_xlabel("Golpes / pie", fontsize=8)
    ax_spt.grid(True, linestyle=":", alpha=0.5)
    if zs:
        ax_spt.plot(n_fld, zs, "o--", color="#64748b", markersize=3.8, linewidth=1.0, label="N campo")
        ax_spt.plot(n60s, zs, "s-", color="#145388", markersize=4.2, linewidth=1.5, label="N60")
        ax_spt.plot(n160s, zs, "^-", color="#0d4f43", markersize=3.8, linewidth=1.25, label="(N1)60")
        ax_spt.legend(loc="lower right", fontsize=7, frameon=True)
    ax_spt.set_xlim(0, 65)

    zr = [float(t["depth_m"]) for t in tests if t.get("rqd_pct") is not None]
    rqds = [float(t["rqd_pct"]) for t in tests if t.get("rqd_pct") is not None]
    ax_rqd.set_title("RQD (%)", fontsize=8.5, fontweight="bold")
    ax_rqd.set_xlabel("Calidad (%)", fontsize=8)
    ax_rqd.set_xlim(0, 105)
    ax_rqd.grid(True, linestyle=":", alpha=0.5)
    if zr:
        ax_rqd.barh(zr, rqds, height=max(0.45, depth_tot * 0.04), color="#0d4f43", alpha=0.82)

    fig.subplots_adjust(left=0.09, right=0.97, top=0.91, bottom=0.14)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=220)
    plt.close(fig)
    return buf.getvalue()


def _draw_sample_symbol_pdf(pdf: FPDF, x: float, y: float, w: float, h: float, stype: str) -> None:
    """Dibuja símbolo estándar de muestra (Alterada X, SPT caja, Shelby sólido, Núcleo doble)."""
    st = (stype or "").lower()
    cx = x + w * 0.5
    bw = min(w - 3.0, 5.0)
    bh = max(h, 2.2)
    bx = cx - bw * 0.5
    pdf.set_draw_color(30, 41, 59)
    pdf.set_line_width(0.22)
    if "shelby" in st or "inalter" in st or st == "sh":
        pdf.set_fill_color(20, 52, 82)
        pdf.rect(bx, y, bw, bh, style="FD")
    elif "nucleo" in st or "núcleo" in st or "roca" in st or st == "n":
        pdf.set_fill_color(241, 245, 249)
        pdf.rect(bx, y, bw, bh, style="FD")
        pdf.line(bx + bw * 0.33, y, bx + bw * 0.33, y + bh)
        pdf.line(bx + bw * 0.66, y, bx + bw * 0.66, y + bh)
    else:
        # Cuchara partida SPT / Alterada (caja con X)
        pdf.set_fill_color(255, 255, 255)
        pdf.rect(bx, y, bw, bh, style="FD")
        pdf.line(bx, y, bx + bw, y + bh)
        pdf.line(bx + bw, y, bx, y + bh)


def _draw_well_construction_pdf(
    pdf: FPDF,
    x: float,
    y_body: float,
    w: float,
    z_top: float,
    z_bot: float,
    z_to_y,
    intervals: list[dict[str, Any]],
) -> None:
    """Dibuja columna gráfica estilo Bentley gINT de construcción de pozo / piezómetro Casagrande."""
    if not intervals:
        pdf.set_xy(x + 1.0, y_body + 10.0)
        pdf.set_font("Helvetica", "I", 5.8)
        pdf.set_text_color(120, 132, 146)
        pdf.multi_cell(w - 2.0, 3.2, "Sin instalacion de pozo o piezometro registrada.", align="C")
        pdf.set_text_color(17, 24, 39)
        return

    cx = x + w * 0.5
    ann_w = min(w - 4.0, 18.0)
    ann_x = cx - ann_w * 0.5
    pipe_w = ann_w * 0.36
    pipe_x = cx - pipe_w * 0.5

    for iv in sorted(intervals, key=lambda r: float(r.get("depth_from_m", 0))):
        d0 = float(iv.get("depth_from_m", 0.0))
        d1 = float(iv.get("depth_to_m", d0 + 1.0))
        if d1 <= z_top or d0 >= z_bot:
            continue
        y0 = z_to_y(max(d0, z_top))
        y1 = z_to_y(min(d1, z_bot))
        sh = max(1.6, y1 - y0)

        bf = str(iv.get("backfill_type") or "cement_grout").lower()
        pt = str(iv.get("pipe_type") or "blank_pvc").lower()

        # 1. Relleno anular (izquierda y derecha de la tubería)
        if bf == "bentonite_seal":
            pdf.set_fill_color(205, 224, 212)
        elif bf in ("silica_sand", "gravel_pack"):
            pdf.set_fill_color(248, 232, 194)
        elif bf == "native_backfill":
            pdf.set_fill_color(228, 219, 206)
        else:
            pdf.set_fill_color(218, 224, 232)
        pdf.set_draw_color(71, 85, 105)
        pdf.set_line_width(0.18)
        pdf.rect(ann_x, y0, ann_w, sh, style="FD")

        # Textura del espacio anular
        pdf.set_draw_color(95, 108, 124)
        pdf.set_line_width(0.14)
        if bf == "bentonite_seal":
            yy = y0 + 1.8
            while yy < y1 - 1.0:
                pdf.ellipse(ann_x + 1.3, yy - 0.6, 1.3, 1.2)
                pdf.ellipse(ann_x + ann_w - 2.6, yy - 0.6, 1.3, 1.2)
                yy += 2.6
        elif bf in ("silica_sand", "gravel_pack"):
            yy = y0 + 1.3
            while yy < y1 - 0.6:
                for ox in (1.2, 2.8, ann_w - 2.8, ann_w - 1.4):
                    pdf.line(ann_x + ox, yy, ann_x + ox + 0.35, yy)
                yy += 1.9
        else:
            # Lechada de cemento (diagonales)
            yy = y0 + 1.5
            while yy < y1 - 0.5:
                pdf.line(ann_x, yy, pipe_x, min(y1, yy + 2.0))
                pdf.line(pipe_x + pipe_w, yy, ann_x + ann_w, min(y1, yy + 2.0))
                yy += 2.6

        # 2. Tubería central (ciega PVC, ranurada o punta piezométrica)
        if pt != "none":
            pdf.set_fill_color(255, 255, 255)
            pdf.set_draw_color(20, 52, 82)
            pdf.set_line_width(0.32)
            pdf.rect(pipe_x, y0, pipe_w, sh, style="FD")
            if pt in ("screen_slotted", "piezo_tip"):
                pdf.set_draw_color(2, 132, 199)
                pdf.set_line_width(0.22)
                yy = y0 + 1.2
                while yy < y1 - 0.6:
                    pdf.line(pipe_x + 0.5, yy, pipe_x + pipe_w - 0.5, yy)
                    yy += 1.4
                if pt == "piezo_tip" and d1 <= z_bot:
                    pdf.set_fill_color(20, 52, 82)
                    pdf.rect(pipe_x - 0.3, y1 - 1.6, pipe_w + 0.6, 1.6, style="F")
    pdf.set_draw_color(30, 41, 59)
    pdf.set_line_width(0.2)


# ==============================================================================
# PLANTILLA 1 & 2: gINT TABLOIDE SUELO/ROCA Y POZO/PIEZÓMETRO (17" x 11")
# ==============================================================================

def _export_gint_tabloid_pdf(
    project: dict[str, Any],
    analyses: dict[str, dict[str, Any]],
    boreholes: list[dict[str, Any]],
    piezo_mode: bool = False,
) -> bytes:
    cfg = project.get("report_config") or {}
    m_per_page = max(4.0, min(25.0, float(cfg.get("meters_per_page") or 10.0)))
    show_elev = bool(cfg.get("show_elevation_col", True))
    show_photos = bool(cfg.get("show_photos_col", True)) and not piezo_mode

    # Tabloide apaisado 431.8 x 279.4 mm
    page_w, page_h = 431.8, 279.4
    m = 8.0
    usable_w = page_w - 2 * m  # 415.8 mm
    usable_h = page_h - 2 * m  # 263.4 mm

    pdf = FPDF(orientation="L", unit="mm", format=(page_h, page_w))
    pdf.set_auto_page_break(auto=False)

    # Definición dinámica de columnas estilo gINT Report Design (suma exacta = 415.8 mm)
    if piezo_mode:
        cols = [
            ("prof_l", "PROF. / COTA\n(m)" if show_elev else "PROF.\n(m)", 18.0 if show_elev else 13.0),
            ("recup", "RECUP.\n(%)", 11.5),
            ("m_sym", "TIPO\nMUESTRA", 13.5),
            ("m_num", "MUESTRA\nNo.", 13.5),
            ("golpes", "GOLPES\n(N)", 18.5),
            ("rqd", "RQD\n(%)", 14.5),
            ("uscs", "U.S.C.S.", 13.5),
            ("lito", "LITOLOGIA", 15.0),
            ("desc", "DESCRIPCION ESTRATIGRAFICA", 70.5 if show_elev else 75.5),
            ("prof_r", "PROF.\n(m)", 10.5),
            ("graph", "GRAFICO: N / N60 / LP-w-LL (%)", 50.0),
            ("lab", "LABORATORIO /\nIN-SITU", 42.0),
            ("well", "CONSTRUCCION\nPOZO / PIEZO", 28.0),
            ("well_desc", "DETALLE DE INSTALACION,\nSELLOS Y FILTROS", 60.0),
            ("obs", "OBSERVACIONES /\nNIVEL DE AGUA", 36.8),
        ]
    else:
        desc_w = (70.5 if show_elev else 75.5) + (0.0 if show_photos else 52.0)
        cols = [
            ("prof_l", "PROF. / COTA\n(m)" if show_elev else "PROF.\n(m)", 18.0 if show_elev else 13.0),
            ("recup", "RECUP.\n(%)", 12.0),
            ("m_sym", "TIPO\nMUESTRA", 13.5),
            ("m_num", "MUESTRA\nNo.", 13.5),
            ("golpes", "GOLPES\n(N)", 19.0),
            ("sist", "SIST. /\nDIAM.", 13.0),
            ("rqd", "RQD\n(%)", 15.5),
            ("rev", "REV.\nTUB.", 11.5),
            ("uscs", "U.S.C.S.", 14.0),
            ("lito", "LITOLOGIA", 15.5),
            ("desc", "DESCRIPCION ESTRATIGRAFICA", desc_w),
            ("prof_r", "PROF.\n(m)", 11.0),
            ("graph", "GRAFICO: N / N60 / LP-w-LL (%)", 56.0),
            ("lab", "LABORATORIO /\nIN-SITU", 43.0),
        ]
        if show_photos:
            cols.append(("fotos", "REGISTRO FOTOGRAFICO\n(CAJAS / MUESTRAS)", 52.0))
        cols.append(("obs", "OBSERVACIONES /\nNIVEL DE AGUA", 37.8))
    col_x: dict[str, tuple[float, float]] = {}
    cx = m
    for key, _, cw in cols:
        col_x[key] = (cx, cw)
        cx += cw

    for bh in boreholes:
        an = analyses.get(str(bh.get("id")), {})
        depth_tot = max(float(bh.get("depth_total_m") or 10.0), 1.0)
        elev_top = float(bh.get("elevation_m") or 0.0)
        n_pages = max(1, math.ceil(depth_tot / m_per_page))
        zw = an.get("water_table_m")

        for p_idx in range(n_pages):
            z_top = p_idx * m_per_page
            z_bot = (p_idx + 1) * m_per_page
            pdf.add_page()

            # Marco exterior
            pdf.set_draw_color(20, 32, 46)
            pdf.set_line_width(0.4)
            pdf.rect(m, m, usable_w, usable_h)
            pdf.set_line_width(0.2)

            # ---- BLOQUE ENCABEZADO (38 mm) ----
            y_hdr = m
            h_hdr = 38.0
            w_b1, w_b2, w_b3 = 104.0, 114.0, 108.0
            w_b4 = usable_w - w_b1 - w_b2 - w_b3  # 89.8 mm

            # B1: Logo Empresa + Cliente / Código / Proyecto
            pdf.rect(m, y_hdr, w_b1, h_hdr)
            has_logo_co = _place_img_fit(pdf, cfg.get("logo_company_b64"), m + 2, y_hdr + 1.5, 34, 15)
            pdf.set_xy(m + (38 if has_logo_co else 2), y_hdr + 2.0)
            pdf.set_font("Helvetica", "B", 8.5)
            pdf.set_text_color(20, 52, 82)
            pdf.multi_cell(w_b1 - (40 if has_logo_co else 4), 3.7, _pdf_safe(project.get("company_name", "BENCHLINE GEOTECNIA")))
            pdf.set_xy(m + (38 if has_logo_co else 2), y_hdr + 10.2)
            pdf.set_font("Helvetica", "", 6.6)
            pdf.set_text_color(71, 85, 105)
            pdf.multi_cell(w_b1 - (40 if has_logo_co else 4), 3.1, _pdf_safe(f"{cfg.get('company_subtitle', '')}\n{cfg.get('company_contact', '')}"))

            pdf.set_text_color(17, 24, 39)
            pdf.line(m, y_hdr + 18.0, m + w_b1, y_hdr + 18.0)
            b1_rows = [
                ("CLIENTE:", project.get("client", "")),
                ("CÓDIGO:", cfg.get("project_code", "")),
                ("PROYECTO:", project.get("name", "")),
            ]
            ry = y_hdr + 18.0
            for lbl, val in b1_rows:
                rh = 6.0 if lbl != "PROYECTO:" else 8.0
                pdf.set_xy(m + 1.2, ry + 1.0)
                pdf.set_font("Helvetica", "B", 6.6)
                pdf.cell(17.5, 3.6, _pdf_safe(lbl))
                pdf.set_font("Helvetica", "", 6.8)
                pdf.multi_cell(w_b1 - 20.0, 3.3, _pdf_safe(str(val)[:76]))
                ry += rh
                if ry < y_hdr + h_hdr - 1:
                    pdf.line(m, ry, m + w_b1, ry)

            # B2: Localización, Fechas, Personal
            x2 = m + w_b1
            pdf.rect(x2, y_hdr, w_b2, h_hdr)
            b2_rows = [
                ("LOCALIZACIÓN:", project.get("location", "")),
                ("FECHA COMIENZO:", cfg.get("date_start") or bh.get("drilling_date", "")),
                ("FECHA FINAL:", cfg.get("date_end") or bh.get("drilling_date", "")),
                ("ING. / INSPECTOR:", cfg.get("inspector_name") or project.get("responsible", "")),
                ("GEÓLOGO:", cfg.get("geologist_name") or "-"),
                ("REVISÓ:", cfg.get("reviewer_name") or "-"),
            ]
            rh2 = h_hdr / len(b2_rows)
            for idx_r, (lbl, val) in enumerate(b2_rows):
                ry = y_hdr + idx_r * rh2
                if idx_r > 0:
                    pdf.line(x2, ry, x2 + w_b2, ry)
                pdf.set_xy(x2 + 1.5, ry + 1.3)
                pdf.set_font("Helvetica", "B", 6.6)
                pdf.cell(28, 3.8, _pdf_safe(lbl))
                pdf.set_font("Helvetica", "", 6.8)
                pdf.cell(w_b2 - 30.5, 3.8, _pdf_safe(str(val)[:52]))

            # B3: COORDENADAS
            x3 = x2 + w_b2
            pdf.rect(x3, y_hdr, w_b3, h_hdr)
            pdf.set_fill_color(236, 241, 247)
            pdf.set_xy(x3, y_hdr)
            pdf.set_font("Helvetica", "B", 7.0)
            pdf.cell(w_b3, 5.2, "COORDENADAS Y GEOMETRIA DE EXPLORACION", border=1, align="C", fill=True)
            b3_rows = [
                ("ORIGEN / CRS:", project.get("crs", "EPSG:9377")),
                ("ESTE (m):", f"{float(bh['easting']):,.2f}" if bh.get("easting") is not None else "-"),
                ("NORTE (m):", f"{float(bh['northing']):,.2f}" if bh.get("northing") is not None else "-"),
                ("COTA (msnm):", f"{elev_top:,.2f} m"),
                ("INSTRUMENTO:", cfg.get("gps_instrument", "GNSS RTK")),
                ("PROF. TOTAL (m):", f"{depth_tot:.2f} m  |  NSR-10: {an.get('nsr10_profile', '-')}"),
            ]
            rh3 = (h_hdr - 5.2) / len(b3_rows)
            for idx_r, (lbl, val) in enumerate(b3_rows):
                ry = y_hdr + 5.2 + idx_r * rh3
                if idx_r > 0:
                    pdf.line(x3, ry, x3 + w_b3, ry)
                pdf.set_xy(x3 + 1.5, ry + 0.9)
                pdf.set_font("Helvetica", "B", 6.5)
                pdf.cell(27, 3.6, _pdf_safe(lbl))
                pdf.set_font("Helvetica", "", 6.8)
                pdf.cell(w_b3 - 29.5, 3.6, _pdf_safe(val))

            # B4: PERFORACIÓN + HOJA + LOGO CLIENTE + TALADRO / REV
            x4 = x3 + w_b3
            pdf.rect(x4, y_hdr, w_b4, h_hdr)
            pdf.set_fill_color(20, 52, 82)
            pdf.set_text_color(255, 255, 255)
            pdf.set_xy(x4, y_hdr)
            pdf.set_font("Helvetica", "B", 8.8)
            pdf.cell(w_b4 * 0.62, 8.0, _pdf_safe(f"SONDEO: {bh.get('name', 'P-01')}"), border=1, align="C", fill=True)
            pdf.set_fill_color(13, 79, 67)
            pdf.set_font("Helvetica", "B", 7.6)
            pdf.cell(w_b4 * 0.38, 8.0, f"HOJA {p_idx + 1} DE {n_pages}", border=1, align="C", fill=True)

            pdf.set_text_color(17, 24, 39)
            _place_img_fit(pdf, cfg.get("logo_client_b64"), x4 + 3, y_hdr + 9.0, w_b4 - 6, 12.0)
            pdf.line(x4, y_hdr + 22.0, x4 + w_b4, y_hdr + 22.0)
            b4_rows = [
                ("TALADRO:", cfg.get("rig_equipment") or bh.get("drilling_method", "")),
                ("ORIENTACIÓN:", cfg.get("orientation", "Vertical (-90 deg)")),
                ("REVISIÓN:", f"{cfg.get('revision', 'Rev. 0')}  |  Em={bh.get('hammer_efficiency_pct', 60):.0f}%"),
            ]
            rh4 = (h_hdr - 22.0) / len(b4_rows)
            for idx_r, (lbl, val) in enumerate(b4_rows):
                ry = y_hdr + 22.0 + idx_r * rh4
                if idx_r > 0:
                    pdf.line(x4, ry, x4 + w_b4, ry)
                pdf.set_xy(x4 + 1.5, ry + 0.8)
                pdf.set_font("Helvetica", "B", 6.4)
                pdf.cell(20, 3.6, _pdf_safe(lbl))
                pdf.set_font("Helvetica", "", 6.5)
                pdf.cell(w_b4 - 22.5, 3.6, _pdf_safe(str(val)[:36]))

            # ---- ENCABEZADO DE COLUMNAS (14 mm) ----
            y_th = y_hdr + h_hdr
            h_th = 14.0
            pdf.set_fill_color(236, 241, 247)
            pdf.set_text_color(17, 24, 39)
            for key, label, cw in cols:
                x0, _ = col_x[key]
                pdf.rect(x0, y_th, cw, h_th, style="FD")
                if key == "graph":
                    # Sub-leyenda de escalas dentro del encabezado gráfico
                    pdf.set_xy(x0, y_th + 0.8)
                    pdf.set_font("Helvetica", "B", 6.2)
                    pdf.cell(cw, 3.5, "SPT N / N60 (0-100)  |  LP-w-LL (%)", align="C")
                    pdf.set_xy(x0 + 1, y_th + 4.8)
                    pdf.set_font("Helvetica", "", 5.4)
                    pdf.set_text_color(20, 83, 136)
                    pdf.cell(cw - 2, 3.0, "[o--] N campo   [s-] N60   [|-|] LP-LL   [D] w%", align="C")
                    pdf.set_text_color(17, 24, 39)
                    # Eje numérico 0 20 40 60 80 100
                    pdf.line(x0, y_th + 9.2, x0 + cw, y_th + 9.2)
                    pdf.set_font("Helvetica", "", 5.6)
                    for tick_v in (0, 20, 40, 60, 80, 100):
                        tx = x0 + 2.0 + (cw - 4.0) * (tick_v / 100.0)
                        pdf.line(tx, y_th + 9.2, tx, y_th + 10.6)
                        pdf.set_xy(tx - 3.5, y_th + 10.5)
                        pdf.cell(7.0, 3.0, str(tick_v), align="C")
                else:
                    pdf.set_xy(x0 + 0.3, y_th + (4.8 if "\n" not in label else 3.2))
                    pdf.set_font("Helvetica", "B", 5.5 if len(label) >= 9 and "\n" not in label else 6.0)
                    pdf.multi_cell(cw - 0.6, 3.2, _pdf_safe(label), align="C")

            # ---- CUERPO DE DATOS (175 mm) ----
            y_body = y_th + h_th
            h_body = 175.0
            mm_per_m = h_body / m_per_page

            def z_to_y(z: float) -> float:
                return y_body + max(0.0, min(m_per_page, z - z_top)) * mm_per_m

            # Marco de columnas verticales
            for key, _, cw in cols:
                x0, _ = col_x[key]
                pdf.rect(x0, y_body, cw, h_body)

            # 1. Escalas de profundidad izquierda y derecha (ticks cada 0.2 m, etiquetas cada 1.0 m)
            x_pl, w_pl = col_x["prof_l"]
            x_pr, w_pr = col_x["prof_r"]
            pdf.set_font("Helvetica", "", 6.2)
            pdf.set_draw_color(100, 116, 139)
            z_cur = z_top
            step_idx = 0
            while z_cur <= z_bot + 1e-6:
                yy = z_to_y(z_cur)
                is_major = step_idx % 5 == 0
                tick_l = 3.2 if is_major else 1.5
                pdf.line(x_pl + w_pl - tick_l, yy, x_pl + w_pl, yy)
                pdf.line(x_pr, yy, x_pr + tick_l, yy)
                if is_major and z_cur > z_top + 1e-6 and z_cur < z_bot - 1e-6:
                    pdf.set_xy(x_pl + 0.4, yy - 1.8)
                    lbl_pl = f"{z_cur:.1f}/{elev_top - z_cur:.1f}" if show_elev else f"{z_cur:.1f}"
                    pdf.set_font("Helvetica", "", 5.1 if show_elev else 6.2)
                    pdf.cell(w_pl - 3.6, 3.5, lbl_pl, align="R")
                    pdf.set_font("Helvetica", "", 6.2)
                    pdf.set_xy(x_pr + 3.2, yy - 1.8)
                    pdf.cell(w_pr - 3.5, 3.5, f"{z_cur:.1f}", align="L")
                z_cur = round(z_cur + 0.2, 2)
                step_idx += 1
            pdf.set_draw_color(30, 41, 59)

            # 2. Estratos: Litología + USCS + Descripción + Elevaciones
            x_uscs, w_uscs = col_x["uscs"]
            x_lito, w_lito = col_x["lito"]
            x_desc, w_desc = col_x["desc"]
            x_rev, w_rev = col_x.get("rev", (0.0, 0.0))

            for st in sorted(bh.get("strata") or [], key=lambda r: float(r.get("depth_from_m", 0))):
                d0 = float(st.get("depth_from_m", 0))
                d1 = min(float(st.get("depth_to_m", 0)), depth_tot)
                if d1 <= z_top or d0 >= z_bot:
                    continue
                c0 = max(d0, z_top)
                c1 = min(d1, z_bot)
                y0, y1 = z_to_y(c0), z_to_y(c1)
                sh = max(1.0, y1 - y0)

                _draw_lithology_patch_pdf(pdf, x_lito, y0, w_lito, sh, st.get("uscs", ""))
                pdf.rect(x_uscs, y0, w_uscs, sh)
                pdf.set_xy(x_uscs, y0 + max(0.2, sh * 0.5 - 2.0))
                uc_lbl = str(st.get("uscs", ""))
                pdf.set_font("Helvetica", "B", 5.3 if len(uc_lbl) > 5 else 6.8)
                pdf.cell(w_uscs, 4.0, _pdf_safe(uc_lbl), align="C")

                # Separador estratigráfico en descripción
                pdf.line(x_desc, y1, x_desc + w_desc, y1)
                if sh >= 5.0:
                    pdf.set_xy(x_desc + 1.5, y0 + 1.0)
                    pdf.set_font("Helvetica", "B", 6.4)
                    pdf.cell(w_desc - 20.0, 3.3, _pdf_safe(f"De {d0:.2f} m a {d1:.2f} m ({uc_lbl}):"), new_x=XPos.LEFT, new_y=YPos.NEXT)
                    pdf.set_x(x_desc + 1.5)
                    pdf.set_font("Helvetica", "", 6.4)
                    max_chars = int((sh - 4.0) / 3.0) * 52
                    desc_txt = str(st.get("description") or "").strip()[: max(40, max_chars)]
                    pdf.multi_cell(w_desc - 3.0, 3.0, _pdf_safe(desc_txt))
                # Etiqueta de cota en límite inferior del estrato
                if d1 <= z_bot:
                    elev_bot = elev_top - d1
                    pdf.set_xy(x_desc + w_desc - 24.5, max(y0, y1 - 3.5))
                    pdf.set_font("Helvetica", "I", 5.8)
                    pdf.set_text_color(71, 85, 105)
                    pdf.cell(23.5, 3.2, f"Cota {elev_bot:.2f} m", align="R")
                    pdf.set_text_color(17, 24, 39)

            # Revestimiento a lo largo de columna
            if z_top < depth_tot:
                y_end_bh = z_to_y(min(depth_tot, z_bot))
                if w_rev > 0:
                    pdf.set_xy(x_rev + 0.5, y_body + 4.0)
                    pdf.set_font("Helvetica", "", 6.0)
                    pdf.multi_cell(w_rev - 1.0, 3.2, _pdf_safe(cfg.get("casing_type", "HW/NW")), align="C")
                if depth_tot <= z_bot:
                    pdf.set_fill_color(241, 245, 249)
                    pdf.rect(x_desc, y_end_bh, w_desc, 5.5, style="FD")
                    pdf.set_xy(x_desc, y_end_bh + 0.8)
                    pdf.set_font("Helvetica", "B", 6.8)
                    pdf.cell(w_desc, 4.0, _pdf_safe(f"FIN DE PERFORACION A {depth_tot:.2f} m  (Cota {elev_top - depth_tot:.2f} m)"), align="C")

            # Nivel Freático (triángulo invertido azul en columna descripción)
            if zw is not None and z_top <= float(zw) <= z_bot:
                yw = z_to_y(float(zw))
                pdf.set_draw_color(2, 132, 199)
                pdf.set_line_width(0.45)
                pdf.line(x_lito, yw, x_desc + w_desc, yw)
                pdf.set_fill_color(2, 132, 199)
                pdf.polygon([(x_desc + 2.0, yw - 2.6), (x_desc + 5.6, yw - 2.6), (x_desc + 3.8, yw)], style="F")
                pdf.set_xy(x_desc + 6.5, yw - 3.6)
                pdf.set_font("Helvetica", "B", 6.2)
                pdf.set_text_color(2, 132, 199)
                pdf.cell(32, 3.4, f"N.F. = {float(zw):.2f} m")
                pdf.set_text_color(17, 24, 39)
                pdf.set_draw_color(30, 41, 59)
                pdf.set_line_width(0.2)

            # 3. Ensayos SPT / Muestras / RQD / Lab Summary
            an_by_z = {round(float(t["depth_m"]), 2): t for t in (an.get("tests") or [])}
            samples_by_z = bh.get("samples") or []
            x_rec, w_rec = col_x["recup"]
            x_msym, w_msym = col_x["m_sym"]
            x_mnum, w_mnum = col_x["m_num"]
            x_golp, w_golp = col_x["golpes"]
            x_sist, w_sist = col_x.get("sist", (0.0, 0.0))
            x_rqd, w_rqd = col_x["rqd"]
            x_lab, w_lab = col_x["lab"]

            for rt in sorted(bh.get("spt_tests") or [], key=lambda r: float(r.get("depth_m", 0))):
                z = float(rt.get("depth_m", 0))
                if not (z_top <= z <= z_bot):
                    continue
                yy = z_to_y(z)
                ta = an_by_z.get(round(z, 2), {})
                # Símbolo de muestra
                is_rock = rt.get("rqd_pct") is not None and float(rt.get("rqd_pct") or 0) > 0
                stype = "N" if is_rock else "SS"
                _draw_sample_symbol_pdf(pdf, x_msym, max(y_body + 0.5, yy - 1.8), w_msym, 3.6, stype)

                # Recuperación %
                tcr = rt.get("tcr_pct")
                if tcr is not None:
                    pdf.set_xy(x_rec, yy - 1.8)
                    pdf.set_font("Helvetica", "", 6.2)
                    pdf.cell(w_rec, 3.6, f"{float(tcr):.0f}%", align="C")

                # Muestra No.
                scode = rt.get("sample_code") or f"S-{z:.1f}"
                pdf.set_xy(x_mnum, yy - 1.8)
                pdf.set_font("Helvetica", "B", 6.2)
                pdf.cell(w_mnum, 3.6, _pdf_safe(scode), align="C")

                # Golpes n1-n2-n3 (N)
                n_str = f"{rt.get('n1', '-')}-{rt.get('n2', '-')}-{rt.get('n3', '-')}"
                n_disp = ta.get("n_display", "-")
                pdf.set_xy(x_golp, yy - 1.8)
                pdf.set_font("Helvetica", "", 5.9)
                pdf.cell(w_golp, 3.6, _pdf_safe(f"{n_str} ({n_disp})"), align="C")

                # Sistema / Diámetro
                if w_sist > 0:
                    pdf.set_xy(x_sist, yy - 1.8)
                    pdf.set_font("Helvetica", "", 5.8)
                    pdf.cell(w_sist, 3.6, "NQ" if is_rock else "SPT", align="C")

                # Mini barra RQD %
                rqd_v = rt.get("rqd_pct")
                if rqd_v is not None:
                    rv = max(0.0, min(100.0, float(rqd_v)))
                    bar_w = (w_rqd - 2.0) * (rv / 100.0)
                    pdf.set_fill_color(13, 79, 67)
                    pdf.rect(x_rqd + 1.0, yy - 1.4, bar_w, 2.8, style="F")
                    pdf.set_xy(x_rqd, yy - 1.8)
                    pdf.set_font("Helvetica", "B", 5.6)
                    pdf.set_text_color(255, 255, 255) if rv > 48 else pdf.set_text_color(17, 24, 39)
                    pdf.cell(w_rqd, 3.6, f"{rv:.0f}%", align="C")
                    pdf.set_text_color(17, 24, 39)

                # Resumen Laboratorio inline (2 líneas limpias sin truncar)
                line1, line2 = [], []
                if rt.get("moisture_pct") is not None:
                    line1.append(f"w={float(rt['moisture_pct']):.1f}%")
                if rt.get("ll_pct") is not None or rt.get("lp_pct") is not None:
                    line1.append(f"LL/LP={rt.get('ll_pct', '-')}/{rt.get('lp_pct', '-')}")
                if rt.get("qu_kpa") is not None:
                    line2.append(f"qu={float(rt['qu_kpa']):.0f}kPa")
                if ta.get("n60") is not None:
                    line2.append(f"N60={ta['n60']}")
                lab_txt = "\n".join(x for x in (" | ".join(line1), " | ".join(line2)) if x)
                if lab_txt:
                    pdf.set_xy(x_lab + 1.0, yy - 2.8)
                    pdf.set_font("Helvetica", "", 5.6)
                    pdf.multi_cell(w_lab - 2.0, 2.8, _pdf_safe(lab_txt))

            # Muestras Shelby / especiales registradas en samples
            for smp in samples_by_z:
                z0 = float(smp.get("depth_from_m", 0))
                z1 = float(smp.get("depth_to_m", z0 + 0.5))
                if z1 <= z_top or z0 >= z_bot:
                    continue
                if "shelby" in str(smp.get("type", "")).lower():
                    y0 = z_to_y(max(z0, z_top))
                    y1 = z_to_y(min(z1, z_bot))
                    _draw_sample_symbol_pdf(pdf, x_msym, y0, w_msym, max(3.5, y1 - y0), "SH")
                    pdf.set_xy(x_mnum, y0)
                    pdf.set_font("Helvetica", "B", 6.0)
                    pdf.cell(w_mnum, 3.5, _pdf_safe(smp.get("code", "SH")), align="C")

            # Ensayos In-Situ Complementarios (CPTu, Veleta, DCP, Lefranc, PMT, Is50) inline en columna Lab/In-Situ
            insitu_rows = an.get("insitu_tests") or analyze_insitu_tests(bh.get("insitu_tests"))
            for isr in insitu_rows:
                iz = float(isr.get("depth_m", 0.0))
                if not (z_top <= iz <= z_bot):
                    continue
                iy = z_to_y(iz)
                pdf.set_text_color(13, 79, 67)
                pdf.set_xy(x_lab + 1.0, max(y_body + 0.6, iy - 2.4))
                pdf.set_font("Helvetica", "B", 5.5)
                tag_txt = f"[{isr['short']}] {isr['primary_reading']} | {isr['derived_summary']}"
                pdf.multi_cell(w_lab - 2.0, 2.7, _pdf_safe(tag_txt[:68]))
                pdf.set_text_color(17, 24, 39)

            # 4. Gráfico compuesto gINT alineado
            x_g, w_g = col_x["graph"]
            g_png = _render_gint_combined_plot_png(bh, an, z_top, z_bot, w_g - 0.6, h_body - 0.6)
            pdf.image(io.BytesIO(g_png), x=x_g + 0.3, y=y_body + 0.3, w=w_g - 0.6, h=h_body - 0.6)

            # 5. Columna Piezómetro / Pozo (gint_piezo) o Registro Fotográfico embebido (gint_tabloid)
            if piezo_mode and "well" in col_x:
                x_wl, w_wl = col_x["well"]
                x_wd, w_wd = col_x["well_desc"]
                w_intervals = bh.get("well_construction") or []
                _draw_well_construction_pdf(pdf, x_wl, y_body, w_wl, z_top, z_bot, z_to_y, w_intervals)
                pipe_labels = {
                    "blank_pvc": "Tuberia ciega PVC",
                    "screen_slotted": "Filtro ranurado PVC",
                    "piezo_tip": "Punta piezometro Casagrande",
                    "steel_casing": "Revestimiento acero",
                    "none": "Sin tuberia",
                }
                bf_labels = {
                    "cement_grout": "Lechada de cemento",
                    "bentonite_seal": "Sello de bentonita",
                    "silica_sand": "Empaque arena silice",
                    "gravel_pack": "Empaque de grava",
                    "native_backfill": "Material propio",
                }
                for iv in sorted(w_intervals, key=lambda r: float(r.get("depth_from_m", 0))):
                    d0, d1 = float(iv.get("depth_from_m", 0)), float(iv.get("depth_to_m", 0))
                    if d1 <= z_top or d0 >= z_bot:
                        continue
                    y0, y1 = z_to_y(max(d0, z_top)), z_to_y(min(d1, z_bot))
                    pdf.line(x_wd, y1, x_wd + w_wd, y1)
                    if y1 - y0 >= 4.5:
                        p_lbl = pipe_labels.get(str(iv.get("pipe_type", "")).lower(), "PVC")
                        b_lbl = bf_labels.get(str(iv.get("backfill_type", "")).lower(), "Sello")
                        diam = iv.get("diameter_mm")
                        d_txt = f" (D={float(diam):.0f}mm)" if diam else ""
                        pdf.set_xy(x_wd + 1.5, y0 + 0.8)
                        pdf.set_font("Helvetica", "B", 6.0)
                        pdf.cell(w_wd - 3.0, 3.0, _pdf_safe(f"{d0:.2f}-{d1:.2f} m: {p_lbl}{d_txt}"), new_x=XPos.LEFT, new_y=YPos.NEXT)
                        pdf.set_x(x_wd + 1.5)
                        pdf.set_font("Helvetica", "", 5.8)
                        note_s = f"Anular: {b_lbl}. {iv.get('note', '')}".strip()
                        pdf.multi_cell(w_wd - 3.0, 2.8, _pdf_safe(note_s[:130]))
            elif "fotos" in col_x:
                x_ph, w_ph = col_x["fotos"]
                page_photos = [
                    ph for ph in (bh.get("photos") or [])
                    if z_top - 0.1 <= float(ph.get("depth_m", 0.0)) < z_bot
                ]
                if page_photos:
                    slot_h = min(46.0, (h_body - 6.0) / max(len(page_photos), 1))
                    for idx_p, ph in enumerate(page_photos[:4]):
                        py = y_body + 3.0 + idx_p * slot_h
                        pdf.set_draw_color(180, 190, 202)
                        pdf.rect(x_ph + 1.5, py, w_ph - 3.0, slot_h - 3.0)
                        _place_img_fit(pdf, ph.get("data_uri"), x_ph + 2.2, py + 0.8, w_ph - 4.4, slot_h - 9.5)
                        pdf.set_xy(x_ph + 1.8, py + slot_h - 8.4)
                        pdf.set_font("Helvetica", "B", 5.6)
                        pdf.cell(w_ph - 3.6, 3.2, _pdf_safe(f"CAJA: {str(ph.get('title', ''))[:32]}"), align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
                        pdf.set_x(x_ph + 1.8)
                        pdf.set_font("Helvetica", "", 5.5)
                        pdf.cell(w_ph - 3.6, 2.8, _pdf_safe(f"Prof. ref: {float(ph.get('depth_m', 0)):.2f} m"), align="C")
                    pdf.set_draw_color(30, 41, 59)
                else:
                    pdf.set_xy(x_ph + 2, y_body + 10)
                    pdf.set_font("Helvetica", "I", 6.2)
                    pdf.set_text_color(120, 132, 146)
                    pdf.multi_cell(w_ph - 4, 3.5, "Sin fotografias registradas en este intervalo de profundidad.", align="C")
                    pdf.set_text_color(17, 24, 39)

            # 6. Observaciones / Nivel de Agua
            x_ob, w_ob = col_x["obs"]
            obs_lines = []
            if p_idx == 0:
                if bh.get("observations"):
                    obs_lines.append(f"Obs. Campo:\n{bh.get('observations')}")
                if zw is not None:
                    obs_lines.append(f"Nivel Freatico:\nN.F. = {float(zw):.2f} m")
                if cfg.get("water_level_am") or cfg.get("water_level_pm"):
                    obs_lines.append(f"Lecturas N.A.:\n6 AM: {cfg.get('water_level_am') or '-'}\n6 PM: {cfg.get('water_level_pm') or '-'}")
                if an.get("nsr10_profile"):
                    obs_lines.append(f"NSR-10 A.2.4:\nPerfil {an['nsr10_profile']}\nN_bar = {an.get('nsr10_n_bar', '-')}")
            if p_idx < n_pages - 1:
                obs_lines.append(f"(Continua en Hoja {p_idx + 2} de {n_pages})")
            else:
                obs_lines.append(f"Fin de perforacion:\n{depth_tot:.2f} m")
            pdf.set_xy(x_ob + 1.5, y_body + 2.5)
            pdf.set_font("Helvetica", "", 6.2)
            pdf.multi_cell(w_ob - 3.0, 3.3, _pdf_safe("\n\n".join(obs_lines)))

            # ---- PIE DE PÁGINA: LEYENDA + CONVENCIONES + FIRMAS (36.4 mm) ----
            y_ft = y_body + h_body
            h_ft = usable_h - h_hdr - h_th - h_body  # 36.4 mm
            w_leg = 114.0
            w_conv = 152.0
            w_sigs = usable_w - w_leg - w_conv  # 149.8 mm

            # Leyenda
            pdf.rect(m, y_ft, w_leg, h_ft)
            pdf.set_fill_color(236, 241, 247)
            pdf.set_xy(m, y_ft)
            pdf.set_font("Helvetica", "B", 6.5)
            pdf.cell(w_leg, 4.5, "LEYENDA DE MUESTREO Y LITOLOGIA", border=1, align="C", fill=True)
            _draw_sample_symbol_pdf(pdf, m + 3, y_ft + 6.5, 7, 4.2, "SS")
            pdf.set_xy(m + 11, y_ft + 6.5)
            pdf.set_font("Helvetica", "", 6.0)
            pdf.cell(44, 4.2, "Cuchara SPT / Alterada")
            _draw_sample_symbol_pdf(pdf, m + 56, y_ft + 6.5, 7, 4.2, "SH")
            pdf.set_xy(m + 64, y_ft + 6.5)
            pdf.cell(48, 4.2, "Tubo Shelby (Inalterada)")
            _draw_sample_symbol_pdf(pdf, m + 3, y_ft + 12.5, 7, 4.2, "N")
            pdf.set_xy(m + 11, y_ft + 12.5)
            pdf.cell(44, 4.2, "Nucleo de Roca (HQ / NQ)")
            pdf.set_fill_color(2, 132, 199)
            pdf.polygon([(m + 58, y_ft + 13.0), (m + 62, y_ft + 13.0), (m + 60, y_ft + 16.0)], style="F")
            pdf.set_xy(m + 64, y_ft + 12.5)
            pdf.cell(48, 4.2, "Nivel Freatico (N.F.)")

            # Muestras USCS usadas en este sondeo
            used_uscs = list(dict.fromkeys(str(s.get("uscs", "")) for s in (bh.get("strata") or [])))[:6]
            sx_u = m + 3.0
            sy_u = y_ft + 19.5
            for idx_u, ucode in enumerate(used_uscs):
                ux = sx_u + (idx_u % 3) * 36.5
                uy = sy_u + (idx_u // 3) * 7.5
                _draw_lithology_patch_pdf(pdf, ux, uy, 8.0, 5.2, ucode)
                pdf.set_xy(ux + 9.2, uy + 0.6)
                pdf.set_font("Helvetica", "B", 5.8)
                pdf.cell(26.0, 4.0, _pdf_safe(ucode))

            # Convenciones
            xc = m + w_leg
            pdf.rect(xc, y_ft, w_conv, h_ft)
            pdf.set_fill_color(236, 241, 247)
            pdf.set_xy(xc, y_ft)
            pdf.set_font("Helvetica", "B", 6.5)
            pdf.cell(w_conv, 4.5, "CONVENCIONES Y NORMATIVA VIGENTE", border=1, align="C", fill=True)
            conv_txt = (
                "CAMPO: SPT segun ASTM D1586 / INV E-111-22 (Martillo 63.5 kg, caida 0.76 m). "
                "N = N2 + N3 (golpes/30 cm); R = Rechazo (>=50 golpes en 15 cm). "
                "TCR = Recuperacion Total (%); RQD = Indice de Calidad de Roca (ASTM D6032). "
                "Clasificacion de suelos segun ASTM D2487 (USCS) y NSR-10 Titulo A.2.4.\n"
                "LABORATORIO: w% = Humedad Natural (INV E-122-22); LL/LP = Limites de Atterberg "
                "(INV E-125/126-22); qu = Compresion Inconfinada (INV E-152-22); "
                "N60 y (N1)60 corregidos por energia (CE), longitud de varilla (CR) y sobrecarga (CN)."
            )
            pdf.set_xy(xc + 2.0, y_ft + 5.6)
            pdf.set_font("Helvetica", "", 5.9)
            pdf.multi_cell(w_conv - 4.0, 3.25, _pdf_safe(conv_txt))

            # Firmas (4 roles: OPERADOR | DIGITALIZÓ | REVISÓ | APROBÓ)
            xs = xc + w_conv
            pdf.rect(xs, y_ft, w_sigs, h_ft)
            role_w = w_sigs / 4.0
            sign_roles = [
                ("OPERADOR", cfg.get("operator_name") or bh.get("operator", ""), cfg.get("sig_operator_b64")),
                ("DIGITALIZO", cfg.get("digitizer_name") or cfg.get("inspector_name", ""), None),
                ("REVISO", cfg.get("reviewer_name") or project.get("responsible", ""), cfg.get("sig_reviewer_b64")),
                ("APROBO", cfg.get("approver_name") or project.get("responsible", ""), cfg.get("sig_approver_b64")),
            ]
            for idx_s, (rlbl, rname, rsig) in enumerate(sign_roles):
                rx = xs + idx_s * role_w
                pdf.rect(rx, y_ft, role_w, h_ft)
                pdf.set_fill_color(236, 241, 247)
                pdf.set_xy(rx, y_ft)
                pdf.set_font("Helvetica", "B", 6.2)
                pdf.cell(role_w, 4.5, rlbl, border=1, align="C", fill=True)
                _place_img_fit(pdf, rsig, rx + 2.5, y_ft + 6.0, role_w - 5.0, h_ft - 16.5)
                pdf.line(rx + 3.0, y_ft + h_ft - 8.2, rx + role_w - 3.0, y_ft + h_ft - 8.2)
                pdf.set_xy(rx + 1.0, y_ft + h_ft - 7.6)
                pdf.set_font("Helvetica", "", 5.8)
                pdf.multi_cell(role_w - 2.0, 3.0, _pdf_safe(str(rname or "-")[:32]), align="C")

    return bytes(pdf.output())


# ==============================================================================
# PLANTILLA 2: REGISTRO DE PERFORACIÓN VERTICAL (CARTA — CONSULTORÍA INVIAS)
# ==============================================================================

def _export_campo_vertical_pdf(
    project: dict[str, Any],
    analyses: dict[str, dict[str, Any]],
    boreholes: list[dict[str, Any]],
) -> bytes:
    cfg = project.get("report_config") or {}
    pdf = FPDF(orientation="P", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=True, margin=12)
    m = 10.0
    pw = 215.9 - 2 * m  # 195.9 mm

    for bh in boreholes:
        an = analyses.get(str(bh.get("id")), {})
        pdf.add_page()
        pdf.set_draw_color(30, 41, 59)
        pdf.set_line_width(0.25)

        # Encabezado con Logo Empresa + Título + Logo Cliente / Control
        y = m
        h_top = 20.0
        w_l, w_r = 40.0, 44.0
        w_c = pw - w_l - w_r
        pdf.rect(m, y, w_l, h_top)
        if not _place_img_fit(pdf, cfg.get("logo_company_b64"), m + 2, y + 1.5, w_l - 4, h_top - 3):
            pdf.set_xy(m + 1.5, y + 5.0)
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.set_text_color(20, 52, 82)
            pdf.multi_cell(w_l - 3, 3.8, _pdf_safe(project.get("company_name", "BENCHLINE")), align="C")

        pdf.rect(m + w_l, y, w_c, h_top)
        pdf.set_text_color(17, 24, 39)
        pdf.set_xy(m + w_l, y + 2.5)
        pdf.set_font("Helvetica", "B", 10.0)
        pdf.cell(w_c, 5.2, "REGISTRO DE PERFORACION DE CAMPO", align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
        pdf.set_x(m + w_l)
        pdf.set_font("Helvetica", "", 7.5)
        pdf.set_text_color(71, 85, 105)
        pdf.cell(w_c, 4.2, "INVESTIGACION DEL SUBSUELO - SPT (INV E-111-22 / ASTM D1586)", align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
        pdf.set_x(m + w_l)
        pdf.set_font("Helvetica", "B", 7.8)
        pdf.set_text_color(20, 52, 82)
        pdf.cell(w_c, 4.5, _pdf_safe(f"[X] SONDEO    [ ] APIQUE    |    SONDEO No.: {bh.get('name', 'P-01')}"), align="C")

        xr = m + w_l + w_c
        pdf.rect(xr, y, w_r, h_top)
        has_cl = _place_img_fit(pdf, cfg.get("logo_client_b64"), xr + 2, y + 1.2, w_r - 4, 8.5)
        pdf.set_text_color(17, 24, 39)
        pdf.set_font("Helvetica", "B", 7.0)
        pdf.set_xy(xr + 1.5, y + (10.2 if has_cl else 2.8))
        pdf.cell(w_r - 3, 3.8, _pdf_safe(f"CODIGO: {cfg.get('project_code', '')}"), new_x=XPos.LEFT, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 6.8)
        pdf.set_x(xr + 1.5)
        pdf.cell(w_r - 3, 3.6, _pdf_safe(f"Fecha: {bh.get('drilling_date') or cfg.get('date_start', '')}"), new_x=XPos.LEFT, new_y=YPos.NEXT)
        if not has_cl:
            pdf.set_x(xr + 1.5)
            pdf.cell(w_r - 3, 3.6, _pdf_safe(f"Rev.: {cfg.get('revision', 'Rev. 0')}"), new_x=XPos.LEFT, new_y=YPos.NEXT)

        # Ficha Técnica de Campo
        y += h_top
        pdf.set_fill_color(241, 245, 249)
        zw_txt = f"{an['water_table_m']:.2f} m" if an.get("water_table_m") is not None else "No detectado"
        meta = [
            ("PROYECTO:", project.get("name", ""), "CLIENTE:", project.get("client", "")),
            ("LOCALIZACION:", f"{project.get('location', '')} ({cfg.get('municipality', '')})", "ABSCISA / REF.:", cfg.get("abscissa") or cfg.get("contract_ref", "-")),
            ("COORDENADAS:", f"{project.get('crs', 'EPSG:9377')}  E={bh.get('easting', '-')}  N={bh.get('northing', '-')}", "COTA / PROF.:", f"{bh.get('elevation_m', '-')} msnm  |  {bh.get('depth_total_m', '-')} m"),
            ("EQUIPO / MART.:", f"{cfg.get('rig_equipment', '')[:26]} ({cfg.get('hammer_weight_kg', 63.5)} kg / {cfg.get('drop_height_m', 0.76)} m)", "NIVEL FREATICO:", f"{zw_txt}  |  NSR-10: {an.get('nsr10_profile', '-')}"),
            ("OPERADOR:", cfg.get("operator_name") or bh.get("operator", "-"), "SUPERVISOR:", cfg.get("inspector_name") or project.get("responsible", "-")),
        ]
        for l1, v1, l2, v2 in meta:
            pdf.set_xy(m, y)
            pdf.set_font("Helvetica", "B", 6.8)
            pdf.cell(26, 4.9, _pdf_safe(l1), border=1, fill=True)
            pdf.set_font("Helvetica", "", 6.9)
            pdf.cell(77, 4.9, _pdf_safe(str(v1)[:48]), border=1)
            pdf.set_font("Helvetica", "B", 6.8)
            pdf.cell(26, 4.9, _pdf_safe(l2), border=1, fill=True)
            pdf.set_font("Helvetica", "", 6.9)
            pdf.cell(pw - 129, 4.9, _pdf_safe(str(v2)[:40]), border=1)
            y += 4.9

        insitu_rows = an.get("insitu_tests") or analyze_insitu_tests(bh.get("insitu_tests"))
        has_insitu = bool(insitu_rows) and bool(cfg.get("show_insitu_table", True))
        pdf.set_xy(m, y + 1.2)
        # Gráfica compuesta alta resolución ajustada para mantener hoja única con tabla In-Situ y firmas
        chart_bytes = _render_borehole_mpl_png(bh, an)
        if has_insitu:
            pdf.image(io.BytesIO(chart_bytes), x=m + 27.0, y=pdf.get_y(), w=pw - 54.0)
            pdf.set_y(pdf.get_y() + 72.5)
        else:
            pdf.image(io.BytesIO(chart_bytes), x=m + 14.0, y=pdf.get_y(), w=pw - 28.0)
            pdf.set_y(pdf.get_y() + 85.0)

        # Tabla 1: Registro Estratos + Muestras
        pdf.set_font("Helvetica", "B", 7.8)
        pdf.set_fill_color(20, 52, 82)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(pw, 5.0, "1. PERFIL ESTRATIGRAFICO Y DESCRIPCION LITOLOGICA", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
        pdf.set_text_color(17, 24, 39)
        pdf.set_fill_color(236, 241, 247)
        pdf.set_font("Helvetica", "B", 7.0)
        for txt, wc in [("De (m)", 16), ("A (m)", 16), ("USCS", 18), ("Revest.", 18), ("Descripcion del Material y Observaciones", pw - 68)]:
            pdf.cell(wc, 4.6, txt, border=1, align="C", fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", "", 6.8)
        r_h1 = 4.2 if has_insitu else 4.8
        for st in bh.get("strata") or []:
            pdf.cell(16, r_h1, f"{float(st.get('depth_from_m', 0)):.2f}", border=1, align="R")
            pdf.cell(16, r_h1, f"{float(st.get('depth_to_m', 0)):.2f}", border=1, align="R")
            pdf.cell(18, r_h1, _pdf_safe(st.get("uscs", "")), border=1, align="C")
            pdf.cell(18, r_h1, _pdf_safe(cfg.get("casing_type", "HW/NW")[:10]), border=1, align="C")
            pdf.cell(pw - 68, r_h1, _pdf_safe(str(st.get("description", ""))[:88]), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.ln(1.5)
        # Tabla 2: Golpes 6"/12"/18", Recup, RQD, N60, (N1)60
        pdf.set_font("Helvetica", "B", 7.8)
        pdf.set_fill_color(20, 52, 82)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(pw, 5.0, "2. ENSAYOS DE PENETRACION ESTANDAR (SPT), RECUPERACION Y RQD", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
        pdf.set_text_color(17, 24, 39)
        pdf.set_fill_color(236, 241, 247)
        pdf.set_font("Helvetica", "B", 6.8)
        tcols = [
            ("Prof (m)", 15), ("Muestra", 16), ("USCS", 14), ('6"/12"/18"', 24),
            ("N", 12), ("N60", 14), ("(N1)60", 16), ("sigma'v", 18),
            ("Recup%", 15), ("RQD%", 14), ("w%", 14), ("Phi / Cu est.", pw - 172),
        ]
        for txt, wc in tcols:
            pdf.cell(wc, 4.8, txt, border=1, align="C", fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", "", 6.8)
        raw_by_z = {round(float(r.get("depth_m", 0)), 2): r for r in (bh.get("spt_tests") or [])}
        for t in an.get("tests") or []:
            rt = raw_by_z.get(round(float(t["depth_m"]), 2), {})
            est = f"phi={t['phi_est_deg']} deg" if t.get("phi_est_deg") is not None else (f"cu={t['cu_est_kpa']} kPa" if t.get("cu_est_kpa") is not None else "-")
            vals = [
                f"{t['depth_m']:.2f}",
                rt.get("sample_code", "-"),
                t["uscs"],
                f"{t.get('n1') or '-'}/{t.get('n2') or '-'}/{t.get('n3') or '-'}",
                t["n_display"],
                f"{t['n60']:.1f}" if t.get("n60") is not None else "-",
                f"{t['n1_60']:.1f}" if t.get("n1_60") is not None else "-",
                f"{t['sigma_eff_kpa']:.1f}",
                f"{t['tcr_pct']:.0f}" if t.get("tcr_pct") is not None else "-",
                f"{t['rqd_pct']:.0f}" if t.get("rqd_pct") is not None else "-",
                f"{float(rt['moisture_pct']):.1f}" if rt.get("moisture_pct") is not None else "-",
                est,
            ]
            r_h2 = 4.0 if has_insitu else 4.4
            for idx_c, ((_, wc), v) in enumerate(zip(tcols, vals)):
                pdf.set_font("Helvetica", "", 5.4 if (idx_c == 2 and len(str(v)) > 5) else 6.6)
                pdf.cell(wc, r_h2, _pdf_safe(v), border=1, align="C")
            pdf.ln()

        # Tabla 3 opcional: Ensayos In-Situ Complementarios (CPTu / Veleta / DCP / Lefranc / PMT / Is50)
        if has_insitu:
            pdf.ln(1.5)
            if pdf.get_y() > 235:
                pdf.add_page()
            pdf.set_font("Helvetica", "B", 7.6)
            pdf.set_fill_color(13, 79, 67)
            pdf.set_text_color(255, 255, 255)
            pdf.cell(pw, 4.8, "3. ENSAYOS IN-SITU COMPLEMENTARIOS (CPTu / VELETA / DCP / PERMEABILIDAD / Is50)", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
            pdf.set_text_color(17, 24, 39)
            pdf.set_fill_color(236, 241, 247)
            pdf.set_font("Helvetica", "B", 6.6)
            icols = [("Prof (m)", 14), ("Metodo", 28), ("Norma", 34), ("Lectura Campo", 44), ("Resultado Derivado", 41), ("Clasificacion", pw - 161)]
            for txt, wc in icols:
                pdf.cell(wc, 4.3, txt, border=1, align="C", fill=True)
            pdf.ln()
            pdf.set_font("Helvetica", "", 6.2)
            for isr in insitu_rows:
                ivals = [
                    f"{isr['depth_m']:.2f}",
                    isr["method_label"][:24],
                    isr["standard"][:26],
                    isr["primary_reading"][:32],
                    isr["derived_summary"][:30],
                    isr["classification"][:26],
                ]
                for (_, wc), v in zip(icols, ivals):
                    pdf.cell(wc, 3.9, _pdf_safe(v), border=1, align="C")
                pdf.ln()

        # Observaciones + Firmas
        pdf.ln(1.2)
        if pdf.get_y() > 248:
            pdf.add_page()
        pdf.set_font("Helvetica", "I", 7.0)
        pdf.multi_cell(pw, 3.8, _pdf_safe(f"Observaciones: {bh.get('observations') or 'Sin observaciones adicionales.'}"))
        pdf.ln(1.5)
        sig_y = pdf.get_y()
        sw = pw / 4.0
        for idx_s, (lbl, nm, sg) in enumerate([
            ("OPERADOR", cfg.get("operator_name") or bh.get("operator", "-"), cfg.get("sig_operator_b64")),
            ("INSPECTOR", cfg.get("inspector_name") or "-", None),
            ("REVISO", cfg.get("reviewer_name") or project.get("responsible", "-"), cfg.get("sig_reviewer_b64")),
            ("APROBO", cfg.get("approver_name") or project.get("responsible", "-"), cfg.get("sig_approver_b64")),
        ]):
            sx = m + idx_s * sw
            pdf.rect(sx, sig_y, sw, 20.0)
            pdf.set_fill_color(241, 245, 249)
            pdf.set_xy(sx, sig_y)
            pdf.set_font("Helvetica", "B", 6.4)
            pdf.cell(sw, 4.2, lbl, border=1, align="C", fill=True)
            _place_img_fit(pdf, sg, sx + 4, sig_y + 4.8, sw - 8, 9.5)
            pdf.set_xy(sx + 1, sig_y + 15.2)
            pdf.set_font("Helvetica", "", 6.2)
            pdf.cell(sw - 2, 3.8, _pdf_safe(str(nm)[:28]), align="C")

    return bytes(pdf.output())


# ==============================================================================
# PLANTILLA 3: PERFIL DE APIQUE / CALICATA INV E-101-22 (CARTA)
# ==============================================================================

def _export_apique_inv101_pdf(
    project: dict[str, Any],
    analyses: dict[str, dict[str, Any]],
    boreholes: list[dict[str, Any]],
) -> bytes:
    cfg = project.get("report_config") or {}
    pdf = FPDF(orientation="P", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=True, margin=12)
    m = 10.0
    pw = 215.9 - 2 * m

    for bh in boreholes:
        an = analyses.get(str(bh.get("id")), {})
        pdf.add_page()
        pdf.set_draw_color(30, 41, 59)
        pdf.set_line_width(0.25)

        # Encabezado
        y = m
        h_top = 20.0
        pdf.rect(m, y, 42, h_top)
        if not _place_img_fit(pdf, cfg.get("logo_company_b64"), m + 2, y + 1.5, 38, h_top - 3):
            pdf.set_xy(m + 2, y + 5.0)
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.set_text_color(13, 79, 67)
            pdf.multi_cell(38, 3.8, _pdf_safe(project.get("company_name", "BENCHLINE")), align="C")

        pdf.rect(m + 42, y, pw - 84, h_top)
        pdf.set_text_color(17, 24, 39)
        pdf.set_xy(m + 42, y + 2.5)
        pdf.set_font("Helvetica", "B", 10.0)
        pdf.cell(pw - 84, 5.2, "INVESTIGACION DEL SUBSUELO - PERFIL DE APIQUE", align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
        pdf.set_x(m + 42)
        pdf.set_font("Helvetica", "", 7.4)
        pdf.set_text_color(71, 85, 105)
        pdf.cell(pw - 84, 4.2, "Norma de referencia: INV E-101-22 / ASTM D420 / ASTM D2488", align="C", new_x=XPos.LEFT, new_y=YPos.NEXT)
        pdf.set_x(m + 42)
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(13, 79, 67)
        pdf.cell(pw - 84, 4.5, _pdf_safe(f"APIQUE / EXPLORACION No.: {bh.get('name', 'AP-01')}"), align="C")

        pdf.rect(m + pw - 42, y, 42, h_top)
        has_cl = _place_img_fit(pdf, cfg.get("logo_client_b64"), m + pw - 40, y + 1.2, 38, 9.0)
        pdf.set_text_color(17, 24, 39)
        pdf.set_xy(m + pw - 40.5, y + (10.8 if has_cl else 3.5))
        pdf.set_font("Helvetica", "B", 7.0)
        pdf.cell(39, 3.8, _pdf_safe(f"Fecha: {bh.get('drilling_date') or cfg.get('date_start', '')}"), new_x=XPos.LEFT, new_y=YPos.NEXT)
        pdf.set_x(m + pw - 40.5)
        pdf.set_font("Helvetica", "", 6.8)
        pdf.cell(39, 3.6, _pdf_safe(f"Rev.: {cfg.get('revision', 'Rev. 0')}"))

        # Ficha de Localización
        y += h_top
        pdf.set_fill_color(241, 245, 249)
        zw_txt = f"{an['water_table_m']:.2f} m" if an.get("water_table_m") is not None else "No encontrado"
        for l1, v1, l2, v2 in [
            ("PROYECTO:", project.get("name", ""), "CLIENTE:", project.get("client", "")),
            ("DEPTO / MPIO:", f"{cfg.get('department', '')} / {cfg.get('municipality', '')}", "ABSCISA / TRAMO:", cfg.get("abscissa") or project.get("location", "")),
            ("COORDENADAS:", f"E={bh.get('easting', '-')}  N={bh.get('northing', '-')} ({project.get('crs', 'EPSG:9377')})", "COTA / PROF.:", f"{bh.get('elevation_m', '-')} msnm | {bh.get('depth_total_m', '-')} m"),
            ("REALIZO:", cfg.get("operator_name") or bh.get("operator", "-"), "NIVEL FREATICO:", zw_txt),
        ]:
            pdf.set_xy(m, y)
            pdf.set_font("Helvetica", "B", 6.8)
            pdf.cell(26, 5.0, _pdf_safe(l1), border=1, fill=True)
            pdf.set_font("Helvetica", "", 6.9)
            pdf.cell(77, 5.0, _pdf_safe(str(v1)[:48]), border=1)
            pdf.set_font("Helvetica", "B", 6.8)
            pdf.cell(26, 5.0, _pdf_safe(l2), border=1, fill=True)
            pdf.set_font("Helvetica", "", 6.9)
            pdf.cell(pw - 129, 5.0, _pdf_safe(str(v2)[:40]), border=1)
            y += 5.0

        y += 3.0
        # Columna gráfica + Tabla de Horizontes (115 mm de alto)
        h_prof = 112.0
        depth_tot = max(float(bh.get("depth_total_m") or 3.0), 0.5)
        ap_cols = [
            ("Escala\n(m)", 14.0),
            ("Perfil\nGrafico", 18.0),
            ("Muestra\nNo./Tipo", 20.0),
            ("Estrato", 14.0),
            ("w Nat.\n(%)", 14.0),
            ("LL/LP\n(%)", 16.0),
            ("SUCS", 15.0),
            ("Descripcion del Horizonte y Observaciones de Campo", pw - 111.0),
        ]
        pdf.set_fill_color(13, 79, 67)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 6.8)
        cx = m
        for title, cw in ap_cols:
            pdf.rect(cx, y, cw, 10.0, style="FD")
            pdf.set_xy(cx + 0.4, y + (3.2 if "\n" not in title else 1.8))
            pdf.multi_cell(cw - 0.8, 3.2, _pdf_safe(title), align="C")
            cx += cw

        y_grid = y + 10.0
        pdf.set_text_color(17, 24, 39)
        cx = m
        for _, cw in ap_cols:
            pdf.rect(cx, y_grid, cw, h_prof)
            cx += cw

        # Marcas de profundidad
        n_steps = 10
        for i in range(n_steps + 1):
            z_val = depth_tot * (i / n_steps)
            yy = y_grid + h_prof * (i / n_steps)
            pdf.line(m + 11.0, yy, m + 14.0, yy)
            if 0 < i < n_steps:
                pdf.set_xy(m + 0.5, yy - 1.8)
                pdf.set_font("Helvetica", "", 6.2)
                pdf.cell(10.0, 3.5, f"{z_val:.2f}", align="R")

        # Pintar estratos escalados
        raw_tests = bh.get("spt_tests") or []
        for idx_s, st in enumerate(sorted(bh.get("strata") or [], key=lambda r: float(r.get("depth_from_m", 0))), start=1):
            d0 = float(st.get("depth_from_m", 0))
            d1 = min(float(st.get("depth_to_m", 0)), depth_tot)
            y0 = y_grid + (d0 / depth_tot) * h_prof
            y1 = y_grid + (d1 / depth_tot) * h_prof
            sh = max(2.0, y1 - y0)
            _draw_lithology_patch_pdf(pdf, m + 14.0, y0, 18.0, sh, st.get("uscs", ""))

            # Buscar ensayo representativo en el estrato
            st_tests = [t for t in raw_tests if d0 <= float(t.get("depth_m", -1)) <= d1]
            rep = st_tests[0] if st_tests else {}
            w_str = f"{float(rep['moisture_pct']):.1f}" if rep.get("moisture_pct") is not None else "-"
            lllp = f"{rep.get('ll_pct', '-')}/{rep.get('lp_pct', '-')}" if (rep.get("ll_pct") or rep.get("lp_pct")) else "-"
            m_lbl = f"{rep.get('sample_code', f'M-{idx_s:02d}')}\n(B / SS)"

            cx = m + 32.0
            for txt, cw, al in [
                (m_lbl, 20.0, "C"),
                (f"E-{idx_s}", 14.0, "C"),
                (w_str, 14.0, "C"),
                (lllp, 16.0, "C"),
                (st.get("uscs", ""), 15.0, "C"),
            ]:
                pdf.line(cx, y1, cx + cw, y1)
                if sh >= 5.0:
                    pdf.set_xy(cx + 0.5, y0 + max(0.5, sh * 0.5 - 2.6))
                    f_sz = 5.0 if (cw == 15.0 and len(str(txt)) > 5) else 6.4
                    pdf.set_font("Helvetica", "B" if cw == 15.0 else "", f_sz)
                    pdf.multi_cell(cw - 1.0, 3.0, _pdf_safe(txt), align=al)
                cx += cw

            pdf.line(cx, y1, m + pw, y1)
            if sh >= 5.0:
                pdf.set_xy(cx + 1.5, y0 + 1.0)
                pdf.set_font("Helvetica", "", 6.6)
                pdf.multi_cell(m + pw - cx - 2.5, 3.2, _pdf_safe(f"[{d0:.2f}-{d1:.2f} m] {st.get('description', '')}"[:170]))

        # Tira fotográfica del apique (hasta 3 fotos horizontales)
        y_ph = y_grid + h_prof + 3.0
        pdf.set_fill_color(236, 241, 247)
        pdf.set_xy(m, y_ph)
        pdf.set_font("Helvetica", "B", 7.4)
        pdf.cell(pw, 5.0, "REGISTRO FOTOGRAFICO DE EXCAVACION Y MUESTRAS", border=1, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        y_ph += 5.0
        photos = (bh.get("photos") or [])[:3]
        h_pbox = 42.0
        if photos:
            slot_w = pw / max(len(photos), 1)
            for idx_p, ph in enumerate(photos):
                px = m + idx_p * slot_w
                pdf.rect(px, y_ph, slot_w, h_pbox)
                _place_img_fit(pdf, ph.get("data_uri"), px + 2, y_ph + 1.5, slot_w - 4, h_pbox - 8.5)
                pdf.set_xy(px + 1, y_ph + h_pbox - 6.5)
                pdf.set_font("Helvetica", "", 6.2)
                pdf.cell(slot_w - 2, 5.0, _pdf_safe(f"{ph.get('title', '')[:30]} ({ph.get('depth_m', 0)} m)"), align="C")
        else:
            pdf.rect(m, y_ph, pw, 22.0)
            pdf.set_xy(m, y_ph + 8.0)
            pdf.set_font("Helvetica", "I", 7.2)
            pdf.cell(pw, 5.0, "Sin registro fotografico adjunto para esta exploracion.", align="C")
            h_pbox = 22.0

        # Convenciones + Firmas
        y_sig = y_ph + h_pbox + 2.5
        pdf.set_xy(m, y_sig)
        pdf.set_font("Helvetica", "I", 6.4)
        pdf.cell(pw, 4.0, "Convenciones Tipo de Muestra: B = Bolsa  |  L = Lona  |  Bl = Bloque Inalterado  |  SS = Cuchara SPT  |  SH = Tubo Shelby", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        y_sig += 4.5
        sw = pw / 3.0
        for idx_s, (lbl, nm, sg) in enumerate([
            ("REALIZO / CAMPO", cfg.get("operator_name") or bh.get("operator", "-"), cfg.get("sig_operator_b64")),
            ("REVISO / GEOTECNIA", cfg.get("reviewer_name") or project.get("responsible", "-"), cfg.get("sig_reviewer_b64")),
            ("APROBO / DIRECTOR", cfg.get("approver_name") or project.get("responsible", "-"), cfg.get("sig_approver_b64")),
        ]):
            sx = m + idx_s * sw
            pdf.rect(sx, y_sig, sw, 20.0)
            pdf.set_fill_color(241, 245, 249)
            pdf.set_xy(sx, y_sig)
            pdf.set_font("Helvetica", "B", 6.5)
            pdf.cell(sw, 4.2, lbl, border=1, align="C", fill=True)
            _place_img_fit(pdf, sg, sx + 8, y_sig + 4.8, sw - 16, 9.5)
            pdf.set_xy(sx + 1, y_sig + 15.2)
            pdf.set_font("Helvetica", "", 6.4)
            pdf.cell(sw - 2, 3.8, _pdf_safe(str(nm)[:36]), align="C")

    return bytes(pdf.output())


def export_borehole_log_pdf(
    project: dict[str, Any],
    analyses: dict[str, dict[str, Any]],
    template: str | None = None,
    borehole_id: int | None = None,
) -> bytes:
    """Genera PDF corporativo de registros de perforación según la plantilla seleccionada."""
    cfg = project.get("report_config") or {}
    style = (template or cfg.get("template_style") or "gint_tabloid").strip().lower()
    boreholes = project.get("boreholes") or []
    if borehole_id is not None:
        boreholes = [b for b in boreholes if b.get("id") == borehole_id] or boreholes

    if style == "campo_vertical":
        return _export_campo_vertical_pdf(project, analyses, boreholes)
    if style == "apique_inv101":
        return _export_apique_inv101_pdf(project, analyses, boreholes)
    if style == "gint_piezo":
        return _export_gint_tabloid_pdf(project, analyses, boreholes, piezo_mode=True)
    return _export_gint_tabloid_pdf(project, analyses, boreholes, piezo_mode=False)


def export_photo_log_pdf(project: dict[str, Any]) -> bytes:
    """Genera PDF de registro fotográfico ordenado por sondeo y profundidad con logos corporativos."""
    cfg = project.get("report_config") or {}
    pdf = FPDF(orientation="P", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()
    m = 10.0
    pw = 215.9 - 2 * m

    # Encabezado dual
    pdf.rect(m, m, 36, 16)
    _place_img_fit(pdf, cfg.get("logo_company_b64"), m + 2, m + 1.5, 32, 13)
    pdf.set_fill_color(20, 52, 82)
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(m + 36, m)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.cell(pw - 72, 16, _pdf_safe(f"REGISTRO FOTOGRAFICO  |  {project.get('name', '')[:42]}"), border=1, align="C", fill=True)
    pdf.rect(m + pw - 36, m, 36, 16)
    _place_img_fit(pdf, cfg.get("logo_client_b64"), m + pw - 34, m + 1.5, 32, 13)

    pdf.set_text_color(30, 41, 59)
    pdf.set_y(m + 20)

    count_photos = 0
    for bh in project.get("boreholes") or []:
        photos = bh.get("photos") or []
        if not photos:
            continue
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_fill_color(241, 245, 249)
        pdf.cell(pw, 6.5, _pdf_safe(f"Sondeo {bh.get('name')} - Prof. {bh.get('depth_total_m')} m ({len(photos)} fotografias)"), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
        pdf.ln(2)
        for ph in photos:
            dec = decode_data_uri_image(ph.get("data_uri"))
            if not dec:
                continue
            if pdf.get_y() > 195:
                pdf.add_page()
            py = pdf.get_y()
            pdf.rect(m + 18, py, pw - 36, 72)
            _place_img_fit(pdf, ph.get("data_uri"), m + 20, py + 2, pw - 40, 60)
            pdf.set_xy(m + 20, py + 64)
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.cell(pw - 40, 5, _pdf_safe(f"{ph.get('title', 'Fotografia')}  |  Prof. referencia: {ph.get('depth_m', 0)} m"), align="C")
            pdf.set_y(py + 75)
            count_photos += 1

    if count_photos == 0:
        pdf.set_font("Helvetica", "", 9.5)
        pdf.cell(0, 8, "No hay fotografias adjuntas en esta campana.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    return bytes(pdf.output())


def export_section_and_map_pdf(project: dict[str, Any], section_data: dict[str, Any], v_exag: float = 2.0) -> bytes:
    """Genera PDF horizontal con plano georreferenciado de localización y sección geológica 2D."""
    cfg = project.get("report_config") or {}
    pdf = FPDF(orientation="L", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=True, margin=12)

    # Lámina 1: Plano de localización con tabla
    pdf.add_page()
    pdf.set_fill_color(20, 52, 82)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.cell(0, 8, _pdf_safe(f"PLANO DE LOCALIZACION DE SONDEOS ({project.get('crs', 'EPSG:9377')})  |  {project.get('name', '')[:60]}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
    pdf.set_text_color(30, 41, 59)

    fig_map, ax = plt.subplots(figsize=(6.8, 4.4))
    bhs = [b for b in (project.get("boreholes") or []) if b.get("easting") is not None and b.get("northing") is not None]
    if bhs:
        xs = [float(b["easting"]) for b in bhs]
        ys = [float(b["northing"]) for b in bhs]
        ax.scatter(xs, ys, c="#145388", s=70, zorder=4, edgecolors="#0f172a")
        for b in bhs:
            ax.annotate(b["name"], (float(b["easting"]), float(b["northing"])), xytext=(6, 6), textcoords="offset points", fontsize=8.5, fontweight="bold")
        if section_data.get("start_pt") and section_data.get("end_pt"):
            ax.plot([section_data["start_pt"][0], section_data["end_pt"][0]], [section_data["start_pt"][1], section_data["end_pt"][1]], "r--", linewidth=1.4, label="Corte A-A'")
            ax.legend(fontsize=8)
    ax.set_title(f"Coordenadas Planas {project.get('crs', 'EPSG:9377')}", fontsize=9.5, fontweight="bold")
    ax.set_xlabel("Este [m]", fontsize=8.5)
    ax.set_ylabel("Norte [m]", fontsize=8.5)
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.set_aspect("equal", adjustable="datalim")
    fig_map.tight_layout()
    mbuf = io.BytesIO()
    fig_map.savefig(mbuf, format="png", dpi=200)
    plt.close(fig_map)

    pdf.image(io.BytesIO(mbuf.getvalue()), x=10, y=22, w=145)
    pdf.set_xy(160, 24)
    pdf.set_fill_color(236, 241, 247)
    pdf.set_font("Helvetica", "B", 8)
    for txt, wc in [("Sondeo", 20), ("Este (m)", 30), ("Norte (m)", 30), ("Cota", 16), ("Prof.", 14)]:
        pdf.cell(wc, 6, txt, border=1, fill=True, align="C")
    pdf.ln()
    pdf.set_font("Helvetica", "", 7.5)
    for b in bhs:
        pdf.set_x(160)
        pdf.cell(20, 5.5, _pdf_safe(b["name"]), border=1, align="C")
        pdf.cell(30, 5.5, f"{float(b['easting']):.2f}", border=1, align="R")
        pdf.cell(30, 5.5, f"{float(b['northing']):.2f}", border=1, align="R")
        pdf.cell(16, 5.5, f"{float(b.get('elevation_m', 0)):.1f}", border=1, align="R")
        pdf.cell(14, 5.5, f"{float(b.get('depth_total_m', 0)):.1f}", border=1, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    _place_img_fit(pdf, cfg.get("logo_company_b64"), 160, 168, 45, 22)
    _place_img_fit(pdf, cfg.get("logo_client_b64"), 215, 168, 45, 22)

    # Lámina 2: Sección geológica 2D
    pdf.add_page()
    pdf.set_fill_color(20, 52, 82)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.cell(0, 8, _pdf_safe(f"SECCION GEOLOGICA CORRELACIONADA A-A'  |  Escala vertical ref: 1H:{v_exag:g}V"), new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)

    fig_sec, axs = plt.subplots(figsize=(9.8, 5.0))
    terrain = section_data.get("terrain_profile") or []
    if terrain:
        axs.plot([t["s_m"] for t in terrain], [t["elev_m"] for t in terrain], color="#15803d", linewidth=2.0, label="Terreno natural")
    for corr in section_data.get("correlations") or []:
        mat = resolve_lithology(corr["uscs"])
        axs.fill([corr["x_left"], corr["x_right"], corr["x_right"], corr["x_left"]], [corr["top_left"], corr["top_right"], corr["bot_right"], corr["bot_left"]], color=mat["color"], alpha=0.4, edgecolor="#475569", linestyle="--", linewidth=0.7)
    wl = section_data.get("water_line") or []
    if len(wl) >= 2:
        axs.plot([p["s_m"] for p in wl], [p["elev_m"] for p in wl], color="#0284c7", linestyle="-.", linewidth=1.6, label="Nivel freatico")
    sec_len = max(float(section_data.get("length_m") or 100.0), 40.0)
    bw = max(2.5, sec_len * 0.018)
    for bh in section_data.get("projected_boreholes") or []:
        cx = bh["chainage_m"]
        axs.text(cx, bh["elevation_m"] + 1.0, bh["name"], ha="center", fontsize=8.5, fontweight="bold")
        for st in bh.get("strata") or []:
            mat = resolve_lithology(st["uscs"])
            axs.add_patch(mpatches.Rectangle((cx - bw / 2, st["elev_bot_m"]), bw, st["elev_top_m"] - st["elev_bot_m"], facecolor=mat["color"], edgecolor="#0f172a", linewidth=0.8, alpha=0.9))
    axs.set_xlim(-10, sec_len + 10)
    axs.set_ylim(float(section_data.get("z_min", 2520)), float(section_data.get("z_max", 2570)))
    axs.set_xlabel("Abscisa a lo largo de seccion [m]", fontsize=9, fontweight="bold")
    axs.set_ylabel("Elevacion [m s.n.m.]", fontsize=9, fontweight="bold")
    axs.grid(True, linestyle=":", alpha=0.55)
    axs.legend(loc="upper right", fontsize=8)
    fig_sec.tight_layout()
    sbuf = io.BytesIO()
    fig_sec.savefig(sbuf, format="png", dpi=220)
    plt.close(fig_sec)

    pdf.image(io.BytesIO(sbuf.getvalue()), x=10, y=22, w=258)
    return bytes(pdf.output())
