window.LogsCharts = (() => {
  const instances = {};

  function colors() {
    const dark = document.documentElement.getAttribute("data-theme") === "dark";
    return dark
      ? { text: "#e6eaf0", muted: "#9aa4b2", grid: "rgba(148,163,184,0.18)", axis: "#6d7787" }
      : { text: "#1c2128", muted: "#525b68", grid: "rgba(100,116,139,0.2)", axis: "#1e293b" };
  }

  function getChart(id) {
    const el = document.getElementById(id);
    if (!el) return null;
    if (instances[id]) instances[id].dispose();
    const chart = echarts.init(el);
    instances[id] = chart;
    return chart;
  }

  function renderAnalysisCharts(analysis) {
    if (!analysis || !analysis.tests) return;
    const c = colors();
    const tests = analysis.tests.filter((t) => t.n60 != null || t.sigma_eff_kpa != null);
    const maxD = Math.max(10, ...tests.map((t) => Number(t.depth_m) + 1.5));

    const chSpt = getChart("chartSptDepth");
    if (chSpt) {
      chSpt.setOption({
        tooltip: { trigger: "axis" },
        legend: { top: 4, textStyle: { color: c.text, fontSize: 11 } },
        grid: { left: 54, right: 20, top: 36, bottom: 38 },
        xAxis: {
          type: "value", name: "Golpes / pie", nameLocation: "middle", nameGap: 24,
          nameTextStyle: { color: c.text, fontWeight: 700, fontSize: 11 },
          axisLine: { lineStyle: { color: c.axis } }, axisLabel: { color: c.muted },
          splitLine: { lineStyle: { color: c.grid, type: "dashed" } }, min: 0,
        },
        yAxis: {
          type: "value", inverse: true, min: 0, max: Math.ceil(maxD),
          name: "Profundidad [m]", nameLocation: "middle", nameGap: 36,
          nameTextStyle: { color: c.text, fontWeight: 700, fontSize: 11 },
          axisLine: { lineStyle: { color: c.axis } }, axisLabel: { color: c.muted },
          splitLine: { lineStyle: { color: c.grid, type: "dashed" } },
        },
        series: [
          { name: "N campo", type: "line", symbol: "circle", symbolSize: 6, lineStyle: { type: "dashed", width: 1.5 }, data: tests.filter((t) => t.n_field != null).map((t) => [t.n_field, t.depth_m]), color: "#64748b" },
          { name: "N60", type: "line", symbol: "rect", symbolSize: 7, lineStyle: { width: 2.2 }, data: tests.filter((t) => t.n60 != null).map((t) => [t.n60, t.depth_m]), color: "#2563eb" },
          { name: "(N1)60", type: "line", symbol: "triangle", symbolSize: 7, lineStyle: { width: 2 }, data: tests.filter((t) => t.n1_60 != null).map((t) => [t.n1_60, t.depth_m]), color: "#0f766e" },
        ],
      });
    }

    const chStr = getChart("chartStressDepth");
    if (chStr) {
      chStr.setOption({
        tooltip: { trigger: "axis" },
        legend: { top: 4, textStyle: { color: c.text, fontSize: 11 } },
        grid: { left: 54, right: 24, top: 36, bottom: 38 },
        xAxis: {
          type: "value", name: "Esfuerzo vertical [kPa]", nameLocation: "middle", nameGap: 24,
          nameTextStyle: { color: c.text, fontWeight: 700, fontSize: 11 },
          axisLine: { lineStyle: { color: c.axis } }, axisLabel: { color: c.muted },
          splitLine: { lineStyle: { color: c.grid, type: "dashed" } }, min: 0,
        },
        yAxis: {
          type: "value", inverse: true, min: 0, max: Math.ceil(maxD),
          name: "Profundidad [m]", nameLocation: "middle", nameGap: 36,
          nameTextStyle: { color: c.text, fontWeight: 700, fontSize: 11 },
          axisLine: { lineStyle: { color: c.axis } }, axisLabel: { color: c.muted },
          splitLine: { lineStyle: { color: c.grid, type: "dashed" } },
        },
        series: [
          { name: "σv Total", type: "line", lineStyle: { width: 2 }, data: tests.map((t) => [t.sigma_v_kpa, t.depth_m]), color: "#d97706" },
          { name: "u Poros", type: "line", lineStyle: { width: 1.6, type: "dashed" }, data: tests.map((t) => [t.u_kpa, t.depth_m]), color: "#0284c7" },
          { name: "σ'v Efectivo", type: "line", lineStyle: { width: 2.3 }, data: tests.map((t) => [t.sigma_eff_kpa, t.depth_m]), color: "#15803d" },
        ],
      });
    }
  }

  function resizeAll() {
    Object.values(instances).forEach((ch) => {
      try { ch.resize(); } catch {}
    });
  }

  return { renderAnalysisCharts, resizeAll };
})();
