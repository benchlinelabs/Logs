"""Campaña geotécnica de referencia pre-cargada (Corredor Av. Boyacá – Calle 80, Bogotá D.C.) con fotografías de núcleo sintéticas reales."""

from __future__ import annotations

import base64
import io
from typing import Any

from PIL import Image, ImageDraw

from geologs.core.geodesy import latlon_to_planar


def _make_sample_photo_b64(label: str, subtitle: str, tone: tuple[int, int, int]) -> str:
    """Genera una imagen PNG realista y nítida tipo testigo geotécnico para registro fotográfico."""
    w, h = 480, 300
    img = Image.new("RGB", (w, h), (242, 244, 247))
    draw = ImageDraw.Draw(img)

    # Marco de caja portatestigos / bandeja metálica
    draw.rectangle([20, 26, w - 20, h - 54], fill=(224, 218, 206), outline=(72, 82, 95), width=2)
    # Testigo granular / arcilloso con variación natural
    r, g, b = tone
    for row in range(3):
        y0 = 42 + row * 56
        y1 = y0 + 42
        draw.rectangle([38, y0, w - 38, y1], fill=(r, g, b), outline=(max(0, r - 45), max(0, g - 45), max(0, b - 45)), width=2)
        for seg in range(70, w - 50, 52):
            draw.line([(seg, y0), (seg + 4, y1)], fill=(max(0, r - 60), max(0, g - 60), max(0, b - 60)), width=2)
    # Escala métrica inferior
    draw.rectangle([20, h - 46, w - 20, h - 18], fill=(26, 36, 51))
    for i in range(10):
        x = 32 + i * 42
        draw.rectangle([x, h - 40, x + 20, h - 32], fill=(250, 250, 250) if i % 2 == 0 else (245, 158, 11))
    draw.text((34, 6), f"{label} — {subtitle}", fill=(30, 41, 59))
    draw.text((32, h - 16), "Escala gráfica de campaña · Control de calidad Logs", fill=(100, 116, 139))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def build_bogota_contour_dxf() -> str:
    """Genera un DXF R12 de curvas de nivel topográficas reales alineadas con las cotas P-01..P-04."""
    e0, n0 = latlon_to_planar(4.6884, -74.0848, "EPSG:9377")
    lines = ["0", "SECTION", "2", "ENTITIES"]
    # Elevaciones suaves crecientes hacia los Cerros Orientales (2556 m a 2566 m)
    for idx, elev in enumerate([2556.0, 2557.5, 2559.0, 2560.5, 2562.0, 2563.5, 2565.0]):
        x_base = e0 - 15.0 + idx * 92.0
        y_a = n0 - 650.0
        y_b = n0 + 950.0
        lines.extend(
            [
                "0",
                "LWPOLYLINE",
                "8",
                "TOPO-CURVAS",
                "90",
                "3",
                "38",
                f"{elev:.2f}",
                "10",
                f"{x_base:.3f}",
                "20",
                f"{y_a:.3f}",
                "10",
                f"{x_base + 30.0:.3f}",
                "20",
                f"{0.5 * (y_a + y_b):.3f}",
                "10",
                f"{x_base - 12.0:.3f}",
                "20",
                f"{y_b:.3f}",
            ]
        )
    lines.extend(["0", "ENDSEC", "0", "EOF"])
    return "\n".join(lines)


def bogota_sample_campaign() -> dict[str, Any]:
    """Campaña piloto Bogotá D.C. con 4 perforaciones realistas, SPT, RQD y fotos."""
    return {
        "name": "Intercambiador Vial Bogotá D.C. (Av. Boyacá – Cl. 80)",
        "client": "Consorcio Infraestructura Andina",
        "location": "Bogotá D.C., Colombia",
        "crs": "EPSG:9377",
        "responsible": "Ing. Geotecnista MP 25202-0001",
        "company_name": "Benchline Geotecnia & Exploración",
        "contour_dxf_text": build_bogota_contour_dxf(),
        "report_config": {
            "template_style": "gint_tabloid",
            "project_code": "INF-BOG-2026-014",
            "contract_ref": "CTO-2026-084",
            "revision": "Rev. 1",
            "company_subtitle": "Exploración del Subsuelo y Geotecnia Vial",
            "company_contact": "Bogotá D.C., Colombia",
            "operator_name": "C. Ramírez (Cuadrilla Alfa)",
            "inspector_name": "Ing. L. Mendoza",
            "geologist_name": "Geól. M. Torres",
            "digitizer_name": "Téc. A. Pardo",
            "reviewer_name": "Ing. P. Perilla, MSc.",
            "approver_name": "Dir. Geotecnia MP 25202-0001",
            "rig_equipment": "Longyear 38 / Martillo Automático SPT",
            "hammer_weight_kg": 63.5,
            "drop_height_m": 0.76,
            "casing_type": "HW / NW",
            "diameter_system": "HQ / NQ / SPT",
            "orientation": "Vertical (-90°)",
            "gps_instrument": "GNSS RTK Doble Frecuencia",
            "date_start": "2026-10-14",
            "date_end": "2026-10-19",
            "water_level_am": "2.40 m",
            "water_level_pm": "2.45 m",
            "abscissa": "K0+120 – K0+480",
            "department": "Bogotá D.C.",
            "municipality": "Engativá / Suba",
            "meters_per_page": 10.0,
        },
        "lab_orders": [
            {
                "order_number": "OE-2026-001",
                "order_type": "suelos",
                "order_date": "2026-10-20",
                "requester": "Ing. L. Mendoza",
                "lab_name": "Laboratorio Central de Geotecnia ISO/IEC 17025",
                "assigned_to": "Coord. Laboratorio Suelos",
                "date_assigned": "2026-10-20",
                "date_delivery": "2026-10-28",
                "contract_ref": "CTO-2026-084",
                "notes": (
                    "1. Verificar integridad y rotulado de muestras antes de ensayar.\n"
                    "2. Priorizar muestras inalteradas Shelby (SH-01) para consolidación 1D y compresión inconfinada.\n"
                    "3. Reportar resultados conforme a normativa INVIAS 2022 y ASTM vigente."
                ),
                "items": [
                    {"borehole": "P-01", "sample_code": "M-02", "sample_type": "SS", "depth_from_m": 3.0, "depth_to_m": 3.45, "uscs": "CH", "description": "Arcilla lacustre blanda", "tests": {"w_nat": True, "gran_lav": True, "atterberg": True, "gs": True}},
                    {"borehole": "P-01", "sample_code": "SH-01", "sample_type": "SH", "depth_from_m": 5.0, "depth_to_m": 5.60, "uscs": "CH", "description": "Arcilla gris plástica inalterada", "tests": {"w_nat": True, "peso_unit": True, "qu": True, "consolidacion": True, "triaxial": True}},
                    {"borehole": "P-02", "sample_code": "M-02", "sample_type": "SS", "depth_from_m": 3.0, "depth_to_m": 3.45, "uscs": "CH", "description": "Arcilla marrón media", "tests": {"w_nat": True, "gran_lav": True, "atterberg": True}},
                    {"borehole": "P-03", "sample_code": "M-03", "sample_type": "SS", "depth_from_m": 6.0, "depth_to_m": 6.45, "uscs": "GC", "description": "Grava arcillosa coluvial", "tests": {"w_nat": True, "gran_lav": True, "atterberg": True, "corte_dir": True}},
                ],
            }
        ],
        "boreholes": [
            {
                "name": "P-01",
                "drilling_method": "Rotatoria / SPT con revestimiento",
                "diameter_mm": 100.0,
                "hammer_efficiency_pct": 60.0,
                "sampler_has_liner": True,
                "elevation_m": 2556.2,
                "depth_total_m": 20.0,
                "lat": 4.6884,
                "lon": -74.0848,
                "drilling_date": "2026-10-14",
                "operator": "Cuadrilla Alfa",
                "observations": "Suelo lacustre típico de la Sabana sobre horizonte arenoso compacto.",
                "water_levels": [{"depth_m": 2.4, "note": "Nivel freático estabilizado 24 h"}],
                "strata": [
                    {"depth_from_m": 0.0, "depth_to_m": 1.6, "uscs": "FILL", "description": "Relleno granular antrópico y suelo orgánico oscuro."},
                    {"depth_from_m": 1.6, "depth_to_m": 7.5, "uscs": "CH", "description": "Arcilla gris plástica blanda a media con vetas orgánicas (Formación Sabana)."},
                    {"depth_from_m": 7.5, "depth_to_m": 13.0, "uscs": "ML", "description": "Limo arcilloso gris verdoso con intercalaciones arenosas finas."},
                    {"depth_from_m": 13.0, "depth_to_m": 17.5, "uscs": "SM", "description": "Arena limosa fina gris parda densa con lentes de grava fina."},
                    {"depth_from_m": 17.5, "depth_to_m": 20.0, "uscs": "SANDSTONE", "description": "Arenisca gris amarillenta moderadamente meteorizada (Formación Guadalupe)."},
                ],
                "spt_tests": [
                    {"depth_m": 1.5, "n1": 4, "n2": 5, "n3": 6, "qu_kpa": 95, "moisture_pct": 31.2, "ll_pct": 48, "lp_pct": 24, "sample_code": "M-01"},
                    {"depth_m": 3.0, "n1": 2, "n2": 2, "n3": 3, "qu_kpa": 42, "moisture_pct": 62.5, "ll_pct": 78, "lp_pct": 35, "sample_code": "M-02"},
                    {"depth_m": 4.5, "n1": 2, "n2": 3, "n3": 3, "qu_kpa": 48, "moisture_pct": 66.0, "ll_pct": 81, "lp_pct": 37, "sample_code": "M-03"},
                    {"depth_m": 6.0, "n1": 3, "n2": 4, "n3": 4, "qu_kpa": 56, "moisture_pct": 58.1, "ll_pct": 74, "lp_pct": 33, "sample_code": "M-04"},
                    {"depth_m": 9.0, "n1": 5, "n2": 7, "n3": 8, "qu_kpa": 110, "moisture_pct": 36.4, "ll_pct": 44, "lp_pct": 27, "sample_code": "M-05"},
                    {"depth_m": 12.0, "n1": 7, "n2": 9, "n3": 11, "qu_kpa": 135, "moisture_pct": 32.0, "ll_pct": 41, "lp_pct": 25, "sample_code": "M-06"},
                    {"depth_m": 15.0, "n1": 12, "n2": 18, "n3": 21, "moisture_pct": 18.4, "sample_code": "M-07"},
                    {"depth_m": 18.5, "n1": 24, "n2": 32, "n3": "R", "tcr_pct": 86.0, "rqd_pct": 68.0, "sample_code": "N-01"},
                ],
                "samples": [
                    {"code": "M-02", "depth_from_m": 3.0, "depth_to_m": 3.45, "type": "Cuchara SPT", "recovery_pct": 85.0},
                    {"code": "SH-01", "depth_from_m": 5.0, "depth_to_m": 5.6, "type": "Shelby (Inalterada)", "recovery_pct": 94.0},
                    {"code": "N-01", "depth_from_m": 17.5, "depth_to_m": 20.0, "type": "Núcleo NQ", "recovery_pct": 86.0},
                ],
                "photos": [
                    {"title": "Sitio de perforación P-01", "depth_m": 0.0, "data_uri": _make_sample_photo_b64("P-01", "Superficie y montaje", (130, 146, 132))},
                    {"title": "Muestra CH (3.0–3.45 m)", "depth_m": 3.0, "data_uri": _make_sample_photo_b64("M-02 (3.0 m)", "Arcilla lacustre CH", (148, 128, 108))},
                    {"title": "Caja núcleo N-01 (17.5–20.0 m)", "depth_m": 18.5, "data_uri": _make_sample_photo_b64("N-01 (18.5 m)", "Arenisca fracturada RQD 68%", (188, 152, 108))},
                ],
                "insitu_tests": [
                    {"depth_m": 3.5, "method": "veleta", "value1": 28.0, "value2": 9.5, "value3": 0.85, "notes": "Veleta FVT en arcilla blanda Sabana"},
                    {"depth_m": 5.5, "method": "veleta", "value1": 34.0, "value2": 11.0, "value3": 0.85, "notes": "Veleta FVT bajo nivel freático"},
                    {"depth_m": 10.5, "method": "cptu", "value1": 2.45, "value2": 62.0, "value3": 145.0, "notes": "Piezocono en limo arcilloso"},
                    {"depth_m": 14.5, "method": "permeabilidad", "value1": 3.2e-4, "value2": 80.0, "value3": 0.0, "notes": "Ensayo Lefranc cabeza variable en arena limosa"},
                    {"depth_m": 18.8, "method": "carga_puntual", "value1": 2.4, "value2": 22.0, "value3": 47.6, "notes": "Carga puntual axial en núcleo NQ arenisca"},
                ],
                "well_construction": [
                    {"depth_from_m": 0.0, "depth_to_m": 1.5, "pipe_type": "blank_pvc", "backfill_type": "cement_grout", "diameter_mm": 50.8, "note": "Sello sanitario en cemento + brocal metálico"},
                    {"depth_from_m": 1.5, "depth_to_m": 2.5, "pipe_type": "blank_pvc", "backfill_type": "bentonite_seal", "diameter_mm": 50.8, "note": "Sello superior de pellets de bentonita"},
                    {"depth_from_m": 2.5, "depth_to_m": 9.0, "pipe_type": "blank_pvc", "backfill_type": "cement_grout", "diameter_mm": 50.8, "note": "Tubería ciega PVC 2\" Schedule 40"},
                    {"depth_from_m": 9.0, "depth_to_m": 10.0, "pipe_type": "blank_pvc", "backfill_type": "bentonite_seal", "diameter_mm": 50.8, "note": "Sello hidráulico sobre filtro"},
                    {"depth_from_m": 10.0, "depth_to_m": 12.0, "pipe_type": "screen_slotted", "backfill_type": "silica_sand", "diameter_mm": 50.8, "note": "Filtro ranurado 0.5 mm + arena sílice #20/40 (Piezómetro Casagrande)"},
                ],
            },
            {
                "name": "P-02",
                "drilling_method": "Rotatoria / SPT con revestimiento",
                "diameter_mm": 100.0,
                "hammer_efficiency_pct": 60.0,
                "sampler_has_liner": True,
                "elevation_m": 2558.4,
                "depth_total_m": 22.0,
                "lat": 4.6894,
                "lon": -74.0832,
                "drilling_date": "2026-10-16",
                "operator": "Cuadrilla Alfa",
                "observations": "Transición hacia horizonte arenoso de apoyo de pilotes.",
                "water_levels": [{"depth_m": 2.9, "note": "Nivel freático final de jornada"}],
                "strata": [
                    {"depth_from_m": 0.0, "depth_to_m": 1.4, "uscs": "FILL", "description": "Subbase granular de vía existente y recebo."},
                    {"depth_from_m": 1.4, "depth_to_m": 6.0, "uscs": "CH", "description": "Arcilla marrón grisácea de alta plasticidad, consistencia media."},
                    {"depth_from_m": 6.0, "depth_to_m": 11.5, "uscs": "ML", "description": "Limo pardo claro micáceo con trazas arenosas."},
                    {"depth_from_m": 11.5, "depth_to_m": 16.5, "uscs": "SM", "description": "Arena limosa gris verdosa compacta a muy densa."},
                    {"depth_from_m": 16.5, "depth_to_m": 22.0, "uscs": "SANDSTONE", "description": "Arenisca dura estratificada con intercalaciones de lodolita."},
                ],
                "spt_tests": [
                    {"depth_m": 1.5, "n1": 5, "n2": 6, "n3": 7, "moisture_pct": 28.0, "sample_code": "M-01"},
                    {"depth_m": 3.0, "n1": 3, "n2": 3, "n3": 4, "qu_kpa": 55, "moisture_pct": 54.0, "ll_pct": 72, "lp_pct": 33, "sample_code": "M-02"},
                    {"depth_m": 5.0, "n1": 3, "n2": 4, "n3": 5, "qu_kpa": 68, "moisture_pct": 50.2, "ll_pct": 68, "lp_pct": 31, "sample_code": "M-03"},
                    {"depth_m": 8.0, "n1": 6, "n2": 8, "n3": 10, "moisture_pct": 34.0, "sample_code": "M-04"},
                    {"depth_m": 11.0, "n1": 9, "n2": 12, "n3": 14, "moisture_pct": 25.0, "sample_code": "M-05"},
                    {"depth_m": 14.0, "n1": 16, "n2": 22, "n3": 26, "moisture_pct": 16.5, "sample_code": "M-06"},
                    {"depth_m": 17.0, "n1": 26, "n2": "R", "n3": "R", "tcr_pct": 92.0, "rqd_pct": 78.0, "sample_code": "N-01"},
                    {"depth_m": 20.5, "n1": "R", "n2": "R", "n3": "R", "tcr_pct": 96.0, "rqd_pct": 85.0, "sample_code": "N-02"},
                ],
                "samples": [
                    {"code": "M-02", "depth_from_m": 3.0, "depth_to_m": 3.45, "type": "Cuchara SPT", "recovery_pct": 90.0},
                    {"code": "N-01", "depth_from_m": 16.5, "depth_to_m": 22.0, "type": "Núcleo NQ", "recovery_pct": 94.0},
                ],
                "photos": [
                    {"title": "Núcleo N-02 Arenisca RQD 85%", "depth_m": 20.5, "data_uri": _make_sample_photo_b64("N-02 (20.5 m)", "Arenisca competente", (196, 160, 118))},
                ],
                "insitu_tests": [
                    {"depth_m": 4.0, "method": "veleta", "value1": 42.0, "value2": 16.0, "value3": 0.88, "notes": "Arcilla marrón media"},
                    {"depth_m": 18.0, "method": "permeabilidad", "value1": 3.8, "value2": 300.0, "value3": 1.0, "notes": "Prueba Lugeon en arenisca estratificada"},
                    {"depth_m": 20.8, "method": "carga_puntual", "value1": 3.1, "value2": 22.0, "value3": 47.6, "notes": "Arenisca competente Guadalupe"},
                ],
                "well_construction": [],
            },
            {
                "name": "P-03",
                "drilling_method": "Rotatoria / Núcleo NQ",
                "diameter_mm": 100.0,
                "hammer_efficiency_pct": 60.0,
                "sampler_has_liner": True,
                "elevation_m": 2561.5,
                "depth_total_m": 18.0,
                "lat": 4.6902,
                "lon": -74.0815,
                "drilling_date": "2026-10-18",
                "operator": "Cuadrilla Beta",
                "observations": "Piedemonte oriental con gravas coluviales y manto de arenisca somero.",
                "water_levels": [{"depth_m": 3.8, "note": "Nivel freático medido al retirar tubería"}],
                "strata": [
                    {"depth_from_m": 0.0, "depth_to_m": 1.2, "uscs": "FILL", "description": "Cobertura orgánica y recebo."},
                    {"depth_from_m": 1.2, "depth_to_m": 4.5, "uscs": "CL", "description": "Arcilla parda limosa firme con fragmentos angulares."},
                    {"depth_from_m": 4.5, "depth_to_m": 9.0, "uscs": "GC", "description": "Grava arcillosa mal gradada (coluvión de piedemonte) muy compacta."},
                    {"depth_from_m": 9.0, "depth_to_m": 13.5, "uscs": "SM", "description": "Arena media amarillenta de alta compacidad."},
                    {"depth_from_m": 13.5, "depth_to_m": 18.0, "uscs": "SANDSTONE", "description": "Arenisca cuarzosa gris blanca fracturada a sana."},
                ],
                "spt_tests": [
                    {"depth_m": 1.5, "n1": 6, "n2": 7, "n3": 8, "qu_kpa": 140, "moisture_pct": 24.5, "ll_pct": 42, "lp_pct": 21, "sample_code": "M-01"},
                    {"depth_m": 3.5, "n1": 7, "n2": 9, "n3": 11, "qu_kpa": 165, "moisture_pct": 22.0, "ll_pct": 39, "lp_pct": 19, "sample_code": "M-02"},
                    {"depth_m": 6.0, "n1": 14, "n2": 19, "n3": 24, "moisture_pct": 14.0, "sample_code": "M-03"},
                    {"depth_m": 10.5, "n1": 18, "n2": 25, "n3": 29, "moisture_pct": 15.2, "sample_code": "M-04"},
                    {"depth_m": 14.5, "n1": 28, "n2": "R", "n3": "R", "tcr_pct": 95.0, "rqd_pct": 82.0, "sample_code": "N-01"},
                    {"depth_m": 17.5, "n1": "R", "n2": "R", "n3": "R", "tcr_pct": 98.0, "rqd_pct": 91.0, "sample_code": "N-02"},
                ],
                "samples": [
                    {"code": "M-03", "depth_from_m": 6.0, "depth_to_m": 6.45, "type": "Cuchara SPT", "recovery_pct": 80.0},
                    {"code": "N-02", "depth_from_m": 13.5, "depth_to_m": 18.0, "type": "Núcleo NQ", "recovery_pct": 96.0},
                ],
                "photos": [
                    {"title": "Grava coluvial GC (6.0 m)", "depth_m": 6.0, "data_uri": _make_sample_photo_b64("M-03 (6.0 m)", "Grava arcillosa GC", (164, 174, 186))},
                ],
                "insitu_tests": [
                    {"depth_m": 1.2, "method": "dcp", "value1": 18.5, "value2": 5.4, "value3": 30.0, "notes": "Cono dinámico en subrasante arcillosa"},
                    {"depth_m": 16.0, "method": "carga_puntual", "value1": 3.6, "value2": 22.0, "value3": 47.6, "notes": "Arenisca cuarzosa sana"},
                ],
                "well_construction": [],
            },
            {
                "name": "P-04",
                "drilling_method": "Rotatoria / SPT",
                "diameter_mm": 100.0,
                "hammer_efficiency_pct": 60.0,
                "sampler_has_liner": True,
                "elevation_m": 2564.8,
                "depth_total_m": 16.0,
                "lat": 4.6910,
                "lon": -74.0801,
                "drilling_date": "2026-10-19",
                "operator": "Cuadrilla Beta",
                "observations": "Estribo oriental sobre roca sedimentaria somera con lutitas intercaladas.",
                "water_levels": [{"depth_m": 4.5, "note": "Nivel freático estático"}],
                "strata": [
                    {"depth_from_m": 0.0, "depth_to_m": 1.0, "uscs": "FILL", "description": "Suelo vegetal y relleno limoso."},
                    {"depth_from_m": 1.0, "depth_to_m": 4.0, "uscs": "CL", "description": "Arcilla parda rojiza de rigidez media a dura."},
                    {"depth_from_m": 4.0, "depth_to_m": 8.0, "uscs": "GC", "description": "Grava y cantos areniscosos con matriz arcillosa firme."},
                    {"depth_from_m": 8.0, "depth_to_m": 12.0, "uscs": "SHALE", "description": "Arcillolita / Lutita gris oscura laminada."},
                    {"depth_from_m": 12.0, "depth_to_m": 16.0, "uscs": "SANDSTONE", "description": "Arenisca dura masiva (basamento firme de estribo)."},
                ],
                "spt_tests": [
                    {"depth_m": 1.5, "n1": 8, "n2": 9, "n3": 11, "qu_kpa": 180, "moisture_pct": 21.0, "ll_pct": 41, "lp_pct": 20, "sample_code": "M-01"},
                    {"depth_m": 3.0, "n1": 9, "n2": 12, "n3": 14, "qu_kpa": 210, "moisture_pct": 19.5, "ll_pct": 38, "lp_pct": 18, "sample_code": "M-02"},
                    {"depth_m": 6.0, "n1": 16, "n2": 22, "n3": 26, "moisture_pct": 13.8, "sample_code": "M-03"},
                    {"depth_m": 9.5, "n1": 24, "n2": 32, "n3": "R", "tcr_pct": 88.0, "rqd_pct": 64.0, "sample_code": "N-01"},
                    {"depth_m": 14.0, "n1": "R", "n2": "R", "n3": "R", "tcr_pct": 99.0, "rqd_pct": 94.0, "sample_code": "N-02"},
                ],
                "samples": [
                    {"code": "N-01", "depth_from_m": 8.0, "depth_to_m": 12.0, "type": "Núcleo NQ", "recovery_pct": 88.0},
                    {"code": "N-02", "depth_from_m": 12.0, "depth_to_m": 16.0, "type": "Núcleo NQ", "recovery_pct": 99.0},
                ],
                "photos": [
                    {"title": "Núcleo N-01 Lutita (9.5 m)", "depth_m": 9.5, "data_uri": _make_sample_photo_b64("N-01 (9.5 m)", "Arcillolita laminada RQD 64%", (124, 132, 145))},
                ],
                "insitu_tests": [
                    {"depth_m": 3.2, "method": "presiometro", "value1": 14.8, "value2": 1180.0, "value3": 75.0, "notes": "Presiómetro en arcilla firme de estribo"},
                    {"depth_m": 14.2, "method": "carga_puntual", "value1": 4.2, "value2": 22.0, "value3": 47.6, "notes": "Arenisca dura de apoyo"},
                ],
                "well_construction": [],
            },
        ],
    }
