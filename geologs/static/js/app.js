(() => {
  const LITH_CODES = ["FILL", "CL", "CH", "ML", "MH", "SC", "SM", "SP", "GC", "GP", "PT", "SHALE", "SANDSTONE", "LIMESTONE", "IGNEOUS"];

  const state = {
    projectId: null,
    bundle: null,
    activeBhId: null,
    darkColSvg: false,
    photosDraft: [],
    cadStatus: null,
  };

  function toast(msg, kind = "info") {
    const box = document.getElementById("toastContainer");
    const el = document.createElement("div");
    el.className = `toast ${kind}`;
    el.textContent = msg;
    box.appendChild(el);
    setTimeout(() => el.remove(), 4000);
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, opts);
    if (!res.ok) {
      let detail = `Error HTTP ${res.status}`;
      try {
        const j = await res.json();
        detail = j.detail || detail;
      } catch {}
      throw new Error(detail);
    }
    return res.json();
  }

  function switchTab(tabId) {
    document.querySelectorAll(".nav-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabId));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === tabId));
    if (tabId === "tab-gis") window.LogsMap.invalidate();
    if (tabId === "tab-engine") {
      renderEngineView();
      setTimeout(() => window.LogsCharts.resizeAll(), 60);
    }
    if (tabId === "tab-bridge") refreshAgsPreview();
  }

  async function loadProject(projectId) {
    const cn = document.getElementById("cnMethodSelect").value || "liao_whitman";
    const data = await api(`/api/projects/${projectId}?cn_method=${encodeURIComponent(cn)}&dark_svg=${state.darkColSvg}`);
    state.projectId = data.project.id;
    state.bundle = data;
    const bhs = data.project.boreholes || [];
    if (!state.activeBhId || !bhs.some((b) => b.id === state.activeBhId)) {
      state.activeBhId = bhs.length ? bhs[0].id : null;
    }
    renderAll();
  }

  async function boot() {
    window.LogsMap.init((lat, lon) => {
      document.getElementById("mapCoordBadge").textContent = `Cursor: ${lat.toFixed(5)}°, ${lon.toFixed(5)}°`;
    });
    wireEvents();
    try {
      const h = await api("/api/health");
      state.cadStatus = h.cad_converter || null;
      const noteEl = document.getElementById("cadEngineNote");
      if (noteEl && state.cadStatus) {
        noteEl.textContent = state.cadStatus.available
          ? `Motor activo: ${state.cadStatus.engine} (conversión .DWG disponible)`
          : state.cadStatus.note || "Usa .DXF o puente AutoLISP (.LSP) en AutoCAD/Civil 3D.";
      }
    } catch {}
    const list = await api("/api/projects");
    if (list.projects && list.projects.length) {
      await loadProject(list.projects[0].id);
    }
  }

  function renderAll() {
    const b = state.bundle;
    if (!b) return;
    const p = b.project;
    const bhs = p.boreholes || [];
    const totalDepth = bhs.reduce((acc, x) => acc + Number(x.depth_total_m || 0), 0);

    document.getElementById("topProjectName").textContent = p.name;
    document.getElementById("topProjectStats").textContent = `${bhs.length} sondeos · ${totalDepth.toFixed(1)} m`;
    document.getElementById("sbCrs").textContent = p.crs;
    document.getElementById("sbCounts").textContent = `${bhs.length} sondeos · ${totalDepth.toFixed(1)} m perforados`;

    document.getElementById("projName").value = p.name || "";
    document.getElementById("projClient").value = p.client || "";
    document.getElementById("projLocation").value = p.location || "";
    document.getElementById("projCrs").value = p.crs || "EPSG:9377";
    document.getElementById("projResponsible").value = p.responsible || "";
    document.getElementById("projCompany").value = p.company_name || "";

    const issues = b.validation_issues || [];
    document.getElementById("sbValidation").textContent = issues.length ? `${issues.length} alertas de auditoría` : "Datos auditados sin errores";
    document.getElementById("validationBox").innerHTML = issues.length
      ? issues.map((x) => `<div class="issue-item issue-${x.level}"><strong>${x.borehole}:</strong> ${x.msg}</div>`).join("")
      : `<div class="issue-item issue-ok">Sin solapes, profundidades invertidas ni inconsistencias RQD/TCR.</div>`;

    window.LogsMap.renderCampaign(bhs, b.analyses, (bhId) => {
      state.activeBhId = bhId;
      populateSelectors();
      populateEditorForm();
      switchTab("tab-editor");
    });

    const tbody = document.querySelector("#boreholesSummaryTable tbody");
    tbody.innerHTML = bhs.map((bh) => {
      const an = b.analyses[String(bh.id)] || {};
      return `<tr>
        <td><strong>${bh.name}</strong></td>
        <td class="num">${Number(bh.depth_total_m).toFixed(1)}</td>
        <td class="num">${Number(bh.elevation_m).toFixed(2)}</td>
        <td class="num">${bh.easting != null ? Number(bh.easting).toFixed(2) : "-"}</td>
        <td class="num">${bh.northing != null ? Number(bh.northing).toFixed(2) : "-"}</td>
        <td class="num">${an.water_table_m != null ? an.water_table_m.toFixed(2) : "Seco"}</td>
        <td class="num">${an.n60_mean ?? "-"}</td>
        <td class="num">${an.rqd_mean != null ? an.rqd_mean + "%" : "-"}</td>
        <td>${an.nsr10_profile || "-"}</td>
        <td>
          <button type="button" class="btn btn-xs" data-edit-bh="${bh.id}">Editar</button>
        </td>
      </tr>`;
    }).join("");
    tbody.querySelectorAll("[data-edit-bh]").forEach((btn) => {
      btn.onclick = () => {
        state.activeBhId = Number(btn.dataset.editBh);
        populateSelectors();
        populateEditorForm();
        switchTab("tab-editor");
      };
    });

    populateSelectors();
    populateEditorForm();
    renderEngineView();
    document.getElementById("svgSectionStage").innerHTML = b.section_svg || "";
    document.getElementById("secContourStatus").textContent =
      `Curvas topográficas cargadas: ${b.contour_segments_count || 0} segmentos DXF | Longitud de sección: ${b.section?.length_m ?? 0} m`;
  }

  function populateSelectors() {
    const bhs = state.bundle?.project?.boreholes || [];
    const opts = bhs.map((b) => `<option value="${b.id}">${b.name} (${b.depth_total_m} m)</option>`).join("");
    const selEd = document.getElementById("editorBoreholeSelect");
    const selEn = document.getElementById("engineBoreholeSelect");
    selEd.innerHTML = opts;
    selEn.innerHTML = opts;
    if (state.activeBhId) {
      selEd.value = String(state.activeBhId);
      selEn.value = String(state.activeBhId);
    }
  }

  function addStratumRow(row = { depth_from_m: 0, depth_to_m: 1, uscs: "CL", description: "" }) {
    const tr = document.createElement("tr");
    const opts = LITH_CODES.map((c) => `<option value="${c}" ${row.uscs === c ? "selected" : ""}>${c}</option>`).join("");
    tr.innerHTML = `
      <td><input type="number" step="0.05" class="st-from" value="${row.depth_from_m ?? 0}" /></td>
      <td><input type="number" step="0.05" class="st-to" value="${row.depth_to_m ?? 1}" /></td>
      <td><select class="st-uscs">${opts}</select></td>
      <td><input type="text" class="st-desc" value="${(row.description || "").replace(/"/g, "&quot;")}" /></td>
      <td><button type="button" class="btn btn-xs btn-danger btn-del-row">×</button></td>
    `;
    tr.querySelector(".btn-del-row").onclick = () => tr.remove();
    document.querySelector("#strataEditTable tbody").appendChild(tr);
  }

  function addSptRow(row = { depth_m: 1.5, n1: 3, n2: 4, n3: 5 }) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><input type="number" step="0.1" class="sp-z" value="${row.depth_m ?? 1.5}" style="width:58px;" /></td>
      <td><input type="text" class="sp-n1" value="${row.n1 ?? ""}" style="width:44px;" /></td>
      <td><input type="text" class="sp-n2" value="${row.n2 ?? ""}" style="width:44px;" /></td>
      <td><input type="text" class="sp-n3" value="${row.n3 ?? ""}" style="width:44px;" /></td>
      <td><input type="number" step="1" class="sp-tcr" value="${row.tcr_pct ?? ""}" style="width:54px;" /></td>
      <td><input type="number" step="1" class="sp-rqd" value="${row.rqd_pct ?? ""}" style="width:54px;" /></td>
      <td><input type="number" step="1" class="sp-qu" value="${row.qu_kpa ?? ""}" style="width:62px;" /></td>
      <td><input type="number" step="0.1" class="sp-w" value="${row.moisture_pct ?? ""}" style="width:54px;" /></td>
      <td><button type="button" class="btn btn-xs btn-danger btn-del-row">×</button></td>
    `;
    tr.querySelector(".btn-del-row").onclick = () => tr.remove();
    document.querySelector("#sptEditTable tbody").appendChild(tr);
  }

  function renderPhotoThumbs() {
    const grid = document.getElementById("bhPhotosGrid");
    grid.innerHTML = state.photosDraft.length
      ? state.photosDraft.map((p, idx) => `
          <div class="photo-card">
            <img src="${p.data_uri}" alt="${p.title}" />
            <div style="margin-top:4px;font-size:11px;"><strong>${p.title}</strong></div>
            <div style="display:flex;justify-content:space-between;align-items:center;margin-top:2px;">
              <span style="font-size:10.5px;color:var(--text-muted);">Prof: ${p.depth_m ?? 0} m</span>
              <button type="button" class="btn btn-xs btn-danger" data-del-photo="${idx}">Quitar</button>
            </div>
          </div>`).join("")
      : `<div style="font-size:11.5px;color:var(--text-muted);">Sin fotografías adjuntas en este sondeo.</div>`;
    grid.querySelectorAll("[data-del-photo]").forEach((btn) => {
      btn.onclick = () => {
        state.photosDraft.splice(Number(btn.dataset.delPhoto), 1);
        renderPhotoThumbs();
      };
    });
  }

  function populateEditorForm() {
    const bhs = state.bundle?.project?.boreholes || [];
    const bh = bhs.find((x) => x.id === state.activeBhId);
    if (!bh) return;
    document.getElementById("bhName").value = bh.name || "";
    document.getElementById("bhElev").value = bh.elevation_m ?? 2560;
    document.getElementById("bhDepth").value = bh.depth_total_m ?? 15;
    document.getElementById("bhLat").value = bh.lat ?? "";
    document.getElementById("bhLon").value = bh.lon ?? "";
    const wl = (bh.water_levels || [])[0];
    document.getElementById("bhWater").value = wl && wl.depth_m != null ? wl.depth_m : "";
    document.getElementById("bhDiam").value = bh.diameter_mm ?? 100;
    document.getElementById("bhEff").value = bh.hammer_efficiency_pct ?? 60;
    document.getElementById("bhMethod").value = bh.drilling_method || "";
    document.getElementById("bhObs").value = bh.observations || "";

    document.querySelector("#strataEditTable tbody").innerHTML = "";
    (bh.strata || []).forEach(addStratumRow);
    document.querySelector("#sptEditTable tbody").innerHTML = "";
    (bh.spt_tests || []).forEach(addSptRow);
    state.photosDraft = [...(bh.photos || [])];
    renderPhotoThumbs();

    document.getElementById("svgColStage").innerHTML = state.bundle.borehole_svgs[String(bh.id)] || "";
  }

  async function saveCurrentBorehole() {
    if (!state.projectId) return;
    const strata = Array.from(document.querySelectorAll("#strataEditTable tbody tr")).map((tr) => ({
      depth_from_m: Number(tr.querySelector(".st-from").value || 0),
      depth_to_m: Number(tr.querySelector(".st-to").value || 0),
      uscs: tr.querySelector(".st-uscs").value,
      description: tr.querySelector(".st-desc").value,
    }));
    const spt_tests = Array.from(document.querySelectorAll("#sptEditTable tbody tr")).map((tr) => {
      const tcr = tr.querySelector(".sp-tcr").value;
      const rqd = tr.querySelector(".sp-rqd").value;
      const qu = tr.querySelector(".sp-qu").value;
      const w = tr.querySelector(".sp-w").value;
      return {
        depth_m: Number(tr.querySelector(".sp-z").value || 0),
        n1: tr.querySelector(".sp-n1").value || null,
        n2: tr.querySelector(".sp-n2").value || null,
        n3: tr.querySelector(".sp-n3").value || null,
        tcr_pct: tcr !== "" ? Number(tcr) : null,
        rqd_pct: rqd !== "" ? Number(rqd) : null,
        qu_kpa: qu !== "" ? Number(qu) : null,
        moisture_pct: w !== "" ? Number(w) : null,
      };
    });
    const wlRaw = document.getElementById("bhWater").value;
    const latRaw = document.getElementById("bhLat").value;
    const lonRaw = document.getElementById("bhLon").value;
    const payload = {
      id: state.activeBhId,
      name: document.getElementById("bhName").value || "P-01",
      elevation_m: Number(document.getElementById("bhElev").value || 2560),
      depth_total_m: Number(document.getElementById("bhDepth").value || 15),
      lat: latRaw !== "" ? Number(latRaw) : null,
      lon: lonRaw !== "" ? Number(lonRaw) : null,
      diameter_mm: Number(document.getElementById("bhDiam").value || 100),
      hammer_efficiency_pct: Number(document.getElementById("bhEff").value || 60),
      drilling_method: document.getElementById("bhMethod").value,
      observations: document.getElementById("bhObs").value,
      water_levels: wlRaw !== "" ? [{ depth_m: Number(wlRaw), note: "Nivel freático registrado" }] : [],
      strata,
      spt_tests,
      photos: state.photosDraft,
    };
    const cn = document.getElementById("cnMethodSelect").value || "liao_whitman";
    const data = await api(`/api/projects/${state.projectId}/boreholes?cn_method=${encodeURIComponent(cn)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    state.bundle = data;
    state.activeBhId = data.saved_borehole_id || state.activeBhId;
    renderAll();
    toast("Sondeo guardado y columna recalculada.", "success");
  }

  function renderEngineView() {
    if (!state.bundle) return;
    const bhId = document.getElementById("engineBoreholeSelect").value || state.activeBhId;
    const an = state.bundle.analyses[String(bhId)];
    if (!an) return;

    document.getElementById("engineKpiGrid").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Sondeo Evaluado</div><div class="kpi-val">${an.borehole_name}</div><div class="kpi-sub">Eficiencia Em=${an.hammer_efficiency_pct}% · Método ${an.cn_method}</div></div>
      <div class="kpi-card"><div class="kpi-label">N60 Promedio / Máximo</div><div class="kpi-val">${an.n60_mean ?? "-"} / ${an.n60_max ?? "-"}</div><div class="kpi-sub">Golpes corregidos por energía</div></div>
      <div class="kpi-card"><div class="kpi-label">RQD Promedio (ASTM D6032)</div><div class="kpi-val">${an.rqd_mean != null ? an.rqd_mean + "%" : "N/A"}</div><div class="kpi-sub">Nivel freático: ${an.water_table_m != null ? an.water_table_m + " m" : "No detectado"}</div></div>
      <div class="kpi-card"><div class="kpi-label">Perfil Sísmico NSR-10 A.2.4</div><div class="kpi-val">${an.nsr10_profile}</div><div class="kpi-sub">N_bar=${an.nsr10_n_bar ?? "-"} · q_adm mín=${an.q_adm_shallow_kpa ?? "-"} kPa · Lic.: ${an.liquefaction_summary || "Baja"}</div></div>
    `;

    const tbody = document.querySelector("#engineAuditTable tbody");
    tbody.innerHTML = (an.tests || []).map((t) => `<tr>
      <td class="num">${t.depth_m.toFixed(2)}</td>
      <td><strong>${t.uscs}</strong></td>
      <td class="num">${t.n1 ?? "-"}/${t.n2 ?? "-"}/${t.n3 ?? "-"}</td>
      <td class="num"><strong>${t.n_display}</strong></td>
      <td class="num">${t.sigma_v_kpa.toFixed(1)}</td>
      <td class="num">${t.u_kpa.toFixed(1)}</td>
      <td class="num">${t.sigma_eff_kpa.toFixed(1)}</td>
      <td class="num">${t.ce.toFixed(2)}</td>
      <td class="num">${t.cr.toFixed(2)}</td>
      <td class="num">${t.cn.toFixed(2)}</td>
      <td class="num"><strong>${t.n60 ?? "-"}</strong></td>
      <td class="num"><strong>${t.n1_60 ?? "-"}</strong></td>
      <td class="num">${t.rqd_pct != null ? t.rqd_pct.toFixed(0) + "%" : "-"}</td>
      <td class="num">${t.phi_est_deg ?? "-"}</td>
      <td class="num">${t.cu_est_kpa ?? "-"}</td>
      <td class="num">${t.es_est_mpa ?? "-"}</td>
      <td class="num"><strong>${t.q_adm_kpa ?? "-"}</strong></td>
      <td>${t.liq_risk || "No licuable"}</td>
    </tr>`).join("");

    window.LogsCharts.renderAnalysisCharts(an);
  }

  async function recalcSection() {
    if (!state.projectId) return;
    const payload = {
      buffer_m: Number(document.getElementById("secBufferM").value || 250),
      v_exag: Number(document.getElementById("secVExag").value || 2),
      correlate: document.getElementById("secCorrelateChk").checked,
      dark: document.getElementById("secDarkChk").checked,
    };
    const res = await api(`/api/projects/${state.projectId}/section`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    document.getElementById("svgSectionStage").innerHTML = res.section_svg || "";
    document.getElementById("secContourStatus").textContent =
      `Curvas DXF: ${res.contour_segments_count} segmentos | Longitud sección: ${res.section.length_m} m | Exageración 1H:${payload.v_exag}V`;
    toast("Sección geológica actualizada.", "success");
  }

  async function refreshAgsPreview() {
    if (!state.projectId) return;
    const res = await fetch(`/api/projects/${state.projectId}/export/ags`);
    document.getElementById("agsLivePreview").value = await res.text();
  }

  async function downloadExport(fmt) {
    if (!state.projectId) return;
    if (fmt === "dwg") {
      try {
        const st = state.cadStatus || (await api("/api/cad/status"));
        state.cadStatus = st;
        if (!st.available) {
          toast(st.note || "Sin conversor .DWG headless disponible; usa .DXF o AutoLISP (.LSP).", "error");
          return;
        }
      } catch (err) {
        toast(err.message, "error");
        return;
      }
    }
    const cn = encodeURIComponent(document.getElementById("cnMethodSelect").value || "liao_whitman");
    const vex = encodeURIComponent(document.getElementById("secVExag").value || "2");
    const extra = fmt === "svg_column" && state.activeBhId ? `&borehole_id=${state.activeBhId}` : "";
    window.location.href = `/api/projects/${state.projectId}/export/${fmt}?cn_method=${cn}&v_exag=${vex}${extra}`;
  }

  function wireEvents() {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.onclick = () => switchTab(btn.dataset.tab);
    });

    // Menú superior clásico
    document.querySelectorAll(".menu-trigger").forEach((trg) => {
      trg.onclick = (e) => {
        e.stopPropagation();
        const item = trg.closest(".menu-item");
        const wasOpen = item.classList.contains("open");
        document.querySelectorAll(".menu-item.open").forEach((m) => m.classList.remove("open"));
        if (!wasOpen) item.classList.add("open");
      };
    });
    document.addEventListener("click", () => {
      document.querySelectorAll(".menu-item.open").forEach((m) => m.classList.remove("open"));
    });
    document.querySelectorAll(".menu-dropdown button").forEach((btn) => {
      btn.onclick = async () => {
        const act = btn.dataset.action;
        if (act === "go-tab") switchTab(btn.dataset.target);
        else if (act === "open-help") window.LogsHelp.open(btn.dataset.topic || "workflow");
        else if (act === "toggle-theme") document.getElementById("btnThemeToggle").click();
        else if (act === "export-dxf") downloadExport("dxf");
        else if (act === "export-lsp") downloadExport("lsp");
        else if (act === "export-dwg") downloadExport("dwg");
        else if (act === "export-pdf-logs") downloadExport("pdf_logs");
        else if (act === "export-glogs") downloadExport("glogs");
        else if (act === "download-template") window.location.href = "/api/templates/excel";
        else if (act === "new-borehole") document.getElementById("btnNewBorehole").click();
        else if (act === "recalc-section") { switchTab("tab-section"); await recalcSection(); }
        else if (act === "fit-map") document.getElementById("btnFitMap").click();
        else if (act === "load-bogota") {
          const r = await api("/api/projects/sample-bogota", { method: "POST" });
          await loadProject(r.id);
          toast("Campaña ejemplo Bogotá D.C. cargada.", "success");
        }
      };
    });

    document.getElementById("btnThemeToggle").onclick = () => {
      const dark = document.documentElement.getAttribute("data-theme") === "dark";
      if (dark) document.documentElement.removeAttribute("data-theme");
      else document.documentElement.setAttribute("data-theme", "dark");
      renderEngineView();
      setTimeout(() => window.LogsCharts.resizeAll(), 60);
    };

    document.getElementById("btnTopHelp").onclick = () => window.LogsHelp.open("workflow");
    document.getElementById("btnCloseHelp").onclick = () => window.LogsHelp.close();
    document.addEventListener("keydown", (e) => {
      if (e.key === "F1") { e.preventDefault(); window.LogsHelp.open("workflow"); }
      if (e.key === "Escape") window.LogsHelp.close();
    });

    document.getElementById("btnTopDxf").onclick = () => downloadExport("dxf");
    document.getElementById("btnSecExportDxf").onclick = () => downloadExport("dxf");
    document.getElementById("btnSecExportLsp").onclick = () => downloadExport("lsp");
    document.getElementById("btnSecExportDwg").onclick = () => downloadExport("dwg");
    document.getElementById("btnTopPdfLogs").onclick = () => downloadExport("pdf_logs");
    document.getElementById("btnGoBridge").onclick = () => switchTab("tab-bridge");
    document.getElementById("btnFitMap").onclick = () => {
      const pts = (state.bundle?.project?.boreholes || []).filter((b) => b.lat != null && b.lon != null).map((b) => [b.lat, b.lon]);
      window.LogsMap.fitBounds(pts);
    };

    document.getElementById("btnSaveProjectMeta").onclick = async () => {
      if (!state.projectId) return;
      const meta = {
        name: document.getElementById("projName").value,
        client: document.getElementById("projClient").value,
        location: document.getElementById("projLocation").value,
        crs: document.getElementById("projCrs").value,
        responsible: document.getElementById("projResponsible").value,
        company_name: document.getElementById("projCompany").value,
        contour_dxf_text: state.bundle.project.contour_dxf_text || "",
      };
      state.bundle = await api(`/api/projects/${state.projectId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(meta),
      });
      renderAll();
      toast("Campaña actualizada y coordenadas reproyectadas.", "success");
    };

    const createBlankBorehole = async () => {
      if (!state.projectId) return;
      const nextNum = (state.bundle?.project?.boreholes?.length || 0) + 1;
      const first = (state.bundle?.project?.boreholes || [])[0];
      const res = await api(`/api/projects/${state.projectId}/boreholes`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: `P-${String(nextNum).padStart(2, "0")}`,
          lat: first?.lat ? first.lat + 0.0006 : 4.69,
          lon: first?.lon ? first.lon + 0.0006 : -74.082,
          elevation_m: 2560,
          depth_total_m: 15,
          strata: [{ depth_from_m: 0, depth_to_m: 15, uscs: "CL", description: "Estrato inicial" }],
          spt_tests: [{ depth_m: 1.5, n1: 3, n2: 4, n3: 5 }],
        }),
      });
      state.bundle = res;
      state.activeBhId = res.saved_borehole_id;
      renderAll();
      switchTab("tab-editor");
      toast("Nuevo sondeo agregado.");
    };
    document.getElementById("btnNewBorehole").onclick = createBlankBorehole;
    document.getElementById("btnAddBoreholeCard").onclick = createBlankBorehole;

    document.getElementById("editorBoreholeSelect").onchange = (e) => {
      state.activeBhId = Number(e.target.value);
      populateEditorForm();
    };
    document.getElementById("engineBoreholeSelect").onchange = renderEngineView;
    document.getElementById("cnMethodSelect").onchange = () => loadProject(state.projectId);
    document.getElementById("btnSaveBorehole").onclick = saveCurrentBorehole;
    document.getElementById("btnDeleteBorehole").onclick = async () => {
      if (!state.projectId || !state.activeBhId) return;
      state.bundle = await api(`/api/projects/${state.projectId}/boreholes/${state.activeBhId}`, { method: "DELETE" });
      state.activeBhId = state.bundle.project.boreholes[0]?.id || null;
      renderAll();
      toast("Sondeo eliminado.");
    };

    document.getElementById("btnAddStratum").onclick = () => addStratumRow();
    document.getElementById("btnAddSpt").onclick = () => addSptRow();
    document.getElementById("btnToggleColTheme").onclick = async () => {
      state.darkColSvg = !state.darkColSvg;
      await loadProject(state.projectId);
    };
    document.getElementById("btnDownloadColSvg").onclick = () => downloadExport("svg_column");
    document.getElementById("btnRecalcSection").onclick = recalcSection;
    document.getElementById("btnSecDownloadSvg").onclick = () => downloadExport("svg_section");

    document.getElementById("photoUploadInput").onchange = (e) => {
      const f = e.target.files[0];
      if (!f) return;
      const reader = new FileReader();
      reader.onload = () => {
        state.photosDraft.push({ title: f.name.replace(/\.[^.]+$/, ""), depth_m: 0.0, data_uri: reader.result });
        renderPhotoThumbs();
      };
      reader.readAsDataURL(f);
    };

    document.getElementById("importExcelInput").onchange = async (e) => {
      const f = e.target.files[0];
      if (!f) return;
      const fd = new FormData();
      fd.append("file", f);
      const res = await api("/api/import/excel", { method: "POST", body: fd });
      await loadProject(res.id);
      switchTab("tab-gis");
      toast("Excel importado correctamente.", "success");
    };

    document.getElementById("importAgsInput").onchange = async (e) => {
      const f = e.target.files[0];
      if (!f) return;
      const fd = new FormData();
      fd.append("file", f);
      const res = await api("/api/import/ags", { method: "POST", body: fd });
      await loadProject(res.id);
      switchTab("tab-gis");
      toast("Archivo AGS 4.1 importado correctamente.", "success");
    };

    document.getElementById("importContoursInput").onchange = async (e) => {
      const f = e.target.files[0];
      if (!f || !state.projectId) return;
      const fd = new FormData();
      fd.append("file", f);
      state.bundle = await api(`/api/projects/${state.projectId}/upload-contours`, { method: "POST", body: fd });
      renderAll();
      switchTab("tab-section");
      toast("Curvas de nivel DXF integradas a la sección.", "success");
    };

    document.querySelectorAll("[data-export-fmt]").forEach((btn) => {
      btn.onclick = () => downloadExport(btn.dataset.exportFmt);
    });
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
