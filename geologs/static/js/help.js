window.LogsHelp = (() => {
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
          <li><strong>5. Secciones 2D y Entregables:</strong> Importa curvas de nivel en <code>.dxf</code> para perfil topográfico real y exporta planos editables AutoCAD R12 <code>.dxf</code>, informes PDF, Excel con fórmulas y AGS 4.1.</li>
        </ol>
      `,
    },
    {
      id: "spt",
      code: "SPT",
      title: "Ensayo SPT (ASTM D1586) y Simulador",
      body: `
        <h4>Conteo normativo por tramos de 15 cm (6") + Simulador Interactivo</h4>
        <p>En el ensayo SPT estándar (martillo de 63.5 kg, caída 76 cm), se hinca el muestreador partido 45 cm en tres tramos de 15 cm (6"). El primer tramo (<code>0–15 cm</code>) es de asentamiento; el valor <strong>N</strong> es la suma del segundo y tercer tramo (<code>N = N2 + N3</code>). Si en un tramo se superan 50 golpes sin completar 15 cm se registra <strong>Rechazo (R)</strong>.</p>
        <div style="border:1px solid var(--border);background:var(--surface-alt);padding:10px;border-radius:2px;margin:8px 0;">
          <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
            <strong>Simulador Didáctico SPT (6" / 12" / 18")</strong>
            <div style="display:flex;gap:6px;">
              <button type="button" class="btn btn-xs btn-primary" id="btnSptBlow">Dar 1 Golpe (+1)</button>
              <button type="button" class="btn btn-xs" id="btnSptAuto5">+5 Golpes</button>
              <button type="button" class="btn btn-xs" id="btnSptReset">Reiniciar</button>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:255px 1fr;gap:12px;align-items:center;">
            <svg id="sptSimSvg" viewBox="0 0 245 185" width="245" height="185" style="background:var(--surface);border:1px solid var(--border);">
              <line x1="45" y1="18" x2="95" y2="18" stroke="#64748b" stroke-width="2"/>
              <line x1="45" y1="18" x2="22" y2="115" stroke="#64748b" stroke-width="2"/>
              <line x1="95" y1="18" x2="118" y2="115" stroke="#64748b" stroke-width="2"/>
              <rect id="sptHammer" x="60" y="28" width="20" height="24" fill="#d97706" stroke="#1e293b" stroke-width="1.2"/>
              <rect x="65" y="70" width="10" height="6" fill="#334155"/>
              <line x1="70" y1="52" x2="70" y2="115" stroke="#1e293b" stroke-width="3"/>
              <rect x="14" y="115" width="218" height="22" fill="#c9a87c" fill-opacity="0.5"/>
              <rect x="14" y="137" width="218" height="22" fill="#b08968" fill-opacity="0.6"/>
              <rect x="14" y="159" width="218" height="22" fill="#e9c46a" fill-opacity="0.65"/>
              <g id="sptSpoon" transform="translate(0,0)">
                <rect x="65" y="115" width="10" height="26" fill="#2563eb" stroke="#0f172a" stroke-width="1"/>
              </g>
              <circle id="sptImpact" cx="70" cy="72" r="2" fill="none" stroke="#ea580c" stroke-width="2" opacity="0"/>
              <text x="140" y="130" font-size="9" fill="currentColor">Tramo 1 (0–15 cm)</text>
              <text x="140" y="152" font-size="9" fill="currentColor">Tramo 2 (15–30 cm)</text>
              <text x="140" y="174" font-size="9" fill="currentColor">Tramo 3 (30–45 cm)</text>
            </svg>
            <div style="font-family:Consolas,monospace;font-size:12px;">
              <div>Tramo 1 (asentamiento 6"): <strong id="simN1">0</strong> golpes</div>
              <div>Tramo 2 (cálculo N2, 12"): <strong id="simN2">0</strong> golpes</div>
              <div>Tramo 3 (cálculo N3, 18"): <strong id="simN3">0</strong> golpes</div>
              <hr style="border:none;border-top:1px solid var(--border);margin:8px 0;"/>
              <div>N campo (N2 + N3): <strong id="simNTotal" style="font-size:15px;color:var(--primary);">0</strong></div>
              <div id="simStateText" style="color:var(--text-muted);margin-top:4px;">Toca "Dar 1 Golpe" para simular la hinca.</div>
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
          <li><strong>2. Archivo DXF AC1009 enriquecido:</strong> Incluye bloques <code>SONDEO_MARK</code>, tabla de tipos de línea (<code>DASHED</code>), capas <code>GEOL-*</code> y correlación 2D editable sin licencia previa.</li>
          <li><strong>3. Conversor local .DWG:</strong> Cuando se detecta <em>ODA File Converter</em> u otro motor headless operativo en Windows, la opción <code>Convertir a .DWG</code> genera el binario directamente.</li>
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
        <p>La exportación e importación <strong>AGS 4.1</strong> genera los grupos normalizados <code>PROJ</code>, <code>LOCA</code>, <code>GEOL</code>, <code>ISPT</code>, <code>CORE</code>, <code>SAMP</code> y <code>WSTG</code> listos para otros sistemas geotécnicos (como <em>Slope</em> o <em>Foundations</em>).</p>
      `,
    },
  ];

  let simState = { stage: 1, n1: 0, n2: 0, n3: 0 };

  function updateSimUi() {
    const n1El = document.getElementById("simN1");
    if (!n1El) return;
    n1El.textContent = simState.n1;
    document.getElementById("simN2").textContent = simState.n2;
    document.getElementById("simN3").textContent = simState.n3;
    const isRefusal = simState.n1 >= 50 || simState.n2 >= 50 || simState.n3 >= 50;
    const tot = isRefusal ? "R (Rechazo >=50 en tramo)" : String(simState.n2 + simState.n3);
    document.getElementById("simNTotal").textContent = tot;
    const stepOffset = (simState.stage - 1) * 20;
    const spoon = document.getElementById("sptSpoon");
    if (spoon) spoon.setAttribute("transform", `translate(0, ${stepOffset})`);
    const msg = isRefusal
      ? "Se alcanzó Rechazo (R >= 50 golpes en 15 cm)."
      : `Hincando Tramo ${simState.stage} (${["0–15 cm", "15–30 cm", "30–45 cm"][simState.stage - 1]}).`;
    document.getElementById("simStateText").textContent = msg;
  }

  function stepBlow(count = 1) {
    const ham = document.getElementById("sptHammer");
    const imp = document.getElementById("sptImpact");
    if (ham) {
      ham.setAttribute("y", "46");
      setTimeout(() => ham.setAttribute("y", "28"), 130);
    }
    if (imp) {
      imp.setAttribute("opacity", "1");
      imp.setAttribute("r", "12");
      setTimeout(() => {
        imp.setAttribute("opacity", "0");
        imp.setAttribute("r", "2");
      }, 180);
    }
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
    updateSimUi();
  }

  function renderTopic(id) {
    const topic = TOPICS.find((t) => t.id === id) || TOPICS[0];
    document.querySelectorAll(".help-nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.topic === topic.id));
    document.getElementById("helpBody").innerHTML = topic.body;
    if (topic.id === "spt") {
      document.getElementById("btnSptBlow").onclick = () => stepBlow(1);
      document.getElementById("btnSptAuto5").onclick = () => stepBlow(5);
      document.getElementById("btnSptReset").onclick = () => {
        simState = { stage: 1, n1: 0, n2: 0, n3: 0 };
        updateSimUi();
      };
      updateSimUi();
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
