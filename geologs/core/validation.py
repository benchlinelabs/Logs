"""Validación geotécnica de integridad en registros de perforación."""

from __future__ import annotations

from typing import Any


def validate_borehole(bh: dict[str, Any]) -> list[dict[str, str]]:
    """Valida coherencia estratigráfica, SPT, RQD y elevaciones devolviendo lista de hallazgos."""
    issues: list[dict[str, str]] = []
    name = bh.get("name", "Sondeo")
    depth_total = float(bh.get("depth_total_m") or 0.0)
    if depth_total <= 0:
        issues.append({"level": "error", "borehole": name, "msg": "La profundidad total debe ser mayor a 0 m."})

    strata = sorted(bh.get("strata") or [], key=lambda r: float(r.get("depth_from_m", 0.0)))
    prev_to = 0.0
    for idx, st in enumerate(strata, start=1):
        d0 = float(st.get("depth_from_m", 0.0))
        d1 = float(st.get("depth_to_m", 0.0))
        if d1 <= d0:
            issues.append(
                {
                    "level": "error",
                    "borehole": name,
                    "msg": f"Estrato {idx}: profundidad invertida o nula ({d0:.2f} – {d1:.2f} m).",
                }
            )
        if idx == 1 and d0 > 0.02:
            issues.append(
                {
                    "level": "warning",
                    "borehole": name,
                    "msg": f"El primer estrato inicia a {d0:.2f} m (hueco en superficie 0.00 m).",
                }
            )
        if d0 < prev_to - 1e-4:
            issues.append(
                {
                    "level": "error",
                    "borehole": name,
                    "msg": f"Estrato {idx} ({d0:.2f} m) se solapa con el anterior ({prev_to:.2f} m).",
                }
            )
        elif d0 > prev_to + 0.02 and idx > 1:
            issues.append(
                {
                    "level": "warning",
                    "borehole": name,
                    "msg": f"Vacío estratigráfico entre {prev_to:.2f} m y {d0:.2f} m.",
                }
            )
        prev_to = max(prev_to, d1)

    if strata and abs(prev_to - depth_total) > 0.05:
        issues.append(
            {
                "level": "warning",
                "borehole": name,
                "msg": f"La suma estratigráfica termina en {prev_to:.2f} m vs profundidad total {depth_total:.2f} m.",
            }
        )

    for idx, row in enumerate(bh.get("spt_tests") or [], start=1):
        z = float(row.get("depth_m", 0.0))
        if z < 0 or (depth_total > 0 and z > depth_total + 0.5):
            issues.append(
                {
                    "level": "warning",
                    "borehole": name,
                    "msg": f"Ensayo #{idx} a {z:.2f} m excede la profundidad total ({depth_total:.2f} m).",
                }
            )
        rqd = row.get("rqd_pct")
        tcr = row.get("tcr_pct")
        if rqd is not None and tcr is not None and float(rqd) > float(tcr) + 1e-4:
            issues.append(
                {
                    "level": "error",
                    "borehole": name,
                    "msg": f"Ensayo #{idx} ({z:.2f} m): RQD ({rqd}%) no puede superar TCR ({tcr}%).",
                }
            )
    return issues
