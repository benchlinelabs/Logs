# Logs v1.1.0

**Exploración Geotécnica, Registros de Perforación SPT/RQD, Puente AutoLISP/DWG y Secciones 2D CAD DXF**  
*Parte del ecosistema abierto **Benchline** (`https://benchlinelabs.github.io/`).*

---

## Capacidades principales

- **100 % escritorio offline (Windows x64, licencia MIT):** sin suscripciones por número de sondeos ni dependencias obligatorias de AutoCAD.
- **Geodesia colombiana e internacional:** conversión bidireccional **WGS84 ↔ MAGNA-SIRGAS Origen Nacional (`EPSG:9377`)** y zonas Gauss-Krüger (`EPSG:3115 / 3116 / 3117`) con mapa interactivo Leaflet.
- **Motor geotécnico normativo:** cálculo completo de ensayo **SPT (ASTM D1586)** con rechazo `R`, esfuerzos efectivos por estrato, factores $C_E, C_B, C_S, C_R, C_N$ ($N_{60}$ y $(N_1)_{60}$), calidad de roca **TCR/RQD (ASTM D6032)**, parámetros preliminares ($\phi', c_u, E_s$) y perfil sísmico **NSR-10 Tabla A.2.4-1**.
- **Auditoría en vivo:** detección automática de profundidades invertidas, solapes estratigráficos, vacíos y errores `RQD > TCR`.
- **Secciones geológicas 2D y Puente AutoCAD / Civil 3D (.DXF / .LSP / .DWG):** lectura de curvas de nivel desde archivos `.dxf` (`LWPOLYLINE`, `POLYLINE`, `LINE`), correlación estratigráfica multipozo y exportación a **AutoCAD DXF AC1009 con bloques y líneas `DASHED`**, **puente AutoLISP (`.lsp`, comando `LOGSDRAW`)** con sombreados nativos `HATCH` sobre cualquier `.DWG` abierto, conversión local a `.DWG` (cuando exista ODA File Converter / CoreConsole operativo), **SVG limpio**, **PDF multipágina**, **Excel con fórmulas vivas**, **AGS 4.1**, **GeoJSON**, **KML** y formato **`.glogs`**.

## Ejecución local y pruebas

```powershell
python -m pytest -v
python run_logs.py
```
