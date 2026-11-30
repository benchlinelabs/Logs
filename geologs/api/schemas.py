"""Esquemas de entrada y validación Pydantic para Logs."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ProjectMetaUpdate(BaseModel):
    name: str = "Estudio Geotécnico"
    client: str = ""
    location: str = ""
    crs: str = "EPSG:9377"
    responsible: str = ""
    company_name: str = "Benchline Geotecnia & Exploración"
    company_logo_b64: str = ""
    contour_dxf_text: str = ""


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


class SectionRequest(BaseModel):
    start_pt: tuple[float, float] | None = None
    end_pt: tuple[float, float] | None = None
    buffer_m: float = 250.0
    correlate: bool = True
    v_exag: float = 2.0
    dark: bool = True
    cn_method: str = "liao_whitman"


class ProjectCreatePayload(ProjectMetaUpdate):
    boreholes: list[BoreholePayload] = Field(default_factory=list)
