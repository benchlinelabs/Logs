"""Esquemas de entrada y validación Pydantic para Logs."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ReportConfigPayload(BaseModel):
    template_style: str = "gint_tabloid"
    project_code: str = "GEO-2026-001"
    contract_ref: str = ""
    revision: str = "Rev. 0"
    company_subtitle: str = "Estudios y Diseños Geotécnicos"
    company_contact: str = "Bogotá D.C., Colombia"
    logo_company_b64: str = ""
    logo_client_b64: str = ""
    operator_name: str = ""
    inspector_name: str = ""
    geologist_name: str = ""
    digitizer_name: str = ""
    reviewer_name: str = ""
    approver_name: str = ""
    sig_operator_b64: str = ""
    sig_reviewer_b64: str = ""
    sig_approver_b64: str = ""
    rig_equipment: str = "Perforadora Rotatoria / Percusión SPT"
    hammer_weight_kg: float = 63.5
    drop_height_m: float = 0.76
    casing_type: str = "HW / NW"
    diameter_system: str = "HQ / NQ / SPT"
    orientation: str = "Vertical (-90°)"
    gps_instrument: str = "GNSS RTK / Estación Total"
    date_start: str = ""
    date_end: str = ""
    water_level_am: str = ""
    water_level_pm: str = ""
    abscissa: str = ""
    department: str = "Cundinamarca"
    municipality: str = "Bogotá D.C."
    meters_per_page: float = 10.0
    show_elevation_col: bool = True
    show_photos_col: bool = True
    show_well_col: bool = True
    show_insitu_table: bool = True


class ProjectMetaUpdate(BaseModel):
    name: str = "Estudio Geotécnico"
    client: str = ""
    location: str = ""
    crs: str = "EPSG:9377"
    responsible: str = ""
    company_name: str = "Benchline Geotecnia & Exploración"
    company_logo_b64: str = ""
    contour_dxf_text: str = ""
    report_config: dict[str, Any] | None = None


class BoreholePayload(BaseModel):
    id: int | None = None
    name: str
    drilling_method: str = "Rotatoria / Percusión SPT"
    diameter_mm: float = 100.0
    hammer_efficiency_pct: float = 60.0
    sampler_has_liner: bool = True
    elevation_m: float = 2560.0
    depth_total_m: float = 15.0
    lat: float | None = None
    lon: float | None = None
    easting: float | None = None
    northing: float | None = None
    drilling_date: str = ""
    operator: str = ""
    observations: str = ""
    strata: list[dict[str, Any]] = Field(default_factory=list)
    water_levels: list[dict[str, Any]] = Field(default_factory=list)
    spt_tests: list[dict[str, Any]] = Field(default_factory=list)
    samples: list[dict[str, Any]] = Field(default_factory=list)
    photos: list[dict[str, Any]] = Field(default_factory=list)
    insitu_tests: list[dict[str, Any]] = Field(default_factory=list)
    well_construction: list[dict[str, Any]] = Field(default_factory=list)


class SectionRequest(BaseModel):
    start_pt: tuple[float, float] | None = None
    end_pt: tuple[float, float] | None = None
    buffer_m: float = 250.0
    correlate: bool = True
    v_exag: float = 2.0
    dark: bool = True
    cn_method: str = "liao_whitman"


class LabOrderItem(BaseModel):
    borehole: str = "P-01"
    sample_code: str = "M-01"
    sample_type: str = "SS"  # B, SS, SH, L, BL, N
    depth_from_m: float = 0.0
    depth_to_m: float = 1.5
    uscs: str = ""
    description: str = ""
    tests: dict[str, bool] = Field(default_factory=dict)


class LabOrderPayload(BaseModel):
    id: int | None = None
    order_number: str = "OE-2026-001"
    order_type: str = "suelos"  # suelos | pavimentos
    order_date: str = ""
    requester: str = ""
    lab_name: str = "Laboratorio de Suelos, Pavimentos y Geotecnia"
    assigned_to: str = ""
    date_assigned: str = ""
    date_delivery: str = ""
    contract_ref: str = ""
    notes: str = (
        "1. Verificar integridad y rotulado de muestras antes de ensayar.\n"
        "2. Reportar anomalías o insuficiencia de masa al ingeniero geotecnista.\n"
        "3. Aplicar normas INVIAS 2022 y ASTM vigentes en cada procedimiento."
    )
    items: list[LabOrderItem] = Field(default_factory=list)


class ProjectCreatePayload(ProjectMetaUpdate):
    boreholes: list[BoreholePayload] = Field(default_factory=list)
    lab_orders: list[LabOrderPayload] = Field(default_factory=list)
