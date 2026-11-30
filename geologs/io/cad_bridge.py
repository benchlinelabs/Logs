"""Puente AutoCAD / Civil 3D: generador AutoLISP (.lsp) con HATCH nativos y detector local .DWG."""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from geologs.core.lithology import resolve_lithology


def _clean_external_env() -> dict[str, str]:
    """Remueve rutas internas de PyInstaller (_MEIPASS) antes de lanzar binarios externos como AutoCAD."""
    env = os.environ.copy()
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass and "PATH" in env:
        mei_norm = os.path.normcase(os.path.normpath(str(meipass)))
        parts = [p for p in env["PATH"].split(os.pathsep) if os.path.normcase(os.path.normpath(p)) != mei_norm]
        env["PATH"] = os.pathsep.join(parts)
    env.pop("_MEIPASS2", None)
    return env


def _run_quiet_subprocess(cmd: list[str], cwd: str, timeout: int) -> subprocess.CompletedProcess[bytes]:
    """Ejecuta binarios externos sin consola y suprime alertas modales DLL de Windows (SEM_FAILCRITICALERRORS)."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    prev_mode = None
    if sys.platform == "win32":
        try:
            k32 = ctypes.windll.kernel32
            prev_mode = k32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
        except Exception:
            prev_mode = None
    try:
        return subprocess.run(
            cmd,
            cwd=cwd,
            env=_clean_external_env(),
            capture_output=True,
            timeout=timeout,
            creationflags=flags,
        )
    finally:
        if prev_mode is not None:
            try:
                ctypes.windll.kernel32.SetErrorMode(prev_mode)
            except Exception:
                pass


def _lisp_escape(text: Any) -> str:
    return str(text or "").replace("\\", "/").replace('"', "'").replace("\n", " ").strip()


def _cad_hatch_for_uscs(uscs: str) -> tuple[str, float]:
    """Asocia código litológico con patrón AutoCAD estándar y escala segura."""
    mat = resolve_lithology(uscs)
    pat = mat["pattern"]
    if "clay" in pat or "shale" in pat:
        return "ANSI31", 1.2
    if "sand" in pat or "silt" in pat:
        return "AR-SAND", 0.12
    if "gravel" in pat:
        return "GRAVEL", 0.35
    if "sandstone" in pat or "limestone" in pat:
        return "BRICK", 0.55
    if "igneous" in pat:
        return "CROSS", 0.8
    return "ANSI37", 1.0


def build_project_autolisp(
    project: dict[str, Any],
    section_data: dict[str, Any],
    analyses: dict[str, dict[str, Any]],
    v_exag: float = 2.0,
) -> str:
    """Genera una rutina AutoLISP (.lsp) autocontenida para AutoCAD / Civil 3D (comando LOGSDRAW)."""
    bhs = [b for b in (project.get("boreholes") or []) if b.get("easting") is not None and b.get("northing") is not None]
    xs = [float(b["easting"]) for b in bhs] or [4880000.0]
    ys = [float(b["northing"]) for b in bhs] or [2076000.0]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span = max(max_x - min_x, max_y - min_y, 80.0)
    r_sym = max(1.8, span * 0.014)
    txt_h = max(2.0, span * 0.018)

    z_min = float(section_data.get("z_min") or 2520.0)
    z_max = float(section_data.get("z_max") or 2570.0)
    sec_len = max(float(section_data.get("length_m") or 100.0), 40.0)
    default_ox = min_x
    default_oy = min_y - span * 0.65

    lines: list[str] = [
        f";;; Logs v1.1.0 — Puente CAD / Civil 3D para '{_lisp_escape(project.get('name'))}'",
        ";;; Instrucciones: arrastre este archivo sobre su plano .DWG o ejecute APPLOAD -> LOGSDRAW.",
        "(defun _logs_layer (name aci)",
        '  (if (not (tblsearch "LAYER" name))',
        '    (entmakex (list \'(0 . "LAYER") \'(100 . "AcDbSymbolTableRecord") \'(100 . "AcDbLayerTableRecord") (cons 2 name) \'(70 . 0) (cons 62 aci) \'(6 . "CONTINUOUS")))',
        "  )",
        ")",
        "(defun _logs_txt (layer x y h txt aci)",
        '  (entmakex (list \'(0 . "TEXT") (cons 8 layer) (cons 10 (list x y 0.0)) (cons 40 h) (cons 1 txt) (cons 62 aci)))',
        ")",
        "(defun _logs_line (layer x1 y1 x2 y2 aci)",
        '  (entmakex (list \'(0 . "LINE") (cons 8 layer) (cons 10 (list x1 y1 0.0)) (cons 11 (list x2 y2 0.0)) (cons 62 aci)))',
        ")",
        "(defun _logs_box_hatch (layer_col layer_hat x0 y0 x1 y1 pat sc aci / ent)",
        "  (setq ent (entmakex (list '(0 . \"LWPOLYLINE\") '(100 . \"AcDbEntity\") (cons 8 layer_col) (cons 62 aci) '(100 . \"AcDbPolyline\") '(90 . 4) '(70 . 1) (cons 10 (list x0 y0)) (cons 10 (list x1 y0)) (cons 10 (list x1 y1)) (cons 10 (list x0 y1)))))",
        "  (if ent",
        "    (if (vl-catch-all-error-p (vl-catch-all-apply '(lambda () (command \"_.-LAYER\" \"_S\" layer_hat \"\") (command \"_.-HATCH\" \"_P\" pat sc 0.0 \"_S\" ent \"\" \"\"))))",
        "      (vl-catch-all-apply '(lambda () (command \"_.-HATCH\" \"_P\" \"ANSI31\" 0.8 0.0 \"_S\" ent \"\" \"\")))",
        "    )",
        "  )",
        ")",
        "(defun c:LOGSDRAW (/ old_os old_cmd old_clayer pt ox oy)",
        '  (setq old_os (getvar "OSMODE") old_cmd (getvar "CMDECHO") old_clayer (getvar "CLAYER"))',
        '  (setvar "OSMODE" 0) (setvar "CMDECHO" 0)',
        '  (_logs_layer "GEOL-PLAN-SONDEOS" 3)',
        '  (_logs_layer "GEOL-PLAN-TEXTO" 7)',
        '  (_logs_layer "GEOL-PLAN-CORTE" 1)',
        '  (_logs_layer "GEOL-TABLA-COORD" 7)',
        '  (_logs_layer "GEOL-1D-COLUMNAS" 7)',
        '  (_logs_layer "GEOL-1D-TRAMA" 8)',
        '  (_logs_layer "GEOL-1D-SPT" 4)',
        '  (_logs_layer "GEOL-SEC-TERRENO" 3)',
        '  (_logs_layer "GEOL-SEC-GRILLA" 9)',
        '  (_logs_layer "GEOL-SEC-CORREL" 8)',
        '  (_logs_layer "GEOL-SEC-FREATICO" 5)',
        '  (_logs_layer "GEOL-SEC-TEXTO" 7)',
        "  ;; 1. Sondeos en coordenadas reales de planta",
    ]

    for b in bhs:
        bx, by = float(b["easting"]), float(b["northing"])
        elev = float(b.get("elevation_m") or 0.0)
        d_tot = float(b.get("depth_total_m") or 0.0)
        lbl = _lisp_escape(f"{b['name']} (Z={elev:.1f}m | P={d_tot:.1f}m)")
        lines.append(f'  (entmakex (list \'(0 . "CIRCLE") \'(8 . "GEOL-PLAN-SONDEOS") \'(62 . 3) (cons 10 (list {bx:.3f} {by:.3f} 0.0)) (cons 40 {r_sym:.3f})))')
        lines.append(f'  (_logs_line "GEOL-PLAN-SONDEOS" {bx - r_sym * 1.4:.3f} {by:.3f} {bx + r_sym * 1.4:.3f} {by:.3f} 3)')
        lines.append(f'  (_logs_line "GEOL-PLAN-SONDEOS" {bx:.3f} {by - r_sym * 1.4:.3f} {bx:.3f} {by + r_sym * 1.4:.3f} 3)')
        lines.append(f'  (_logs_txt "GEOL-PLAN-TEXTO" {bx + r_sym * 1.6:.3f} {by:.3f} {txt_h:.3f} "{lbl}" 7)')

    if section_data.get("start_pt") and section_data.get("end_pt"):
        sx0, sy0 = section_data["start_pt"]
        sx1, sy1 = section_data["end_pt"]
        lines.append(f'  (_logs_line "GEOL-PLAN-CORTE" {sx0:.3f} {sy0:.3f} {sx1:.3f} {sy1:.3f} 1)')
        lines.append(f'  (_logs_txt "GEOL-PLAN-CORTE" {sx0:.3f} {sy0 + txt_h:.3f} {txt_h * 1.1:.3f} "A" 1)')
        lines.append(f'  (_logs_txt "GEOL-PLAN-CORTE" {sx1:.3f} {sy1 + txt_h:.3f} {txt_h * 1.1:.3f} "A\'" 1)')

    lines.extend(
        [
            '  (setq pt (getpoint "\\n[Logs] Clic para ubicar Seccion 2D + Tabla (Enter = automatico): "))',
            f"  (if pt (setq ox (car pt) oy (cadr pt)) (setq ox {default_ox:.3f} oy {default_oy:.3f}))",
            f'  (_logs_txt "GEOL-SEC-TEXTO" ox (+ oy {(z_max - z_min) * v_exag + 7.0:.2f}) 3.2 "SECCION GEOLOGICA A-A\' ({_lisp_escape(project.get("name"))}) - Escala 1H:{v_exag:g}V" 7)',
        ]
    )

    terrain = section_data.get("terrain_profile") or []
    for i in range(len(terrain) - 1):
        p1, p2 = terrain[i], terrain[i + 1]
        lines.append(
            f'  (_logs_line "GEOL-SEC-TERRENO" (+ ox {p1["s_m"]:.3f}) (+ oy {(p1["elev_m"] - z_min) * v_exag:.3f}) '
            f'(+ ox {p2["s_m"]:.3f}) (+ oy {(p2["elev_m"] - z_min) * v_exag:.3f}) 3)'
        )

    for corr in section_data.get("correlations") or []:
        mat = resolve_lithology(corr["uscs"])
        aci = int(mat["aci"])
        lines.append(
            f'  (_logs_line "GEOL-SEC-CORREL" (+ ox {corr["x_left"]:.3f}) (+ oy {(corr["top_left"] - z_min) * v_exag:.3f}) '
            f'(+ ox {corr["x_right"]:.3f}) (+ oy {(corr["top_right"] - z_min) * v_exag:.3f}) {aci})'
        )
        lines.append(
            f'  (_logs_line "GEOL-SEC-CORREL" (+ ox {corr["x_left"]:.3f}) (+ oy {(corr["bot_left"] - z_min) * v_exag:.3f}) '
            f'(+ ox {corr["x_right"]:.3f}) (+ oy {(corr["bot_right"] - z_min) * v_exag:.3f}) {aci})'
        )

    wl = section_data.get("water_line") or []
    for i in range(len(wl) - 1):
        p1, p2 = wl[i], wl[i + 1]
        lines.append(
            f'  (_logs_line "GEOL-SEC-FREATICO" (+ ox {p1["s_m"]:.3f}) (+ oy {(p1["elev_m"] - z_min) * v_exag:.3f}) '
            f'(+ ox {p2["s_m"]:.3f}) (+ oy {(p2["elev_m"] - z_min) * v_exag:.3f}) 5)'
        )

    col_half_w = max(2.5, sec_len * 0.015)
    for bh in section_data.get("projected_boreholes") or []:
        cx = bh["chainage_m"]
        top_y = (bh["elevation_m"] - z_min) * v_exag
        lines.append(f'  (_logs_txt "GEOL-SEC-TEXTO" (+ ox {cx - col_half_w:.3f}) (+ oy {top_y + 3.0:.3f}) 2.5 "{_lisp_escape(bh["name"])}" 7)')
        for st in bh.get("strata") or []:
            yt = (st["elev_top_m"] - z_min) * v_exag
            yb = (st["elev_bot_m"] - z_min) * v_exag
            pat, sc = _cad_hatch_for_uscs(st["uscs"])
            aci = int(resolve_lithology(st["uscs"])["aci"])
            lines.append(
                f'  (_logs_box_hatch "GEOL-1D-COLUMNAS" "GEOL-1D-TRAMA" (+ ox {cx - col_half_w:.3f}) (+ oy {yb:.3f}) '
                f'(+ ox {cx + col_half_w:.3f}) (+ oy {yt:.3f}) "{pat}" {sc:.3f} {aci})'
            )
            lines.append(f'  (_logs_txt "GEOL-SEC-TEXTO" (+ ox {cx + col_half_w + 1.5:.3f}) (+ oy {0.5 * (yt + yb):.3f}) 1.6 "{_lisp_escape(st["uscs"])}" 7)')

    lines.extend(
        [
            '  (setvar "CLAYER" old_clayer) (setvar "OSMODE" old_os) (setvar "CMDECHO" old_cmd)',
            '  (command "_.-ZOOM" "_E")',
            '  (princ "\\n[Logs] Planta, columnas con HATCH y seccion 2D insertadas. Ya puede guardar como .DWG.")',
            "  (princ)",
            ")",
            '(princ "\\n[Logs CAD Bridge] Cargado correctamente. Escriba LOGSDRAW en la barra de comandos.")',
            "(princ)",
        ]
    )
    return "\n".join(lines)


_CONVERTER_CACHE: dict[str, Any] | None = None


def detect_dwg_converters(force_refresh: bool = False, probe_exec: bool = True) -> dict[str, Any]:
    """Detecta y valida conversores CAD locales (ODA File Converter o Autodesk accoreconsole.exe)."""
    global _CONVERTER_CACHE
    if _CONVERTER_CACHE is not None and not force_refresh:
        return dict(_CONVERTER_CACHE)

    oda_hit = shutil.which("ODAFileConverter") or shutil.which("ODAFileConverter.exe")
    if not oda_hit:
        for base in (Path(r"C:\Program Files\ODA"), Path(r"C:\Program Files (x86)\ODA")):
            if base.exists():
                found = sorted(base.rglob("ODAFileConverter.exe"), reverse=True)
                if found:
                    oda_hit = str(found[0])
                    break
    if oda_hit and Path(oda_hit).exists():
        _CONVERTER_CACHE = {"available": True, "engine": "ODA File Converter", "path": oda_hit, "note": "Conversión nativa .DXF -> .DWG lista."}
        return dict(_CONVERTER_CACHE)

    acad_hit = shutil.which("accoreconsole") or shutil.which("accoreconsole.exe")
    if not acad_hit:
        autodesk_dir = Path(r"C:\Program Files\Autodesk")
        if autodesk_dir.exists():
            found = sorted(
                list(autodesk_dir.glob("AutoCAD */accoreconsole.exe")) + list(autodesk_dir.glob("*Civil 3D*/accoreconsole.exe")),
                reverse=True,
            )
            if found:
                acad_hit = str(found[0])
    if acad_hit and Path(acad_hit).exists():
        if not probe_exec:
            return {
                "available": False,
                "engine": None,
                "path": acad_hit,
                "note": "AutoCAD detectado. Usa Exportar .DXF o Puente AutoLISP (.LSP) en tu plano .DWG.",
            }
        try:
            probe = _run_quiet_subprocess([acad_hit, "/?"], cwd=str(Path(acad_hit).parent), timeout=4)
            if probe.returncode == 0:
                _CONVERTER_CACHE = {"available": True, "engine": "AutoCAD CoreConsole", "path": acad_hit, "note": "AutoCAD CoreConsole operativo."}
                return dict(_CONVERTER_CACHE)
        except Exception:
            pass
        _CONVERTER_CACHE = {
            "available": False,
            "engine": None,
            "path": acad_hit,
            "note": "AutoCAD detectado en el sistema pero CoreConsole headless no responde; usa Exportar .DXF o Puente AutoLISP (.LSP) directamente en tu plano .DWG.",
        }
        return dict(_CONVERTER_CACHE)

    _CONVERTER_CACHE = {
        "available": False,
        "engine": None,
        "path": None,
        "note": "Sin conversor headless .DWG local. Abre el .DXF o arrastra el archivo AutoLISP (.LSP) dentro de AutoCAD / Civil 3D para guardar en .DWG.",
    }
    return dict(_CONVERTER_CACHE)


def convert_dxf_to_dwg(dxf_text: str) -> bytes:
    """Convierte DXF a binario nativo DWG usando ODA File Converter o AutoCAD accoreconsole local."""
    info = detect_dwg_converters()
    if not info["available"] or not info["path"]:
        raise RuntimeError(
            "No se detectó AutoCAD (accoreconsole.exe) ni ODA File Converter en este equipo. "
            "Exporta el archivo .DXF o el puente AutoLISP (.LSP) para abrirlo y guardarlo directamente como .DWG."
        )

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpd:
        tp = Path(tmpd)
        in_dir = tp / "in"
        out_dir = tp / "out"
        in_dir.mkdir(parents=True, exist_ok=True)
        out_dir.mkdir(parents=True, exist_ok=True)
        dxf_path = in_dir / "campana.dxf"
        dwg_path = out_dir / "campana.dwg"
        dxf_path.write_text(dxf_text, encoding="utf-8")

        if info["engine"] == "ODA File Converter":
            _run_quiet_subprocess(
                [info["path"], str(in_dir), str(out_dir), "ACAD2018", "DWG", "0", "1", "*.dxf"],
                cwd=str(Path(info["path"]).parent),
                timeout=60,
            )
        else:
            scr_path = tp / "convert.scr"
            scr_path.write_text(
                f'_FILEDIA\n0\n_OPEN\n"{dxf_path}"\n_ZOOM\n_E\n_SAVEAS\n2018\n"{dwg_path}"\n_QUIT\n_Y\n',
                encoding="utf-8",
            )
            res = _run_quiet_subprocess([info["path"], "/s", str(scr_path)], cwd=str(Path(info["path"]).parent), timeout=60)
            if res.returncode != 0 and not dwg_path.exists():
                out_tail = (res.stdout or b"").decode("utf-8", errors="ignore")[-400:]
                raise RuntimeError(f"AutoCAD CoreConsole devolvió código {res.returncode}: {out_tail}")

        if not dwg_path.exists():
            raise RuntimeError("El conversor local no produjo campana.dwg.")
        raw = dwg_path.read_bytes()
        if not raw.startswith(b"AC10"):
            raise RuntimeError("La salida generada no presenta cabecera válida DWG (AC10xx).")
        return raw
