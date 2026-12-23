"""Motor de interpretación para ensayos geotécnicos in-situ complementarios al SPT:
- CPTu (Cono Eléctrico con Piezocono, ASTM D5778 / INV E-111)
- Veleta de Campo FVT (ASTM D2573 / INV E-170-22)
- Penetrómetro Dinámico de Cono DCP / DPL (ASTM D6951 / INV E-172-22)
- Permeabilidad en Sondeo Lefranc / Lugeon (ASTM D4630)
- Presiómetro de Menard PMT (ASTM D4719)
- Carga Puntual en Roca Is(50) (ASTM D5731 / ISRM)
"""

from __future__ import annotations

from typing import Any

INSITU_METHOD_CATALOG: dict[str, dict[str, str]] = {
    "cptu": {
        "label": "Piezocono CPTu",
        "short": "CPTu",
        "standard": "ASTM D5778",
        "v1_label": "qc (MPa)",
        "v2_label": "fs (kPa)",
        "v3_label": "u2 (kPa)",
    },
    "veleta": {
        "label": "Veleta de Campo (FVT)",
        "short": "FVT",
        "standard": "ASTM D2573 / INV E-170-22",
        "v1_label": "Su pico (kPa)",
        "v2_label": "Su remold. (kPa)",
        "v3_label": "Corr. μ (Bjerrum)",
    },
    "dcp": {
        "label": "Cono Dinámico (DCP / DPL)",
        "short": "DCP",
        "standard": "ASTM D6951 / INV E-172-22",
        "v1_label": "Penetr. (mm/golpe)",
        "v2_label": "N10 (golpes/10cm)",
        "v3_label": "Prof. tramo (cm)",
    },
    "permeabilidad": {
        "label": "Permeabilidad Lefranc / Lugeon",
        "short": "k / UL",
        "standard": "ASTM D4630 / USBR",
        "v1_label": "k (cm/s) o UL",
        "v2_label": "Presión (kPa)",
        "v3_label": "Tipo (0=Lefranc,1=Lugeon)",
    },
    "presiometro": {
        "label": "Presiómetro (PMT)",
        "short": "PMT",
        "standard": "ASTM D4719",
        "v1_label": "Em (MPa)",
        "v2_label": "pL (kPa)",
        "v3_label": "p0 (kPa)",
    },
    "carga_puntual": {
        "label": "Carga Puntual Is(50)",
        "short": "Is(50)",
        "standard": "ASTM D5731 / ISRM",
        "v1_label": "Is(50) (MPa)",
        "v2_label": "Factor K (def. 22)",
        "v3_label": "Diám. De (mm)",
    },
}


def _f(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def interpret_insitu_record(rec: dict[str, Any]) -> dict[str, Any]:
    """Calcula parámetros derivados y clasificación geotécnica para un ensayo in-situ."""
    method = str(rec.get("method") or "veleta").strip().lower()
    if method not in INSITU_METHOD_CATALOG:
        method = "veleta"
    meta = INSITU_METHOD_CATALOG[method]
    depth = _f(rec.get("depth_m")) or 0.0
    v1 = _f(rec.get("value1"))
    v2 = _f(rec.get("value2"))
    v3 = _f(rec.get("value3"))
    notes = str(rec.get("notes") or "").strip()

    primary_reading = "-"
    derived_summary = "-"
    classification = "-"
    derived: dict[str, Any] = {}

    if method == "cptu":
        qc = v1
        fs = v2
        u2 = v3
        parts = []
        if qc is not None:
            parts.append(f"qc={qc:.2f} MPa")
        if fs is not None:
            parts.append(f"fs={fs:.1f} kPa")
        if u2 is not None:
            parts.append(f"u2={u2:.0f} kPa")
        primary_reading = ", ".join(parts) or "-"
        if qc is not None and qc > 0:
            rf = round(100.0 * (fs or 0.0) / (qc * 1000.0), 2) if fs is not None else None
            derived["rf_pct"] = rf
            if rf is not None:
                if qc < 1.2 and rf >= 3.0:
                    sbt = "SBT 3: Arcilla blanda a media"
                elif qc < 3.0 and rf >= 1.8:
                    sbt = "SBT 4: Limo arcilloso"
                elif qc < 7.0 and rf >= 1.0:
                    sbt = "SBT 5: Arena limosa"
                elif qc >= 7.0 and rf < 1.2:
                    sbt = "SBT 6: Arena limpia densa"
                else:
                    sbt = "SBT 5-6: Transicion granular"
                derived["sbt_zone"] = sbt
                derived_summary = f"Rf = {rf:.2f}%"
                classification = sbt
            else:
                classification = "Suelo fino" if qc < 2.0 else "Suelo granular"
                derived_summary = f"qc = {qc:.2f} MPa"

    elif method == "veleta":
        su_p = v1
        su_r = v2
        mu = v3 if (v3 is not None and 0.4 <= v3 <= 1.2) else 1.0
        parts = []
        if su_p is not None:
            parts.append(f"Su={su_p:.1f} kPa")
        if su_r is not None:
            parts.append(f"Sur={su_r:.1f} kPa")
        primary_reading = ", ".join(parts) or "-"
        if su_p is not None and su_p > 0:
            su_corr = round(su_p * mu, 1)
            derived["su_corr_kpa"] = su_corr
            if su_r is not None and su_r > 0:
                st = round(su_p / su_r, 2)
                derived["sensitivity_st"] = st
                if st < 2.0:
                    s_cls = "Baja sensibilidad"
                elif st < 4.0:
                    s_cls = "Sensibilidad media"
                elif st < 8.0:
                    s_cls = "Arcilla sensitiva"
                else:
                    s_cls = "Extra-sensitiva"
                derived_summary = f"St = {st:.2f} | Su,corr = {su_corr:.1f} kPa"
                classification = s_cls
            else:
                cons = "Muy blanda" if su_p < 12 else ("Blanda" if su_p < 25 else ("Media" if su_p < 50 else ("Firme" if su_p < 100 else "Muy firme")))
                derived_summary = f"Su,corr = {su_corr:.1f} kPa"
                classification = f"Consistencia {cons}"

    elif method == "dcp":
        dn = v1
        n10 = v2
        if dn is not None and dn > 0:
            primary_reading = f"DN={dn:.1f} mm/golpe"
            cbr = round(min(100.0, max(1.0, 292.0 / (dn ** 1.12))), 1)
            derived["cbr_est_pct"] = cbr
            mr_mpa = round(17.6 * (cbr ** 0.64), 1)
            derived["mr_est_mpa"] = mr_mpa
            derived_summary = f"CBR est = {cbr:.1f}% | Mr = {mr_mpa:.0f} MPa"
            classification = "Subrasante pobre" if cbr < 5 else ("Regular" if cbr < 10 else ("Buena" if cbr < 20 else "Excelente / Granular"))
        elif n10 is not None:
            primary_reading = f"N10={n10:.0f} golpes/10cm"
            derived_summary = f"N10 = {n10:.0f}"
            classification = "Suelto" if n10 < 5 else ("Medio" if n10 < 15 else "Compacto")

    elif method == "permeabilidad":
        is_lugeon = (v3 is not None and v3 >= 0.5)
        if v1 is not None:
            if is_lugeon:
                ul = v1
                primary_reading = f"{ul:.1f} UL (Lugeon)"
                k_eq = ul * 1.3e-5
                derived["lugeon_ul"] = ul
                derived["k_cm_s"] = k_eq
                derived_summary = f"k eq ~ {k_eq:.1e} cm/s"
                classification = "Muy cerrada (<1 UL)" if ul < 1 else ("Poco fracturada (1-5 UL)" if ul < 5 else ("Moderada (5-15 UL)" if ul < 15 else "Alta permeabilidad (>15 UL)"))
            else:
                k_val = v1
                primary_reading = f"k={k_val:.2e} cm/s (Lefranc)"
                derived["k_cm_s"] = k_val
                derived_summary = f"k = {k_val:.2e} m/s" if False else f"k = {k_val:.2e} cm/s"
                classification = "Impermeable" if k_val < 1e-6 else ("Muy baja" if k_val < 1e-4 else ("Baja" if k_val < 1e-2 else ("Media" if k_val < 1e-1 else "Alta")))

    elif method == "presiometro":
        em = v1
        pl = v2
        parts = []
        if em is not None:
            parts.append(f"Em={em:.1f} MPa")
        if pl is not None:
            parts.append(f"pL={pl:.0f} kPa")
        primary_reading = ", ".join(parts) or "-"
        if em is not None and pl is not None and pl > 0:
            ratio = round((em * 1000.0) / pl, 1)
            derived["em_pl_ratio"] = ratio
            derived_summary = f"Em/pL = {ratio:.1f}"
            classification = "Suelo blando / NC" if ratio < 8 else ("Sobreconsolidado / Firme" if ratio < 16 else "Muy rigido / Roca blanda")

    elif method == "carga_puntual":
        is50 = v1
        k_fac = v2 if (v2 is not None and 10.0 <= v2 <= 30.0) else 22.0
        if is50 is not None and is50 > 0:
            ucs = round(is50 * k_fac, 1)
            derived["ucs_est_mpa"] = ucs
            primary_reading = f"Is(50)={is50:.2f} MPa"
            derived_summary = f"UCS est = {ucs:.1f} MPa (K={k_fac:.0f})"
            if ucs < 5:
                r_cls = "R1: Roca muy blanda"
            elif ucs < 25:
                r_cls = "R2: Roca blanda"
            elif ucs < 50:
                r_cls = "R3: Roca medianamente dura"
            elif ucs < 100:
                r_cls = "R4: Roca dura"
            elif ucs < 250:
                r_cls = "R5: Roca muy dura"
            else:
                r_cls = "R6: Roca extremadamente dura"
            classification = r_cls

    return {
        "depth_m": round(depth, 2),
        "method": method,
        "method_label": meta["label"],
        "short": meta["short"],
        "standard": meta["standard"],
        "value1": v1,
        "value2": v2,
        "value3": v3,
        "primary_reading": primary_reading,
        "derived_summary": derived_summary,
        "classification": classification,
        "derived": derived,
        "notes": notes,
    }


def analyze_insitu_tests(records: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Ordena por profundidad e interpreta todos los ensayos in-situ complementarios de un sondeo."""
    if not records:
        return []
    ordered = sorted(records, key=lambda r: _f(r.get("depth_m")) or 0.0)
    return [interpret_insitu_record(r) for r in ordered]
