"""Conversiones geodésicas EPSG:4326 (WGS84) <-> MAGNA-SIRGAS (Origen Nacional EPSG:9377 y zonas Gauss-Krüger)."""

from __future__ import annotations

import math
from typing import Any

# Elipsoide GRS80 (MAGNA-SIRGAS / WGS84 equivalente a nivel práctico en cartografía geotécnica)
_A = 6378137.0
_F = 1.0 / 298.257222101
_E2 = 2.0 * _F - _F * _F
_EP2 = _E2 / (1.0 - _E2)

PROJECTIONS: dict[str, dict[str, Any]] = {
    "EPSG:9377": {
        "code": "EPSG:9377",
        "name": "MAGNA-SIRGAS / Origen Nacional (CTM12)",
        "lat0": 4.0,
        "lon0": -73.0,
        "k0": 0.9992,
        "fe": 5000000.0,
        "fn": 2000000.0,
    },
    "EPSG:3116": {
        "code": "EPSG:3116",
        "name": "MAGNA-SIRGAS / Colombia Bogotá",
        "lat0": 4.59620041666667,
        "lon0": -74.0775079166667,
        "k0": 1.0,
        "fe": 1000000.0,
        "fn": 1000000.0,
    },
    "EPSG:3115": {
        "code": "EPSG:3115",
        "name": "MAGNA-SIRGAS / Colombia Oeste",
        "lat0": 4.59620041666667,
        "lon0": -77.0775079166667,
        "k0": 1.0,
        "fe": 1000000.0,
        "fn": 1000000.0,
    },
    "EPSG:3117": {
        "code": "EPSG:3117",
        "name": "MAGNA-SIRGAS / Colombia Este Central",
        "lat0": 4.59620041666667,
        "lon0": -71.0775079166667,
        "k0": 1.0,
        "fe": 1000000.0,
        "fn": 1000000.0,
    },
}


def _meridional_arc(lat_rad: float) -> float:
    e2 = _E2
    e4 = e2 * e2
    e6 = e4 * e2
    return _A * (
        (1.0 - e2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0) * lat_rad
        - (3.0 * e2 / 8.0 + 3.0 * e4 / 32.0 + 45.0 * e6 / 1024.0) * math.sin(2.0 * lat_rad)
        + (15.0 * e4 / 256.0 + 45.0 * e6 / 1024.0) * math.sin(4.0 * lat_rad)
        - (35.0 * e6 / 3072.0) * math.sin(6.0 * lat_rad)
    )


def latlon_to_planar(lat_deg: float, lon_deg: float, crs: str = "EPSG:9377") -> tuple[float, float]:
    """Convierte (lat, lon) en grados WGS84 a coordenadas planas (Este, Norte) en metros."""
    p = PROJECTIONS.get(crs, PROJECTIONS["EPSG:9377"])
    phi = math.radians(lat_deg)
    lam = math.radians(lon_deg)
    phi0 = math.radians(p["lat0"])
    lam0 = math.radians(p["lon0"])
    k0 = p["k0"]

    sin_phi = math.sin(phi)
    cos_phi = math.cos(phi)
    tan_phi = math.tan(phi)

    N = _A / math.sqrt(1.0 - _E2 * sin_phi * sin_phi)
    T = tan_phi * tan_phi
    C = _EP2 * cos_phi * cos_phi
    A_term = cos_phi * (lam - lam0)
    M = _meridional_arc(phi)
    M0 = _meridional_arc(phi0)

    A2 = A_term * A_term
    A3 = A2 * A_term
    A4 = A3 * A_term
    A5 = A4 * A_term
    A6 = A5 * A_term

    easting = p["fe"] + k0 * N * (
        A_term
        + (1.0 - T + C) * A3 / 6.0
        + (5.0 - 18.0 * T + T * T + 72.0 * C - 58.0 * _EP2) * A5 / 120.0
    )
    northing = p["fn"] + k0 * (
        (M - M0)
        + N
        * tan_phi
        * (
            A2 / 2.0
            + (5.0 - T + 9.0 * C + 4.0 * C * C) * A4 / 24.0
            + (61.0 - 58.0 * T + T * T + 600.0 * C - 330.0 * _EP2) * A6 / 720.0
        )
    )
    return round(easting, 3), round(northing, 3)


def planar_to_latlon(easting: float, northing: float, crs: str = "EPSG:9377") -> tuple[float, float]:
    """Convierte coordenadas planas (Este, Norte) en metros a (lat, lon) en grados decimales."""
    p = PROJECTIONS.get(crs, PROJECTIONS["EPSG:9377"])
    phi0 = math.radians(p["lat0"])
    lam0 = math.radians(p["lon0"])
    k0 = p["k0"]
    e2 = _E2
    e4 = e2 * e2
    e6 = e4 * e2

    M0 = _meridional_arc(phi0)
    M1 = M0 + (northing - p["fn"]) / k0
    mu = M1 / (_A * (1.0 - e2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0))
    e1 = (1.0 - math.sqrt(1.0 - e2)) / (1.0 + math.sqrt(1.0 - e2))

    phi1 = (
        mu
        + (3.0 * e1 / 2.0 - 27.0 * (e1 ** 3) / 32.0) * math.sin(2.0 * mu)
        + (21.0 * (e1 ** 2) / 16.0 - 55.0 * (e1 ** 4) / 32.0) * math.sin(4.0 * mu)
        + (151.0 * (e1 ** 3) / 96.0) * math.sin(6.0 * mu)
        + (1097.0 * (e1 ** 4) / 512.0) * math.sin(8.0 * mu)
    )

    sin_p1 = math.sin(phi1)
    cos_p1 = math.cos(phi1)
    tan_p1 = math.tan(phi1)

    N1 = _A / math.sqrt(1.0 - e2 * sin_p1 * sin_p1)
    R1 = _A * (1.0 - e2) / ((1.0 - e2 * sin_p1 * sin_p1) ** 1.5)
    T1 = tan_p1 * tan_p1
    C1 = _EP2 * cos_p1 * cos_p1
    D = (easting - p["fe"]) / (N1 * k0)

    D2 = D * D
    D3 = D2 * D
    D4 = D3 * D
    D5 = D4 * D
    D6 = D5 * D

    lat = phi1 - (N1 * tan_p1 / R1) * (
        D2 / 2.0
        - (5.0 + 3.0 * T1 + 10.0 * C1 - 4.0 * C1 * C1 - 9.0 * _EP2) * D4 / 24.0
        + (61.0 + 90.0 * T1 + 298.0 * C1 + 45.0 * T1 * T1 - 252.0 * _EP2 - 3.0 * C1 * C1) * D6 / 720.0
    )
    lon = lam0 + (
        D
        - (1.0 + 2.0 * T1 + C1) * D3 / 6.0
        + (5.0 - 2.0 * C1 + 28.0 * T1 - 3.0 * C1 * C1 + 8.0 * _EP2 + 24.0 * T1 * T1) * D5 / 120.0
    ) / max(cos_p1, 1e-12)

    return round(math.degrees(lat), 7), round(math.degrees(lon), 7)
