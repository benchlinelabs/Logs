window.LogsMap = (() => {
  let map = null;
  let markersLayer = null;
  let sectionLayer = null;

  function init(onCursorMove) {
    const osm = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap",
      maxZoom: 19,
    });
    const sat = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      { attribution: "&copy; Esri World Imagery", maxZoom: 19 }
    );
    const topo = L.tileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenTopoMap",
      maxZoom: 17,
    });

    map = L.map("logsMap", { center: [4.6895, -74.0825], zoom: 16, layers: [osm] });
    L.control.layers({ "Calle (OSM)": osm, "Satélite (ESRI)": sat, "Topográfico": topo }).addTo(map);
    L.control.scale({ metric: true, imperial: false }).addTo(map);

    markersLayer = L.layerGroup().addTo(map);
    sectionLayer = L.layerGroup().addTo(map);

    map.on("mousemove", (e) => {
      if (onCursorMove) onCursorMove(e.latlng.lat, e.latlng.lng);
    });
  }

  function renderCampaign(boreholes, analyses, onSelectBorehole) {
    if (!map || !markersLayer || !sectionLayer) return;
    markersLayer.clearLayers();
    sectionLayer.clearLayers();

    const pts = [];
    boreholes.forEach((b) => {
      if (b.lat == null || b.lon == null) return;
      pts.push([b.lat, b.lon]);
      const an = analyses[String(b.id)] || {};
      const marker = L.circleMarker([b.lat, b.lon], {
        radius: 8,
        color: "#0f172a",
        weight: 2,
        fillColor: "#0284c7",
        fillOpacity: 0.9,
      });
      marker.bindTooltip(`${b.name} (${b.depth_total_m} m)`, { permanent: true, direction: "top", offset: [0, -8] });
      marker.bindPopup(
        `<strong>${b.name}</strong><br/>Prof: ${b.depth_total_m} m · Cota: ${b.elevation_m} m<br/>` +
        `E: ${b.easting ?? "-"} m · N: ${b.northing ?? "-"} m<br/>` +
        `NF: ${an.water_table_m ?? "No hallado"} m · NSR-10: ${an.nsr10_profile ?? "-"}`
      );
      marker.on("click", () => {
        if (onSelectBorehole) onSelectBorehole(b.id);
      });
      markersLayer.addLayer(marker);
    });

    if (pts.length >= 2) {
      L.polyline(pts, { color: "#dc2626", weight: 2.2, dashArray: "6,4" }).addTo(sectionLayer);
      fitBounds(pts);
    } else if (pts.length === 1) {
      map.setView(pts[0], 16);
    }
  }

  function fitBounds(pts) {
    if (!map || !pts || !pts.length) return;
    map.fitBounds(L.latLngBounds(pts), { padding: [36, 36], maxZoom: 17 });
  }

  function invalidate() {
    if (map) setTimeout(() => map.invalidateSize(), 60);
  }

  return { init, renderCampaign, fitBounds, invalidate };
})();
