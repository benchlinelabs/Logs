"""Generación de informes PDF corporativos: Registro de Perforación, Registro Fotográfico y Plano + Sección 2D."""

from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from fpdf import FPDF
from PIL import Image

from geologs.core.lithology import resolve_lithology


def _pdf_safe(txt: Any) -> str:
    """Normaliza caracteres fuera de Latin-1 para fuentes estándar de FPDF sin excepciones."""
    if txt is None:
        return "-"
    s = str(txt)
    rep = {
        "–": "-",
        "—": "-",
        "’": "'",
        "‘": "'",
        "“": '"',
        "”": '"',
        "•": "*",
        "≥": ">=",
        "≤": "<=",
        "σ": "sigma",
        "φ": "phi",
        "Δ": "Delta",
        "→": "->",
        "↔": "<->",
        "₀": "0",
        "₁": "1",
        "₆": "6",
    }
    for k, v in rep.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


def _render_borehole_mpl_png(bh: dict[str, Any], analysis: dict[str, Any]) -> bytes:
    """Renderiza una figura técnica de alta resolución (240 DPI): Litología + Perfil SPT N60 / (N1)60 + RQD."""
    depth_tot = max(float(bh.get("depth_total_m") or 10.0), 1.0)
    fig, (ax_col, ax_spt, ax_rqd) = plt.subplots(
        1, 3, figsize=(7.6, 5.2), sharey=True, gridspec_kw={"width_ratios": [1.0, 2.1, 1.2], "wspace": 0.16}
    )

    ax_col.set_xlim(0, 1)
    ax_col.set_ylim(depth_tot, 0)
    ax_col.set_xticks([])
    ax_col.set_ylabel("Profundidad [m]", fontsize=9, fontweight="bold")
    ax_col.set_title("Columna USCS", fontsize=9, fontweight="bold")

    for st in sorted(bh.get("strata") or [], key=lambda r: float(r.get("depth_from_m", 0))):
        d0 = float(st.get("depth_from_m", 0))
        d1 = min(float(st.get("depth_to_m", 0)), depth_tot)
        mat = resolve_lithology(st.get("uscs"))
        hatch = "///" if "clay" in mat["pattern"] else ("..." if "sand" in mat["pattern"] else ("ooo" if "gravel" in mat["pattern"] else "xxx"))
        rect = mpatches.Rectangle((0.05, d0), 0.9, max(0.1, d1 - d0), facecolor=mat["color"], edgecolor="#1e293b", linewidth=0.9, hatch=hatch, alpha=0.82)
        ax_col.add_patch(rect)
        if d1 - d0 >= depth_tot * 0.06:
            ax_col.text(0.5, 0.5 * (d0 + d1), mat["code"], ha="center", va="center", fontsize=8, fontweight="bold", bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75))

    zw = analysis.get("water_table_m")
    if zw is not None and 0 <= float(zw) <= depth_tot:
        ax_col.axhline(float(zw), color="#0284c7", linestyle="--", linewidth=1.6)
        ax_col.text(0.95, max(0.4, float(zw) - 0.25), f"NF {float(zw):.2f}m", color="#0284c7", fontsize=7.5, fontweight="bold", ha="right")

    tests = analysis.get("tests") or []
    zs = [float(t["depth_m"]) for t in tests if t.get("n60") is not None]
    n_fld = [float(t["n_field"]) for t in tests if t.get("n60") is not None]
    n60s = [float(t["n60"]) for t in tests if t.get("n60") is not None]
    n160s = [float(t["n1_60"]) for t in tests if t.get("n60") is not None]

    ax_spt.set_title("Golpes SPT: N, N60 y (N1)60", fontsize=9, fontweight="bold")
    ax_spt.set_xlabel("Golpes / pie", fontsize=8.5)
    ax_spt.grid(True, linestyle=":", alpha=0.5)
    if zs:
        ax_spt.plot(n_fld, zs, "o--", color="#64748b", markersize=4, linewidth=1.1, label="N campo")
        ax_spt.plot(n60s, zs, "s-", color="#1d4ed8", markersize=4.5, linewidth=1.6, label="N60")
        ax_spt.plot(n160s, zs, "^-", color="#0f766e", markersize=4, linewidth=1.3, label="(N1)60")
        ax_spt.legend(loc="lower right", fontsize=7.5, frameon=True)
    ax_spt.set_xlim(0, 65)

    zr = [float(t["depth_m"]) for t in tests if t.get("rqd_pct") is not None]
    rqds = [float(t["rqd_pct"]) for t in tests if t.get("rqd_pct") is not None]
    ax_rqd.set_title("RQD (%)", fontsize=9, fontweight="bold")
    ax_rqd.set_xlabel("Calidad (%)", fontsize=8.5)
    ax_rqd.set_xlim(0, 105)
    ax_rqd.grid(True, linestyle=":", alpha=0.5)
    if zr:
        ax_rqd.barh(zr, rqds, height=max(0.5, depth_tot * 0.04), color="#15803d", alpha=0.8)

    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=220)
    plt.close(fig)
    return buf.getvalue()


def export_borehole_log_pdf(project: dict[str, Any], analyses: dict[str, dict[str, Any]]) -> bytes:
    """Genera PDF corporativo con registros de perforación completos por sondeo."""
    pdf = FPDF(orientation="P", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=True, margin=14)

    for bh in project.get("boreholes") or []:
        an = analyses.get(str(bh.get("id")), {})
        pdf.add_page()
        # Encabezado corporativo
        pdf.set_fill_color(26, 54, 93)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 9, _pdf_safe(f"{project.get('company_name', 'Benchline Geotecnia')}  |  REGISTRO DE PERFORACION {bh.get('name', '')}"), ln=1, fill=True)
        pdf.set_text_color(30, 41, 59)
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(98, 6, _pdf_safe(f"Proyecto: {project.get('name', '')[:52]}"), border=1)
        pdf.cell(98, 6, _pdf_safe(f"Cliente / Ubicacion: {project.get('client', '')[:22]} - {project.get('location', '')[:25]}"), border=1, ln=1)
        pdf.cell(65, 6, _pdf_safe(f"CRS {project.get('crs', 'EPSG:9377')}: E={bh.get('easting', '-')} | N={bh.get('northing', '-')}"), border=1)
        pdf.cell(65, 6, _pdf_safe(f"Cota: {bh.get('elevation_m', '-')} m | Prof. Total: {bh.get('depth_total_m', '-')} m"), border=1)
        pdf.cell(66, 6, _pdf_safe(f"NF: {an.get('water_table_m') if an.get('water_table_m') is not None else 'No hallado'} m | Perfil NSR-10: {an.get('nsr10_profile', '-')}"), border=1, ln=1)
        pdf.ln(2)

        # Gráfica compuesta alta resolución
        chart_bytes = _render_borehole_mpl_png(bh, an)
        pdf.image(io.BytesIO(chart_bytes), x=10, y=pdf.get_y(), w=196)
        pdf.ln(136)

        # Tabla estratigráfica
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(0, 6, "1. ESTRATIGRAFIA Y DESCRIPCION LITOLOGICA", ln=1)
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_fill_color(235, 240, 247)
        for txt, w_col in [("Desde (m)", 20), ("Hasta (m)", 20), ("USCS", 22), ("Descripcion geotecnica", 134)]:
            pdf.cell(w_col, 6, txt, border=1, fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", "", 8)
        for st in bh.get("strata") or []:
            pdf.cell(20, 5.5, f"{float(st.get('depth_from_m', 0)):.2f}", border=1)
            pdf.cell(20, 5.5, f"{float(st.get('depth_to_m', 0)):.2f}", border=1)
            pdf.cell(22, 5.5, _pdf_safe(st.get("uscs", "")), border=1)
            pdf.cell(134, 5.5, _pdf_safe(str(st.get("description", ""))[:88]), border=1, ln=1)
        pdf.ln(2)

        # Tabla SPT & RQD
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(0, 6, "2. ENSAYOS SPT (ASTM D1586), RQD Y PARAMETROS CORREGIDOS", ln=1)
        pdf.set_font("Helvetica", "B", 7.5)
        cols = [("Prof (m)", 18), ("USCS", 18), ("N1/N2/N3", 28), ("N", 14), ("N60", 16), ("(N1)60", 18), ("sigma'v", 20), ("TCR %", 18), ("RQD %", 18), ("Phi/Cu est.", 30)]
        for txt, w_col in cols:
            pdf.cell(w_col, 5.5, txt, border=1, fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", "", 7.5)
        for t in an.get("tests") or []:
            n_trip = f"{t.get('n1') or '-'}/{t.get('n2') or '-'}/{t.get('n3') or '-'}"
            est = f"phi={t['phi_est_deg']}o" if t.get("phi_est_deg") is not None else (f"cu={t['cu_est_kpa']}kPa" if t.get("cu_est_kpa") is not None else "-")
            vals = [
                f"{t['depth_m']:.2f}",
                t["uscs"],
                n_trip,
                t["n_display"],
                f"{t['n60']:.1f}" if t.get("n60") is not None else "-",
                f"{t['n1_60']:.1f}" if t.get("n1_60") is not None else "-",
                f"{t['sigma_eff_kpa']:.1f}",
                f"{t['tcr_pct']:.0f}" if t.get("tcr_pct") is not None else "-",
                f"{t['rqd_pct']:.0f}" if t.get("rqd_pct") is not None else "-",
                est,
            ]
            for (_, w_col), val in zip(cols, vals):
                pdf.cell(w_col, 5, _pdf_safe(val), border=1)
            pdf.ln()

        pdf.ln(3)
        pdf.set_font("Helvetica", "I", 8)
        pdf.multi_cell(0, 5, _pdf_safe(f"Observaciones: {bh.get('observations', 'Sin observaciones.')} | Responsable: {project.get('responsible', '')}"))

    return bytes(pdf.output())


def export_photo_log_pdf(project: dict[str, Any]) -> bytes:
    """Genera PDF de registro fotográfico ordenado por sondeo y profundidad."""
    pdf = FPDF(orientation="P", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_fill_color(26, 54, 93)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 9, _pdf_safe(f"REGISTRO FOTOGRAFICO DE EXPLORACION  |  {project.get('name', '')[:54]}"), ln=1, fill=True)
    pdf.set_text_color(30, 41, 59)
    pdf.ln(4)

    count_photos = 0
    for bh in project.get("boreholes") or []:
        photos = bh.get("photos") or []
        if not photos:
            continue
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 7, _pdf_safe(f"Sondeo {bh.get('name')} - Prof. {bh.get('depth_total_m')} m ({len(photos)} fotografias)"), ln=1)
        for ph in photos:
            uri = ph.get("data_uri") or ""
            if "," in uri:
                raw_b64 = uri.split(",", 1)[1]
                try:
                    img_bytes = base64.b64decode(raw_b64)
                    Image.open(io.BytesIO(img_bytes)).verify()
                    if pdf.get_y() > 205:
                        pdf.add_page()
                    pdf.image(io.BytesIO(img_bytes), x=18, y=pdf.get_y(), w=115)
                    pdf.ln(74)
                    pdf.set_font("Helvetica", "", 8.5)
                    pdf.cell(0, 5, _pdf_safe(f"   * {ph.get('title', 'Fotografia')} (Prof. ref: {ph.get('depth_m', 0)} m)"), ln=1)
                    pdf.ln(3)
                    count_photos += 1
                except Exception:
                    continue

    if count_photos == 0:
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 8, "No hay fotografias adjuntas en esta campana.", ln=1)
    return bytes(pdf.output())


def export_section_and_map_pdf(project: dict[str, Any], section_data: dict[str, Any], v_exag: float = 2.0) -> bytes:
    """Genera PDF horizontal con plano georreferenciado de localización y sección geológica 2D."""
    pdf = FPDF(orientation="L", unit="mm", format="Letter")
    pdf.set_auto_page_break(auto=True, margin=12)

    # Lámina 1: Plano de localización con tabla
    pdf.add_page()
    pdf.set_fill_color(26, 54, 93)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, _pdf_safe(f"PLANO DE LOCALIZACION DE SONDEOS ({project.get('crs', 'EPSG:9377')})  |  {project.get('name', '')[:60]}"), ln=1, fill=True)
    pdf.set_text_color(30, 41, 59)

    fig_map, ax = plt.subplots(figsize=(6.8, 4.4))
    bhs = [b for b in (project.get("boreholes") or []) if b.get("easting") is not None and b.get("northing") is not None]
    if bhs:
        xs = [float(b["easting"]) for b in bhs]
        ys = [float(b["northing"]) for b in bhs]
        ax.scatter(xs, ys, c="#0284c7", s=70, zorder=4, edgecolors="#0f172a")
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
    pdf.set_font("Helvetica", "B", 8)
    for txt, wc in [("Sondeo", 20), ("Este (m)", 30), ("Norte (m)", 30), ("Cota", 16), ("Prof.", 14)]:
        pdf.cell(wc, 6, txt, border=1)
    pdf.ln()
    pdf.set_font("Helvetica", "", 7.5)
    for b in bhs:
        pdf.set_x(160)
        pdf.cell(20, 5.5, _pdf_safe(b["name"]), border=1)
        pdf.cell(30, 5.5, f"{float(b['easting']):.2f}", border=1)
        pdf.cell(30, 5.5, f"{float(b['northing']):.2f}", border=1)
        pdf.cell(16, 5.5, f"{float(b.get('elevation_m', 0)):.1f}", border=1)
        pdf.cell(14, 5.5, f"{float(b.get('depth_total_m', 0)):.1f}", border=1, ln=1)

    # Lámina 2: Sección geológica 2D
    pdf.add_page()
    pdf.set_fill_color(26, 54, 93)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, _pdf_safe(f"SECCION GEOLOGICA CORRELACIONADA A-A'  |  Escala vertical ref: 1H:{v_exag:g}V"), ln=1, fill=True)

    fig_sec, axs = plt.subplots(figsize=(9.8, 5.0))
    terrain = section_data.get("terrain_profile") or []
    if terrain:
        axs.plot([t["s_m"] for t in terrain], [t["elev_m"] for t in terrain], color="#16a34a", linewidth=2.0, label="Terreno natural")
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
