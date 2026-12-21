"""Cálculo normativo SPT (ASTM D1586, N60, (N1)60), RQD (ASTM D6032) y perfil sísmico NSR-10 A.2.4."""

from __future__ import annotations

import math
from typing import Any

from geologs.core.lithology import resolve_lithology


def _parse_blow_value(val: Any) -> tuple[float | None, bool]:
    """Convierte entrada de golpe SPT ('14', 'R', '50/8', None) en (valor numérico, es_rechazo)."""
    if val is None or val == "":
        return None, False
    if isinstance(val, (int, float)):
        v = float(val)
        return v, v >= 50.0
    s = str(val).strip().upper()
    if s in {"R", "RECHAZO", "REF", ">50", "50+"}:
        return 50.0, True
    if "/" in s:
        head = s.split("/", 1)[0].strip()
        try:
            v = float(head)
            return v, v >= 50.0
        except ValueError:
            return 50.0, True
    try:
        v = float(s)
        return v, v >= 50.0
    except ValueError:
        return None, False


def compute_rod_factor_cr(depth_m: float, stickup_m: float = 1.5) -> float:
    """Factor de longitud de varillaje CR (Skempton 1986 / Youd et al. 2001)."""
    rod_len = max(depth_m + stickup_m, 0.5)
    if rod_len < 3.0:
        return 0.75
    if rod_len < 4.0:
        return 0.80
    if rod_len < 6.0:
        return 0.85
    if rod_len < 10.0:
        return 0.95
    return 1.00


def compute_borehole_factor_cb(diameter_mm: float = 100.0) -> float:
    """Factor de diámetro de perforación CB (Skempton 1986)."""
    if diameter_mm <= 115.0:
        return 1.00
    if diameter_mm <= 150.0:
        return 1.05
    return 1.15


def compute_cn(sigma_v_eff_kpa: float, method: str = "liao_whitman") -> float:
    """Factor de corrección por sobrecarga efectiva CN (Pa = 100 kPa)."""
    sig = max(float(sigma_v_eff_kpa), 8.0)
    m = (method or "liao_whitman").lower()
    if m == "peck":
        return min(2.0, max(0.4, 0.77 * math.log10(2000.0 / sig)))
    if m == "skempton":
        return min(1.7, max(0.4, 2.0 / (1.0 + sig / 100.0)))
    if m == "gonzalez_avg":
        cn_lw = min(1.7, math.sqrt(100.0 / sig))
        cn_pk = min(2.0, 0.77 * math.log10(2000.0 / sig))
        cn_sk = min(1.7, 2.0 / (1.0 + sig / 100.0))
        return min(1.7, max(0.4, (cn_lw + cn_pk + cn_sk) / 3.0))
    return min(1.7, max(0.4, math.sqrt(100.0 / sig)))


def overburden_stress_at_depth(
    strata: list[dict[str, Any]],
    depth_m: float,
    water_table_m: float | None = None,
) -> tuple[float, float, float]:
    """Integra esfuerzo vertical total (sigma_v), presión de poros (u) y efectivo (sigma'_v) en kPa."""
    if depth_m <= 0:
        return 0.0, 0.0, 1.0
    ordered = sorted(strata, key=lambda s: float(s.get("depth_from_m", 0.0)))
    sigma_v = 0.0
    z_cursor = 0.0
    for st in ordered:
        d0 = max(float(st.get("depth_from_m", 0.0)), z_cursor)
        d1 = min(float(st.get("depth_to_m", 0.0)), depth_m)
        if d1 <= d0:
            continue
        mat = resolve_lithology(st.get("uscs"))
        g_nat = float(st.get("gamma_nat") or mat["gamma_nat"])
        g_sat = float(st.get("gamma_sat") or mat["gamma_sat"])
        if water_table_m is None or d1 <= water_table_m:
            sigma_v += (d1 - d0) * g_nat
        elif d0 >= water_table_m:
            sigma_v += (d1 - d0) * g_sat
        else:
            sigma_v += (water_table_m - d0) * g_nat + (d1 - water_table_m) * g_sat
        z_cursor = d1
        if z_cursor >= depth_m:
            break

    if z_cursor < depth_m:
        rem = depth_m - z_cursor
        sigma_v += rem * (20.0 if (water_table_m is not None and depth_m > water_table_m) else 18.5)

    u = max(0.0, (depth_m - water_table_m) * 9.81) if water_table_m is not None else 0.0
    sigma_eff = max(sigma_v - u, 5.0)
    return round(sigma_v, 2), round(u, 2), round(sigma_eff, 2)


def classify_rqd(rqd_pct: float | None) -> str:
    if rqd_pct is None:
        return "-"
    if rqd_pct >= 90.0:
        return "Excelente"
    if rqd_pct >= 75.0:
        return "Buena"
    if rqd_pct >= 50.0:
        return "Regular"
    if rqd_pct >= 25.0:
        return "Mala"
    return "Muy mala"


def _find_stratum_at(strata: list[dict[str, Any]], depth_m: float) -> dict[str, Any]:
    for st in strata:
        if float(st.get("depth_from_m", 0.0)) <= depth_m <= float(st.get("depth_to_m", 0.0)) + 1e-6:
            return st
    return strata[-1] if strata else {"uscs": "CL"}


def analyze_borehole(
    bh: dict[str, Any],
    cn_method: str = "liao_whitman",
    default_hammer_eff: float = 60.0,
) -> dict[str, Any]:
    """Calcula perfil completo SPT (N, N60, (N1)60), esfuerzos efectivos, parámetros preliminares y NSR-10."""
    strata = sorted(bh.get("strata") or [], key=lambda s: float(s.get("depth_from_m", 0.0)))
    water_levels = bh.get("water_levels") or []
    zw = min((float(w["depth_m"]) for w in water_levels if w.get("depth_m") is not None), default=None)

    em = float(bh.get("hammer_efficiency_pct") or default_hammer_eff)
    diam = float(bh.get("diameter_mm") or 100.0)
    has_liner = bool(bh.get("sampler_has_liner", True))
    ce = em / 60.0
    cb = compute_borehole_factor_cb(diam)
    cs = 1.0 if has_liner else 1.2

    tests_out: list[dict[str, Any]] = []
    n_values_30m: list[tuple[float, float]] = []
    n60_all: list[float] = []
    rqd_all: list[float] = []

    raw_tests = sorted(bh.get("spt_tests") or [], key=lambda t: float(t.get("depth_m", 0.0)))
    for idx, t in enumerate(raw_tests):
        z = float(t.get("depth_m", 0.0))
        v1, r1 = _parse_blow_value(t.get("n1"))
        v2, r2 = _parse_blow_value(t.get("n2"))
        v3, r3 = _parse_blow_value(t.get("n3"))

        refusal = bool(r1 or r2 or r3 or str(t.get("n_override", "")).strip().upper() == "R")
        if v2 is not None and v3 is not None:
            n_field = v2 + v3
        elif t.get("n_field") is not None:
            n_field, r_ov = _parse_blow_value(t.get("n_field"))
            refusal = refusal or r_ov
        else:
            n_field = None

        if refusal and (n_field is None or n_field < 50.0):
            n_field = 50.0

        cr = compute_rod_factor_cr(z)
        sig_v, u_kpa, sig_eff = overburden_stress_at_depth(strata, z, zw)
        cn = compute_cn(sig_eff, method=cn_method)

        n60 = round(n_field * ce * cb * cs * cr, 1) if n_field is not None else None
        n1_60 = round(n60 * cn, 1) if n60 is not None else None

        st = _find_stratum_at(strata, z)
        mat = resolve_lithology(st.get("uscs"))
        soil_type = mat["soil_type"]

        phi_deg = None
        cu_kpa = None
        es_mpa = None
        q_adm_kpa = None
        liq_risk = "No licuable"
        if n1_60 is not None and n60 is not None:
            if soil_type in {"sand", "gravel"}:
                phi_deg = round(min(45.0, 20.0 + math.sqrt(20.0 * max(n1_60, 0.0))), 1)
                es_mpa = round(0.75 * (n60 + 15.0), 1)
                # Bowles / Meyerhof preliminar zapata B=2.0 m, s=25 mm (kPa)
                q_adm_kpa = round(min(650.0, max(35.0, 12.0 * n60 * 1.15)), 1)
                if zw is not None and z >= zw and z <= 15.0 and soil_type == "sand":
                    if n1_60 < 15.0:
                        liq_risk = "Alta (H.7)"
                    elif n1_60 < 25.0:
                        liq_risk = "Moderada"
                    else:
                        liq_risk = "Baja"
            elif soil_type in {"clay", "silt", "cohesive_mix"}:
                cu_kpa = round(min(250.0, 6.0 * n60), 1)
                es_mpa = round(max(1.5, 0.35 * n60), 1)
                q_adm_kpa = round(min(420.0, max(25.0, (5.14 * cu_kpa) / 3.0)), 1)
            elif soil_type == "rock":
                q_adm_kpa = round(min(1500.0, 450.0 + 6.0 * float(t.get("rqd_pct") or 50.0)), 1)

        rqd = t.get("rqd_pct")
        tcr = t.get("tcr_pct")
        if rqd is not None:
            rqd_all.append(float(rqd))
        if n60 is not None:
            n60_all.append(n60)

        # Espesor representativo para promedio armónico NSR-10 en primeros 30 m
        if n_field is not None and z <= 30.0:
            z_prev = float(raw_tests[idx - 1]["depth_m"]) if idx > 0 else 0.0
            z_next = float(raw_tests[idx + 1]["depth_m"]) if idx + 1 < len(raw_tests) else min(30.0, float(bh.get("depth_total_m", z)))
            top_i = 0.0 if idx == 0 else 0.5 * (z_prev + z)
            bot_i = min(30.0, z_next if idx + 1 == len(raw_tests) else 0.5 * (z + z_next))
            di = max(0.5, bot_i - top_i)
            n_capped = min(float(n_field), 100.0)
            if n_capped > 0:
                n_values_30m.append((di, n_capped))

        tests_out.append(
            {
                "depth_m": round(z, 2),
                "uscs": mat["code"],
                "n1": t.get("n1"),
                "n2": t.get("n2"),
                "n3": t.get("n3"),
                "refusal": refusal,
                "n_field": round(n_field, 1) if n_field is not None else None,
                "n_display": "R" if refusal else (str(int(round(n_field))) if n_field is not None else "-"),
                "sigma_v_kpa": sig_v,
                "u_kpa": u_kpa,
                "sigma_eff_kpa": sig_eff,
                "ce": round(ce, 3),
                "cb": round(cb, 2),
                "cs": round(cs, 2),
                "cr": round(cr, 2),
                "cn": round(cn, 3),
                "n60": n60,
                "n1_60": n1_60,
                "tcr_pct": float(tcr) if tcr is not None else None,
                "rqd_pct": float(rqd) if rqd is not None else None,
                "rqd_class": classify_rqd(float(rqd) if rqd is not None else None),
                "qu_kpa": float(t["qu_kpa"]) if t.get("qu_kpa") is not None else None,
                "moisture_pct": float(t["moisture_pct"]) if t.get("moisture_pct") is not None else None,
                "ll_pct": float(t["ll_pct"]) if t.get("ll_pct") is not None else None,
                "lp_pct": float(t["lp_pct"]) if t.get("lp_pct") is not None else None,
                "phi_est_deg": phi_deg,
                "cu_est_kpa": cu_kpa,
                "es_est_mpa": es_mpa,
                "q_adm_kpa": q_adm_kpa,
                "liq_risk": liq_risk,
                "sample_code": t.get("sample_code") or "",
            }
        )

    # Perfil sísmico NSR-10 A.2.4 según N medio ponderado (A.2.4.4 / A.2.4-1)
    n_bar = None
    nsr10_profile = "Sin datos SPT"
    nsr10_detail = "Se requieren ensayos SPT o Vs30 para clasificar el perfil de suelo."
    if n_values_30m:
        sum_d = sum(d for d, _ in n_values_30m)
        sum_d_over_n = sum(d / n for d, n in n_values_30m if n > 0)
        if sum_d_over_n > 0:
            n_bar = round(sum_d / sum_d_over_n, 1)
            has_thick_soft_clay = any(
                (float(st.get("depth_to_m", 0)) - float(st.get("depth_from_m", 0))) >= 3.0
                and resolve_lithology(st.get("uscs"))["code"] == "CH"
                and any(r.get("n60") is not None and r["n60"] < 4 and float(st.get("depth_from_m", 0)) <= r["depth_m"] <= float(st.get("depth_to_m", 0)) for r in tests_out)
                for st in strata
            )
            if has_thick_soft_clay:
                nsr10_profile = "E (posible F según espesor blando)"
                nsr10_detail = f"N_ponderado={n_bar}; presencia de arcilla CH muy blanda (N60<4, espesor ≥3 m) requiere verificación de Perfil E/F (NSR-10 A.2.4.2)."
            elif n_bar > 50.0:
                nsr10_profile = "C"
                nsr10_detail = f"Perfil muy denso o roca blanda (N_ponderado = {n_bar} > 50 golpes/pie)."
            elif n_bar >= 15.0:
                nsr10_profile = "D"
                nsr10_detail = f"Suelo rígido (15 ≤ N_ponderado = {n_bar} ≤ 50 golpes/pie, Tabla A.2.4-1)."
            else:
                nsr10_profile = "E"
                nsr10_detail = f"Suelo blando (N_ponderado = {n_bar} < 15 golpes/pie, Tabla A.2.4-1)."

    q_vals = [float(r["q_adm_kpa"]) for r in tests_out if r.get("q_adm_kpa") is not None and 1.0 <= float(r["depth_m"]) <= 6.0]
    if not q_vals:
        q_vals = [float(r["q_adm_kpa"]) for r in tests_out if r.get("q_adm_kpa") is not None]
    liq_high = any("Alta" in str(r.get("liq_risk", "")) for r in tests_out)
    liq_mod = any("Moderada" in str(r.get("liq_risk", "")) for r in tests_out)

    return {
        "borehole_id": bh.get("id"),
        "borehole_name": bh.get("name"),
        "water_table_m": zw,
        "cn_method": cn_method,
        "hammer_efficiency_pct": em,
        "tests": tests_out,
        "n60_mean": round(sum(n60_all) / len(n60_all), 1) if n60_all else None,
        "n60_max": round(max(n60_all), 1) if n60_all else None,
        "rqd_mean": round(sum(rqd_all) / len(rqd_all), 1) if rqd_all else None,
        "q_adm_shallow_kpa": round(min(q_vals), 1) if q_vals else None,
        "liquefaction_summary": "Alta (evaluar H.7)" if liq_high else ("Moderada" if liq_mod else "Baja / No licuable"),
        "nsr10_n_bar": n_bar,
        "nsr10_profile": nsr10_profile,
        "nsr10_detail": nsr10_detail,
    }
