"""Lectura y escritura del estándar geotécnico AGS 4.1 (PROJ, LOCA, GEOL, ISPT, CORE, SAMP, WSTG)."""

from __future__ import annotations

import csv
import io
from typing import Any

from geologs.core.geodesy import latlon_to_planar, planar_to_latlon


def _csv_line(items: list[Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_ALL)
    writer.writerow([str(x if x is not None else "") for x in items])
    return buf.getvalue()


def export_ags4(project: dict[str, Any]) -> str:
    """Exporta proyecto completo a texto estándar AGS 4.1."""
    out: list[str] = []

    def add_group(group: str, headings: list[str], units: list[str], types: list[str], rows: list[list[Any]]) -> None:
        out.append(_csv_line(["GROUP", group]))
        out.append(_csv_line(["HEADING", *headings]))
        out.append(_csv_line(["UNIT", *units]))
        out.append(_csv_line(["TYPE", *types]))
        for r in rows:
            out.append(_csv_line(["DATA", *r]))
        out.append("\n")

    add_group(
        "PROJ",
        ["PROJ_ID", "PROJ_NAME", "PROJ_LOC", "PROJ_CLNT", "PROJ_CONT", "PROJ_ENG", "PROJ_MEMO"],
        ["", "", "", "", "", "", ""],
        ["ID", "X", "X", "X", "X", "X", "X"],
        [[str(project.get("id", "PRJ-01")), project.get("name", ""), project.get("location", ""), project.get("client", ""), project.get("company_name", ""), project.get("responsible", ""), project.get("crs", "EPSG:9377")]],
    )

    loca_rows, geol_rows, ispt_rows, core_rows, samp_rows, wstg_rows = [], [], [], [], [], []
    for b in project.get("boreholes") or []:
        bid = b.get("name", "BH")
        loca_rows.append([bid, "CP", b.get("easting") or "", b.get("northing") or "", b.get("elevation_m") or "", b.get("depth_total_m") or "", b.get("drilling_date") or "", b.get("lat") or "", b.get("lon") or "", b.get("observations") or ""])
        for st in b.get("strata") or []:
            geol_rows.append([bid, st.get("depth_from_m"), st.get("depth_to_m"), st.get("description", ""), st.get("uscs", ""), st.get("uscs", "")])
        for idx, t in enumerate(b.get("spt_tests") or [], start=1):
            ispt_rows.append([bid, t.get("depth_m"), t.get("n1") or "", t.get("n2") or "", t.get("n3") or "", idx])
            if t.get("tcr_pct") is not None or t.get("rqd_pct") is not None:
                core_rows.append([bid, t.get("depth_m"), float(t["depth_m"]) + 1.5, t.get("tcr_pct") or "", t.get("rqd_pct") or ""])
        for s in b.get("samples") or []:
            samp_rows.append([bid, s.get("depth_from_m"), s.get("type", "SPT"), s.get("code", ""), s.get("depth_to_m") or ""])
        for w in b.get("water_levels") or []:
            wstg_rows.append([bid, w.get("depth_m"), w.get("note", "")])

    add_group("LOCA", ["LOCA_ID", "LOCA_TYPE", "LOCA_NATE", "LOCA_NATN", "LOCA_GL", "LOCA_FDEP", "LOCA_STAR", "LOCA_LAT", "LOCA_LON", "LOCA_REM"], ["", "", "m", "m", "m", "m", "yyyy-mm-dd", "deg", "deg", ""], ["ID", "PA", "2DP", "2DP", "2DP", "2DP", "DT", "4DP", "4DP", "X"], loca_rows)
    if geol_rows:
        add_group("GEOL", ["LOCA_ID", "GEOL_TOP", "GEOL_BASE", "GEOL_DESC", "GEOL_LEG", "GEOL_GEOL"], ["", "m", "m", "", "", ""], ["ID", "2DP", "2DP", "X", "PA", "X"], geol_rows)
    if ispt_rows:
        add_group("ISPT", ["LOCA_ID", "ISPT_TOP", "ISPT_N1", "ISPT_N2", "ISPT_N3", "ISPT_REP"], ["", "m", "", "", "", ""], ["ID", "2DP", "X", "X", "X", "0DP"], ispt_rows)
    if core_rows:
        add_group("CORE", ["LOCA_ID", "CORE_TOP", "CORE_BOT", "CORE_PREC", "CORE_RQD"], ["", "m", "m", "%", "%"], ["ID", "2DP", "2DP", "1DP", "1DP"], core_rows)
    if samp_rows:
        add_group("SAMP", ["LOCA_ID", "SAMP_TOP", "SAMP_TYPE", "SAMP_REF", "SAMP_BASE"], ["", "m", "", "", "m"], ["ID", "2DP", "PA", "ID", "2DP"], samp_rows)
    if wstg_rows:
        add_group("WSTG", ["LOCA_ID", "WSTG_DPTH", "WSTG_REM"], ["", "m", ""], ["ID", "2DP", "X"], wstg_rows)

    return "".join(out)


def import_ags4(ags_text: str) -> dict[str, Any]:
    """Importa un archivo AGS 4.x hacia estructura de proyecto Logs."""
    groups: dict[str, list[dict[str, str]]] = {}
    cur_group: str | None = None
    headings: list[str] = []

    reader = csv.reader(io.StringIO(ags_text))
    for row in reader:
        if not row:
            continue
        tag = row[0].strip().upper()
        if tag == "GROUP" and len(row) > 1:
            cur_group = row[1].strip().upper()
            groups.setdefault(cur_group, [])
            headings = []
        elif tag == "HEADING" and cur_group:
            headings = [h.strip().upper() for h in row[1:]]
        elif tag == "DATA" and cur_group and headings:
            rec = {headings[i]: (row[i + 1].strip() if i + 1 < len(row) else "") for i in range(len(headings))}
            groups[cur_group].append(rec)

    proj_row = (groups.get("PROJ") or [{}])[0]
    crs = proj_row.get("PROJ_MEMO") if proj_row.get("PROJ_MEMO", "").startswith("EPSG:") else "EPSG:9377"
    bh_map: dict[str, dict[str, Any]] = {}

    for r in groups.get("LOCA") or []:
        bid = r.get("LOCA_ID") or f"P-{len(bh_map) + 1:02d}"
        east = float(r["LOCA_NATE"]) if r.get("LOCA_NATE") else None
        north = float(r["LOCA_NATN"]) if r.get("LOCA_NATN") else None
        lat = float(r["LOCA_LAT"]) if r.get("LOCA_LAT") else None
        lon = float(r["LOCA_LON"]) if r.get("LOCA_LON") else None
        if (lat is None or lon is None) and east is not None and north is not None:
            lat, lon = planar_to_latlon(east, north, crs=crs)
        elif (east is None or north is None) and lat is not None and lon is not None:
            east, north = latlon_to_planar(lat, lon, crs=crs)

        bh_map[bid] = {
            "name": bid,
            "elevation_m": float(r["LOCA_GL"]) if r.get("LOCA_GL") else 2560.0,
            "depth_total_m": float(r["LOCA_FDEP"]) if r.get("LOCA_FDEP") else 15.0,
            "easting": east,
            "northing": north,
            "lat": lat,
            "lon": lon,
            "drilling_date": r.get("LOCA_STAR", ""),
            "observations": r.get("LOCA_REM", ""),
            "strata": [],
            "water_levels": [],
            "spt_tests": [],
            "samples": [],
            "photos": [],
        }

    for r in groups.get("GEOL") or []:
        bid = r.get("LOCA_ID", "")
        if bid in bh_map and r.get("GEOL_TOP") and r.get("GEOL_BASE"):
            bh_map[bid]["strata"].append(
                {
                    "depth_from_m": float(r["GEOL_TOP"]),
                    "depth_to_m": float(r["GEOL_BASE"]),
                    "uscs": r.get("GEOL_LEG") or r.get("GEOL_GEOL") or "CL",
                    "description": r.get("GEOL_DESC", ""),
                }
            )

    for r in groups.get("ISPT") or []:
        bid = r.get("LOCA_ID", "")
        if bid in bh_map and r.get("ISPT_TOP"):
            bh_map[bid]["spt_tests"].append(
                {
                    "depth_m": float(r["ISPT_TOP"]),
                    "n1": r.get("ISPT_N1") or None,
                    "n2": r.get("ISPT_N2") or None,
                    "n3": r.get("ISPT_N3") or None,
                }
            )

    for r in groups.get("CORE") or []:
        bid = r.get("LOCA_ID", "")
        if bid in bh_map and r.get("CORE_TOP"):
            z = float(r["CORE_TOP"])
            matched = next((t for t in bh_map[bid]["spt_tests"] if abs(float(t["depth_m"]) - z) < 0.1), None)
            tcr = float(r["CORE_PREC"]) if r.get("CORE_PREC") else None
            rqd = float(r["CORE_RQD"]) if r.get("CORE_RQD") else None
            if matched:
                matched["tcr_pct"] = tcr
                matched["rqd_pct"] = rqd
            else:
                bh_map[bid]["spt_tests"].append({"depth_m": z, "tcr_pct": tcr, "rqd_pct": rqd})

    for r in groups.get("SAMP") or []:
        bid = r.get("LOCA_ID", "")
        if bid in bh_map and r.get("SAMP_TOP"):
            bh_map[bid]["samples"].append(
                {
                    "code": r.get("SAMP_REF", ""),
                    "depth_from_m": float(r["SAMP_TOP"]),
                    "depth_to_m": float(r["SAMP_BASE"]) if r.get("SAMP_BASE") else float(r["SAMP_TOP"]) + 0.45,
                    "type": r.get("SAMP_TYPE", "SPT"),
                }
            )

    for r in groups.get("WSTG") or []:
        bid = r.get("LOCA_ID", "")
        if bid in bh_map and r.get("WSTG_DPTH"):
            bh_map[bid]["water_levels"].append({"depth_m": float(r["WSTG_DPTH"]), "note": r.get("WSTG_REM", "AGS")})

    return {
        "name": proj_row.get("PROJ_NAME") or "Campaña Importada AGS",
        "client": proj_row.get("PROJ_CLNT", ""),
        "location": proj_row.get("PROJ_LOC", ""),
        "crs": crs,
        "company_name": proj_row.get("PROJ_CONT") or "Benchline Geotecnia",
        "responsible": proj_row.get("PROJ_ENG", ""),
        "boreholes": list(bh_map.values()),
    }
