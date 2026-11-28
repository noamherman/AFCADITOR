/**
 * AFCADITOR — Interactive 2D Airport Map Canvas, Bulk Table Editor & AI Doctor Client.
 */

const state = {
  enums: {
    parkingNames: [],
    parkingTypes: [],
    parkingSuffixes: ["NONE", "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L"],
    pushbackTypes: ["NONE", "LEFT", "RIGHT", "BOTH"],
    comTypes: [],
  },
  scannedAirports: [],
  activeFilePath: null,
  airportData: null,

  // Pending edits keyed by index
  pendingEdits: {
    parkings: {}, // index -> edited fields
    runways: {},  // index -> edited fields
    comms: {},    // index -> edited fields
  },

  // Selection state
  selectedParkingIndices: new Set(),
  inspectedElement: null, // { kind: 'parking'|'runway', index: number }
  highlightedIssueIndices: new Set(),

  // 2D Map Camera State
  camera: {
    centerLat: 0,
    centerLon: 0,
    metersPerPixel: 5.0,
    isDragging: false,
    isBoxSelecting: false,
    boxSelectToggle: false,
    dragStartX: 0,
    dragStartY: 0,
    dragCurX: 0,
    dragCurY: 0,
    camStartLat: 0,
    camStartLon: 0,
  },
};

// ============================================================================
// Initialization & API Calls
// ============================================================================

document.addEventListener("DOMContentLoaded", async () => {
  setupEventListeners();
  setupCanvasInteraction();
  await loadInitialConfig();
});

function showToast(msg, type = "info") {
  const container = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = `toast toast-${type}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 4200);
}

async function loadInitialConfig() {
  try {
    // 1. Fetch persistent settings & check first run
    const settingsRes = await fetch("/api/settings");
    const settingsJson = await settingsRes.json();
    if (settingsJson.ok) {
      state.appSettings = settingsJson.settings || {};
      state.detectedFolders = settingsJson.detectedFolders || [];
      state.sampleFolder = settingsJson.sampleFolder || "";
    }

    // 2. Fetch config enums and folder lists
    const res = await fetch("/api/config");
    const json = await res.json();
    if (!json.ok) throw new Error(json.error || "Failed to load config");

    state.enums = json.enums;
    populateBulkSelects();

    const folderSel = document.getElementById("communityFolderSelect");
    folderSel.innerHTML = "";
    if (json.communityFolders && json.communityFolders.length > 0) {
      json.communityFolders.forEach((f) => {
        const opt = document.createElement("option");
        opt.value = f;
        opt.textContent = f;
        folderSel.appendChild(opt);
      });
      document.getElementById("customFolderInput").value = json.defaultFolder;
    }

    // 3. Check URL parameters for direct automation / screenshot / tab selection
    const urlParams = new URLSearchParams(window.location.search);
    const forceFirstRun = urlParams.get("firstRun") === "1";
    const directBgl = urlParams.get("bgl");
    const activeTab = urlParams.get("tab");
    const inspectPk = urlParams.get("inspectParking");

    if (forceFirstRun || (settingsJson.isFirstRun && !directBgl)) {
      showFirstRunModal(false);
    } else if (directBgl) {
      await loadAirportBgl(directBgl);
    } else if (json.defaultFolder) {
      await scanFolder(json.defaultFolder);
      if (state.scannedAirports && state.scannedAirports.length > 0) {
        // Automatically select the first airport (KJFK) for immediate view
        await loadAirportBgl(state.scannedAirports[0].filePath);
      }
    } else {
      document.getElementById("airportList").innerHTML =
        `<div class="empty-state">No MSFS Community folder configured. Click "Settings &amp; Terms" above to select your scenery folder.</div>`;
    }

    if (activeTab) {
      const tabBtn = document.querySelector(`.dock-tab[data-tab="${activeTab}"]`);
      if (tabBtn) tabBtn.click();
    }

    if (inspectPk !== null && inspectPk !== undefined && inspectPk !== "") {
      const pIdx = parseInt(inspectPk, 10);
      if (!isNaN(pIdx)) selectParkingStand(pIdx);
    }
  } catch (err) {
    showToast("Error loading config: " + err.message, "error");
  }
}

function showFirstRunModal(isSettingsMode = false) {
  const modal = document.getElementById("firstRunModal");
  const closeBtn = document.getElementById("btnModalClose");
  const banner = document.getElementById("detectionStatusBanner");
  const statusText = document.getElementById("detectionStatusText");
  const folderInput = document.getElementById("modalCommunityFolderInput");
  const chk = document.getElementById("chkAcceptTerms");
  const submitBtn = document.getElementById("btnAcceptFirstRun");

  modal.classList.remove("hidden");
  modal.style.display = "flex";

  // Always keep close button available so user can dismiss anytime
  closeBtn.classList.remove("hidden");
  closeBtn.style.display = "block";

  if (isSettingsMode) {
    submitBtn.textContent = "Save Settings & Rescan";
  } else {
    submitBtn.textContent = "Accept Terms & Launch AFCADITOR";
  }

  if (state.appSettings && state.appSettings.disclaimerAccepted) {
    chk.checked = true;
  }

  const detected = state.detectedFolders && state.detectedFolders.length > 0 ? state.detectedFolders[0] : "";
  const currentSaved = state.appSettings ? state.appSettings.communityFolder : "";
  const prefill = currentSaved || detected || state.sampleFolder || "";
  folderInput.value = prefill;

  if (detected && !detected.toLowerCase().includes("sample_airports")) {
    banner.className = "detection-status-banner detected";
    statusText.textContent = "✓ Auto-detected MSFS Community folder: " + detected;
  } else if (state.sampleFolder && prefill === state.sampleFolder) {
    banner.className = "detection-status-banner detected";
    statusText.textContent = "✓ Demo Mode active: Using bundled sample scenery folder";
  } else {
    banner.className = "detection-status-banner not-detected";
    statusText.textContent = "⚠️ Community folder not automatically found. Please locate it or browse below:";
  }

  updateFirstRunButtonState();
}

function hideFirstRunModal() {
  const modal = document.getElementById("firstRunModal");
  modal.classList.add("hidden");
  modal.style.display = "none";
}

function updateFirstRunButtonState() {
  const chk = document.getElementById("chkAcceptTerms");
  const folderInput = document.getElementById("modalCommunityFolderInput");
  const submitBtn = document.getElementById("btnAcceptFirstRun");
  const statusMsg = document.getElementById("modalStatusMsg");

  const termsAccepted = chk.checked;
  const folderValid = folderInput.value.trim().length > 0;

  if (!termsAccepted && !folderValid) {
    statusMsg.textContent = "Please accept the terms and select your Community folder to continue.";
    submitBtn.disabled = true;
  } else if (!termsAccepted) {
    statusMsg.textContent = "You must check the box to accept the risks and personal use terms.";
    submitBtn.disabled = true;
  } else if (!folderValid) {
    statusMsg.textContent = "Please provide or browse for your MSFS Community folder path.";
    submitBtn.disabled = true;
  } else {
    statusMsg.textContent = "Ready! Click below to enter AFCADITOR.";
    submitBtn.disabled = false;
  }
}

function populateBulkSelects() {
  const typeSel = document.getElementById("bulkTypeSelect");
  typeSel.innerHTML = "";
  state.enums.parkingTypes.forEach((t) => {
    const opt = document.createElement("option");
    opt.value = t;
    opt.textContent = t;
    if (t === "GATE_MEDIUM") opt.selected = true;
    typeSel.appendChild(opt);
  });
}

async function scanFolder(folderPath) {
  const listEl = document.getElementById("airportList");
  listEl.innerHTML = `<div class="empty-state">Scanning ${folderPath} for modded Airport BGLs...</div>`;
  try {
    const res = await fetch(`/api/scan?folder=${encodeURIComponent(folderPath)}`);
    const json = await res.json();
    if (!json.ok) throw new Error(json.error || "Scan failed");

    state.scannedAirports = json.airports || [];
    renderAirportList();
    showToast(`Found ${state.scannedAirports.length} modded Airport BGLs.`, "success");

    if (state.scannedAirports.length > 0 && !state.activeFilePath) {
      await loadAirportBgl(state.scannedAirports[0].filePath);
    }
  } catch (err) {
    listEl.innerHTML = `<div class="empty-state text-danger">${err.message}</div>`;
    showToast(err.message, "error");
  }
}

function renderAirportList() {
  const listEl = document.getElementById("airportList");
  const filter = (document.getElementById("airportSearchInput").value || "").trim().toLowerCase();

  const filtered = state.scannedAirports.filter((ap) => {
    if (!filter) return true;
    return (
      (ap.icao && ap.icao.toLowerCase().includes(filter)) ||
      (ap.name && ap.name.toLowerCase().includes(filter)) ||
      (ap.packageName && ap.packageName.toLowerCase().includes(filter)) ||
      (ap.fileName && ap.fileName.toLowerCase().includes(filter))
    );
  });

  document.getElementById("scannedCountBadge").textContent = filtered.length;
  listEl.innerHTML = "";

  if (filtered.length === 0) {
    listEl.innerHTML = `<div class="empty-state">No matching Airport BGLs found.</div>`;
    return;
  }

  filtered.forEach((ap) => {
    const card = document.createElement("div");
    card.className = "airport-card" + (ap.filePath === state.activeFilePath ? " active" : "");
    const fmtTag = ap.isNative2024
      ? `<span class="pill-tag pill-2024">2024 0x0113</span>`
      : `<span class="pill-tag pill-2020">MSFS 0x0056</span>`;
    const bakTag = ap.hasBackup ? `<span class="pill-tag pill-bak">.BAK</span>` : "";

    card.innerHTML = `
      <div class="airport-card-top">
        <span class="airport-card-icao">${ap.icao || "????"}</span>
        <div style="display:flex;gap:4px;">${bakTag}${fmtTag}</div>
      </div>
      <div class="airport-card-name" title="${ap.name || ap.packageName}">${ap.name || ap.packageName}</div>
      <div class="airport-card-sub" title="${ap.filePath}">${ap.packageName} / ${ap.fileName}</div>
    `;
    card.addEventListener("click", () => loadAirportBgl(ap.filePath));
    listEl.appendChild(card);
  });
}

async function loadAirportBgl(filePath) {
  try {
    const res = await fetch(`/api/airport?path=${encodeURIComponent(filePath)}`);
    const json = await res.json();
    if (!json.ok) throw new Error(json.error || "Failed to parse BGL");

    state.activeFilePath = filePath;
    state.airportData = json.data;
    state.pendingEdits = { parkings: {}, runways: {}, comms: {} };
    state.selectedParkingIndices.clear();
    state.highlightedIssueIndices.clear();
    state.inspectedElement = null;

    renderAirportList();
    updateTopBar();
    updateUnsavedStatus();
    fitMapToAirport();
    renderParkingsTable();
    renderRunwaysTable();
    renderCommsTable();
    renderAiDoctor();
    renderPreservationSummary();
    renderInspector();

    // Auto-select first parking spot for immediate inspection
    if (state.airportData.parkings.length > 0) {
      inspectElement("parking", 0);
    }
  } catch (err) {
    showToast("Failed to load BGL: " + err.message, "error");
  }
}

// ============================================================================
// Topbar & Pending Edits Management
// ============================================================================

function updateTopBar() {
  if (!state.airportData) return;
  const ap = state.airportData.airport;
  document.getElementById("topIcao").textContent = ap.icao || "----";
  document.getElementById("topName").textContent = `${ap.name || "Unnamed Airport"} (${ap.altMeters}m MSL)`;
  document.getElementById("topFile").textContent = ap.filePath;

  const badgesEl = document.getElementById("topBadges");
  const fmtBadge = ap.isNative2024
    ? `<span class="pill-tag pill-2024">MSFS 2024 Native (0x0113)</span>`
    : `<span class="pill-tag pill-2020">MSFS Standard (0x0056)</span>`;
  const bakBadge = ap.hasBackup
    ? `<span class="pill-tag pill-bak">Backup Available (.afcaditor.bak)</span>`
    : "";
  badgesEl.innerHTML = `${fmtBadge}${bakBadge}`;

  document.getElementById("btnRestoreBackup").disabled = !ap.hasBackup;
  document.getElementById("badgeParkings").textContent = state.airportData.parkings.length;
  document.getElementById("badgeRunways").textContent = state.airportData.runways.length;
  document.getElementById("badgeComms").textContent = state.airportData.comms.length;
  document.getElementById("badgeDoctor").textContent = state.airportData.diagnostics.issueCount;
}

function getPendingEditCount() {
  return (
    Object.keys(state.pendingEdits.parkings).length +
    Object.keys(state.pendingEdits.runways).length +
    Object.keys(state.pendingEdits.comms).length
  );
}

function updateUnsavedStatus() {
  const cnt = getPendingEditCount();
  const badge = document.getElementById("unsavedBadge");
  const txt = document.getElementById("unsavedCountText");
  const btnSave = document.getElementById("btnSaveBgl");
  const btnDiscard = document.getElementById("btnDiscardEdits");

  if (cnt > 0) {
    badge.classList.remove("hidden");
    txt.textContent = `${cnt} pending edit${cnt === 1 ? "" : "s"}`;
    btnSave.disabled = false;
    btnDiscard.disabled = false;
  } else {
    badge.classList.add("hidden");
    btnSave.disabled = !state.airportData;
    btnDiscard.disabled = true;
  }
}

function getEffectiveParking(idx) {
  const base = state.airportData.parkings[idx];
  const edit = state.pendingEdits.parkings[idx];
  return edit ? { ...base, ...edit } : base;
}

function getEffectiveRunway(idx) {
  const base = state.airportData.runways[idx];
  const edit = state.pendingEdits.runways[idx];
  return edit ? { ...base, ...edit } : base;
}

function getEffectiveComm(idx) {
  const base = state.airportData.comms[idx];
  const edit = state.pendingEdits.comms[idx];
  return edit ? { ...base, ...edit } : base;
}

function recordParkingEdit(idx, changes) {
  const cur = state.pendingEdits.parkings[idx] || { index: idx };
  Object.assign(cur, changes);

  // Recompute display name if name, number, or suffix changed
  const eff = { ...state.airportData.parkings[idx], ...cur };
  cur.displayName = formatDisplayNameJS(eff.name, eff.number, eff.suffix);

  state.pendingEdits.parkings[idx] = cur;
  updateUnsavedStatus();
  drawAirportMap();
}

function recordRunwayEdit(idx, changes) {
  const cur = state.pendingEdits.runways[idx] || { index: idx };
  Object.assign(cur, changes);
  state.pendingEdits.runways[idx] = cur;
  updateUnsavedStatus();
  drawAirportMap();
}

function recordCommEdit(idx, changes) {
  const cur = state.pendingEdits.comms[idx] || { index: idx };
  Object.assign(cur, changes);
  state.pendingEdits.comms[idx] = cur;
  updateUnsavedStatus();
}

function formatDisplayNameJS(nameStr, number, suffixStr) {
  const map = {
    NONE: "Stand",
    PARKING: "Parking",
    N_PARKING: "N Parking",
    NE_PARKING: "NE Parking",
    E_PARKING: "E Parking",
    SE_PARKING: "SE Parking",
    S_PARKING: "S Parking",
    SW_PARKING: "SW Parking",
    W_PARKING: "W Parking",
    NW_PARKING: "NW Parking",
    GATE: "Gate",
    DOCK: "Dock",
  };
  let base = "";
  if (map[nameStr]) {
    base = `${map[nameStr]} ${number}`;
  } else if (nameStr && nameStr.startsWith("GATE_")) {
    base = `Gate ${nameStr.split("_")[1]}${number}`;
  } else {
    base = `${nameStr} ${number}`;
  }
  if (suffixStr && suffixStr !== "NONE") {
    base += suffixStr;
  }
  return base;
}

function describeWingspanFit(radiusMeters) {
  const span = radiusMeters * 2;
  if (radiusMeters >= 40) return `A380 / B748 (≤${span.toFixed(0)}m)`;
  if (radiusMeters >= 33) return `B777 / A350 / B787 (≤${span.toFixed(0)}m)`;
  if (radiusMeters >= 24) return `B767 / A330 / B757 (≤${span.toFixed(0)}m)`;
  if (radiusMeters >= 18) return `A320 / B737 / A220 (≤${span.toFixed(0)}m)`;
  if (radiusMeters >= 14) return `CRJ / E190 / ATR (≤${span.toFixed(0)}m)`;
  return `GA / Bizjet (≤${span.toFixed(0)}m)`;
}

// ============================================================================
// Save, Auto-Fix & Restore BGL Operations
// ============================================================================

async function saveBglChanges() {
  if (!state.activeFilePath) return;
  const payload = {
    filePath: state.activeFilePath,
    createBackup: true,
    edits: {
      parkings: Object.values(state.pendingEdits.parkings),
      runways: Object.values(state.pendingEdits.runways),
      comms: Object.values(state.pendingEdits.comms),
    },
  };

  const btn = document.getElementById("btnSaveBgl");
  btn.disabled = true;
  btn.textContent = "Patching BGL...";

  try {
    const res = await fetch("/api/airport/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const json = await res.json();
    if (!json.ok) throw new Error(json.error || "Save failed");

    state.airportData = json.data;
    state.pendingEdits = { parkings: {}, runways: {}, comms: {} };

    updateTopBar();
    updateUnsavedStatus();
    renderParkingsTable();
    renderRunwaysTable();
    renderCommsTable();
    renderAiDoctor();
    renderPreservationSummary();
    renderInspector();
    drawAirportMap();

    const pr = json.patchResult;
    const sign = pr.deltaBytes >= 0 ? `+${pr.deltaBytes}` : `${pr.deltaBytes}`;
    showToast(
      `Patched ${state.airportData.airport.fileName} (${sign} bytes, 3D scenery preserved). Backup saved!`,
      "success"
    );
  } catch (err) {
    showToast("Error patching BGL: " + err.message, "error");
  } finally {
    btn.textContent = "Patch & Save BGL";
    updateUnsavedStatus();
  }
}

async function applyAutoFixes(fixIds) {
  if (!state.activeFilePath || !fixIds.length) return;
  try {
    const res = await fetch("/api/airport/autofix", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        filePath: state.activeFilePath,
        fixIds,
      }),
    });
    const json = await res.json();
    if (!json.ok) throw new Error(json.error || "Auto-fix failed");

    state.airportData = json.data;
    state.pendingEdits = { parkings: {}, runways: {}, comms: {} };

    updateTopBar();
    updateUnsavedStatus();
    renderParkingsTable();
    renderRunwaysTable();
    renderCommsTable();
    renderAiDoctor();
    renderPreservationSummary();
    renderInspector();
    drawAirportMap();

    const summary = (json.appliedLog || []).join(" ");
    showToast(`AI Doctor Auto-Fix Complete! ${summary}`, "success");
  } catch (err) {
    showToast("Auto-fix error: " + err.message, "error");
  }
}

async function restoreBackupBgl() {
  if (!state.activeFilePath) return;
  if (!confirm("Restore original unmodified BGL from .afcaditor.bak?")) return;
  try {
    const res = await fetch("/api/airport/restore", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filePath: state.activeFilePath }),
    });
    const json = await res.json();
    if (!json.ok) throw new Error(json.error || "Restore failed");

    state.airportData = json.data;
    state.pendingEdits = { parkings: {}, runways: {}, comms: {} };
    updateTopBar();
    updateUnsavedStatus();
    renderParkingsTable();
    renderRunwaysTable();
    renderCommsTable();
    renderAiDoctor();
    renderPreservationSummary();
    renderInspector();
    drawAirportMap();
    showToast(json.message, "success");
  } catch (err) {
    showToast("Restore failed: " + err.message, "error");
  }
}

// ============================================================================
// 2D Interactive Airport Vector Canvas
// ============================================================================

function latLonToScreen(lat, lon, canvas) {
  const cam = state.camera;
  const cosLat = Math.cos((cam.centerLat * Math.PI) / 180.0);
  const dxMeters = (lon - cam.centerLon) * 111320.0 * cosLat;
  const dyMeters = (lat - cam.centerLat) * 110540.0;
  const x = canvas.width / 2 + dxMeters / cam.metersPerPixel;
  const y = canvas.height / 2 - dyMeters / cam.metersPerPixel;
  return [x, y];
}

function screenToLatLon(x, y, canvas) {
  const cam = state.camera;
  const cosLat = Math.cos((cam.centerLat * Math.PI) / 180.0);
  const dxMeters = (x - canvas.width / 2) * cam.metersPerPixel;
  const dyMeters = (canvas.height / 2 - y) * cam.metersPerPixel;
  const lon = cam.centerLon + dxMeters / (111320.0 * Math.max(0.01, cosLat));
  const lat = cam.centerLat + dyMeters / 110540.0;
  return [lat, lon];
}

function fitMapToAirport() {
  if (!state.airportData) return;
  const ap = state.airportData.airport;
  const canvas = document.getElementById("airportCanvas");
  const wrapper = document.getElementById("canvasWrapper");
  canvas.width = wrapper.clientWidth || 800;
  canvas.height = wrapper.clientHeight || 450;

  let minLat = ap.lat, maxLat = ap.lat;
  let minLon = ap.lon, maxLon = ap.lon;

  state.airportData.parkings.forEach((p) => {
    minLat = Math.min(minLat, p.lat);
    maxLat = Math.max(maxLat, p.lat);
    minLon = Math.min(minLon, p.lon);
    maxLon = Math.max(maxLon, p.lon);
  });
  state.airportData.taxiPoints.forEach((pt) => {
    minLat = Math.min(minLat, pt.lat);
    maxLat = Math.max(maxLat, pt.lat);
    minLon = Math.min(minLon, pt.lon);
    maxLon = Math.max(maxLon, pt.lon);
  });

  state.camera.centerLat = (minLat + maxLat) / 2.0;
  state.camera.centerLon = (minLon + maxLon) / 2.0;

  const cosLat = Math.cos((state.camera.centerLat * Math.PI) / 180.0);
  const spanY = Math.max(400, (maxLat - minLat) * 110540.0 * 1.25);
  const spanX = Math.max(400, (maxLon - minLon) * 111320.0 * cosLat * 1.25);

  state.camera.metersPerPixel = Math.max(
    spanX / Math.max(200, canvas.width),
    spanY / Math.max(200, canvas.height)
  );
  drawAirportMap();
}

function drawAirportMap() {
  const canvas = document.getElementById("airportCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  if (!state.airportData) return;

  const showAprons = document.getElementById("chkLayerAprons").checked;
  const showRunways = document.getElementById("chkLayerRunways").checked;
  const showTaxi = document.getElementById("chkLayerTaxi").checked;
  const showHoldShorts = document.getElementById("chkLayerHoldShorts").checked;
  const showParking = document.getElementById("chkLayerParking").checked;
  const showLabels = document.getElementById("chkLayerLabels").checked;
  const showAirlines = document.getElementById("chkLayerAirlines").checked;

  const mpp = state.camera.metersPerPixel;

  // 1. Draw Apron Polygons
  if (showAprons && state.airportData.aprons) {
    ctx.fillStyle = "rgba(30, 41, 59, 0.52)";
    ctx.strokeStyle = "rgba(51, 65, 85, 0.45)";
    ctx.lineWidth = 1;
    state.airportData.aprons.forEach((apron) => {
      const verts = apron.vertices;
      if (!verts || verts.length < 3) return;
      ctx.beginPath();
      for (let i = 0; i < verts.length; i++) {
        const [sx, sy] = latLonToScreen(verts[i][0], verts[i][1], canvas);
        if (i === 0) ctx.moveTo(sx, sy);
        else ctx.lineTo(sx, sy);
      }
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    });
  }

  // 2. Draw Runways
  if (showRunways && state.airportData.runways) {
    state.airportData.runways.forEach((_, idx) => {
      const rwy = getEffectiveRunway(idx);
      const [cx, cy] = latLonToScreen(rwy.lat, rwy.lon, canvas);
      const lenPx = rwy.lengthMeters / mpp;
      const widPx = Math.max(4, rwy.widthMeters / mpp);
      const rad = ((rwy.heading - 90) * Math.PI) / 180.0;

      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(rad);

      // Runway pavement
      ctx.fillStyle = "#1e293b";
      ctx.strokeStyle = "#64748b";
      ctx.lineWidth = 1.5;
      ctx.fillRect(-lenPx / 2, -widPx / 2, lenPx, widPx);
      ctx.strokeRect(-lenPx / 2, -widPx / 2, lenPx, widPx);

      // Centerline dashes
      ctx.strokeStyle = "rgba(248, 250, 252, 0.55)";
      ctx.setLineDash([8, 6]);
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(-lenPx / 2 + 12, 0);
      ctx.lineTo(lenPx / 2 - 12, 0);
      ctx.stroke();
      ctx.setLineDash([]);

      // Primary / Secondary labels & AI status colors
      ctx.font = "bold 11px 'JetBrains Mono', monospace";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";

      const priOk = rwy.primaryTakeoff || rwy.primaryLanding;
      ctx.fillStyle = priOk ? "#38bdf8" : "#ef4444";
      ctx.fillText(rwy.primaryLabel, -lenPx / 2 + 20, 0);

      const secOk = rwy.secondaryTakeoff || rwy.secondaryLanding;
      ctx.fillStyle = secOk ? "#38bdf8" : "#ef4444";
      ctx.fillText(rwy.secondaryLabel, lenPx / 2 - 20, 0);

      ctx.restore();
    });
  }

  // 3. Draw Taxiway Paths
  const pts = state.airportData.taxiPoints;
  const pks = state.airportData.parkings;
  if (showTaxi && state.airportData.taxiPaths) {
    state.airportData.taxiPaths.forEach((tp) => {
      if (tp.type === "PAINTEDLINE" || tp.type === "ROAD") return;
      const p1 = pts[tp.start];
      let p2 = null;
      if (tp.type === "PARKING") {
        p2 = pks[tp.end];
      } else {
        p2 = pts[tp.end];
      }
      if (!p1 || !p2) return;

      const [x1, y1] = latLonToScreen(p1.lat, p1.lon, canvas);
      const [x2, y2] = latLonToScreen(p2.lat, p2.lon, canvas);

      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);

      if (tp.type === "PARKING") {
        ctx.strokeStyle = "rgba(16, 185, 129, 0.65)";
        ctx.lineWidth = 1.6;
      } else if (tp.type === "RUNWAY") {
        ctx.strokeStyle = "rgba(56, 189, 248, 0.4)";
        ctx.lineWidth = 2.0;
      } else if (tp.type === "VEHICLE") {
        ctx.strokeStyle = "rgba(148, 163, 184, 0.25)";
        ctx.lineWidth = 1.0;
      } else if (tp.type === "CLOSED") {
        ctx.strokeStyle = "rgba(239, 68, 68, 0.55)";
        ctx.lineWidth = 1.5;
      } else {
        ctx.strokeStyle = "rgba(234, 179, 8, 0.52)";
        ctx.lineWidth = Math.max(1.2, Math.min(4.0, tp.widthMeters / (mpp * 4)));
      }
      ctx.stroke();
    });
  }

  // 4. Draw Hold-Short Nodes
  if (showHoldShorts && pts) {
    pts.forEach((pt) => {
      if (pt.typeId === 2 || pt.typeId === 4 || pt.typeId === 5 || pt.typeId === 6) {
        const [sx, sy] = latLonToScreen(pt.lat, pt.lon, canvas);
        ctx.beginPath();
        ctx.arc(sx, sy, Math.max(3.5, 5 / Math.sqrt(mpp)), 0, Math.PI * 2);
        ctx.fillStyle = "#ef4444";
        ctx.fill();
        ctx.strokeStyle = "#fca5a5";
        ctx.lineWidth = 1;
        ctx.stroke();
      }
    });
  }

  // 5. Draw Parking Spots (True Wingspan Radius Circles + Heading Nose Vector + Labels)
  if (showParking && pks) {
    pks.forEach((_, idx) => {
      const pk = getEffectiveParking(idx);
      if (pk.type === "VEHICLE" && mpp > 2.5) return;

      const [sx, sy] = latLonToScreen(pk.lat, pk.lon, canvas);
      if (sx < -60 || sx > canvas.width + 60 || sy < -60 || sy > canvas.height + 60) return;

      const radPx = Math.max(4, pk.radiusMeters / mpp);
      const isSelected = state.selectedParkingIndices.has(idx);
      const isInspected =
        state.inspectedElement &&
        state.inspectedElement.kind === "parking" &&
        state.inspectedElement.index === idx;
      const isEdited = Boolean(state.pendingEdits.parkings[idx]);
      const isIssue = state.highlightedIssueIndices.has(idx);

      let fillColor = "rgba(16, 185, 129, 0.22)";
      let strokeColor = "#10b981";
      if (pk.type === "GATE_HEAVY" || pk.type === "GATE_EXTRA" || pk.radiusMeters >= 34) {
        fillColor = "rgba(168, 85, 247, 0.24)";
        strokeColor = "#a855f7";
      } else if (pk.type === "GATE_MEDIUM" || (pk.type.startsWith("GATE_") && pk.radiusMeters >= 23)) {
        fillColor = "rgba(59, 130, 246, 0.24)";
        strokeColor = "#3b82f6";
      } else if (pk.type.startsWith("GATE_")) {
        fillColor = "rgba(6, 182, 212, 0.24)";
        strokeColor = "#06b6d4";
      } else if (pk.type.includes("CARGO")) {
        fillColor = "rgba(245, 158, 11, 0.24)";
        strokeColor = "#f59e0b";
      }

      if (isIssue) {
        strokeColor = "#f43f5e";
        fillColor = "rgba(244, 63, 94, 0.32)";
      }
      if (isEdited) {
        strokeColor = "#fbbf24";
      }
      if (isSelected || isInspected) {
        fillColor = "rgba(56, 189, 248, 0.42)";
        strokeColor = "#ffffff";
      }

      // Radius circle
      ctx.beginPath();
      ctx.arc(sx, sy, radPx, 0, Math.PI * 2);
      ctx.fillStyle = fillColor;
      ctx.fill();
      ctx.lineWidth = isInspected ? 2.5 : isSelected ? 2.0 : 1.3;
      ctx.strokeStyle = strokeColor;
      ctx.stroke();

      // Heading direction arrow inside radius circle
      const hdgRad = ((pk.heading - 90) * Math.PI) / 180.0;
      const tipX = sx + Math.cos(hdgRad) * radPx;
      const tipY = sy + Math.sin(hdgRad) * radPx;
      ctx.beginPath();
      ctx.moveTo(sx, sy);
      ctx.lineTo(tipX, tipY);
      ctx.strokeStyle = strokeColor;
      ctx.lineWidth = 1.6;
      ctx.stroke();

      // Labels when zoomed in sufficiently
      if (showLabels && mpp < 4.5 && pk.type !== "VEHICLE") {
        ctx.font = "bold 10px 'JetBrains Mono', monospace";
        ctx.textAlign = "center";
        ctx.fillStyle = "#f8fafc";
        ctx.fillText(pk.displayName.replace("Gate ", "").replace("Parking ", "P"), sx, sy - 2);

        if (showAirlines && pk.airlines && pk.airlines.length > 0 && mpp < 2.5) {
          ctx.font = "9px 'JetBrains Mono', monospace";
          ctx.fillStyle = "#93c5fd";
          const airPreview = pk.airlines.slice(0, 3).join(",") + (pk.airlines.length > 3 ? "+" : "");
          ctx.fillText(airPreview, sx, sy + 9);
        }
      }
    });
  }

  // 6. Box Selection Rectangle
  if (state.camera.isBoxSelecting) {
    const x = Math.min(state.camera.dragStartX, state.camera.dragCurX);
    const y = Math.min(state.camera.dragStartY, state.camera.dragCurY);
    const w = Math.abs(state.camera.dragCurX - state.camera.dragStartX);
    const h = Math.abs(state.camera.dragCurY - state.camera.dragStartY);
    ctx.fillStyle = "rgba(56, 189, 248, 0.15)";
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 1.5;
    ctx.fillRect(x, y, w, h);
    ctx.strokeRect(x, y, w, h);
  }
}

function setupCanvasInteraction() {
  const canvas = document.getElementById("airportCanvas");
  const wrapper = document.getElementById("canvasWrapper");

  window.addEventListener("resize", () => {
    canvas.width = wrapper.clientWidth;
    canvas.height = wrapper.clientHeight;
    drawAirportMap();
  });

  canvas.addEventListener("wheel", (e) => {
    e.preventDefault();
    const rect = canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    const [latBefore, lonBefore] = screenToLatLon(mx, my, canvas);

    const zoomFactor = e.deltaY < 0 ? 0.82 : 1.22;
    state.camera.metersPerPixel = Math.max(0.15, Math.min(45.0, state.camera.metersPerPixel * zoomFactor));

    const [latAfter, lonAfter] = screenToLatLon(mx, my, canvas);
    state.camera.centerLat += latBefore - latAfter;
    state.camera.centerLon += lonBefore - lonAfter;

    updateCoordsReadout(mx, my, canvas);
    drawAirportMap();
  });

  canvas.addEventListener("mousedown", (e) => {
    const rect = canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    state.camera.dragStartX = mx;
    state.camera.dragStartY = my;
    state.camera.dragCurX = mx;
    state.camera.dragCurY = my;

    if (e.shiftKey || state.camera.boxSelectToggle) {
      state.camera.isBoxSelecting = true;
    } else {
      state.camera.isDragging = true;
      state.camera.camStartLat = state.camera.centerLat;
      state.camera.camStartLon = state.camera.centerLon;
    }
  });

  window.addEventListener("mousemove", (e) => {
    const rect = canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;

    if (mx >= 0 && mx <= canvas.width && my >= 0 && my <= canvas.height) {
      updateCoordsReadout(mx, my, canvas);
    }

    if (state.camera.isBoxSelecting) {
      state.camera.dragCurX = mx;
      state.camera.dragCurY = my;
      drawAirportMap();
      return;
    }

    if (state.camera.isDragging) {
      const dx = mx - state.camera.dragStartX;
      const dy = my - state.camera.dragStartY;
      const cosLat = Math.cos((state.camera.camStartLat * Math.PI) / 180.0);
      state.camera.centerLon =
        state.camera.camStartLon - (dx * state.camera.metersPerPixel) / (111320.0 * Math.max(0.01, cosLat));
      state.camera.centerLat =
        state.camera.camStartLat + (dy * state.camera.metersPerPixel) / 110540.0;
      drawAirportMap();
    }
  });

  window.addEventListener("mouseup", (e) => {
    const rect = canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    const distMoved = Math.hypot(mx - state.camera.dragStartX, my - state.camera.dragStartY);

    if (state.camera.isBoxSelecting) {
      state.camera.isBoxSelecting = false;
      if (distMoved > 6 && state.airportData) {
        const x1 = Math.min(state.camera.dragStartX, state.camera.dragCurX);
        const x2 = Math.max(state.camera.dragStartX, state.camera.dragCurX);
        const y1 = Math.min(state.camera.dragStartY, state.camera.dragCurY);
        const y2 = Math.max(state.camera.dragStartY, state.camera.dragCurY);

        state.airportData.parkings.forEach((_, idx) => {
          const pk = getEffectiveParking(idx);
          const [sx, sy] = latLonToScreen(pk.lat, pk.lon, canvas);
          if (sx >= x1 && sx <= x2 && sy >= y1 && sy <= y2) {
            state.selectedParkingIndices.add(idx);
          }
        });
        updateSelectionCountUI();
        renderParkingsTable();
      }
      drawAirportMap();
      return;
    }

    if (state.camera.isDragging) {
      state.camera.isDragging = false;
      if (distMoved < 5 && mx >= 0 && mx <= canvas.width && my >= 0 && my <= canvas.height) {
        handleCanvasClick(mx, my, canvas, e.ctrlKey || e.metaKey);
      }
    }
  });
}

function updateCoordsReadout(mx, my, canvas) {
  const [lat, lon] = screenToLatLon(mx, my, canvas);
  const zoom = (5.0 / state.camera.metersPerPixel).toFixed(1);
  document.getElementById("mapCoordsReadout").textContent =
    `Lat: ${lat.toFixed(6)} | Lon: ${lon.toFixed(6)} | Scale: ${state.camera.metersPerPixel.toFixed(2)}m/px (${zoom}x)`;
}

function handleCanvasClick(mx, my, canvas, isMultiToggle) {
  if (!state.airportData) return;
  let bestIdx = null;
  let bestDist = Infinity;

  state.airportData.parkings.forEach((_, idx) => {
    const pk = getEffectiveParking(idx);
    const [sx, sy] = latLonToScreen(pk.lat, pk.lon, canvas);
    const radPx = Math.max(8, pk.radiusMeters / state.camera.metersPerPixel);
    const d = Math.hypot(mx - sx, my - sy);
    if (d <= radPx + 4 && d < bestDist) {
      bestDist = d;
      bestIdx = idx;
    }
  });

  if (bestIdx !== null) {
    if (isMultiToggle) {
      if (state.selectedParkingIndices.has(bestIdx)) {
        state.selectedParkingIndices.delete(bestIdx);
      } else {
        state.selectedParkingIndices.add(bestIdx);
      }
    } else {
      state.selectedParkingIndices.clear();
      state.selectedParkingIndices.add(bestIdx);
    }
    updateSelectionCountUI();
    inspectElement("parking", bestIdx);
    renderParkingsTable();
    drawAirportMap();
  }
}

// ============================================================================
// Tables Rendering & Inline Editing
// ============================================================================

function updateSelectionCountUI() {
  document.getElementById("selectedParkingCount").textContent = state.selectedParkingIndices.size;
}

function getFilteredParkingIndices() {
  if (!state.airportData) return [];
  const textFilter = (document.getElementById("parkingFilterInput").value || "").trim().toLowerCase();
  const typeFilter = document.getElementById("parkingTypeFilter").value;

  return state.airportData.parkings
    .map((_, idx) => getEffectiveParking(idx))
    .filter((pk) => {
      if (typeFilter === "GATE" && !pk.type.startsWith("GATE_")) return false;
      if (typeFilter === "CARGO" && !pk.type.includes("CARGO")) return false;
      if (typeFilter === "RAMP" && !pk.type.startsWith("RAMP_")) return false;
      if (typeFilter === "ISSUES" && !state.highlightedIssueIndices.has(pk.index)) return false;

      if (!textFilter) return true;
      const airStr = (pk.airlines || []).join(" ").toLowerCase();
      return (
        pk.displayName.toLowerCase().includes(textFilter) ||
        pk.type.toLowerCase().includes(textFilter) ||
        airStr.includes(textFilter)
      );
    })
    .map((pk) => pk.index);
}

function renderParkingsTable() {
  const tbody = document.getElementById("parkingsTableBody");
  tbody.innerHTML = "";
  if (!state.airportData) return;

  const connectedSet = new Set();
  state.airportData.taxiPaths.forEach((tp) => {
    if (tp.type === "PARKING") connectedSet.add(tp.end);
  });

  const filteredIndices = getFilteredParkingIndices();
  filteredIndices.forEach((idx) => {
    const pk = getEffectiveParking(idx);
    const isSel = state.selectedParkingIndices.has(idx);
    const isEdited = Boolean(state.pendingEdits.parkings[idx]);
    const isConnected = connectedSet.has(idx);

    const tr = document.createElement("tr");
    if (isSel) tr.classList.add("selected-row");
    if (isEdited) tr.classList.add("edited-row");

    const nameOpts = state.enums.parkingNames
      .map((n) => `<option value="${n}" ${n === pk.name ? "selected" : ""}>${n}</option>`)
      .join("");
    const suffixOpts = state.enums.parkingSuffixes
      .map((s) => `<option value="${s}" ${s === pk.suffix ? "selected" : ""}>${s}</option>`)
      .join("");
    const typeOpts = state.enums.parkingTypes
      .map((t) => `<option value="${t}" ${t === pk.type ? "selected" : ""}>${t}</option>`)
      .join("");
    const pushOpts = state.enums.pushbackTypes
      .map((p) => `<option value="${p}" ${p === pk.pushback ? "selected" : ""}>${p}</option>`)
      .join("");

    const linkBadge = isConnected
      ? `<span class="text-success">Linked</span>`
      : pk.type === "VEHICLE"
      ? `<span class="text-muted">Veh</span>`
      : `<span class="text-danger" title="Orphaned stand: not linked to any PARKING taxiway path">Orphan!</span>`;

    tr.innerHTML = `
      <td><input type="checkbox" class="row-chk" data-idx="${idx}" ${isSel ? "checked" : ""} /></td>
      <td><strong style="color:#38bdf8;cursor:pointer;" class="spot-focus" data-idx="${idx}">${pk.displayName}</strong> ${pk.hasJetway ? '<span class="pill-tag pill-2024" title="Has Jetway">JW</span>' : ""}</td>
      <td><select class="table-input inp-name" data-idx="${idx}">${nameOpts}</select></td>
      <td><input type="number" class="table-input inp-num" data-idx="${idx}" value="${pk.number}" min="0" max="4095" style="width:62px;" /></td>
      <td><select class="table-input inp-suffix" data-idx="${idx}">${suffixOpts}</select></td>
      <td><select class="table-input inp-type" data-idx="${idx}">${typeOpts}</select></td>
      <td><input type="number" class="table-input inp-rad" data-idx="${idx}" value="${pk.radiusMeters}" step="0.5" min="2" max="90" style="width:68px;" /></td>
      <td style="font-size:11px;color:var(--text-secondary);">${describeWingspanFit(pk.radiusMeters)}</td>
      <td><input type="number" class="table-input inp-hdg" data-idx="${idx}" value="${pk.heading}" step="0.5" min="0" max="360" style="width:68px;" /></td>
      <td><select class="table-input inp-push" data-idx="${idx}">${pushOpts}</select></td>
      <td><input type="text" class="table-input inp-air" data-idx="${idx}" value="${(pk.airlines || []).join(", ")}" placeholder="e.g. ELY, BAW, DLH" style="width:230px;" /></td>
      <td>${linkBadge}</td>
    `;
    tbody.appendChild(tr);
  });

  // Wire row listeners
  tbody.querySelectorAll(".row-chk").forEach((chk) => {
    chk.addEventListener("change", (e) => {
      const i = Number(e.target.dataset.idx);
      if (e.target.checked) state.selectedParkingIndices.add(i);
      else state.selectedParkingIndices.delete(i);
      updateSelectionCountUI();
      drawAirportMap();
    });
  });

  tbody.querySelectorAll(".spot-focus").forEach((el) => {
    el.addEventListener("click", (e) => {
      const i = Number(e.target.dataset.idx);
      const pk = getEffectiveParking(i);
      state.camera.centerLat = pk.lat;
      state.camera.centerLon = pk.lon;
      state.camera.metersPerPixel = Math.min(state.camera.metersPerPixel, 1.4);
      inspectElement("parking", i);
      drawAirportMap();
    });
  });

  tbody.querySelectorAll(".inp-name").forEach((el) =>
    el.addEventListener("change", (e) => {
      recordParkingEdit(Number(e.target.dataset.idx), { name: e.target.value });
      renderParkingsTable();
      renderInspector();
    })
  );
  tbody.querySelectorAll(".inp-num").forEach((el) =>
    el.addEventListener("change", (e) => {
      recordParkingEdit(Number(e.target.dataset.idx), { number: Number(e.target.value) });
      renderParkingsTable();
      renderInspector();
    })
  );
  tbody.querySelectorAll(".inp-suffix").forEach((el) =>
    el.addEventListener("change", (e) => {
      recordParkingEdit(Number(e.target.dataset.idx), { suffix: e.target.value });
      renderParkingsTable();
      renderInspector();
    })
  );
  tbody.querySelectorAll(".inp-type").forEach((el) =>
    el.addEventListener("change", (e) => {
      recordParkingEdit(Number(e.target.dataset.idx), { type: e.target.value });
      renderParkingsTable();
      renderInspector();
    })
  );
  tbody.querySelectorAll(".inp-rad").forEach((el) =>
    el.addEventListener("change", (e) => {
      recordParkingEdit(Number(e.target.dataset.idx), { radiusMeters: parseFloat(e.target.value) || 18.0 });
      renderParkingsTable();
      renderInspector();
    })
  );
  tbody.querySelectorAll(".inp-hdg").forEach((el) =>
    el.addEventListener("change", (e) => {
      recordParkingEdit(Number(e.target.dataset.idx), { heading: parseFloat(e.target.value) || 0.0 });
      renderInspector();
    })
  );
  tbody.querySelectorAll(".inp-push").forEach((el) =>
    el.addEventListener("change", (e) => {
      recordParkingEdit(Number(e.target.dataset.idx), { pushback: e.target.value });
      renderInspector();
    })
  );
  tbody.querySelectorAll(".inp-air").forEach((el) =>
    el.addEventListener("change", (e) => {
      const codes = e.target.value
        .split(/[,;\s]+/)
        .map((s) => s.trim().toUpperCase().slice(0, 3))
        .filter(Boolean);
      recordParkingEdit(Number(e.target.dataset.idx), { airlines: codes });
      renderInspector();
    })
  );
}

function renderRunwaysTable() {
  const tbody = document.getElementById("runwaysTableBody");
  tbody.innerHTML = "";
  if (!state.airportData) return;

  state.airportData.runways.forEach((_, idx) => {
    const rwy = getEffectiveRunway(idx);
    const isEdited = Boolean(state.pendingEdits.runways[idx]);
    const tr = document.createElement("tr");
    if (isEdited) tr.classList.add("edited-row");

    tr.innerHTML = `
      <td><strong style="color:#38bdf8;cursor:pointer;" class="rwy-focus" data-idx="${idx}">${rwy.name}</strong></td>
      <td>${rwy.surface}</td>
      <td>${rwy.lengthMeters}m × ${rwy.widthMeters}m</td>
      <td>${rwy.heading}°</td>
      <td>${rwy.primaryIls || "--"} / ${rwy.secondaryIls || "--"}</td>
      <td><strong>${rwy.primaryLabel}</strong></td>
      <td><input type="checkbox" class="rwy-chk" data-idx="${idx}" data-field="primaryTakeoff" ${rwy.primaryTakeoff ? "checked" : ""} /> Allowed</td>
      <td><input type="checkbox" class="rwy-chk" data-idx="${idx}" data-field="primaryLanding" ${rwy.primaryLanding ? "checked" : ""} /> Allowed</td>
      <td>
        <select class="table-input rwy-pat" data-idx="${idx}" data-field="primaryRightPattern">
          <option value="false" ${!rwy.primaryRightPattern ? "selected" : ""}>LEFT</option>
          <option value="true" ${rwy.primaryRightPattern ? "selected" : ""}>RIGHT</option>
        </select>
      </td>
      <td><strong>${rwy.secondaryLabel}</strong></td>
      <td><input type="checkbox" class="rwy-chk" data-idx="${idx}" data-field="secondaryTakeoff" ${rwy.secondaryTakeoff ? "checked" : ""} /> Allowed</td>
      <td><input type="checkbox" class="rwy-chk" data-idx="${idx}" data-field="secondaryLanding" ${rwy.secondaryLanding ? "checked" : ""} /> Allowed</td>
      <td>
        <select class="table-input rwy-pat" data-idx="${idx}" data-field="secondaryRightPattern">
          <option value="false" ${!rwy.secondaryRightPattern ? "selected" : ""}>LEFT</option>
          <option value="true" ${rwy.secondaryRightPattern ? "selected" : ""}>RIGHT</option>
        </select>
      </td>
      <td><input type="number" class="table-input rwy-alt" data-idx="${idx}" value="${rwy.patternAltitudeMeters}" step="10" style="width:75px;" /></td>
      <td>
        <label title="Primary Closed X Marking"><input type="checkbox" class="rwy-chk" data-idx="${idx}" data-field="primaryClosedMarking" ${rwy.primaryClosedMarking ? "checked" : ""} /> ${rwy.primaryLabel}</label>
        <label title="Secondary Closed X Marking" style="margin-left:6px;"><input type="checkbox" class="rwy-chk" data-idx="${idx}" data-field="secondaryClosedMarking" ${rwy.secondaryClosedMarking ? "checked" : ""} /> ${rwy.secondaryLabel}</label>
      </td>
    `;
    tbody.appendChild(tr);
  });

  tbody.querySelectorAll(".rwy-chk").forEach((chk) =>
    chk.addEventListener("change", (e) => {
      const i = Number(e.target.dataset.idx);
      const field = e.target.dataset.field;
      recordRunwayEdit(i, { [field]: e.target.checked });
      renderRunwaysTable();
    })
  );
  tbody.querySelectorAll(".rwy-pat").forEach((sel) =>
    sel.addEventListener("change", (e) => {
      const i = Number(e.target.dataset.idx);
      const field = e.target.dataset.field;
      recordRunwayEdit(i, { [field]: e.target.value === "true" });
      renderRunwaysTable();
    })
  );
  tbody.querySelectorAll(".rwy-alt").forEach((inp) =>
    inp.addEventListener("change", (e) => {
      const i = Number(e.target.dataset.idx);
      recordRunwayEdit(i, { patternAltitudeMeters: parseFloat(e.target.value) || 304.8 });
      renderRunwaysTable();
    })
  );
}

function renderCommsTable() {
  const tbody = document.getElementById("commsTableBody");
  tbody.innerHTML = "";
  if (!state.airportData) return;

  state.airportData.comms.forEach((_, idx) => {
    const cm = getEffectiveComm(idx);
    const isEdited = Boolean(state.pendingEdits.comms[idx]);
    const tr = document.createElement("tr");
    if (isEdited) tr.classList.add("edited-row");

    const typeOpts = state.enums.comTypes
      .map((t) => `<option value="${t}" ${t === cm.type ? "selected" : ""}>${t}</option>`)
      .join("");

    tr.innerHTML = `
      <td>${idx + 1}</td>
      <td><select class="table-input comm-type" data-idx="${idx}">${typeOpts}</select></td>
      <td><input type="number" class="table-input comm-freq" data-idx="${idx}" value="${cm.freqMhz.toFixed(3)}" step="0.005" min="108" max="137" style="width:105px;" /></td>
      <td><input type="text" class="table-input comm-name" data-idx="${idx}" value="${cm.name}" style="width:240px;" /></td>
      <td style="font-family:var(--font-mono);color:var(--text-secondary);">0x${cm.offset.toString(16).toUpperCase()}</td>
    `;
    tbody.appendChild(tr);
  });

  tbody.querySelectorAll(".comm-type").forEach((el) =>
    el.addEventListener("change", (e) => {
      recordCommEdit(Number(e.target.dataset.idx), { type: e.target.value });
      renderCommsTable();
    })
  );
  tbody.querySelectorAll(".comm-freq").forEach((el) =>
    el.addEventListener("change", (e) => {
      recordCommEdit(Number(e.target.dataset.idx), { freqMhz: parseFloat(e.target.value) || 118.0 });
      renderCommsTable();
    })
  );
  tbody.querySelectorAll(".comm-name").forEach((el) =>
    el.addEventListener("change", (e) => {
      recordCommEdit(Number(e.target.dataset.idx), { name: e.target.value });
      renderCommsTable();
    })
  );
}

// ============================================================================
// AI Doctor Diagnostics & One-Click Repairs
// ============================================================================

function renderAiDoctor() {
  if (!state.airportData) return;
  const diag = state.airportData.diagnostics;
  const scoreEl = document.getElementById("doctorHealthScore");
  scoreEl.textContent = `${diag.healthScore} / 100`;
  scoreEl.style.color =
    diag.healthScore >= 85 ? "var(--accent-green)" : diag.healthScore >= 60 ? "var(--accent-amber)" : "var(--accent-red)";

  const st = diag.stats;
  document.getElementById("doctorSummaryStats").innerHTML = `
    <span><strong>${st.totalParkings}</strong> Total Stands (${st.gateCount} Gates, ${st.cargoCount} Cargo, ${st.rampCount} Ramps)</span>
    <span><strong>${st.connectedParkings}</strong> Linked to Taxi Graph</span>
    <span><strong>${st.holdShortCount}</strong> Hold-Short Nodes</span>
    <span><strong>${st.taxiPathCount}</strong> Taxi Paths</span>
  `;

  const listEl = document.getElementById("doctorIssuesList");
  listEl.innerHTML = "";

  if (!diag.issues || diag.issues.length === 0) {
    listEl.innerHTML = `<div class="empty-state text-success">Zero AI Traffic issues detected! All gates, taxi links, hold-shorts, and runways are properly configured.</div>`;
    return;
  }

  diag.issues.forEach((iss) => {
    const card = document.createElement("div");
    card.className = `issue-card severity-${iss.severity}`;

    const highlightBtn =
      iss.affectedIndices && iss.affectedIndices.length > 0
        ? `<button class="btn btn-xs btn-secondary btn-highlight-issue" data-indices="${iss.affectedIndices.join(",")}">Highlight (${iss.affectedIndices.length}) on Map</button>`
        : "";

    const fixBtn = iss.autoFixAvailable
      ? `<button class="btn btn-xs btn-primary btn-autofix-single" data-fixid="${iss.autoFixId}">${iss.autoFixLabel}</button>`
      : "";

    card.innerHTML = `
      <div>
        <div class="issue-title">[${iss.category}] ${iss.title}</div>
        <div class="issue-desc">${iss.description}</div>
      </div>
      <div style="display:flex;gap:8px;align-items:center;">
        ${highlightBtn}
        ${fixBtn}
      </div>
    `;
    listEl.appendChild(card);
  });

  listEl.querySelectorAll(".btn-highlight-issue").forEach((btn) =>
    btn.addEventListener("click", (e) => {
      const idxs = e.target.dataset.indices
        .split(",")
        .map((x) => Number(x))
        .filter((n) => !isNaN(n));
      state.highlightedIssueIndices = new Set(idxs);
      state.selectedParkingIndices = new Set(idxs);
      updateSelectionCountUI();
      renderParkingsTable();
      drawAirportMap();
      showToast(`Highlighted and selected ${idxs.length} affected stands on the map.`, "info");
    })
  );

  listEl.querySelectorAll(".btn-autofix-single").forEach((btn) =>
    btn.addEventListener("click", (e) => {
      const fixId = e.target.dataset.fixid;
      applyAutoFixes([fixId]);
    })
  );
}

// ============================================================================
// Right Sidebar Inspector & Binary Preservation Box
// ============================================================================

function inspectElement(kind, index) {
  state.inspectedElement = { kind, index };
  renderInspector();
  drawAirportMap();
}

function renderInspector() {
  const container = document.getElementById("inspectorBody");
  if (!state.airportData || !state.inspectedElement) {
    container.innerHTML = `<div class="empty-state">Click any Parking Gate on the 2D Map or table row to inspect and edit its AI properties.</div>`;
    return;
  }

  if (state.inspectedElement.kind === "parking") {
    const idx = state.inspectedElement.index;
    const pk = getEffectiveParking(idx);
    if (!pk) return;

    const nameOpts = state.enums.parkingNames
      .map((n) => `<option value="${n}" ${n === pk.name ? "selected" : ""}>${n}</option>`)
      .join("");
    const suffixOpts = state.enums.parkingSuffixes
      .map((s) => `<option value="${s}" ${s === pk.suffix ? "selected" : ""}>${s}</option>`)
      .join("");
    const typeOpts = state.enums.parkingTypes
      .map((t) => `<option value="${t}" ${t === pk.type ? "selected" : ""}>${t}</option>`)
      .join("");
    const pushOpts = state.enums.pushbackTypes
      .map((p) => `<option value="${p}" ${p === pk.pushback ? "selected" : ""}>${p}</option>`)
      .join("");

    const chipsHtml =
      pk.airlines && pk.airlines.length > 0
        ? pk.airlines.map((a) => `<span class="airline-chip">${a}</span>`).join("")
        : `<span class="text-muted" style="font-size:11px;">No airlines assigned (any airline can spawn)</span>`;

    container.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--border-color);padding-bottom:8px;">
        <div>
          <div style="font-size:16px;font-weight:800;color:#38bdf8;">${pk.displayName}</div>
          <div style="font-size:11px;color:var(--text-secondary);font-family:var(--font-mono);">Index #${idx} | Offset 0x${pk.offset.toString(16).toUpperCase()}</div>
        </div>
        ${pk.hasJetway ? '<span class="pill-tag pill-2024">HAS JETWAY</span>' : ""}
      </div>

      <div class="form-row-2">
        <div class="form-group">
          <label class="form-label">Gate Prefix</label>
          <select id="inspName" class="input-select">${nameOpts}</select>
        </div>
        <div class="form-group">
          <label class="form-label">Number &amp; Suffix</label>
          <div style="display:flex;gap:4px;">
            <input type="number" id="inspNumber" class="input-text" value="${pk.number}" min="0" max="4095" />
            <select id="inspSuffix" class="input-select" style="width:74px;">${suffixOpts}</select>
          </div>
        </div>
      </div>

      <div class="form-row-2">
        <div class="form-group">
          <label class="form-label">AI Parking Type</label>
          <select id="inspType" class="input-select">${typeOpts}</select>
        </div>
        <div class="form-group">
          <label class="form-label">Pushback Direction</label>
          <select id="inspPush" class="input-select">${pushOpts}</select>
        </div>
      </div>

      <div class="form-row-2">
        <div class="form-group">
          <label class="form-label">Radius (Meters)</label>
          <input type="number" id="inspRadius" class="input-text" value="${pk.radiusMeters}" step="0.5" min="2" max="90" />
        </div>
        <div class="form-group">
          <label class="form-label">Heading (° True)</label>
          <input type="number" id="inspHeading" class="input-text" value="${pk.heading}" step="0.5" min="0" max="360" />
        </div>
      </div>

      <div style="background:var(--bg-input);border:1px solid var(--border-color);padding:7px 10px;border-radius:5px;font-size:11px;">
        <span style="color:var(--text-secondary);">Max AI Wingspan Fit:</span>
        <strong style="color:#38bdf8;float:right;">${describeWingspanFit(pk.radiusMeters)}</strong>
      </div>

      <div class="form-group">
        <label class="form-label">Quick Radius Presets (FSLTL / AIG / MSFS 2024 Live AI)</label>
        <div style="display:flex;gap:4px;flex-wrap:wrap;">
          <button class="btn btn-xs btn-secondary preset-rad" data-rad="18" data-type="GATE_SMALL">18m (A320/B737)</button>
          <button class="btn btn-xs btn-secondary preset-rad" data-rad="24" data-type="GATE_MEDIUM">24m (B757/B767)</button>
          <button class="btn btn-xs btn-secondary preset-rad" data-rad="34" data-type="GATE_HEAVY">34m (B787/A330)</button>
          <button class="btn btn-xs btn-secondary preset-rad" data-rad="38" data-type="GATE_HEAVY">38m (B777/A350)</button>
          <button class="btn btn-xs btn-secondary preset-rad" data-rad="42" data-type="GATE_EXTRA">42m (A380/B748)</button>
        </div>
      </div>

      <div class="form-group">
        <label class="form-label">Assigned ICAO Airline Codes (comma-separated)</label>
        <input type="text" id="inspAirlines" class="input-text" value="${(pk.airlines || []).join(", ")}" placeholder="e.g. ELY, AAL, BAW, DLH, UAE" />
        <div class="airline-chips">${chipsHtml}</div>
      </div>

      <div class="form-row-2">
        <div class="form-group">
          <label class="form-label">Latitude</label>
          <input type="number" id="inspLat" class="input-text" value="${pk.lat.toFixed(6)}" step="0.00001" />
        </div>
        <div class="form-group">
          <label class="form-label">Longitude</label>
          <input type="number" id="inspLon" class="input-text" value="${pk.lon.toFixed(6)}" step="0.00001" />
        </div>
      </div>
    `;

    document.getElementById("inspName").addEventListener("change", (e) => {
      recordParkingEdit(idx, { name: e.target.value });
      renderParkingsTable();
      renderInspector();
    });
    document.getElementById("inspNumber").addEventListener("change", (e) => {
      recordParkingEdit(idx, { number: Number(e.target.value) });
      renderParkingsTable();
      renderInspector();
    });
    document.getElementById("inspSuffix").addEventListener("change", (e) => {
      recordParkingEdit(idx, { suffix: e.target.value });
      renderParkingsTable();
      renderInspector();
    });
    document.getElementById("inspType").addEventListener("change", (e) => {
      recordParkingEdit(idx, { type: e.target.value });
      renderParkingsTable();
      renderInspector();
    });
    document.getElementById("inspPush").addEventListener("change", (e) => {
      recordParkingEdit(idx, { pushback: e.target.value });
      renderParkingsTable();
      renderInspector();
    });
    document.getElementById("inspRadius").addEventListener("change", (e) => {
      recordParkingEdit(idx, { radiusMeters: parseFloat(e.target.value) || 18.0 });
      renderParkingsTable();
      renderInspector();
    });
    document.getElementById("inspHeading").addEventListener("change", (e) => {
      recordParkingEdit(idx, { heading: parseFloat(e.target.value) || 0.0 });
      renderParkingsTable();
      renderInspector();
    });
    document.getElementById("inspAirlines").addEventListener("change", (e) => {
      const codes = e.target.value
        .split(/[,;\s]+/)
        .map((s) => s.trim().toUpperCase().slice(0, 3))
        .filter(Boolean);
      recordParkingEdit(idx, { airlines: codes });
      renderParkingsTable();
      renderInspector();
    });
    document.getElementById("inspLat").addEventListener("change", (e) => {
      recordParkingEdit(idx, { lat: parseFloat(e.target.value) });
      renderParkingsTable();
    });
    document.getElementById("inspLon").addEventListener("change", (e) => {
      recordParkingEdit(idx, { lon: parseFloat(e.target.value) });
      renderParkingsTable();
    });

    container.querySelectorAll(".preset-rad").forEach((btn) =>
      btn.addEventListener("click", (e) => {
        const r = parseFloat(e.target.dataset.rad);
        const t = e.target.dataset.type;
        recordParkingEdit(idx, { radiusMeters: r, type: t });
        renderParkingsTable();
        renderInspector();
      })
    );
  }
}

function renderPreservationSummary() {
  if (!state.airportData) return;
  const ap = state.airportData.airport;
  document.getElementById("presFormat").textContent = ap.isNative2024
    ? `MSFS 2024 (0x0113)`
    : `MSFS (0x0056)`;
  document.getElementById("presRecordSize").textContent = `${(ap.recordSize / 1024).toFixed(1)} KB`;

  const subEl = document.getElementById("presSubrecords");
  const inv = state.airportData.subrecordInventory || {};
  subEl.innerHTML = Object.entries(inv)
    .map(([k, cnt]) => `<span class="subrec-pill">${k} (${cnt})</span>`)
    .join("");
}

// ============================================================================
// Event Listeners Wiring
// ============================================================================

function setupEventListeners() {
  // Folder scanner
  document.getElementById("communityFolderSelect").addEventListener("change", (e) => {
    document.getElementById("customFolderInput").value = e.target.value;
    scanFolder(e.target.value);
  });

  document.getElementById("btnScanFolder").addEventListener("click", () => {
    const val = document.getElementById("customFolderInput").value.trim();
    if (!val) return;
    if (val.toLowerCase().endsWith(".bgl")) {
      loadAirportBgl(val);
    } else {
      scanFolder(val);
    }
  });

  document.getElementById("btnOpenDirectBgl").addEventListener("click", () => {
    const val = document.getElementById("directBglInput").value.trim().replace(/^"|"$/g, "");
    if (val) loadAirportBgl(val);
  });

  document.getElementById("airportSearchInput").addEventListener("input", () => renderAirportList());

  // Topbar Save / Revert / Restore
  document.getElementById("btnSaveBgl").addEventListener("click", () => saveBglChanges());
  document.getElementById("btnDiscardEdits").addEventListener("click", () => {
    state.pendingEdits = { parkings: {}, runways: {}, comms: {} };
    updateUnsavedStatus();
    renderParkingsTable();
    renderRunwaysTable();
    renderCommsTable();
    renderInspector();
    drawAirportMap();
    showToast("Reverted all unsaved edits.", "info");
  });
  document.getElementById("btnRestoreBackup").addEventListener("click", () => restoreBackupBgl());

  // Map Toolbar
  [
    "chkLayerAprons",
    "chkLayerRunways",
    "chkLayerTaxi",
    "chkLayerHoldShorts",
    "chkLayerParking",
    "chkLayerLabels",
    "chkLayerAirlines",
  ].forEach((id) => {
    document.getElementById(id).addEventListener("change", () => drawAirportMap());
  });

  document.getElementById("btnFitMap").addEventListener("click", () => fitMapToAirport());
  document.getElementById("btnBoxSelectMode").addEventListener("click", (e) => {
    state.camera.boxSelectToggle = !state.camera.boxSelectToggle;
    e.target.classList.toggle("btn-accent", state.camera.boxSelectToggle);
    showToast(
      state.camera.boxSelectToggle
        ? "Box Select enabled: Drag on the map to select multiple gates."
        : "Pan mode enabled (Hold Shift + Drag for Box Select).",
      "info"
    );
  });

  // Dock Tabs
  document.querySelectorAll(".dock-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".dock-tab").forEach((t) => t.classList.remove("active"));
      document.querySelectorAll(".dock-pane").forEach((p) => p.classList.remove("active"));
      tab.classList.add("active");
      document.getElementById(tab.dataset.tab).classList.add("active");
    });
  });

  // Parking Table Filters & Bulk Actions
  document.getElementById("parkingFilterInput").addEventListener("input", () => renderParkingsTable());
  document.getElementById("parkingTypeFilter").addEventListener("change", () => renderParkingsTable());

  document.getElementById("btnSelectVisibleParkings").addEventListener("click", () => {
    getFilteredParkingIndices().forEach((i) => state.selectedParkingIndices.add(i));
    updateSelectionCountUI();
    renderParkingsTable();
    drawAirportMap();
  });

  document.getElementById("btnClearParkingSelection").addEventListener("click", () => {
    state.selectedParkingIndices.clear();
    state.highlightedIssueIndices.clear();
    updateSelectionCountUI();
    renderParkingsTable();
    drawAirportMap();
  });

  document.getElementById("chkAllParkings").addEventListener("change", (e) => {
    if (e.target.checked) {
      getFilteredParkingIndices().forEach((i) => state.selectedParkingIndices.add(i));
    } else {
      state.selectedParkingIndices.clear();
    }
    updateSelectionCountUI();
    renderParkingsTable();
    drawAirportMap();
  });

  // Bulk Apply Airlines (Set)
  document.getElementById("btnBulkSetAirlines").addEventListener("click", () => {
    if (state.selectedParkingIndices.size === 0) {
      showToast("Select one or more gates first (check rows or Shift+Drag on map).", "error");
      return;
    }
    const raw = document.getElementById("bulkAirlinesInput").value;
    const codes = raw
      .split(/[,;\s]+/)
      .map((s) => s.trim().toUpperCase().slice(0, 3))
      .filter(Boolean);
    state.selectedParkingIndices.forEach((idx) => {
      recordParkingEdit(idx, { airlines: codes });
    });
    renderParkingsTable();
    renderInspector();
    showToast(`Applied airlines [${codes.join(", ")}] to ${state.selectedParkingIndices.size} stands.`, "success");
  });

  // Bulk Append Airlines (+Add)
  document.getElementById("btnBulkAppendAirlines").addEventListener("click", () => {
    if (state.selectedParkingIndices.size === 0) {
      showToast("Select one or more gates first.", "error");
      return;
    }
    const raw = document.getElementById("bulkAirlinesInput").value;
    const addCodes = raw
      .split(/[,;\s]+/)
      .map((s) => s.trim().toUpperCase().slice(0, 3))
      .filter(Boolean);
    if (!addCodes.length) return;

    state.selectedParkingIndices.forEach((idx) => {
      const pk = getEffectiveParking(idx);
      const merged = Array.from(new Set([...(pk.airlines || []), ...addCodes]));
      recordParkingEdit(idx, { airlines: merged });
    });
    renderParkingsTable();
    renderInspector();
    showToast(`Appended [${addCodes.join(", ")}] to ${state.selectedParkingIndices.size} stands.`, "success");
  });

  // Bulk Set Radius
  document.getElementById("btnBulkSetRadius").addEventListener("click", () => {
    if (state.selectedParkingIndices.size === 0) {
      showToast("Select one or more gates first.", "error");
      return;
    }
    const rad = parseFloat(document.getElementById("bulkRadiusInput").value);
    if (isNaN(rad) || rad < 2) {
      showToast("Enter a valid radius in meters (e.g. 18, 24, 36).", "error");
      return;
    }
    state.selectedParkingIndices.forEach((idx) => {
      recordParkingEdit(idx, { radiusMeters: rad });
    });
    renderParkingsTable();
    renderInspector();
    showToast(`Set radius=${rad}m on ${state.selectedParkingIndices.size} stands.`, "success");
  });

  // Bulk Set Type
  document.getElementById("btnBulkSetType").addEventListener("click", () => {
    if (state.selectedParkingIndices.size === 0) {
      showToast("Select one or more gates first.", "error");
      return;
    }
    const t = document.getElementById("bulkTypeSelect").value;
    state.selectedParkingIndices.forEach((idx) => {
      recordParkingEdit(idx, { type: t });
    });
    renderParkingsTable();
    renderInspector();
    showToast(`Set type=${t} on ${state.selectedParkingIndices.size} stands.`, "success");
  });

  // Bulk Set Pushback
  document.getElementById("btnBulkSetPushback").addEventListener("click", () => {
    if (state.selectedParkingIndices.size === 0) {
      showToast("Select one or more gates first.", "error");
      return;
    }
    const pb = document.getElementById("bulkPushbackSelect").value;
    state.selectedParkingIndices.forEach((idx) => {
      recordParkingEdit(idx, { pushback: pb });
    });
    renderParkingsTable();
    renderInspector();
    showToast(`Set pushback=${pb} on ${state.selectedParkingIndices.size} stands.`, "success");
  });

  // AI Doctor Run All Auto-Fixes
  document.getElementById("btnRunAllAutoFixes").addEventListener("click", () => {
    applyAutoFixes([
      "fix_undersized_gates",
      "fix_enable_pushback",
      "fix_duplicate_parkings",
      "fix_open_runways",
    ]);
  });

  // Settings & Terms Modal wiring
  document.getElementById("btnOpenSettings").addEventListener("click", () => {
    showFirstRunModal(true);
  });

  document.getElementById("btnModalClose").addEventListener("click", () => {
    hideFirstRunModal();
  });

  document.getElementById("chkAcceptTerms").addEventListener("change", () => {
    updateFirstRunButtonState();
  });

  document.getElementById("modalCommunityFolderInput").addEventListener("input", () => {
    updateFirstRunButtonState();
  });

  document.getElementById("btnModalBrowseFolder").addEventListener("click", async () => {
    const currentVal = document.getElementById("modalCommunityFolderInput").value.trim();
    try {
      showToast("Opening Windows folder picker...", "info");
      const res = await fetch("/api/browse-folder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ initialFolder: currentVal }),
      });
      const data = await res.json();
      if (data.ok && data.folder) {
        document.getElementById("modalCommunityFolderInput").value = data.folder;
        updateFirstRunButtonState();
        showToast("Selected folder: " + data.folder, "info");
      }
    } catch (e) {
      showToast("Failed to open folder picker: " + e.message, "error");
    }
  });

  document.getElementById("btnModalUseSamples").addEventListener("click", () => {
    if (state.sampleFolder) {
      document.getElementById("modalCommunityFolderInput").value = state.sampleFolder;
      updateFirstRunButtonState();
      showToast("Selected bundled sample scenery folder.", "info");
    } else {
      document.getElementById("modalCommunityFolderInput").value = "sample_airports";
      updateFirstRunButtonState();
    }
  });

  document.getElementById("btnAcceptFirstRun").addEventListener("click", async () => {
    const folder = document.getElementById("modalCommunityFolderInput").value.trim();
    const chk = document.getElementById("chkAcceptTerms").checked;
    if (!chk || !folder) return;

    // Immediately close modal
    hideFirstRunModal();
    showToast("Settings accepted. Scanning scenery folder...", "info");

    try {
      const res = await fetch("/api/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          disclaimerAccepted: true,
          communityFolder: folder,
        }),
      });
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || "Failed to save settings");

      state.appSettings = data.settings;

      // Update folder dropdown & custom input
      const folderSel = document.getElementById("communityFolderSelect");
      let found = false;
      for (let i = 0; i < folderSel.options.length; i++) {
        if (folderSel.options[i].value === folder) {
          folderSel.selectedIndex = i;
          found = true;
          break;
        }
      }
      if (!found) {
        const opt = document.createElement("option");
        opt.value = folder;
        opt.textContent = folder;
        folderSel.insertBefore(opt, folderSel.firstChild);
        folderSel.selectedIndex = 0;
      }
      document.getElementById("customFolderInput").value = folder;

      await scanFolder(folder);
    } catch (err) {
      showToast("Notice: " + err.message, "warning");
    }
  });
}
