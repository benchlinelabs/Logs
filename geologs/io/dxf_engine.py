"""Lector de curvas topográficas DXF y escritor CAD DXF AC1009 (R12) con bloques, LTYPE DASHED y capas."""

from __future__ import annotations

import math
from typing import Any

from geologs.core.lithology import resolve_lithology


def _dxf_pairs(text: str) -> list[tuple[int, str]]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    pairs: list[tuple[int, str]] = []
    i = 0
    n = len(lines)
    while i + 1 < n:
        code_raw = lines[i].strip()
        val_raw = lines[i + 1].strip()
        i += 2
        if not code_raw:
            continue
        try:
            code = int(code_raw)
        except ValueError:
            continue
        pairs.append((code, val_raw))
    return pairs


def parse_dxf_contours(dxf_text: str) -> list[tuple[tuple[float, float], tuple[float, float], float]]:
    """Extrae segmentos de curvas de nivel ((x1,y1), (x2,y2), elev) desde LINE, LWPOLYLINE y POLYLINE."""
    if not dxf_text or not dxf_text.strip():
        return []
    pairs = _dxf_pairs(dxf_text)
    segments: list[tuple[tuple[float, float], tuple[float, float], float]] = []

    in_entities = False
    i = 0
    n = len(pairs)
    while i < n:
        code, val = pairs[i]
        if code == 2 and val.upper() == "ENTITIES":
            in_entities = True
            i += 1
            continue
        if in_entities and code == 0 and val.upper() == "ENDSEC":
            break
        if not in_entities:
            i += 1
            continue

        if code == 0 and val.upper() == "LINE":
            props: dict[int, float] = {}
            i += 1
            while i < n and pairs[i][0] != 0:
                c, v = pairs[i]
                if c in {10, 20, 30, 11, 21, 31, 38}:
                    try:
                        props[c] = float(v)
                    except ValueError:
                        pass
                i += 1
            x1, y1 = props.get(10), props.get(20)
            x2, y2 = props.get(11), props.get(21)
            elev = props.get(38, props.get(30, props.get(31)))
            if None not in (x1, y1, x2, y2) and elev is not None:
                segments.append(((float(x1), float(y1)), (float(x2), float(y2)), float(elev)))
            continue

        if code == 0 and val.upper() == "LWPOLYLINE":
            pts: list[tuple[float, float]] = []
            cur_x: float | None = None
            elev: float | None = None
            closed = False
            i += 1
            while i < n and pairs[i][0] != 0:
                c, v = pairs[i]
                if c == 38 or c == 30:
                    try:
                        elev = float(v)
                    except ValueError:
                        pass
                elif c == 70:
                    try:
                        closed = bool(int(v) & 1)
                    except ValueError:
                        pass
                elif c == 10:
                    try:
                        cur_x = float(v)
                    except ValueError:
                        cur_x = None
                elif c == 20 and cur_x is not None:
                    try:
                        pts.append((cur_x, float(v)))
                    except ValueError:
                        pass
                    cur_x = None
                i += 1
            if elev is not None and len(pts) >= 2:
                for k in range(len(pts) - 1):
                    segments.append((pts[k], pts[k + 1], float(elev)))
                if closed and len(pts) > 2:
                    segments.append((pts[-1], pts[0], float(elev)))
            continue

        if code == 0 and val.upper() == "POLYLINE":
            poly_elev: float | None = None
            closed = False
            pts_3d: list[tuple[float, float, float | None]] = []
            i += 1
            while i < n and pairs[i][0] != 0:
                c, v = pairs[i]
                if c == 30:
                    try:
                        poly_elev = float(v)
                    except ValueError:
                        pass
                elif c == 70:
                    try:
                        closed = bool(int(v) & 1)
                    except ValueError:
                        pass
                i += 1
            while i < n:
                if pairs[i][0] == 0 and pairs[i][1].upper() == "SEQEND":
                    i += 1
                    break
                if pairs[i][0] == 0 and pairs[i][1].upper() == "VERTEX":
                    vx = vy = vz = None
                    i += 1
                    while i < n and pairs[i][0] != 0:
                        c, v = pairs[i]
                        try:
                            if c == 10:
                                vx = float(v)
                            elif c == 20:
                                vy = float(v)
                            elif c == 30:
                                vz = float(v)
                        except ValueError:
                            pass
                        i += 1
                    if vx is not None and vy is not None:
                        pts_3d.append((vx, vy, vz if vz is not None else poly_elev))
                    continue
                i += 1
            if len(pts_3d) >= 2:
                for k in range(len(pts_3d) - 1):
                    z = pts_3d[k][2] if pts_3d[k][2] is not None else poly_elev
                    if z is not None:
                        segments.append(((pts_3d[k][0], pts_3d[k][1]), (pts_3d[k + 1][0], pts_3d[k + 1][1]), float(z)))
                if closed and len(pts_3d) > 2:
                    z = pts_3d[-1][2] if pts_3d[-1][2] is not None else poly_elev
                    if z is not None:
                        segments.append(((pts_3d[-1][0], pts_3d[-1][1]), (pts_3d[0][0], pts_3d[0][1]), float(z)))
            continue

        i += 1

    return segments


class DxfR12Writer:
    """Generador ASCII DXF AC1009 con tablas LTYPE/LAYER y bloque SONDEO_MARK reutilizable."""

    def __init__(self) -> None:
        self.entities: list[str] = []
        self.layers: dict[str, tuple[int, str]] = {
            "0": (7, "CONTINUOUS"),
            "GEOL-PLAN-SONDEOS": (3, "CONTINUOUS"),
            "GEOL-PLAN-TEXTO": (7, "CONTINUOUS"),
            "GEOL-PLAN-CORTE": (1, "DASHED"),
            "GEOL-TABLA-COORD": (7, "CONTINUOUS"),
            "GEOL-1D-COLUMNAS": (7, "CONTINUOUS"),
            "GEOL-1D-TRAMA": (8, "CONTINUOUS"),
            "GEOL-1D-SPT": (4, "CONTINUOUS"),
            "GEOL-SEC-TERRENO": (3, "CONTINUOUS"),
            "GEOL-SEC-GRILLA": (9, "CONTINUOUS"),
            "GEOL-SEC-CORREL": (8, "DASHED"),
            "GEOL-SEC-FREATICO": (5, "DASHED"),
            "GEOL-SEC-TEXTO": (7, "CONTINUOUS"),
        }
        self._xs: list[float] = []
        self._ys: list[float] = []

    def _track(self, x: float, y: float) -> None:
        self._xs.append(x)
        self._ys.append(y)

    def add_line(self, x1: float, y1: float, x2: float, y2: float, layer: str, color: int | None = None, ltype: str | None = None) -> None:
        self._track(x1, y1)
        self._track(x2, y2)
        parts = ["0", "LINE", "8", layer]
        if ltype:
            parts.extend(["6", ltype])
        if color is not None:
            parts.extend(["62", str(color)])
        parts.extend(
            ["10", f"{x1:.4f}", "20", f"{y1:.4f}", "30", "0.0", "11", f"{x2:.4f}", "21", f"{y2:.4f}", "31", "0.0"]
        )
        self.entities.extend(parts)

    def add_polyline(self, pts: list[tuple[float, float]], layer: str, closed: bool = False, color: int | None = None, ltype: str | None = None) -> None:
        if len(pts) < 2:
            return
        for x, y in pts:
            self._track(x, y)
        parts = ["0", "POLYLINE", "8", layer, "66", "1", "70", "1" if closed else "0"]
        if ltype:
            parts.extend(["6", ltype])
        if color is not None:
            parts.extend(["62", str(color)])
        for x, y in pts:
            parts.extend(["0", "VERTEX", "8", layer, "10", f"{x:.4f}", "20", f"{y:.4f}", "30", "0.0"])
        parts.extend(["0", "SEQEND"])
        self.entities.extend(parts)

    def add_circle(self, cx: float, cy: float, r: float, layer: str, color: int | None = None) -> None:
        self._track(cx - r, cy - r)
        self._track(cx + r, cy + r)
        parts = ["0", "CIRCLE", "8", layer]
        if color is not None:
            parts.extend(["62", str(color)])
        parts.extend(["10", f"{cx:.4f}", "20", f"{cy:.4f}", "30", "0.0", "40", f"{r:.4f}"])
        self.entities.extend(parts)

    def add_insert(self, block_name: str, cx: float, cy: float, scale: float, layer: str, color: int | None = None) -> None:
        self._track(cx - scale, cy - scale)
        self._track(cx + scale, cy + scale)
        parts = ["0", "INSERT", "8", layer, "2", block_name]
        if color is not None:
            parts.extend(["62", str(color)])
        parts.extend(["10", f"{cx:.4f}", "20", f"{cy:.4f}", "30", "0.0", "41", f"{scale:.4f}", "42", f"{scale:.4f}", "43", "1.0"])
        self.entities.extend(parts)

    def add_text(self, x: float, y: float, height: float, text: str, layer: str, color: int | None = None) -> None:
        self._track(x, y)
        clean = str(text or "").replace("\n", " ").strip()
        parts = ["0", "TEXT", "8", layer]
        if color is not None:
            parts.extend(["62", str(color)])
        parts.extend(["10", f"{x:.4f}", "20", f"{y:.4f}", "30", "0.0", "40", f"{height:.4f}", "1", clean])
        self.entities.extend(parts)

    def add_lithology_box(self, x0: float, y_bot: float, x1: float, y_top: float, uscs: str, layer_col: str, layer_hatch: str) -> None:
        mat = resolve_lithology(uscs)
        aci = int(mat["aci"])
        self.add_polyline([(x0, y_bot), (x1, y_bot), (x1, y_top), (x0, y_top)], layer=layer_col, closed=True, color=aci)
        h = y_top - y_bot
        w = x1 - x0
        if h <= 0.1 or w <= 0.1:
            return
        pat = mat["pattern"]
        step_y = max(0.6, min(2.0, h / 4.0))
        y = y_bot + step_y * 0.5
        while y < y_top - 0.15:
            if "clay" in pat or "shale" in pat:
                self.add_line(x0 + 0.15 * w, y, x0 + 0.45 * w, y, layer_hatch, color=aci)
                self.add_line(x0 + 0.55 * w, y, x0 + 0.85 * w, y, layer_hatch, color=aci)
            elif "sand" in pat or "silt" in pat:
                self.add_circle(x0 + 0.25 * w, y, min(0.08 * w, 0.2), layer_hatch, color=aci)
                self.add_circle(x0 + 0.72 * w, y, min(0.08 * w, 0.2), layer_hatch, color=aci)
            elif "gravel" in pat:
                self.add_circle(x0 + 0.35 * w, y, min(0.14 * w, 0.35), layer_hatch, color=aci)
                self.add_circle(x0 + 0.70 * w, y, min(0.11 * w, 0.28), layer_hatch, color=aci)
            elif "rock" in mat["soil_type"] or "sandstone" in pat or "limestone" in pat:
                self.add_line(x0, y, x1, y, layer_hatch, color=aci)
                self.add_line(x0 + 0.5 * w, y, x0 + 0.5 * w, min(y_top, y + step_y), layer_hatch, color=aci)
            else:
                self.add_line(x0 + 0.2 * w, y - 0.2, x0 + 0.8 * w, y + 0.2, layer_hatch, color=aci)
                self.add_line(x0 + 0.8 * w, y - 0.2, x0 + 0.2 * w, y + 0.2, layer_hatch, color=aci)
            y += step_y

    def render(self) -> str:
        xmin = min(self._xs) if self._xs else 0.0
        ymin = min(self._ys) if self._ys else 0.0
        xmax = max(self._xs) if self._xs else 100.0
        ymax = max(self._ys) if self._ys else 100.0

        out = [
            "0", "SECTION", "2", "HEADER",
            "9", "$ACADVER", "1", "AC1009",
            "9", "$INSUNITS", "70", "6",
            "9", "$LTSCALE", "40", "1.0",
            "9", "$EXTMIN", "10", f"{xmin:.4f}", "20", f"{ymin:.4f}", "30", "0.0",
            "9", "$EXTMAX", "10", f"{xmax:.4f}", "20", f"{ymax:.4f}", "30", "0.0",
            "0", "ENDSEC",
            "0", "SECTION", "2", "TABLES",
            "0", "TABLE", "2", "LTYPE", "70", "2",
            "0", "LTYPE", "2", "CONTINUOUS", "70", "64", "3", "Solid line", "72", "65", "73", "0", "40", "0.0",
            "0", "LTYPE", "2", "DASHED", "70", "64", "3", "Dashed __ __ __", "72", "65", "73", "2", "40", "6.0", "49", "4.0", "49", "-2.0",
            "0", "ENDTAB",
            "0", "TABLE", "2", "LAYER", "70", str(len(self.layers)),
        ]
        for lname, (aci, ltype) in self.layers.items():
            out.extend(["0", "LAYER", "2", lname, "70", "0", "62", str(aci), "6", ltype])
        out.extend([
            "0", "ENDTAB",
            "0", "ENDSEC",
            "0", "SECTION", "2", "BLOCKS",
            "0", "BLOCK", "8", "0", "2", "SONDEO_MARK", "70", "0", "10", "0.0", "20", "0.0", "30", "0.0",
            "0", "CIRCLE", "8", "0", "10", "0.0", "20", "0.0", "30", "0.0", "40", "1.0",
            "0", "LINE", "8", "0", "10", "-1.4", "20", "0.0", "30", "0.0", "11", "1.4", "21", "0.0", "31", "0.0",
            "0", "LINE", "8", "0", "10", "0.0", "20", "-1.4", "30", "0.0", "11", "0.0", "21", "1.4", "31", "0.0",
            "0", "ENDBLK",
            "0", "ENDSEC",
            "0", "SECTION", "2", "ENTITIES",
        ])
        out.extend(self.entities)
        out.extend(["0", "ENDSEC", "0", "EOF"])
        return "\n".join(out)


def build_project_dxf(
    project: dict[str, Any],
    section_data: dict[str, Any],
    analyses: dict[str, dict[str, Any]],
    v_exag: float = 2.0,
) -> str:
    """Construye DXF completo: planta con bloques SONDEO_MARK, tabla de coordenadas, columnas 1D y sección 2D."""
    w = DxfR12Writer()
    bhs = [b for b in (project.get("boreholes") or []) if b.get("easting") is not None and b.get("northing") is not None]

    xs = [float(b["easting"]) for b in bhs] or [5000000.0]
    ys = [float(b["northing"]) for b in bhs] or [2000000.0]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span = max(max_x - min_x, max_y - min_y, 80.0)
    r_sym = max(1.8, span * 0.014)
    txt_h = max(2.0, span * 0.018)

    for b in bhs:
        bx, by = float(b["easting"]), float(b["northing"])
        w.add_insert("SONDEO_MARK", bx, by, r_sym, "GEOL-PLAN-SONDEOS", color=3)
        elev = float(b.get("elevation_m") or 0.0)
        d_tot = float(b.get("depth_total_m") or 0.0)
        w.add_text(bx + r_sym * 1.6, by + 0.5 * txt_h, txt_h, f"{b['name']} (Z={elev:.1f}m | P={d_tot:.1f}m)", "GEOL-PLAN-TEXTO")

    if section_data.get("start_pt") and section_data.get("end_pt"):
        sx0, sy0 = section_data["start_pt"]
        sx1, sy1 = section_data["end_pt"]
        w.add_line(sx0, sy0, sx1, sy1, "GEOL-PLAN-CORTE", color=1, ltype="DASHED")
        w.add_text(sx0, sy0 + txt_h, txt_h * 1.1, "A", "GEOL-PLAN-CORTE", color=1)
        w.add_text(sx1, sy1 + txt_h, txt_h * 1.1, "A'", "GEOL-PLAN-CORTE", color=1)

    tbl_x = max_x + span * 0.16
    tbl_y = max_y
    row_h = txt_h * 2.2
    w.add_text(tbl_x, tbl_y + row_h * 1.2, txt_h * 1.15, f"TABLA DE COORDENADAS ({project.get('crs', 'EPSG:9377')})", "GEOL-TABLA-COORD")
    col_w = [txt_h * 10, txt_h * 13, txt_h * 13, txt_h * 9, txt_h * 9]
    total_w = sum(col_w)
    headers = ["Sondeo", "Este (m)", "Norte (m)", "Cota (m)", "Prof (m)"]
    w.add_polyline([(tbl_x, tbl_y), (tbl_x + total_w, tbl_y), (tbl_x + total_w, tbl_y - row_h), (tbl_x, tbl_y - row_h)], "GEOL-TABLA-COORD", closed=True)
    cx = tbl_x
    for idx, hd in enumerate(headers):
        w.add_text(cx + txt_h * 0.4, tbl_y - row_h * 0.7, txt_h * 0.8, hd, "GEOL-TABLA-COORD")
        cx += col_w[idx]
    for r_idx, b in enumerate(bhs, start=1):
        ry_top = tbl_y - r_idx * row_h
        ry_bot = ry_top - row_h
        w.add_polyline([(tbl_x, ry_bot), (tbl_x + total_w, ry_bot), (tbl_x + total_w, ry_top), (tbl_x, ry_top)], "GEOL-TABLA-COORD", closed=True)
        vals = [b["name"], f"{float(b['easting']):.2f}", f"{float(b['northing']):.2f}", f"{float(b.get('elevation_m', 0)):.2f}", f"{float(b.get('depth_total_m', 0)):.2f}"]
        cx = tbl_x
        for idx, val in enumerate(vals):
            w.add_text(cx + txt_h * 0.4, ry_bot + row_h * 0.3, txt_h * 0.78, val, "GEOL-TABLA-COORD")
            cx += col_w[idx]

    sec_origin_x = min_x
    sec_origin_y = min_y - span * 0.65
    z_min = float(section_data.get("z_min") or 2520.0)
    z_max = float(section_data.get("z_max") or 2570.0)
    sec_len = max(float(section_data.get("length_m") or 100.0), 40.0)

    def sx(chainage: float) -> float:
        return sec_origin_x + chainage

    def sy(elev: float) -> float:
        return sec_origin_y + (elev - z_min) * v_exag

    w.add_text(
        sec_origin_x,
        sy(z_max) + 8.0,
        3.5,
        f"SECCION GEOLOGICA A-A' - {project.get('name', '')} (Escala 1H:{v_exag:g}V)",
        "GEOL-SEC-TEXTO",
        color=7,
    )

    z_tick = math.floor(z_min / 5.0) * 5.0
    while z_tick <= z_max + 2.0:
        yg = sy(z_tick)
        w.add_line(sec_origin_x, yg, sec_origin_x + sec_len, yg, "GEOL-SEC-GRILLA", color=9)
        w.add_text(sec_origin_x - 14.0, yg - 0.8, 2.0, f"{z_tick:.0f}m", "GEOL-SEC-TEXTO")
        z_tick += 5.0

    terrain_pts = [(sx(t["s_m"]), sy(t["elev_m"])) for t in section_data.get("terrain_profile") or []]
    if len(terrain_pts) >= 2:
        w.add_polyline(terrain_pts, "GEOL-SEC-TERRENO", closed=False, color=3)

    for corr in section_data.get("correlations") or []:
        mat = resolve_lithology(corr["uscs"])
        aci = int(mat["aci"])
        w.add_line(sx(corr["x_left"]), sy(corr["top_left"]), sx(corr["x_right"]), sy(corr["top_right"]), "GEOL-SEC-CORREL", color=aci, ltype="DASHED")
        w.add_line(sx(corr["x_left"]), sy(corr["bot_left"]), sx(corr["x_right"]), sy(corr["bot_right"]), "GEOL-SEC-CORREL", color=aci, ltype="DASHED")

    wl_pts = [(sx(pt["s_m"]), sy(pt["elev_m"])) for pt in section_data.get("water_line") or []]
    if len(wl_pts) >= 2:
        w.add_polyline(wl_pts, "GEOL-SEC-FREATICO", closed=False, color=5, ltype="DASHED")

    col_half_w = max(2.5, sec_len * 0.015)
    for bh in section_data.get("projected_boreholes") or []:
        cx = sx(bh["chainage_m"])
        top_y = sy(bh["elevation_m"])
        w.add_text(cx - col_half_w, top_y + 3.2, 2.6, bh["name"], "GEOL-SEC-TEXTO")
        for st in bh.get("strata") or []:
            y_top = sy(st["elev_top_m"])
            y_bot = sy(st["elev_bot_m"])
            w.add_lithology_box(cx - col_half_w, y_bot, cx + col_half_w, y_top, st["uscs"], "GEOL-1D-COLUMNAS", "GEOL-1D-TRAMA")
            w.add_text(cx + col_half_w + 1.5, 0.5 * (y_top + y_bot), 1.6, st["uscs"], "GEOL-SEC-TEXTO")

        an = analyses.get(str(bh.get("id")), {})
        spt_pts: list[tuple[float, float]] = []
        for t in an.get("tests") or []:
            if t.get("n60") is not None:
                zy = sy(bh["elevation_m"] - float(t["depth_m"]))
                px = cx - col_half_w - min(float(t["n60"]), 85.0) * 0.14
                spt_pts.append((px, zy))
                w.add_text(px - 5.5, zy - 0.6, 1.4, f"N60={t['n60']}", "GEOL-1D-SPT", color=4)
        if len(spt_pts) >= 2:
            w.add_polyline(spt_pts, "GEOL-1D-SPT", closed=False, color=4)

    return w.render()
