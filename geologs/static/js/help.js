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
    for (let k = 0; k < 4; k++) {
      const z0 = spoonZ + k * 0.9;
      const z1 = Math.min(3.1, z0 + 0.88);
      if (z1 > z0) isoCyl(gPipe, cam, bx, by, z0, z1, 0.11, k % 2 === 0 ? "#cbd5e1" : "#ea580c", "#f8fafc");
    }
    isoCyl(gPipe, cam, bx, by, 3.05, 3.38, 0.24, "#334155", "#64748b");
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
