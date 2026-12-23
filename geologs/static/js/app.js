(() => {
  const LITH_CODES = ["FILL", "CL", "CH", "ML", "MH", "SC", "SM", "SP", "GC", "GP", "PT", "SHALE", "SANDSTONE", "LIMESTONE", "IGNEOUS"];
  const SAMPLE_TYPES = ["SS", "SH", "B", "L", "BL", "N"];
  const INSITU_METHODS = [
    ["cptu", "Piezocono CPTu (ASTM D5778)"],
    ["veleta", "Veleta FVT (INV E-170-22)"],
    ["dcp", "Cono Dinámico DCP (INV E-172-22)"],
    ["permeabilidad", "Permeabilidad Lefranc / Lugeon"],
    ["presiometro", "Presiómetro PMT (ASTM D4719)"],
    ["carga_puntual", "Carga Puntual Is(50) (ASTM D5731)"],
  ];
  const PIPE_TYPES = [
    ["blank_pvc", "Tubería ciega PVC"],
    ["screen_slotted", "Filtro ranurado PVC"],
    ["piezo_tip", "Punta piezómetro Casagrande"],
    ["steel_casing", "Revestimiento acero"],
    ["none", "Sin tubería"],
  ];
  const BACKFILL_TYPES = [
    ["cement_grout", "Lechada de cemento"],
    ["bentonite_seal", "Sello de bentonita"],
    ["silica_sand", "Empaque arena sílice"],
    ["gravel_pack", "Empaque de grava"],
    ["native_backfill", "Material propio"],
  ];

  const state = {
    projectId: null,
    bundle: null,
    activeBhId: null,
    darkColSvg: false,
    photosDraft: [],
    cadStatus: null,
    reportConfig: {},
    orderCatalog: {},
    activeOrderId: null,
    orderItemsDraft: [],
    previewPage: 1,
    previewPages: 1,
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
    if (tabId === "tab-orders") renderOrderPanel();
    if (tabId === "tab-exports") {
      populateReportConfigForm();
      refreshTemplatePreview();
    }
  }

  function switchSubtab(barId, attrName, targetId) {
    const bar = document.getElementById(barId);
    if (!bar) return;
    bar.querySelectorAll(".subtab-btn").forEach((b) => b.classList.toggle("active", b.dataset[attrName] === targetId));
    const container = bar.parentElement;
    if (!container) return;
    container.querySelectorAll(":scope > .subtab-pane").forEach((p) => p.classList.toggle("active", p.id === targetId));
  }

  async function loadProject(projectId) {
    const cn = document.getElementById("cnMethodSelect").value || "liao_whitman";
    const data = await api(`/api/projects/${projectId}?cn_method=${encodeURIComponent(cn)}&dark_svg=${state.darkColSvg}`);
    state.projectId = data.project.id;
    state.bundle = data;
    state.reportConfig = { ...(data.project.report_config || {}) };
    const bhs = data.project.boreholes || [];
    if (!state.activeBhId || !bhs.some((b) => b.id === state.activeBhId)) {
      state.activeBhId = bhs.length ? bhs[0].id : null;
    }
    const orders = data.project.lab_orders || [];
    if (!state.activeOrderId || !orders.some((o) => o.id === state.activeOrderId)) {
      state.activeOrderId = orders.length ? orders[0].id : null;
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
      state.orderCatalog = h.lab_order_catalog || {};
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
    populateReportConfigForm();
    renderOrderPanel();
    document.getElementById("svgSectionStage").innerHTML = b.section_svg || "";
    document.getElementById("secContourStatus").textContent =
      `Curvas topográficas cargadas: ${b.contour_segments_count || 0} segmentos DXF | Longitud de sección: ${b.section?.length_m ?? 0} m`;
  }

  function populateSelectors() {
    const bhs = state.bundle?.project?.boreholes || [];
    const opts = bhs.map((b) => `<option value="${b.id}">${b.name} (${b.depth_total_m} m)</option>`).join("");
    const selEd = document.getElementById("editorBoreholeSelect");
    const selEn = document.getElementById("engineBoreholeSelect");
    const selPr = document.getElementById("previewBoreholeSelect");
    selEd.innerHTML = opts;
    selEn.innerHTML = opts;
    if (selPr) selPr.innerHTML = opts;
    if (state.activeBhId) {
      selEd.value = String(state.activeBhId);
      selEn.value = String(state.activeBhId);
      if (selPr) selPr.value = String(state.activeBhId);
    }
  }

  // ---- PLANTILLAS, LOGOS Y FIRMAS (v1.3.0) ----

  function _renderImgPreview(elId, b64, emptyLabel) {
    const el = document.getElementById(elId);
    if (!el) return;
    if (b64) {
      el.innerHTML = `<img src="${b64}" alt="Vista previa" />`;
      el.classList.remove("upload-placeholder");
    } else {
      el.textContent = emptyLabel;
      el.classList.add("upload-placeholder");
    }
  }

  function populateReportConfigForm() {
    const c = state.reportConfig || {};
    const activeTpl = c.template_style || "gint_tabloid";
    document.querySelectorAll("#templateCards .tpl-card").forEach((card) => {
      card.classList.toggle("active", card.dataset.tpl === activeTpl);
    });
    const setVal = (id, v) => { const el = document.getElementById(id); if (el) el.value = v ?? ""; };
    setVal("rcProjectCode", c.project_code || "GEO-2026-001");
    setVal("rcContractRef", c.contract_ref || "");
    setVal("rcRevision", c.revision || "Rev. 0");
    setVal("rcCompanySub", c.company_subtitle || "");
    setVal("rcCompanyContact", c.company_contact || "");
    setVal("rcMetersPerPage", c.meters_per_page ?? 10);
    setVal("rcOperator", c.operator_name || "");
    setVal("rcInspector", c.inspector_name || "");
    setVal("rcGeologist", c.geologist_name || "");
    setVal("rcDigitizer", c.digitizer_name || "");
    setVal("rcReviewer", c.reviewer_name || "");
    setVal("rcApprover", c.approver_name || "");
    setVal("rcRig", c.rig_equipment || "");
    setVal("rcCasing", c.casing_type || "HW / NW");
    setVal("rcGps", c.gps_instrument || "GNSS RTK");
    setVal("rcDateStart", c.date_start || "");
    setVal("rcDateEnd", c.date_end || "");
    setVal("rcAbscissa", c.abscissa || "");
    setVal("rcDept", c.department || "");
    setVal("rcMuni", c.municipality || "");
    const am = c.water_level_am || "";
    const pm = c.water_level_pm || "";
    setVal("rcWaterAmPm", am || pm ? `${am} / ${pm}` : "");
    const setChk = (id, v) => { const el = document.getElementById(id); if (el) el.checked = v !== false; };
    setChk("rcShowElev", c.show_elevation_col);
    setChk("rcShowPhotos", c.show_photos_col);
    setChk("rcShowWell", c.show_well_col);
    setChk("rcShowInsitu", c.show_insitu_table);

    _renderImgPreview("prevLogoCompany", c.logo_company_b64, "Sin logo cargado");
    _renderImgPreview("prevLogoClient", c.logo_client_b64, "Opcional");
    _renderImgPreview("prevSigOperator", c.sig_operator_b64, "Opcional");
    _renderImgPreview("prevSigReviewer", c.sig_reviewer_b64, "Opcional");
    _renderImgPreview("prevSigApprover", c.sig_approver_b64, "Opcional");
  }

  function readReportConfigForm() {
    const activeCard = document.querySelector("#templateCards .tpl-card.active");
    const waterRaw = (document.getElementById("rcWaterAmPm")?.value || "").split("/");
    return {
      ...state.reportConfig,
      template_style: activeCard ? activeCard.dataset.tpl : "gint_tabloid",
      project_code: document.getElementById("rcProjectCode")?.value || "",
      contract_ref: document.getElementById("rcContractRef")?.value || "",
      revision: document.getElementById("rcRevision")?.value || "Rev. 0",
      company_subtitle: document.getElementById("rcCompanySub")?.value || "",
      company_contact: document.getElementById("rcCompanyContact")?.value || "",
      meters_per_page: Number(document.getElementById("rcMetersPerPage")?.value || 10),
      operator_name: document.getElementById("rcOperator")?.value || "",
      inspector_name: document.getElementById("rcInspector")?.value || "",
      geologist_name: document.getElementById("rcGeologist")?.value || "",
      digitizer_name: document.getElementById("rcDigitizer")?.value || "",
      reviewer_name: document.getElementById("rcReviewer")?.value || "",
      approver_name: document.getElementById("rcApprover")?.value || "",
      rig_equipment: document.getElementById("rcRig")?.value || "",
      casing_type: document.getElementById("rcCasing")?.value || "HW / NW",
      gps_instrument: document.getElementById("rcGps")?.value || "GNSS RTK",
      date_start: document.getElementById("rcDateStart")?.value || "",
      date_end: document.getElementById("rcDateEnd")?.value || "",
      abscissa: document.getElementById("rcAbscissa")?.value || "",
      department: document.getElementById("rcDept")?.value || "",
      municipality: document.getElementById("rcMuni")?.value || "",
      water_level_am: (waterRaw[0] || "").trim(),
      water_level_pm: (waterRaw[1] || "").trim(),
      show_elevation_col: document.getElementById("rcShowElev")?.checked ?? true,
      show_photos_col: document.getElementById("rcShowPhotos")?.checked ?? true,
      show_well_col: document.getElementById("rcShowWell")?.checked ?? true,
      show_insitu_table: document.getElementById("rcShowInsitu")?.checked ?? true,
    };
  }

  async function refreshTemplatePreview() {
    if (!state.projectId) return;
    const bhSel = document.getElementById("previewBoreholeSelect");
    const bhId = bhSel && bhSel.value ? Number(bhSel.value) : state.activeBhId;
    const mode = document.getElementById("previewModeSelect")?.value || "svg";
    const tpl = state.reportConfig?.template_style || "gint_tabloid";
    const cn = encodeURIComponent(document.getElementById("cnMethodSelect")?.value || "liao_whitman");
    const svgHost = document.getElementById("templatePreviewSvgHost");
    const pdfFrame = document.getElementById("templatePreviewPdfFrame");
    const badge = document.getElementById("previewPageBadge");
    if (!svgHost || !pdfFrame) return;

    if (mode === "pdf") {
      svgHost.style.display = "none";
      pdfFrame.style.display = "block";
      const bhQ = bhId ? `&borehole_id=${bhId}` : "";
      pdfFrame.src = `/api/projects/${state.projectId}/export/pdf_logs?template=${encodeURIComponent(tpl)}${bhQ}&cn_method=${cn}&inline=1&_ts=${Date.now()}`;
      if (badge) badge.textContent = "PDF Real";
      return;
    }

    pdfFrame.style.display = "none";
    svgHost.style.display = "block";
    try {
      const bhQ = bhId ? `&borehole_id=${bhId}` : "";
      const res = await api(`/api/projects/${state.projectId}/preview/template-svg?template=${encodeURIComponent(tpl)}${bhQ}&page=${state.previewPage}&cn_method=${cn}`);
      state.previewPage = res.page || 1;
      state.previewPages = res.pages || 1;
      svgHost.innerHTML = res.svg || "";
      if (badge) badge.textContent = `Hoja ${state.previewPage} / ${state.previewPages}`;
    } catch (err) {
      svgHost.innerHTML = `<div style="padding:18px;color:var(--danger);">No se pudo generar la vista previa: ${err.message}</div>`;
    }
  }

  async function saveReportConfig(silent = false) {
    if (!state.projectId) return;
    const cfg = readReportConfigForm();
    const res = await api(`/api/projects/${state.projectId}/report-config`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cfg),
    });
    state.reportConfig = res.report_config;
    if (state.bundle?.project) state.bundle.project.report_config = res.report_config;
    populateReportConfigForm();
    refreshTemplatePreview();
    if (!silent) toast("Plantilla, logos y firmas guardados.", "success");
  }

  // ---- ÓRDENES DE ENSAYO DE LABORATORIO ----

  function _getActiveOrder() {
    const orders = state.bundle?.project?.lab_orders || [];
    return orders.find((o) => o.id === state.activeOrderId) || orders[0] || null;
  }

  function renderOrderPanel() {
    const orders = state.bundle?.project?.lab_orders || [];
    const sel = document.getElementById("orderSelect");
    if (!sel) return;
    sel.innerHTML = orders.length
      ? orders.map((o) => `<option value="${o.id}">${o.order_number} (${o.order_type})</option>`).join("")
      : `<option value="">Sin órdenes guardadas</option>`;
    const ord = _getActiveOrder();
    if (ord) {
      state.activeOrderId = ord.id;
      sel.value = String(ord.id);
      document.getElementById("ordNumber").value = ord.order_number || "OE-2026-001";
      document.getElementById("ordType").value = ord.order_type || "suelos";
      document.getElementById("ordDate").value = ord.order_date || new Date().toISOString().slice(0, 10);
      document.getElementById("ordRequester").value = ord.requester || "";
      document.getElementById("ordLabName").value = ord.lab_name || "";
      document.getElementById("ordContract").value = ord.contract_ref || "";
      document.getElementById("ordAssignedTo").value = ord.assigned_to || "";
      document.getElementById("ordDateAssigned").value = ord.date_assigned || "";
      document.getElementById("ordDateDelivery").value = ord.date_delivery || "";
      document.getElementById("ordNotes").value = ord.notes || "";
      state.orderItemsDraft = (ord.items || []).map((it) => ({ ...it, tests: { ...(it.tests || {}) } }));
    } else {
      state.activeOrderId = null;
      document.getElementById("ordNumber").value = "OE-2026-001";
      document.getElementById("ordDate").value = new Date().toISOString().slice(0, 10);
      document.getElementById("ordRequester").value = state.bundle?.project?.responsible || "";
      document.getElementById("ordLabName").value = "Laboratorio de Suelos y Materiales ISO/IEC 17025";
      document.getElementById("ordContract").value = state.reportConfig?.contract_ref || "";
      if (!state.orderItemsDraft.length) state.orderItemsDraft = [];
    }
    renderOrderMatrixTable();
  }

  function renderOrderMatrixTable() {
    const otype = document.getElementById("ordType")?.value || "suelos";
    const cols = state.orderCatalog[otype] || state.orderCatalog.suelos || [];
    const thead = document.querySelector("#orderMatrixTable thead");
    const tbody = document.querySelector("#orderMatrixTable tbody");
    const tfoot = document.querySelector("#orderMatrixTable tfoot");
    if (!thead || !tbody || !tfoot) return;

    thead.innerHTML = `<tr>
      <th style="min-width:74px;">Sondeo</th>
      <th style="min-width:68px;">Muestra</th>
      <th style="min-width:60px;">Tipo</th>
      <th style="min-width:64px;">De (m)</th>
      <th style="min-width:64px;">A (m)</th>
      <th style="min-width:58px;">SUCS</th>
      ${cols.map((c) => `<th title="${c.name} (${c.std} / ${c.astm})">${c.short}<br><span style="font-weight:400;font-size:9.5px;color:var(--text-muted);">${c.std}</span></th>`).join("")}
      <th style="width:32px;"></th>
    </tr>`;

    tbody.innerHTML = state.orderItemsDraft.map((item, rIdx) => {
      const tpOpts = SAMPLE_TYPES.map((t) => `<option value="${t}" ${item.sample_type === t ? "selected" : ""}>${t}</option>`).join("");
      return `<tr data-row="${rIdx}">
        <td><input type="text" class="om-bh" value="${item.borehole || ""}" style="width:68px;" /></td>
        <td><input type="text" class="om-smp" value="${item.sample_code || ""}" style="width:62px;" /></td>
        <td><select class="om-tp" style="width:54px;">${tpOpts}</select></td>
        <td><input type="number" step="0.05" class="om-z0" value="${item.depth_from_m ?? 0}" style="width:58px;" /></td>
        <td><input type="number" step="0.05" class="om-z1" value="${item.depth_to_m ?? 1.5}" style="width:58px;" /></td>
        <td><input type="text" class="om-uscs" value="${item.uscs || ""}" style="width:52px;" /></td>
        ${cols.map((c) => `<td><input type="checkbox" class="om-chk" data-key="${c.key}" ${item.tests?.[c.key] ? "checked" : ""} /></td>`).join("")}
        <td><button type="button" class="btn btn-xs btn-danger om-del">×</button></td>
      </tr>`;
    }).join("");

    tbody.querySelectorAll("tr").forEach((tr) => {
      const idx = Number(tr.dataset.row);
      tr.querySelector(".om-bh").onchange = (e) => { state.orderItemsDraft[idx].borehole = e.target.value; };
      tr.querySelector(".om-smp").onchange = (e) => { state.orderItemsDraft[idx].sample_code = e.target.value; };
      tr.querySelector(".om-tp").onchange = (e) => { state.orderItemsDraft[idx].sample_type = e.target.value; };
      tr.querySelector(".om-z0").onchange = (e) => { state.orderItemsDraft[idx].depth_from_m = Number(e.target.value || 0); };
      tr.querySelector(".om-z1").onchange = (e) => { state.orderItemsDraft[idx].depth_to_m = Number(e.target.value || 0); };
      tr.querySelector(".om-uscs").onchange = (e) => { state.orderItemsDraft[idx].uscs = e.target.value; };
      tr.querySelectorAll(".om-chk").forEach((chk) => {
        chk.onchange = () => {
          state.orderItemsDraft[idx].tests = state.orderItemsDraft[idx].tests || {};
          state.orderItemsDraft[idx].tests[chk.dataset.key] = chk.checked;
          updateOrderTotals();
        };
      });
      tr.querySelector(".om-del").onclick = () => {
        state.orderItemsDraft.splice(idx, 1);
        renderOrderMatrixTable();
      };
    });

    updateOrderTotals();
  }

  function updateOrderTotals() {
    const otype = document.getElementById("ordType")?.value || "suelos";
    const cols = state.orderCatalog[otype] || state.orderCatalog.suelos || [];
    const tfoot = document.querySelector("#orderMatrixTable tfoot");
    if (!tfoot) return;
    let grand = 0;
    const sums = cols.map((c) => {
      const cnt = state.orderItemsDraft.reduce((acc, it) => acc + (it.tests?.[c.key] ? 1 : 0), 0);
      grand += cnt;
      return cnt;
    });
    tfoot.innerHTML = `<tr class="order-totals-row">
      <td colspan="6" style="text-align:right;">TOTAL ENSAYOS (${grand}):</td>
      ${sums.map((n) => `<td>${n}</td>`).join("")}
      <td></td>
    </tr>`;
    const badge = document.getElementById("orderSummaryBadge");
    if (badge) badge.textContent = `${state.orderItemsDraft.length} muestras · ${grand} ensayos`;
  }

  async function saveCurrentOrder(silent = false) {
    if (!state.projectId) return null;
    const payload = {
      id: state.activeOrderId,
      order_number: document.getElementById("ordNumber").value || "OE-2026-001",
      order_type: document.getElementById("ordType").value || "suelos",
      order_date: document.getElementById("ordDate").value || "",
      requester: document.getElementById("ordRequester").value || "",
      lab_name: document.getElementById("ordLabName").value || "",
      contract_ref: document.getElementById("ordContract").value || "",
      assigned_to: document.getElementById("ordAssignedTo").value || "",
      date_assigned: document.getElementById("ordDateAssigned").value || "",
      date_delivery: document.getElementById("ordDateDelivery").value || "",
      notes: document.getElementById("ordNotes").value || "",
      items: state.orderItemsDraft,
    };
    const res = await api(`/api/projects/${state.projectId}/lab-orders`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    state.activeOrderId = res.id;
    if (state.bundle?.project) state.bundle.project.lab_orders = res.lab_orders;
    renderOrderPanel();
    if (!silent) toast(`Orden ${payload.order_number} guardada.`, "success");
    return res.id;
  }

  async function exportCurrentOrder(fmt) {
    const oid = await saveCurrentOrder(true);
    if (!oid) return;
    window.location.href = `/api/projects/${state.projectId}/lab-orders/${oid}/export/${fmt}`;
  }

  // ---- EDITOR DE SONDEOS ----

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

  function addInsituRow(row = { depth_m: 3.0, method: "veleta", value1: 30, value2: 10, value3: 0.85, notes: "" }, interpreted = null) {
    const tr = document.createElement("tr");
    const mOpts = INSITU_METHODS.map(([k, lbl]) => `<option value="${k}" ${row.method === k ? "selected" : ""}>${lbl}</option>`).join("");
    const badgeHtml = interpreted
      ? `<span class="insitu-badge">${interpreted.derived_summary}</span> <span style="font-size:10.5px;color:var(--text-muted);">${interpreted.classification}</span>`
      : `<span style="font-size:10.5px;color:var(--text-muted);">Guarda (Ctrl+S) para calcular índice</span>`;
    tr.innerHTML = `
      <td><input type="number" step="0.1" class="is-z" value="${row.depth_m ?? 3.0}" style="width:56px;" /></td>
      <td><select class="is-m">${mOpts}</select></td>
      <td><input type="number" step="any" class="is-v1" value="${row.value1 ?? ""}" style="width:64px;" /></td>
      <td><input type="number" step="any" class="is-v2" value="${row.value2 ?? ""}" style="width:64px;" /></td>
      <td><input type="number" step="any" class="is-v3" value="${row.value3 ?? ""}" style="width:56px;" /></td>
      <td>
        <div style="margin-bottom:2px;">${badgeHtml}</div>
        <input type="text" class="is-notes" value="${(row.notes || "").replace(/"/g, "&quot;")}" placeholder="Observaciones de campo..." />
      </td>
      <td><button type="button" class="btn btn-xs btn-danger btn-del-row">×</button></td>
    `;
    tr.querySelector(".btn-del-row").onclick = () => tr.remove();
    document.querySelector("#insituEditTable tbody").appendChild(tr);
  }

  function addWellRow(row = { depth_from_m: 0.0, depth_to_m: 2.0, pipe_type: "blank_pvc", backfill_type: "cement_grout", diameter_mm: 50.8, note: "" }) {
    const tr = document.createElement("tr");
    const pOpts = PIPE_TYPES.map(([k, lbl]) => `<option value="${k}" ${row.pipe_type === k ? "selected" : ""}>${lbl}</option>`).join("");
    const bOpts = BACKFILL_TYPES.map(([k, lbl]) => `<option value="${k}" ${row.backfill_type === k ? "selected" : ""}>${lbl}</option>`).join("");
    tr.innerHTML = `
      <td><input type="number" step="0.1" class="wl-from" value="${row.depth_from_m ?? 0}" style="width:58px;" /></td>
      <td><input type="number" step="0.1" class="wl-to" value="${row.depth_to_m ?? 2}" style="width:58px;" /></td>
      <td><select class="wl-pipe">${pOpts}</select></td>
      <td><select class="wl-bf">${bOpts}</select></td>
      <td><input type="number" step="0.1" class="wl-diam" value="${row.diameter_mm ?? 50.8}" style="width:58px;" /></td>
      <td><input type="text" class="wl-note" value="${(row.note || "").replace(/"/g, "&quot;")}" /></td>
      <td><button type="button" class="btn btn-xs btn-danger btn-del-row">×</button></td>
    `;
    tr.querySelector(".btn-del-row").onclick = () => tr.remove();
    document.querySelector("#wellEditTable tbody").appendChild(tr);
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
    const isTbody = document.querySelector("#insituEditTable tbody");
    if (isTbody) {
      isTbody.innerHTML = "";
      const anInsitu = (state.bundle?.analyses?.[String(bh.id)]?.insitu_tests) || [];
      (bh.insitu_tests || []).forEach((r, idx) => addInsituRow(r, anInsitu[idx] || null));
    }
    const wlTbody = document.querySelector("#wellEditTable tbody");
    if (wlTbody) {
      wlTbody.innerHTML = "";
      (bh.well_construction || []).forEach(addWellRow);
    }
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
    const insitu_tests = Array.from(document.querySelectorAll("#insituEditTable tbody tr")).map((tr) => {
      const v1 = tr.querySelector(".is-v1").value;
      const v2 = tr.querySelector(".is-v2").value;
      const v3 = tr.querySelector(".is-v3").value;
      return {
        depth_m: Number(tr.querySelector(".is-z").value || 0),
        method: tr.querySelector(".is-m").value,
        value1: v1 !== "" ? Number(v1) : null,
        value2: v2 !== "" ? Number(v2) : null,
        value3: v3 !== "" ? Number(v3) : null,
        notes: tr.querySelector(".is-notes").value || "",
      };
    });
    const well_construction = Array.from(document.querySelectorAll("#wellEditTable tbody tr")).map((tr) => ({
      depth_from_m: Number(tr.querySelector(".wl-from").value || 0),
      depth_to_m: Number(tr.querySelector(".wl-to").value || 0),
      pipe_type: tr.querySelector(".wl-pipe").value,
      backfill_type: tr.querySelector(".wl-bf").value,
      diameter_mm: Number(tr.querySelector(".wl-diam").value || 50.8),
      note: tr.querySelector(".wl-note").value || "",
    }));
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
      insitu_tests,
      well_construction,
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

  async function downloadExport(fmt, singleBh = false) {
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
    const tpl = encodeURIComponent(state.reportConfig?.template_style || "gint_tabloid");
    const bhParam = (singleBh || fmt === "svg_column") && state.activeBhId ? `&borehole_id=${state.activeBhId}` : "";
    window.location.href = `/api/projects/${state.projectId}/export/${fmt}?cn_method=${cn}&v_exag=${vex}&template=${tpl}${bhParam}`;
  }

  function _wireImageUploader(inputId, cfgKey) {
    const inp = document.getElementById(inputId);
    if (!inp) return;
    inp.onchange = (e) => {
      const f = e.target.files[0];
      if (!f) return;
      const reader = new FileReader();
      reader.onload = async () => {
        state.reportConfig[cfgKey] = reader.result;
        populateReportConfigForm();
        await saveReportConfig(true);
        toast("Imagen cargada en la plantilla.", "success");
      };
      reader.readAsDataURL(f);
    };
  }

  function wireEvents() {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.onclick = () => switchTab(btn.dataset.tab);
    });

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
        else if (act === "go-editor-sub") {
          switchTab("tab-editor");
          switchSubtab("editorSubtabs", "edSub", btn.dataset.sub);
        } else if (act === "open-preview") {
          switchTab("tab-exports");
          refreshTemplatePreview();
        } else if (act === "open-preview-pdf") {
          switchTab("tab-exports");
          const mSel = document.getElementById("previewModeSelect");
          if (mSel) mSel.value = "pdf";
          refreshTemplatePreview();
        } else if (act === "save-context") await saveActiveContext();
        else if (act === "recalc-all") { await loadProject(state.projectId); toast("Campaña y análisis recalculados.", "success"); }
        else if (act === "open-help") window.LogsHelp.open(btn.dataset.topic || "workflow");
        else if (act === "toggle-theme") document.getElementById("btnThemeToggle").click();
        else if (act === "toggle-col-theme") document.getElementById("btnToggleColTheme").click();
        else if (act === "export-dxf") downloadExport("dxf");
        else if (act === "export-lsp") downloadExport("lsp");
        else if (act === "export-dwg") downloadExport("dwg");
        else if (act === "export-pdf-logs") downloadExport("pdf_logs");
        else if (act === "export-xlsx") downloadExport("xlsx");
        else if (act === "export-map-pdf") downloadExport("pdf_map_section");
        else if (act === "export-photos-pdf") downloadExport("pdf_photos");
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

    async function saveActiveContext() {
      const activeTab = document.querySelector(".tab-panel.active")?.id;
      if (activeTab === "tab-editor") await saveCurrentBorehole();
      else if (activeTab === "tab-orders") await saveCurrentOrder(false);
      else if (activeTab === "tab-exports") await saveReportConfig(false);
      else document.getElementById("btnSaveProjectMeta").click();
    }

    // Sub-tabs en Tab 2 (Editor estilo gINT) y Tab 7 (Diseño de Hoja)
    document.querySelectorAll("#editorSubtabs .subtab-btn").forEach((b) => {
      b.onclick = () => switchSubtab("editorSubtabs", "edSub", b.dataset.edSub);
    });
    document.querySelectorAll("#reportSubtabs .subtab-btn").forEach((b) => {
      b.onclick = () => switchSubtab("reportSubtabs", "rcSub", b.dataset.rcSub);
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
    const TAB_ORDER = ["tab-gis", "tab-editor", "tab-engine", "tab-section", "tab-bridge", "tab-orders", "tab-exports"];
    document.addEventListener("keydown", (e) => {
      if (e.key === "F1") { e.preventDefault(); window.LogsHelp.open("workflow"); }
      else if (e.key === "Escape") {
        window.LogsHelp.close();
        document.querySelectorAll(".menu-item.open").forEach((m) => m.classList.remove("open"));
      } else if (e.key === "F5") {
        e.preventDefault();
        const activeTab = document.querySelector(".tab-panel.active")?.id;
        if (activeTab === "tab-section") recalcSection();
        else if (activeTab === "tab-exports") refreshTemplatePreview();
        else loadProject(state.projectId).then(() => toast("Cálculos recalculados.", "success"));
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        saveActiveContext();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "n") {
        e.preventDefault();
        document.getElementById("btnNewBorehole").click();
      } else if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === "p") {
        e.preventDefault();
        switchTab("tab-exports");
        const mSel = document.getElementById("previewModeSelect");
        if (mSel) mSel.value = "pdf";
        refreshTemplatePreview();
      } else if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "p") {
        e.preventDefault();
        downloadExport("pdf_logs");
      } else if (e.altKey && e.key >= "1" && e.key <= "7") {
        e.preventDefault();
        const tid = TAB_ORDER[Number(e.key) - 1];
        if (tid) switchTab(tid);
      }
    });

    const btnGoPreview = document.getElementById("btnGoPreview");
    if (btnGoPreview) btnGoPreview.onclick = () => { switchTab("tab-exports"); refreshTemplatePreview(); };
    const btnPreviewFromEditor = document.getElementById("btnPreviewFromEditor");
    if (btnPreviewFromEditor) btnPreviewFromEditor.onclick = () => {
      const selPr = document.getElementById("previewBoreholeSelect");
      if (selPr && state.activeBhId) selPr.value = String(state.activeBhId);
      switchTab("tab-exports");
      refreshTemplatePreview();
    };

    document.getElementById("btnTopDxf").onclick = () => downloadExport("dxf");
    document.getElementById("btnSecExportDxf").onclick = () => downloadExport("dxf");
    document.getElementById("btnSecExportLsp").onclick = () => downloadExport("lsp");
    document.getElementById("btnSecExportDwg").onclick = () => downloadExport("dwg");
    document.getElementById("btnTopPdfLogs").onclick = () => downloadExport("pdf_logs");
    const btnGoOrders = document.getElementById("btnGoOrders");
    if (btnGoOrders) btnGoOrders.onclick = () => switchTab("tab-orders");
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
        report_config: state.reportConfig,
      };
      state.bundle = await api(`/api/projects/${state.projectId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(meta),
      });
      renderAll();
      toast("Campaña actualizada y coordenadas reproyectadas.", "success");
    };

    // Plantillas, Vista Previa gINT, Logos y Firmas
    document.querySelectorAll("#templateCards .tpl-card").forEach((card) => {
      card.onclick = async () => {
        document.querySelectorAll("#templateCards .tpl-card").forEach((c) => c.classList.remove("active"));
        card.classList.add("active");
        state.reportConfig.template_style = card.dataset.tpl;
        state.previewPage = 1;
        await saveReportConfig(true);
      };
    });
    ["rcShowElev", "rcShowPhotos", "rcShowWell", "rcShowInsitu", "rcMetersPerPage"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.onchange = async () => { state.previewPage = 1; await saveReportConfig(true); };
    });
    const selPrBh = document.getElementById("previewBoreholeSelect");
    if (selPrBh) selPrBh.onchange = () => { state.previewPage = 1; refreshTemplatePreview(); };
    const selPrMode = document.getElementById("previewModeSelect");
    if (selPrMode) selPrMode.onchange = () => refreshTemplatePreview();
    const btnRefPr = document.getElementById("btnRefreshPreview");
    if (btnRefPr) btnRefPr.onclick = async () => { await saveReportConfig(true); };
    const btnPrevP = document.getElementById("btnPrevPage");
    if (btnPrevP) btnPrevP.onclick = () => { if (state.previewPage > 1) { state.previewPage--; refreshTemplatePreview(); } };
    const btnNextP = document.getElementById("btnNextPage");
    if (btnNextP) btnNextP.onclick = () => { if (state.previewPage < state.previewPages) { state.previewPage++; refreshTemplatePreview(); } };
    const btnPrPdf = document.getElementById("btnPreviewDownloadPdf");
    if (btnPrPdf) btnPrPdf.onclick = async () => {
      await saveReportConfig(true);
      const selBh = document.getElementById("previewBoreholeSelect");
      if (selBh && selBh.value) state.activeBhId = Number(selBh.value);
      downloadExport("pdf_logs", true);
    };
    document.getElementById("btnSaveReportConfig").onclick = () => saveReportConfig(false);
    document.getElementById("btnExportTplPdf").onclick = async () => { await saveReportConfig(true); downloadExport("pdf_logs"); };
    document.getElementById("btnExportTplXlsx").onclick = async () => { await saveReportConfig(true); downloadExport("xlsx"); };
    document.getElementById("btnExportActiveBhPdf").onclick = async () => { await saveReportConfig(true); downloadExport("pdf_logs", true); };
    document.getElementById("btnExportActiveBhXlsx").onclick = async () => { await saveReportConfig(true); downloadExport("xlsx", true); };

    _wireImageUploader("upLogoCompany", "logo_company_b64");
    _wireImageUploader("upLogoClient", "logo_client_b64");
    _wireImageUploader("upSigOperator", "sig_operator_b64");
    _wireImageUploader("upSigReviewer", "sig_reviewer_b64");
    _wireImageUploader("upSigApprover", "sig_approver_b64");
    document.querySelectorAll("[data-clear-img]").forEach((btn) => {
      btn.onclick = async () => {
        state.reportConfig[btn.dataset.clearImg] = "";
        populateReportConfigForm();
        await saveReportConfig(true);
      };
    });

    // Órdenes de Ensayo
    document.getElementById("orderSelect").onchange = (e) => {
      state.activeOrderId = e.target.value ? Number(e.target.value) : null;
      renderOrderPanel();
    };
    document.getElementById("ordType").onchange = () => renderOrderMatrixTable();
    document.getElementById("btnNewOrder").onclick = () => {
      state.activeOrderId = null;
      const n = (state.bundle?.project?.lab_orders?.length || 0) + 1;
      document.getElementById("ordNumber").value = `OE-2026-${String(n).padStart(3, "0")}`;
      state.orderItemsDraft = [];
      renderOrderMatrixTable();
      toast("Nueva orden lista para diligenciar o auto-llenar desde sondeos.");
    };
    document.getElementById("btnAutoFillOrder").onclick = async () => {
      if (!state.projectId) return;
      const otype = document.getElementById("ordType").value || "suelos";
      const res = await api(`/api/projects/${state.projectId}/lab-orders/auto-fill?order_type=${encodeURIComponent(otype)}`, { method: "POST" });
      state.orderItemsDraft = res.items || [];
      renderOrderMatrixTable();
      toast(`${state.orderItemsDraft.length} muestras cargadas desde los sondeos del proyecto.`, "success");
    };
    document.getElementById("btnAddOrderRow").onclick = () => {
      state.orderItemsDraft.push({
        borehole: state.bundle?.project?.boreholes?.[0]?.name || "P-01",
        sample_code: `M-${String(state.orderItemsDraft.length + 1).padStart(2, "0")}`,
        sample_type: "SS",
        depth_from_m: 1.5,
        depth_to_m: 2.0,
        uscs: "CL",
        tests: { w_nat: true, gran_lav: true, atterberg: true },
      });
      renderOrderMatrixTable();
    };
    document.getElementById("btnSaveOrder").onclick = () => saveCurrentOrder(false);
    document.getElementById("btnDeleteOrder").onclick = async () => {
      if (!state.projectId || !state.activeOrderId) return;
      const res = await api(`/api/projects/${state.projectId}/lab-orders/${state.activeOrderId}`, { method: "DELETE" });
      state.bundle.project.lab_orders = res.lab_orders;
      state.activeOrderId = res.lab_orders[0]?.id || null;
      renderOrderPanel();
      toast("Orden eliminada.");
    };
    document.getElementById("btnExportOrderPdf").onclick = () => exportCurrentOrder("pdf");
    document.getElementById("btnExportOrderXlsx").onclick = () => exportCurrentOrder("xlsx");
    document.getElementById("btnExportOrderGeorder").onclick = () => exportCurrentOrder("georder");

    // Sondeos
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
    const btnAddIs = document.getElementById("btnAddInsitu");
    if (btnAddIs) btnAddIs.onclick = () => addInsituRow();
    const btnAddWl = document.getElementById("btnAddWellRow");
    if (btnAddWl) btnAddWl.onclick = () => addWellRow();
    const btnPrePz = document.getElementById("btnPresetPiezo");
    if (btnPrePz) btnPrePz.onclick = () => {
      const tb = document.querySelector("#wellEditTable tbody");
      if (!tb) return;
      tb.innerHTML = "";
      const zTot = Number(document.getElementById("bhDepth")?.value || 12);
      const zEnd = Math.min(zTot, 12.0);
      [
        { depth_from_m: 0.0, depth_to_m: 1.5, pipe_type: "blank_pvc", backfill_type: "cement_grout", diameter_mm: 50.8, note: "Sello sanitario en cemento + brocal" },
        { depth_from_m: 1.5, depth_to_m: 2.5, pipe_type: "blank_pvc", backfill_type: "bentonite_seal", diameter_mm: 50.8, note: "Sello superior de bentonita" },
        { depth_from_m: 2.5, depth_to_m: Math.max(3.5, zEnd - 3.0), pipe_type: "blank_pvc", backfill_type: "cement_grout", diameter_mm: 50.8, note: "Tubería ciega PVC 2\" Sch 40" },
        { depth_from_m: Math.max(3.5, zEnd - 3.0), depth_to_m: Math.max(4.5, zEnd - 2.0), pipe_type: "blank_pvc", backfill_type: "bentonite_seal", diameter_mm: 50.8, note: "Sello hidráulico sobre filtro" },
        { depth_from_m: Math.max(4.5, zEnd - 2.0), depth_to_m: zEnd, pipe_type: "screen_slotted", backfill_type: "silica_sand", diameter_mm: 50.8, note: "Filtro ranurado 0.5 mm + arena sílice #20/40" },
      ].forEach(addWellRow);
      toast("Plantilla de piezómetro Casagrande cargada. Guarda (Ctrl+S) para aplicar.", "success");
    };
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
