window.LogsHelp = (() => {
  const COS30 = Math.cos(Math.PI / 6);
  const SIN30 = 0.5;
  const NS = "http://www.w3.org/2000/svg";

  function svgEl(tag, attrs) {
    const n = document.createElementNS(NS, tag);
    if (attrs) Object.keys(attrs).forEach((k) => n.setAttribute(k, String(attrs[k])));
    return n;
  }

  function isoPt(cam, x, y, z) {
    return [cam.ox + (x - y) * COS30 * cam.s, cam.oy + (x + y) * SIN30 * cam.s - z * cam.s];
  }

  function isoPoly(parent, cam, pts3, fill, stroke, sw) {
    const p = svgEl("polygon", {
      points: pts3.map((c) => isoPt(cam, c[0], c[1], c[2]).map((v) => v.toFixed(1)).join(",")).join(" "),
      fill: fill || "none",
    });
    if (stroke) {
      p.setAttribute("stroke", stroke);
      p.setAttribute("stroke-width", String(sw || 0.7));
      p.setAttribute("stroke-linejoin", "round");
    }
    parent.appendChild(p);
  }

  function isoPrism(parent, cam, x0, y0, z0, x1, y1, z1, pal) {
    const st = "rgba(15,23,42,0.35)";
    isoPoly(parent, cam, [[x0, y1, z1], [x1, y1, z1], [x1, y1, z0], [x0, y1, z0]], pal.left, st, 0.65);
    isoPoly(parent, cam, [[x1, y0, z1], [x1, y1, z1], [x1, y1, z0], [x1, y0, z0]], pal.right, st, 0.65);
    isoPoly(parent, cam, [[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], pal.top, st, 0.65);
  }

  function isoCyl(parent, cam, cx, cy, z0, z1, r, bodyFill, topFill) {
    const rx = r * Math.SQRT2 * COS30 * cam.s;
    const ry = r * Math.SQRT2 * SIN30 * cam.s;
    const bot = isoPt(cam, cx, cy, z0);
    const top = isoPt(cam, cx, cy, z1);
    const st = "rgba(15,23,42,0.45)";
    const d = `M ${(top[0] - rx).toFixed(1)} ${top[1].toFixed(1)} L ${(bot[0] - rx).toFixed(1)} ${bot[1].toFixed(1)} A ${rx.toFixed(1)} ${ry.toFixed(1)} 0 0 0 ${(bot[0] + rx).toFixed(1)} ${bot[1].toFixed(1)} L ${(top[0] + rx).toFixed(1)} ${top[1].toFixed(1)} Z`;
    parent.appendChild(svgEl("path", { d, fill: bodyFill, stroke: st, "stroke-width": "0.7" }));
    parent.appendChild(svgEl("ellipse", { cx: top[0].toFixed(1), cy: top[1].toFixed(1), rx: rx.toFixed(1), ry: ry.toFixed(1), fill: topFill, stroke: st, "stroke-width": "0.7" }));
  }

  const TOPICS = [
    {
      id: "workflow",
      code: "01",
      title: "Flujo de Campaña en 5 Pasos",
      body: `
        <h4>Del registro de campo al CAD DXF y memoria PDF</h4>
        <ol>
          <li><strong>1. Campaña y CRS:</strong> Define nombre, cliente y proyección oficial (<code>EPSG:9377</code> Origen Nacional o zonas MAGNA Bogotá/Oeste/Este).</li>
          <li><strong>2. Sondeos y Fotos:</strong> Captura estratigrafía USCS/roca, ensayos SPT (N1/N2/N3), RQD y adjunta fotografías locales de sitio o cajas de núcleos.</li>
          <li><strong>3. Validación Geotécnica:</strong> Revisa en la columna izquierda de Mapa GIS alertas automáticas de estratos invertidos, vacíos o <code>RQD &gt; TCR</code>.</li>
          <li><strong>4. Cálculos SPT y NSR-10:</strong> Consulta <code>N60</code>, <code>(N1)60</code>, esfuerzos efectivos y clasificación preliminar sísmica <code>NSR-10 A.2.4</code>.</li>
          <li><strong>5. Secciones 2D y Entregables:</strong> Importa curvas de nivel en <code>.dxf</code> para perfil topográfico real y exporta planos editables AutoCAD R12 <code>.dxf</code>, puente AutoLISP <code>.lsp</code>, PDF, Excel y AGS 4.1.</li>
        </ol>
      `,
    },
    {
      id: "gint",
      code: "gINT",
      title: "Plantillas y Vista Previa estilo gINT",
      body: `
        <h4>Flujo Entrada → Diseño → Vista Previa (Bentley gINT)</h4>
        <p><strong>Benchline Logs v1.4.0</strong> adopta la lógica modular de <em>gINT Professional</em> para registros de perforación:</p>
        <ul>
          <li><strong>Sub-pestañas de Entrada (Tab 2):</strong> Separa Datos Generales, Estratigrafía, SPT/RQD/Lab, Ensayos In-Situ, Construcción de Piezómetro/Pozo y Fotografías junto a la Columna 1D en vivo.</li>
          <li><strong>4 Plantillas Corporativas (Tab 7):</strong> <code>gINT Suelo/Roca 17"×11"</code>, <code>gINT Pozo / Piezómetro 17"×11"</code> (con columna gráfica de sellos cemento/bentonita/filtro ranurado), <code>Campo Vertical INVIAS</code> y <code>Perfil de Apique INV E-101-22</code>.</li>
          <li><strong>Diseño de Columnas y Escala:</strong> Activa o desactiva la columna dual <em>Profundidad/Cota</em>, la columna fotográfica y la escala (<code>4–25 m/hoja</code>) observando el cambio inmediato en la <strong>Vista Previa Vectorial Instantánea</strong> o en la <strong>Vista PDF Real</strong> antes de exportar.</li>
        </ul>
      `,
    },
    {
      id: "insitu",
      code: "IN-S",
      title: "Ensayos In-Situ (CPTu, Veleta, Is50)",
      body: `
        <h4>Exploración multiprueba más allá del SPT</h4>
        <ul>
          <li><strong>Piezocono CPTu (ASTM D5778):</strong> Calcula razón de fricción <code>Rf = 100·fs/qc</code> y zona SBT preliminar de Robertson.</li>
          <li><strong>Veleta de Campo FVT (ASTM D2573 / INV E-170-22):</strong> Determina sensibilidad <code>St = Su,pico / Su,remold</code> y resistencia corregida por factor de Bjerrum <code>μ</code>.</li>
          <li><strong>Cono Dinámico DCP (ASTM D6951 / INV E-172-22):</strong> Correlaciona <code>CBR = 292 / DN^1.12</code> (USACE/Kleyn) y módulo resiliente <code>Mr</code>.</li>
          <li><strong>Permeabilidad Lefranc / Lugeon (ASTM D4630):</strong> Clasifica estanqueidad de suelos (<code>k cm/s</code>) o macizos rocosos (<code>UL</code>).</li>
          <li><strong>Presiómetro PMT (ASTM D4719):</strong> Evalúa razón <code>Em / pL</code> y estado de consolidación.</li>
          <li><strong>Carga Puntual Is(50) (ASTM D5731):</strong> Estima resistencia compresiva uniaxial <code>UCS = K · Is(50)</code> (grado ISRM R1–R6).</li>
        </ul>
      `,
    },
    {
      id: "spt",
      code: "SPT",
      title: "Ensayo SPT (ASTM D1586) y Simulador",
      body: `
        <h4>Conteo normativo por tramos de 15 cm (6") + Simulador Isométrico 3D</h4>
        <p>En el ensayo SPT estándar (martillo de 63.5 kg, caída 76 cm), se hinca el muestreador partido 45 cm en tres tramos de 15 cm (6"). El primer tramo (<code>0–15 cm</code>) es de asentamiento; el valor <strong>N</strong> es la suma del segundo y tercer tramo (<code>N = N2 + N3</code>). Si en un tramo se superan 50 golpes sin completar 15 cm se registra <strong>Rechazo (R)</strong>.</p>
        <div style="border:1px solid var(--border);background:var(--surface-alt);padding:10px;border-radius:2px;margin:8px 0;">
          <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
            <strong>Simulador Isométrico SPT (6" / 12" / 18")</strong>
            <div style="display:flex;gap:6px;">
              <button type="button" class="btn btn-xs btn-primary" id="btnSptBlow">Dar Golpe (o mantener)</button>
              <button type="button" class="btn btn-xs" id="btnSptAuto5">+5 Golpes</button>
              <button type="button" class="btn btn-xs" id="btnSptReset">Reiniciar</button>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:250px 1fr;gap:12px;align-items:center;">
            <svg id="sptSimSvg" viewBox="0 0 245 245" width="245" height="245" style="background:var(--surface);border:1px solid var(--border);cursor:pointer;"></svg>
            <div style="font-family:Consolas,monospace;font-size:12px;">
              <div>Tramo 1 (asentamiento 6"): <strong id="simN1">0</strong> golpes</div>
              <div>Tramo 2 (cálculo N2, 12"): <strong id="simN2">0</strong> golpes</div>
              <div>Tramo 3 (cálculo N3, 18"): <strong id="simN3">0</strong> golpes</div>
              <hr style="border:none;border-top:1px solid var(--border);margin:8px 0;"/>
              <div>N campo (N2 + N3): <strong id="simNTotal" style="font-size:15px;color:var(--primary);">0</strong></div>
              <div id="simStateText" style="color:var(--text-muted);margin-top:4px;">Toca la lámina o mantén pulsado "Dar Golpe".</div>
            </div>
          </div>
        </div>
        <p><strong>Correcciones implementadas:</strong> <code>N60 = N * CE * CB * CS * CR</code> y <code>(N1)60 = CN * N60</code> con esfuerzo vertical efectivo integrado por estrato y nivel freático.</p>
      `,
    },
    {
      id: "cad",
      code: "CAD",
      title: "Secciones 2D, AutoLISP (.LSP) y DWG/DXF",
      body: `
        <h4>Entrega editable directa para AutoCAD y Civil 3D</h4>
        <ul>
          <li><strong>1. Puente AutoLISP (.LSP):</strong> Descarga el archivo <code>.lsp</code> y arrástralo sobre tu plano <code>.DWG</code> abierto (con cajetín y topografía del proyecto). Ejecuta el comando <code>LOGSDRAW</code> para insertar planta, corte 2D y columnas con sombreados nativos <code>HATCH</code> listos para guardar como <code>.DWG</code>.</li>
          <li><strong>2. Archivo DXF AC1009 enriquecido:</strong> Incluye bloques <code>SONDEO_MARK</code>, tabla de tipos de línea (<code>DASHED</code>), capas <code>GEOL-*</code> y correlación 2D editable.</li>
          <li><strong>3. Conversor local .DWG:</strong> Cuando se detecta <em>ODA File Converter</em> o motor CAD operativo en Windows, la opción <code>Convertir a .DWG</code> genera el binario directamente.</li>
        </ul>
      `,
    },
    {
      id: "ags",
      code: "AGS",
      title: "Proyección Geodésica y Estándar AGS 4.1",
      body: `
        <h4>MAGNA-SIRGAS Origen Nacional (EPSG:9377) y zonas Gauss-Krüger</h4>
        <p>Toda perforación georreferenciada en Latitud/Longitud WGS84 se reproyecta automáticamente al seleccionar entre <code>EPSG:9377</code> (Res. IGAC 471/2020), <code>EPSG:3116</code> (Bogotá), <code>EPSG:3115</code> (Oeste) y <code>EPSG:3117</code> (Este Central).</p>
        <p>La exportación e importación <strong>AGS 4.1</strong> genera los grupos normalizados <code>PROJ</code>, <code>LOCA</code>, <code>GEOL</code>, <code>ISPT</code>, <code>CORE</code>, <code>SAMP</code> y <code>WSTG</code>.</p>
      `,
    },
    {
      id: "apique",
      code: "INV",
      title: "Simulador 3D Apique (INV E-101)",
      body: `
        <h4>Exploración manual a cielo abierto (INV E-101 / ASTM D420)</h4>
        <p>Excava por niveles de 0.5 m para exponer horizontes, activar entibado de seguridad desde 1.5 m, controlar nivel freático y tallar bloques inalterados cúbicos.</p>
        <div class="spt-sim-box" style="display:grid;grid-template-columns:230px 1fr;gap:14px;align-items:center;">
          <svg id="logsApqSvg" viewBox="0 0 230 205" width="230" height="205" style="background:var(--bg-subtle);border:1px solid var(--border);border-radius:6px;"></svg>
          <div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px;">
              <button type="button" class="btn btn-primary btn-xs" id="btnLogsApqDig">Excavar +0.5 m</button>
              <button type="button" class="btn btn-xs" id="btnLogsApqBlock">Tallar Bloque</button>
              <button type="button" class="btn btn-xs" id="btnLogsApqWater">Nivel Freático</button>
              <button type="button" class="btn btn-xs" id="btnLogsApqReset">Reiniciar</button>
            </div>
            <p class="mono" id="logsApqStats" style="font-size:12px;margin:0 0 6px;">Profundidad: 0.0 / 2.5 m · Entibado: No req. · Bloques: 0</p>
            <p id="logsApqMsg" style="font-size:12px;color:var(--text-muted);margin:0;">Pulsa "Excavar +0.5 m" para avanzar la excavación y muestrear en pared.</p>
          </div>
        </div>
      `,
    },
    {
      id: "rqd3d",
      code: "RQD",
      title: "Simulador 3D Rotatoria TCR/RQD",
      body: `
        <h4>Perforación rotatoria con broca diamantada (ASTM D2113 / D6032)</h4>
        <p>El <strong>TCR</strong> mide el porcentaje total recuperado en la corrida de 1.50 m y el <strong>RQD</strong> contabiliza únicamente fragmentos de roca sana ≥ 10 cm.</p>
        <div class="spt-sim-box" style="display:grid;grid-template-columns:230px 1fr;gap:14px;align-items:center;">
          <svg id="logsRqdSvg" viewBox="0 0 230 205" width="230" height="205" style="background:var(--bg-subtle);border:1px solid var(--border);border-radius:6px;"></svg>
          <div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px;">
              <button type="button" class="btn btn-primary btn-xs" id="btnLogsRqdRun">Correr 1.5 m</button>
              <button type="button" class="btn btn-xs" id="btnLogsRqdFrac">Roca Fracturada</button>
              <button type="button" class="btn btn-xs" id="btnLogsRqdSound">Roca Sana</button>
            </div>
            <p class="mono" id="logsRqdStats" style="font-size:12px;margin:0 0 6px;">Corrida: 150 cm · TCR: — · RQD: —</p>
            <p id="logsRqdMsg" style="font-size:12px;color:var(--text-muted);margin:0;">Ejecuta una corrida para observar la extracción de testigos en caja portatestigos.</p>
          </div>
        </div>
      `,
    },
    {
      id: "qa",
      code: "QA",
      title: "Verificación ASTM D1586 / NSR-10",
      body: `
        <h4>Control de calidad y verificación numérica reproducible</h4>
        <p>Cada compilación de <strong>Logs</strong> valida en vivo los factores de energía ASTM D1586, esfuerzos efectivos hidrostáticos y correcciones de sobrecarga Liao &amp; Whitman.</p>
        <div id="qaBenchTableLogs"><p>Consultando <code>/api/benchmarks/verify</code>...</p></div>
      `,
    },
    {
      id: "shortcuts",
      code: "KEY",
      title: "Atajos de Teclado y Productividad",
      body: `
        <h4>Atajos de escritorio estándar</h4>
        <table class="data-table">
          <thead><tr><th>Atajo</th><th>Acción</th></tr></thead>
          <tbody>
            <tr><td><code>Ctrl + S</code></td><td>Guardar contexto activo (Sondeo, Proyecto, Orden o Configuración de Plantilla)</td></tr>
            <tr><td><code>Ctrl + N</code></td><td>Crear nuevo sondeo o apique en la campaña activa</td></tr>
            <tr><td><code>F5</code></td><td>Recalcular análisis SPT / In-Situ, sección 2D o vista previa activa</td></tr>
            <tr><td><code>Ctrl + P</code></td><td>Exportar registros de perforación en PDF con plantilla activa</td></tr>
            <tr><td><code>Ctrl + Shift + P</code></td><td>Abrir estudio de Vista Previa PDF del sondeo activo (Tab 7)</td></tr>
            <tr><td><code>Alt + 1 .. 7</code></td><td>Cambiar directamente entre las 7 pestañas del flujo de trabajo</td></tr>
            <tr><td><code>F1 / Esc</code></td><td>Abrir o cerrar el Centro de Ayuda y Referencia Geotécnica</td></tr>
          </tbody>
        </table>
      `,
    },
    {
      id: "about",
      code: "VER",
      title: "Acerca de Benchline Logs v1.4.0",
      body: `
        <h4>Benchline Logs v1.4.0 — Exploración Geotécnica de Código Abierto</h4>
        <p>Software de escritorio gratuito bajo licencia <strong>MIT</strong> para campañas de exploración del subsuelo (SPT, RQD, CPTu, Veleta, DCP, Lefranc/Lugeon, PMT, Is50, Piezómetros), registros estilo gINT con vista previa en vivo, órdenes de ensayo INVIAS 2022 y secciones geológicas CAD DXF/AutoLISP.</p>
        <p>Parte de la suite abierta <strong>Benchline</strong> (<a href="https://benchlinelabs.github.io/" target="_blank" rel="noopener">benchlinelabs.github.io</a>).</p>
      `,
    },
  ];

  let simState = { stage: 1, n1: 0, n2: 0, n3: 0 };

  function renderIsoSpt(dropPx) {
    const svg = document.getElementById("sptSimSvg");
    if (!svg) return;
    svg.innerHTML = "";
    const cam = { ox: 128, oy: 128, s: 18.5 };
    const gBack = svgEl("g");
    const gPipe = svgEl("g");
    const gFront = svgEl("g");
    const gRig = svgEl("g");
    svg.append(gBack, gPipe, gFront, gRig);

    const p1 = { top: "#7c9a4d", left: "#cbb18a", right: "#a98c63" };
    const p2 = { top: "#c9a87c", left: "#b68e66", right: "#8f6948" };
    const p3 = { top: "#d8b473", left: "#d5ad64", right: "#a98344" };
    isoPrism(gBack, cam, -2.5, -2.5, -4.5, 2.5, 0.0, -3.0, p3);
    isoPrism(gBack, cam, -2.5, -2.5, -3.0, 2.5, 0.0, -1.5, p2);
    isoPrism(gBack, cam, -2.5, -2.5, -1.5, 2.5, 0.0, 0.0, p1);
    isoPrism(gFront, cam, -2.5, 0.0, -4.5, 0.0, 2.5, -3.0, p3);
    isoPrism(gFront, cam, -2.5, 0.0, -3.0, 0.0, 2.5, -1.5, p2);
    isoPrism(gFront, cam, -2.5, 0.0, -1.5, 0.0, 2.5, 0.0, p1);

    [[-0.75, '0–15 cm (6")'], [-2.25, '15–30 cm (12")'], [-3.75, '30–45 cm (18")']].forEach((r) => {
      const pt = isoPt(cam, 2.7, 0.1, r[0]);
      const t = svgEl("text", { x: pt[0].toFixed(1), y: pt[1].toFixed(1), "font-size": "7.5", fill: "currentColor" });
      t.textContent = r[1];
      gBack.appendChild(t);
    });

    const bx = 0.38;
    const by = 0.38;
    const frac = simState.stage === 1 ? Math.min(1, simState.n1 / 6) : simState.stage === 2 ? 1 + Math.min(1, simState.n2 / 8) : 2 + Math.min(1, simState.n3 / 10);
    const spoonZ = -frac * 1.45;
    isoCyl(gPipe, cam, bx, by, -0.5, 0.25, 0.34, "#475569", "#94a3b8");
    isoCyl(gPipe, cam, bx, by, spoonZ - 1.35, spoonZ, 0.22, "#0284c7", "#38bdf8");
    const rodLen = 3.08 - spoonZ;
    const nSeg = Math.max(4, Math.ceil(rodLen / 0.85));
    const dz = rodLen / nSeg;
    for (let k = 0; k < nSeg; k++) {
      const z0 = spoonZ + k * dz;
      const z1 = Math.min(3.08, z0 + dz);
      if (z1 > z0) isoCyl(gPipe, cam, bx, by, z0, z1, 0.11, k % 2 === 0 ? "#cbd5e1" : "#ea580c", "#f8fafc");
    }
    isoCyl(gPipe, cam, bx, by, 3.05, 3.38, 0.24, "#334155", "#64748b");
    isoCyl(gRig, cam, bx, by, 3.38, 6.08, 0.08, "#94a3b8", "#cbd5e1");
    const hZ0 = 4.35 - (dropPx || 0);
    isoCyl(gRig, cam, bx, by, hZ0, hZ0 + 0.95, 0.35, "#d97706", "#fbbf24");

    const apex = isoPt(cam, bx, by, 6.2);
    [[-2.05, 2.05, 0], [2.15, -1.9, 0], [-1.95, -2.05, 0]].forEach((leg) => {
      const p0 = isoPt(cam, leg[0], leg[1], leg[2]);
      gRig.appendChild(svgEl("line", { x1: p0[0].toFixed(1), y1: p0[1].toFixed(1), x2: apex[0].toFixed(1), y2: apex[1].toFixed(1), stroke: "#64748b", "stroke-width": "2.2", "stroke-linecap": "round" }));
    });
    isoCyl(gRig, cam, bx, by, 6.05, 6.32, 0.26, "#475569", "#94a3b8");

    if (dropPx && dropPx > 0) {
      const anvil = isoPt(cam, bx, by, 3.38);
      gRig.appendChild(svgEl("ellipse", { cx: anvil[0].toFixed(1), cy: anvil[1].toFixed(1), rx: "16", ry: "9.2", fill: "none", stroke: "#ea580c", "stroke-width": "1.8" }));
    }
  }

  function updateSimUi(dropPx = 0) {
    const n1El = document.getElementById("simN1");
    if (!n1El) return;
    n1El.textContent = simState.n1;
    document.getElementById("simN2").textContent = simState.n2;
    document.getElementById("simN3").textContent = simState.n3;
    const isRefusal = simState.n1 >= 50 || simState.n2 >= 50 || simState.n3 >= 50;
    document.getElementById("simNTotal").textContent = isRefusal ? "R (Rechazo >=50 en tramo)" : String(simState.n2 + simState.n3);
    renderIsoSpt(dropPx);
    document.getElementById("simStateText").textContent = isRefusal
      ? "Se alcanzó Rechazo (R >= 50 golpes en 15 cm)."
      : `Hincando Tramo ${simState.stage} (${["0–15 cm", "15–30 cm", "30–45 cm"][simState.stage - 1]}).`;
  }

  function stepBlow(count = 1) {
    if (simState.n1 >= 50 || simState.n2 >= 50 || simState.n3 >= 50) return;
    for (let i = 0; i < count; i++) {
      if (simState.stage === 1) {
        simState.n1++;
        if (simState.n1 >= 6) simState.stage = 2;
      } else if (simState.stage === 2) {
        simState.n2++;
        if (simState.n2 >= 8) simState.stage = 3;
      } else if (simState.n3 < 50) {
        simState.n3++;
      }
    }
    updateSimUi(0.95);
    setTimeout(() => updateSimUi(0), 120);
  }

  function bindHold(elNode, fn) {
    let tid = null;
    const stop = () => {
      if (tid) {
        clearInterval(tid);
        tid = null;
      }
    };
    elNode.addEventListener("pointerdown", () => {
      fn();
      stop();
      tid = setInterval(fn, 180);
    });
    window.addEventListener("pointerup", stop);
    elNode.addEventListener("pointerleave", stop);
  }

  function renderTopic(id) {
    const topic = TOPICS.find((t) => t.id === id) || TOPICS[0];
    document.querySelectorAll(".help-nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.topic === topic.id));
    document.getElementById("helpBody").innerHTML = topic.body;
    if (topic.id === "spt") {
      bindHold(document.getElementById("btnSptBlow"), () => stepBlow(1));
      bindHold(document.getElementById("sptSimSvg"), () => stepBlow(1));
      document.getElementById("btnSptAuto5").onclick = () => stepBlow(5);
      document.getElementById("btnSptReset").onclick = () => {
        simState = { stage: 1, n1: 0, n2: 0, n3: 0 };
        updateSimUi(0);
      };
      updateSimUi(0);
    } else if (topic.id === "apique") {
      let apq = { depth: 0, water: false, blocks: 0 };
      const drawApq = () => {
        const svg = document.getElementById("logsApqSvg");
        if (!svg) return;
        svg.innerHTML = "";
        const cam = { ox: 115, oy: 112, s: 17.5 };
        const p1 = { top: "#7c9a4d", left: "#cbb18a", right: "#a98c63" };
        const p2 = { top: "#c9a87c", left: "#b68e66", right: "#8f6948" };
        const p3 = { top: "#b08968", left: "#9c7250", right: "#7c573c" };
        isoPrism(svg, cam, -2.6, -2.6, -3.6, 2.6, 0.2, -2.4, p3);
        isoPrism(svg, cam, -2.6, -2.6, -2.4, 2.6, 0.2, -1.2, p2);
        isoPrism(svg, cam, -2.6, -2.6, -1.2, 2.6, 0.2, 0.0, p1);
        const pitZ = -Math.min(2.5, apq.depth) * 1.35;
        if (apq.depth > 0) {
          isoPrism(svg, cam, -1.1, -1.1, pitZ, 1.1, 1.1, 0.02, { top: "#334155", left: "#1e293b", right: "#0f172a" });
          if (apq.depth >= 1.5) {
            for (let z = -0.4; z > pitZ + 0.1; z -= 0.7) {
              isoPrism(svg, cam, -1.12, -1.12, z - 0.14, 1.12, -0.95, z, { top: "#b45309", left: "#92400e", right: "#78350f" });
            }
          }
          if (apq.water && apq.depth >= 1.5) {
            isoPrism(svg, cam, -1.05, -1.05, pitZ, 1.05, 1.05, pitZ + 0.55, { top: "#38bdf8", left: "#0284c7", right: "#0369a1" });
          }
        }
        if (apq.blocks > 0) {
          isoPrism(svg, cam, 1.5, -1.4, 0.0, 2.25, -0.65, 0.72, { top: "#fef3c7", left: "#d97706", right: "#b45309" });
        }
        const sh = apq.depth >= 1.5 ? "Activo (≥1.5 m)" : "No req.";
        document.getElementById("logsApqStats").textContent = `Profundidad: ${apq.depth.toFixed(1)} / 2.5 m · Entibado: ${sh} · Bloques: ${apq.blocks}`;
        document.getElementById("logsApqMsg").textContent = apq.depth === 0 ? "Superficie natural lista para excavación." : `Horizonte expuesto a ${apq.depth.toFixed(1)} m${apq.water && apq.depth >= 1.5 ? " con infiltración freática." : "."}`;
      };
      document.getElementById("btnLogsApqDig").onclick = () => { apq.depth = Math.min(2.5, Number((apq.depth + 0.5).toFixed(1))); drawApq(); };
      document.getElementById("btnLogsApqBlock").onclick = () => { if (apq.depth >= 0.5) { apq.blocks++; drawApq(); } };
      document.getElementById("btnLogsApqWater").onclick = () => { apq.water = !apq.water; drawApq(); };
      document.getElementById("btnLogsApqReset").onclick = () => { apq = { depth: 0, water: false, blocks: 0 }; drawApq(); };
      drawApq();
    } else if (topic.id === "rqd3d") {
      let mode = "sound";
      let ran = false;
      const drawRqd = () => {
        const svg = document.getElementById("logsRqdSvg");
        if (!svg) return;
        svg.innerHTML = "";
        const cam = { ox: 112, oy: 118, s: 17.5 };
        isoPrism(svg, cam, -2.5, -2.5, -3.2, 2.5, 0.4, -1.5, { top: "#64748b", left: "#475569", right: "#334155" });
        isoPrism(svg, cam, -2.5, -2.5, -1.5, 2.5, 0.4, 0.0, { top: "#94a3b8", left: "#64748b", right: "#475569" });
        const barrelZ = ran ? -2.8 : -0.4;
        isoCyl(svg, cam, 0.0, -0.4, barrelZ, barrelZ + 2.4, 0.34, "#0f766e", "#2dd4bf");
        isoCyl(svg, cam, 0.0, -0.4, barrelZ + 2.4, 3.0, 0.16, "#334155", "#94a3b8");
        const pieces = mode === "sound" ? [38, 34, 29, 25, 14] : [18, 7, 6, 14, 5, 8, 12, 6, 9];
        const tcr = Math.min(100, Math.round((pieces.reduce((a, b) => a + b, 0) / 150) * 100));
        const rqd = Math.min(100, Math.round((pieces.filter((p) => p >= 10).reduce((a, b) => a + b, 0) / 150) * 100));
        if (ran) {
          let cur = -2.2;
          pieces.slice(0, 6).forEach((p) => {
            const len = (p / 150) * 3.8;
            isoPrism(svg, cam, cur, 1.0, 0.05, cur + len - 0.06, 1.55, 0.52, p >= 10 ? { top: "#2dd4bf", left: "#0f766e", right: "#115e59" } : { top: "#f59e0b", left: "#d97706", right: "#b45309" });
            cur += len;
          });
        }
        const cls = rqd >= 90 ? "Excelente" : rqd >= 75 ? "Buena" : rqd >= 50 ? "Regular" : rqd >= 25 ? "Mala" : "Muy Mala";
        document.getElementById("logsRqdStats").textContent = ran ? `Corrida: 150 cm · TCR: ${tcr}% · RQD: ${rqd}% (${cls})` : "Corrida: 150 cm · Listo para perforar";
        document.getElementById("logsRqdMsg").textContent = ran ? `Fragmentos ≥10 cm en verde-teal; <10 cm en ámbar (Deere: ${cls}).` : "Selecciona tipo de macizo y pulsa Correr 1.5 m.";
      };
      document.getElementById("btnLogsRqdRun").onclick = () => { ran = true; drawRqd(); };
      document.getElementById("btnLogsRqdFrac").onclick = () => { mode = "fractured"; ran = true; drawRqd(); };
      document.getElementById("btnLogsRqdSound").onclick = () => { mode = "sound"; ran = true; drawRqd(); };
      drawRqd();
    } else if (topic.id === "qa") {
      const box = document.getElementById("qaBenchTableLogs");
      if (box) {
        fetch("/api/benchmarks/verify")
          .then((r) => r.json())
          .then((d) => {
            const list = d.benchmarks || d.checks || [];
            const rows = list
              .map(
                (c) => `<tr><td>${c.case}</td><td><b>${c.calc ?? c.computed ?? "-"}</b></td><td>${c.ref ?? c.expected ?? "-"}</td><td style="color:${c.pass ? "var(--ok)" : "var(--danger)"};font-weight:700;">${c.pass ? "PASS" : "FAIL"}</td></tr>`
              )
              .join("");
            box.innerHTML = `<p><b>Estado global:</b> ${d.all_passed ? "Verificado (ASTM D1586 / NSR-10)" : "Revisar"}</p><table class="data-table"><thead><tr><th>Caso</th><th>Calculado</th><th>Referencia</th><th>Estado</th></tr></thead><tbody>${rows}</tbody></table>`;
          })
          .catch(() => {
            box.innerHTML = "<p>No se pudo consultar /api/benchmarks/verify.</p>";
          });
      }
    }
  }

  function open(topicId = "workflow") {
    const modal = document.getElementById("helpModal");
    modal.style.display = "flex";
    const nav = document.getElementById("helpNav");
    nav.innerHTML = TOPICS.map(
      (t) => `<button type="button" class="help-nav-btn" data-topic="${t.id}"><span class="help-code">${t.code}</span><span>${t.title}</span></button>`
    ).join("");
    nav.querySelectorAll(".help-nav-btn").forEach((btn) => {
      btn.onclick = () => renderTopic(btn.dataset.topic);
    });
    renderTopic(topicId);
  }

  function close() {
    document.getElementById("helpModal").style.display = "none";
  }

  return { open, close };
})();
