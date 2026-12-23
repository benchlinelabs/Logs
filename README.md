<div align="center">

<img alt="Logs" src="docs/assets/logs_mark.svg" width="64" height="64">

# Logs

**Exploración geotécnica del subsuelo, registros de perforación SPT/RQD, columnas litológicas 1D y secciones geológicas 2D con puente CAD.**  
*Parte del ecosistema abierto [**Benchline**](https://benchlinelabs.github.io/).*

[![Version](https://img.shields.io/badge/versión-1.4.0-0072B2.svg)](pyproject.toml)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776ab.svg)](pyproject.toml)
[![Platform](https://img.shields.io/badge/plataformas-Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-0078d6.svg)](pyproject.toml)
[![Standards](https://img.shields.io/badge/normativa-ASTM%20%C2%B7%20NSR--10%20%C2%B7%20AGS%204.1-0f766e.svg)](#capacidades-técnicas-y-normativa)
[![License: MIT](https://img.shields.io/badge/licencia-MIT-10b981.svg)](LICENSE)

[Instalación](#instalación-multiplataforma) · [Capacidades](#capacidades-técnicas-y-normativa) · [Puente AutoCAD / Civil 3D](#flujo-de-trabajo-autocad--civil-3d) · [Galería](#galería-técnica) · [Compilación y Pruebas](#ejecución-desde-código-fuente-y-compilación)

</div>

---

`Logs` es una aplicación de escritorio desarrollada bajo arquitectura local para el registro, validación normativa, representación gráfica y entrega documental de campañas de exploración geotécnica en Colombia y proyectos de infraestructura vial, estructural y ambiental.

---

## Instalación Multiplataforma

### Opción A — Instalador Clásico de Windows (`Setup.exe`)

1. Descarga **`Logs-Setup-1.4.0.exe`** desde la sección [Releases](https://github.com/benchlinelabs/Logs/releases).
2. Ejecuta el asistente de instalación: instala por usuario en `%LOCALAPPDATA%\Programs\Logs`, crea accesos directos e incluye desinstalador estándar de Windows.
3. Las campañas y bases de datos se guardan en `%LOCALAPPDATA%\Benchline\Logs\logs.db`, separadas de los binarios ejecutables para preservar los proyectos entre actualizaciones.

### Opción B — Paquete Portable Windows (`.zip`)

1. Descarga y descomprime **`Logs-1.4.0-Windows-Portable.zip`**.
2. Ejecuta **`Logs.exe`**. La base de datos se crea en `./data/logs.db` junto al ejecutable.

### Opción C — macOS / Linux / Paquete Python (`pip`)

- **macOS**: descarga `Logs-1.4.0-macOS.dmg` o `Logs-1.4.0-macOS.zip` desde [Releases](https://github.com/benchlinelabs/Logs/releases) (`~/Library/Application Support/Benchline/Logs`).
- **Linux**: descarga `Logs-1.4.0-Linux-x64.tar.gz` (`~/.local/share/benchline-logs`).
- **Python (`pip install`)**:

```bash
pip install git+https://github.com/benchlinelabs/Logs.git
logs-app
```

---

## Capacidades Técnicas y Normativa

| Módulo | Metodologías, Normas y Funciones Implementadas | Entregable / Salida |
| :--- | :--- | :--- |
| **Geodesia y Mapa GIS** | Conversión bidireccional **WGS84 ↔ MAGNA-SIRGAS Origen Nacional (`EPSG:9377`)** y zonas Gauss-Krüger (`EPSG:3115 / 3116 / 3117`) sobre mapa **Leaflet** multi-capa con traza en planta del eje de corte `A–A'`. | Plano de localización georreferenciado, GeoJSON y KML. |
| **Auditoría de Campo** | Captura tabular local de perforaciones rotatorias y SPT, detección en tiempo real de profundidades invertidas, solapes estratigráficos, vacíos entre tramos e inconsistencias **`RQD > TCR`**. | Campaña auditada con resumen estadístico por sondeo. |
| **Motor SPT y Roca (ASTM / NSR-10)** | Cálculo automático de golpeos $N_{\text{campo}}$ (**ASTM D1586**) con detección de rechazo **`R`**, integración de esfuerzos totales y efectivos por estrato ($\sigma_v, \sigma'_v$), factores de corrección ($C_E, C_B, C_S, C_R, C_N$) para **$N_{60}$** y **$(N_1)_{60}$**, índices de recuperación **TCR / RQD (ASTM D6032)**, estimación preliminar de parámetros geotécnicos ($\phi', c_u, E_s$) y perfil sísmico **NSR-10 Tabla A.2.4-1**. | Tablas de parámetros calculados y gráficas $N_{60}/(N_1)_{60}$ vs. profundidad. |
| **Columnas 1D y Secciones 2D** | Columnas litológicas vectoriales a escala con patrón USCS/roca, nivel freático, curvas de golpeo y RQD; lectura de elevaciones $Z$ desde curvas de nivel **`.dxf`** (`LWPOLYLINE`, `POLYLINE`, `LINE`), corte automático de terreno y correlación estratigráfica multipozo con relación `1H:nV`. | Columnas SVG/PDF y perfiles estratigráficos 2D editables. |
| **Plantillas estilo gINT, Vista Previa y Órdenes de Ensayo** | Cuatro plantillas seleccionables con **estudio de vista previa en vivo (Vectorial + PDF Real)** para **PDF y Excel (`.xlsx`)**: **gINT Suelo/Roca (`17"×11"`)**, **gINT Pozo / Piezómetro Casagrande (`17"×11"`)**, **Registro Campo Vertical INVIAS** y **Perfil de Apique `INV E-101-22`**, con columnas configurables (profundidad/cota, fotos, sellos), ensayos in-situ complementarios (`CPTu`, `Veleta FVT`, `DCP`, `Lefranc/Lugeon`, `PMT`, `Is50`), logos duales, firmas y **Órdenes de Ensayo** (`PDF`, `Excel` con `COUNTIF` y `.georder.json`). | Registros corporativos estilo gINT, piezómetros y órdenes de laboratorio listas para firma. |
| **Puente CAD, Documentación e Intercambio** | Exportación **AutoCAD DXF `AC1009`**, rutina **AutoLISP (`.lsp`)**, detección local de conversión `.DWG`, informes **PDF multipágina** (registros litológicos, anexo fotográfico y plano + sección apaisado), **Excel (`.xlsx`)** con fórmulas activas, **AGS 4.1** y archivo estructurado **`.glogs`**. | Planos editables para AutoCAD/Civil 3D y memorias técnicas. |

---

## Flujo de Trabajo AutoCAD / Civil 3D

`Logs` genera entregas compatibles con flujos estándar de dibujo técnico en oficina:

1. **Archivo vectorial `.DXF` (`AC1009`):** organizado en capas diferenciadas (`GEOL-PLANTA-*`, `GEOL-1D-COLUMNAS`, `GEOL-SEC-TERRENO`, `GEOL-SEC-CORREL`, `GEOL-SEC-FREATICO`), con bloques de sondaje (`SONDEO_MARK`) y tipos de línea `DASHED`.
2. **Puente AutoLISP (`.LSP` — comando `LOGSDRAW`):** script autocontenido diseñado para cargar mediante `APPLOAD` o arrastre directo sobre cualquier plano `.DWG` existente con su propio rótulo y cajetín, dibujando la planta, columnas y sección 2D con patrones **`_.-HATCH`** nativos de AutoCAD (`ANSI31`, `AR-SAND`, `GRAVEL`, `BRICK`, `CROSS`, `ANSI37`).
3. **Conversión local `.DWG` (opcional):** verifica automáticamente la disponibilidad operativa de herramientas locales instaladas en el equipo (`ODA File Converter` o `accoreconsole.exe`) desde la pestaña de exportaciones.

---

## Galería Técnica

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/logs_gis_light.png" alt="Mapa GIS y Campaña EPSG:9377" width="100%"/>
      <br/><sub><b>Mapa GIS y Catálogo de Perforaciones</b> — Coordenadas EPSG:9377, traza de sección A–A' y auditoría</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/logs_editor_1d.png" alt="Editor de Sondeo y Columna Litológica 1D" width="100%"/>
      <br/><sub><b>Editor Técnico y Columna Litológica 1D</b> — Estratigrafía USCS/roca, SPT/RQD y vista vectorial en vivo</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/logs_section_2d.png" alt="Sección Geológica 2D sobre curvas DXF" width="100%"/>
      <br/><sub><b>Sección Estratigráfica 2D Correlacionada</b> — Terreno muestreado sobre curvas DXF y vista CAD</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/logs_exports_cad.png" alt="Centro de Entregables CAD, PDF, Excel y AGS" width="100%"/>
      <br/><sub><b>Centro de Entregables Vectoriales</b> — DXF AC1009, puente AutoLISP (.lsp), PDF, XLSX y AGS 4.1</sub>
    </td>
  </tr>
</table>

---

## Ejecución desde Código Fuente y Compilación

### 1. Entorno de Desarrollo y Pruebas

```powershell
git clone https://github.com/benchlinelabs/Logs.git
cd Logs
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
python run_logs.py
```

Ejecutar la suite de pruebas automatizadas:

```powershell
python -m pytest -v
```

### 2. Compilar Paquete Portable e Instalador Windows (`Setup.exe`)

Requiere Python (`pip install -e ".[build]"`) e **Inno Setup 6**:

```powershell
python build_installer.py
```

Genera en `dist/`:
- `dist/Logs/Logs.exe` y `dist/Logs-1.4.0-Windows-Portable.zip`
- `dist/Logs-Setup-1.4.0.exe`

Para compilar únicamente la distribución portable `.zip`:

```powershell
python build_portable.py
```

---

## Licencia

Software de código abierto distribuido bajo licencia **MIT**. Consulta [LICENSE](LICENSE) para más detalles.
