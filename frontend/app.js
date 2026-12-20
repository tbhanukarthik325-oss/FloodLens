(() => {
  const state = { overview: null, zones: [], scenarioZones: [], selectedZone: null, installPrompt: null, layer: "flood", map: null, mapLayer: null, mapMarkers: new Map(), user: null, alerts: [], dismissedAlertIds: new Set(), activeToastId: null, authMode: "login" };
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const escapeHTML = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
  const riskKey = (label) => String(label || "low").toLowerCase();
  const zoneName = (zoneId) => state.zones.find((zone) => zone.id === zoneId)?.name || zoneId || "Unknown area";
  const asNumber = (value, decimals = 0) => value !== null && value !== undefined && value !== "" && Number.isFinite(Number(value)) ? Number(value).toFixed(decimals) : "—";

  async function api(path, options = {}) {
    const response = await fetch(path, {
      ...options,
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = Array.isArray(body.detail) ? body.detail.map((item) => item.msg).join(" ") : body.detail;
      throw new Error(detail || `Request failed (${response.status})`);
    }
    return body;
  }

  function formatUpdated(iso) {
    if (!iso) return "Not available";
    return new Intl.DateTimeFormat("en-IN", { hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(new Date(iso));
  }

  const fieldTimeFormatter = new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23",
  });
  const fieldDateFormatter = new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata", weekday: "long", day: "numeric", month: "long", year: "numeric",
  });

  function updateFieldClock() {
    const now = new Date();
    const iso = now.toISOString();
    const clock = $("#telanganaClock");
    const date = $("#telanganaDate");
    clock.textContent = fieldTimeFormatter.format(now);
    clock.dateTime = iso;
    date.textContent = fieldDateFormatter.format(now);
    date.dateTime = iso;
  }

  function renderWeatherWidget(weather) {
    const available = Boolean(weather.available);
    $("#weatherWidgetTemp").textContent = available ? asNumber(weather.temperature_c, 1) : "—";
    $("#weatherWidgetFeelsLike").textContent = available ? `${asNumber(weather.apparent_temperature_c, 0)}°C` : "—°";
    $("#weatherWidgetRain").textContent = available ? `${asNumber(weather.precipitation_mm, 1)} mm` : "— mm";
    $("#weatherWidgetHumidity").textContent = available ? `${asNumber(weather.humidity_pct, 0)}%` : "—%";
    $("#weatherWidgetWind").textContent = available ? `${asNumber(weather.wind_gust_kmh, 0)} km/h` : "— km/h";
    const status = $("#weatherWidgetStatus");
    status.classList.toggle("offline", !available);
    status.innerHTML = `<i></i>${available ? "MODEL LIVE" : "OFFLINE"}`;
    $("#weatherWidgetNote").textContent = available
      ? "Model readings across 33 district reference points · refreshes every 10 min"
      : "Weather feed is offline; the Telangana clock remains live.";
  }

  function timeAgo(iso) {
    const time = new Date(iso).getTime();
    if (!Number.isFinite(time)) return "just now";
    const minutes = Math.max(0, Math.floor((Date.now() - time) / 60000));
    if (minutes < 1) return "just now";
    if (minutes < 60) return `${minutes} min ago`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours} hr ago`;
    return `${Math.floor(hours / 24)} day ago`;
  }

  function setConnection(online, message) {
    const status = $("#systemStatus");
    status.classList.toggle("online", online);
    status.classList.toggle("offline", !online);
    $("span:last-child", status).textContent = message;
  }

  function renderOverview(data) {
    state.overview = data;
    state.zones = data.zones || [];
    if (!state.selectedZone || !state.zones.some((zone) => zone.id === state.selectedZone)) {
      state.selectedZone = state.zones[0]?.id || null;
    }

    const weather = data.weather || {};
    renderWeatherWidget(weather);
    $("#updatedAt").textContent = formatUpdated(data.generated_at);
    $("#rainNow").innerHTML = weather.available
      ? `${asNumber(weather.precipitation_mm, 1)}<small> mm</small>`
      : `—<small> mm</small>`;
    $("#rainForecast").innerHTML = weather.available
      ? `${asNumber(weather.next_6h_mm, 1)}<small> mm</small>`
      : `—<small> mm</small>`;
    $("#heatNow").innerHTML = weather.available
      ? `${asNumber(weather.apparent_temperature_c, 0)}<small> °C</small>`
      : `—<small> °C</small>`;
    $("#windGust").innerHTML = weather.available
      ? `${asNumber(weather.wind_gust_kmh, 0)}<small> km/h</small>`
      : `—<small> km/h</small>`;
    $("#rainSource").textContent = weather.available ? "Peak · all districts" : "Live feed unavailable";
    $("#forecastSource").textContent = weather.available ? "Highest district total" : "Forecast unavailable";
    $("#districtCount").textContent = String(data.district_count || state.zones.length || 33);
    $("#seasonLabel").textContent = weather.season?.label || "Year-round monitoring";
    $("#seasonDetail").textContent = weather.season?.detail || "Weather indicators across every district";
    $("#residentReportCount").textContent = `${data.reports?.length ?? 0} reports`;
    $("#weatherStatus").textContent = weather.available
      ? `Open-Meteo · 33 district reference points · mean ${asNumber(weather.temperature_c, 0)}°C · refreshes every 10 min`
      : "Live weather is unavailable. District signals are waiting for a connection.";
    setConnection(true, weather.available ? "Weather connected" : "Offline demo mode");
    renderMap(state.zones);
    renderRiskList(state.zones);
    renderReports(data.reports || []);
    renderMunicipalQueue(data.reports || []);
    renderZoneSelect();
    renderPlanningSummary(state.zones);
    renderForecast(weather);
    renderActiveAlerts();
  }

  const layerInfo = {
    flood: { title: "Water", kicker: "WATER SCREEN", heading: "Districts to inspect", subtitle: "A relative flood-screen index combines illustrative susceptibility inputs with local modeled rain." },
    heat: { title: "Heat", kicker: "HEAT SIGNAL", heading: "Feels-like heat by district", subtitle: "Modeled apparent temperature; colour bands are prototype indicators, not official heat advisories." },
    hotwind: { title: "Hot-dry wind", kicker: "HOT-DRY WIND", heading: "Heat and dry wind overlap", subtitle: "A simplified indicator combines feels-like heat, wind speed and humidity to surface hot-dry wind conditions." },
    wind: { title: "Gusts", kicker: "WIND GUST SIGNAL", heading: "Strongest modeled gusts", subtitle: "Hourly 10 m wind gust model output by district reference point; this is not an official warning." },
    cold: { title: "Cool nights", kicker: "COOL-NIGHT SIGNAL", heading: "Lowest forecast temperatures", subtitle: "Minimum modeled air temperature in the next 24 hours; this is a screening view, not health advice." },
  };

  function signalScore(zone) {
    const weather = zone.weather || {};
    const value = (field) => weather[field] !== null && weather[field] !== undefined && weather[field] !== "" && Number.isFinite(Number(weather[field])) ? Number(weather[field]) : null;
    if (state.layer === "flood") {
      return { score: Number(zone.score) || 0, level: zone.risk_level || "Low", detail: `${asNumber(weather.next_6h_mm, 1)} mm next 6h` };
    }
    if (!state.overview?.weather?.available) return { score: 0, level: "Low", detail: "Weather feed unavailable" };
    if (state.layer === "heat") {
      const temp = value("apparent_temperature_c");
      if (temp === null) return { score: 0, level: "Low", detail: "Not available" };
      const score = temp >= 44 ? 78 + Math.min(22, (temp - 44) * 3) : temp >= 40 ? 55 + (temp - 40) * 5.75 : temp >= 35 ? 35 + (temp - 35) * 4 : Math.max(0, (temp - 20) * 2.1);
      return { score: Math.min(100, Math.round(score)), level: grade(score), detail: `${asNumber(temp, 1)}°C feels like` };
    }
    if (state.layer === "hotwind") {
      const score = value("hot_wind_score") ?? 0;
      return { score, level: grade(score), detail: score >= 60 ? "Hot and dry wind overlap" : score >= 35 ? "Heat and wind building" : "Limited overlap" };
    }
    if (state.layer === "wind") {
      const gust = value("wind_gust_kmh");
      if (gust === null) return { score: 0, level: "Low", detail: "Not available" };
      const score = gust >= 60 ? 78 + Math.min(22, gust - 60) : gust >= 40 ? 55 + (gust - 40) * 1.15 : gust >= 25 ? 35 + (gust - 25) * 1.3 : gust * 1.3;
      return { score: Math.min(100, Math.round(score)), level: grade(score), detail: `${asNumber(gust, 0)} km/h gust` };
    }
    const cold = value("min_temperature_24h_c");
    if (cold === null) return { score: 0, level: "Low", detail: "Not available" };
    const score = cold <= 10 ? 80 + Math.min(20, (10 - cold) * 3) : cold <= 14 ? 60 + (14 - cold) * 5 : cold <= 18 ? 35 + (18 - cold) * 6.25 : Math.max(0, 34 - (cold - 18) * 2);
    return { score: Math.min(100, Math.round(score)), level: grade(score), detail: `${asNumber(cold, 1)}°C 24h low` };
  }

  function grade(score) {
    if (score >= 75) return "Severe";
    if (score >= 55) return "High";
    if (score >= 35) return "Elevated";
    return "Low";
  }

  function setLayer(layer) {
    if (!layerInfo[layer]) return;
    state.layer = layer;
    $$(".signal-choice").forEach((button) => {
      const active = button.dataset.layer === layer;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    $("#signalKicker").textContent = layerInfo[layer].kicker;
    $("#riskTitle").textContent = layerInfo[layer].heading;
    $("#signalSubtitle").textContent = layerInfo[layer].subtitle;
    renderMap(state.zones);
    renderRiskList(state.zones);
    renderForecast(state.overview?.weather || {});
  }

  function renderMap(zones) {
    if (!window.L) {
      $("#mapFallback").hidden = false;
      return;
    }
    $("#mapFallback").hidden = true;
    if (!state.map) {
      state.map = window.L.map("telanganaMap", { zoomControl: true, scrollWheelZoom: false, zoomSnap: 0.5 });
      state.map.fitBounds([[15.65, 76.85], [20.15, 81.85]], { padding: [18, 18] });
      window.L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      }).addTo(state.map);
      state.mapLayer = window.L.layerGroup().addTo(state.map);
    }
    state.mapLayer.clearLayers();
    state.mapMarkers.clear();
    zones.forEach((zone) => {
      const signal = signalScore(zone);
      const risk = riskKey(signal.level);
      const selected = zone.id === state.selectedZone ? " selected" : "";
      const icon = window.L.divIcon({
        className: `district-marker ${risk}${selected}`,
        html: `<span><i></i></span>`,
        iconSize: [22, 22],
        iconAnchor: [11, 11],
      });
      const marker = window.L.marker([zone.latitude, zone.longitude], {
        icon,
        title: `${zone.name} · ${signal.level} · ${signal.detail}`,
        keyboard: true,
      });
      marker.bindTooltip(`${zone.name}<br>${signal.level} · ${signal.detail}`, { direction: "top", offset: [0, -7] });
      marker.on("click", () => selectZone(zone.id, false));
      marker.addTo(state.mapLayer);
      state.mapMarkers.set(zone.id, marker);
    });
    const selected = zones.find((zone) => zone.id === state.selectedZone);
    const caption = $("#selectionCaption");
    const signal = selected ? signalScore(selected) : null;
    if (caption) caption.textContent = selected
      ? `${selected.name} · ${signal.level} ${layerInfo[state.layer].title.toLowerCase()} · ${signal.detail}`
      : "Select a district node to inspect its current signal";
  }

  function selectZone(zoneId, moveMap = true) {
    state.selectedZone = zoneId;
    renderMap(state.zones);
    const selected = state.zones.find((zone) => zone.id === zoneId);
    if (moveMap && selected && state.map) state.map.setView([selected.latitude, selected.longitude], Math.max(8, state.map.getZoom()), { animate: true });
    const row = $$(".risk-row").find((item) => item.dataset.zone === zoneId);
    if (row) {
      row.classList.add("selected-row");
      window.setTimeout(() => row.classList.remove("selected-row"), 650);
    }
  }

  function renderRiskList(zones) {
    const list = $("#riskList");
    if (!zones.length) { list.innerHTML = '<div class="empty-state">No district data available.</div>'; return; }
    const ranked = zones.map((zone) => ({ zone, signal: signalScore(zone) })).sort((a, b) => b.signal.score - a.signal.score);
    list.innerHTML = ranked.slice(0, 6).map(({ zone, signal }) => {
      const risk = riskKey(signal.level);
      return `<button class="risk-row${zone.id === state.selectedZone ? " selected-row" : ""}" type="button" data-zone="${escapeHTML(zone.id)}" aria-label="${escapeHTML(zone.name)}, ${escapeHTML(signal.level)}, ${escapeHTML(signal.detail)}"><span class="risk-zone"><span class="zone-mini-pin">⌖</span><span><b class="risk-zone-name">${escapeHTML(zone.name)}</b><small class="risk-zone-meta">${escapeHTML(signal.detail)}</small></span></span><span class="risk-bar"><span class="${risk}" style="width:${Math.max(4, Math.min(100, signal.score))}%"></span></span><b class="risk-score">${Math.round(signal.score)}</b></button>`;
    }).join("");
    $$(".risk-row", list).forEach((row) => row.addEventListener("click", () => selectZone(row.dataset.zone)));
  }

  function renderReports(reports) {
    const root = $("#reportList");
    const residentRoot = $("#residentReportList");
    if (!reports.length) {
      const empty = '<div class="empty-state">No community reports yet. Share a local issue from the Resident view.</div>';
      root.innerHTML = empty;
      residentRoot.innerHTML = '<div class="empty-state">No reports have been shared yet.</div>';
      return;
    }
    const markup = reports.map((report) => {
      const level = String(report.severity || "Medium").toLowerCase();
      return `<article class="report-row"><span class="report-icon-box">⌁</span><span class="report-main"><b class="report-title">${escapeHTML(report.issue_type)} · ${escapeHTML(zoneName(report.zone_id))}</b><small class="report-meta">${escapeHTML(timeAgo(report.created_at))} · ${escapeHTML(report.status)}</small></span><span class="severity-badge ${escapeHTML(level)}">${escapeHTML(report.severity)}</span></article>`;
    }).join("");
    root.innerHTML = markup;
    residentRoot.innerHTML = markup;
  }

  function renderMunicipalQueue(reports) {
    const queue = $("#municipalQueue");
    const metrics = $("#municipalQueueMetrics");
    const counts = { Received: 0, Reviewing: 0, "Team dispatched": 0, Resolved: 0 };
    reports.forEach((report) => {
      if (Object.prototype.hasOwnProperty.call(counts, report.status)) counts[report.status] += 1;
    });
    metrics.innerHTML = `<span><b>${counts.Received}</b> Received</span><span><b>${counts.Reviewing}</b> Reviewing</span><span><b>${counts["Team dispatched"]}</b> Dispatched</span><span><b>${counts.Resolved}</b> Resolved</span>`;
    if (!reports.length) {
      queue.innerHTML = '<div class="empty-state">Reports will appear here when residents submit them.</div>';
      return;
    }
    const statuses = ["Received", "Reviewing", "Team dispatched", "Resolved"];
    queue.innerHTML = reports.map((report) => {
      const options = statuses.map((status) => `<option value="${status}"${status === report.status ? " selected" : ""}>${status}</option>`).join("");
      const level = String(report.severity || "Medium").toLowerCase();
      return `<article class="municipal-queue-row" data-report="${report.id}"><div class="queue-issue"><span class="report-icon-box">⌁</span><span><b>${escapeHTML(report.issue_type)} · ${escapeHTML(zoneName(report.zone_id))}</b><small>Report #${report.id} · ${escapeHTML(timeAgo(report.created_at))}</small></span></div><p class="queue-detail">${escapeHTML(report.details)}</p><span class="severity-badge ${escapeHTML(level)}">${escapeHTML(report.severity)}</span><label class="queue-status-control"><span>STATUS</span><select aria-label="Status for report ${report.id}">${options}</select></label><button type="button" class="queue-save">Update</button><span class="queue-feedback" role="status" aria-live="polite"></span></article>`;
    }).join("");
    $$(".municipal-queue-row", queue).forEach((row) => {
      $(".queue-save", row).addEventListener("click", async () => {
        const button = $(".queue-save", row);
        const feedback = $(".queue-feedback", row);
        button.disabled = true;
        feedback.textContent = "Saving…";
        try {
          await api(`/api/reports/${row.dataset.report}/status`, {
            method: "PATCH",
            body: JSON.stringify({ status: $(".queue-status-control select", row).value }),
          });
          feedback.textContent = "Saved";
          await refreshOverview();
        } catch (error) {
          feedback.textContent = error.message || "Update failed";
        } finally {
          button.disabled = false;
        }
      });
    });
  }

  function renderForecast(weather) {
    const chart = $("#rainChart");
    const config = {
      flood: { title: "Rainfall outlook", short: "RAIN", field: "precipitation_mm", unit: "mm", foot: "Peak district precipitation · probability in tooltip" },
      heat: { title: "Feels-like heat outlook", short: "FEELS LIKE", field: "apparent_temperature_c", unit: "°C", foot: "Highest district apparent temperature each hour" },
      hotwind: { title: "Hot-dry wind outlook", short: "HOT-DRY", field: "hot_wind_score", unit: "idx", foot: "Simplified heat + wind + dryness indicator" },
      wind: { title: "Wind gust outlook", short: "GUST", field: "wind_gust_kmh", unit: "km/h", foot: "Highest modeled district gust each hour" },
      cold: { title: "Cool-night outlook", short: "LOW TEMP", field: "cold_min_c", unit: "°C", foot: "Lowest modeled district temperature each hour" },
    }[state.layer];
    $("#forecastTitle").textContent = config.title;
    $("#forecastWindow").textContent = "NEXT 24 HOURS";
    $("#forecastFoot").textContent = config.foot;
    chart.setAttribute("aria-label", `${config.title}, next 24 hours`);
    if (!weather.available || !weather.hours?.length) {
      chart.innerHTML = '<div class="empty-state" style="width:100%">Forecast is unavailable while offline.</div>';
      return;
    }
    const hours = weather.hours.filter((hour, index) => index % 2 === 0);
    const values = hours.map((hour) => hour[config.field]).filter((value) => value !== null && value !== undefined && value !== "").map(Number).filter(Number.isFinite);
    const low = Math.min(...values);
    const high = Math.max(...values);
    chart.innerHTML = hours.map((hour) => {
      const rawAmount = hour[config.field];
      const amount = Number(rawAmount);
      const valid = rawAmount !== null && rawAmount !== undefined && rawAmount !== "" && Number.isFinite(amount);
      const height = valid ? (state.layer === "flood" ? Math.max(4, (amount / Math.max(1, high)) * 68) : 12 + ((amount - low) / Math.max(1, high - low)) * 56) : 4;
      const time = String(hour.time || "").slice(11, 16);
      const display = valid ? amount.toFixed(state.layer === "wind" || state.layer === "hotwind" ? 0 : 1) : "—";
      const extra = state.layer === "flood" ? ` · ${Number(hour.probability_pct) || 0}% chance` : "";
      return `<div class="rain-hour" title="${escapeHTML(time)} · ${display} ${config.unit}${extra}"><b>${display}</b><div class="bar-area"><span class="rain-bar" style="height:${height}px;opacity:${!valid || amount === 0 ? .22 : .95}"></span></div><em>${escapeHTML(time)}</em></div>`;
    }).join("");
  }

  function renderZoneSelect() {
    const select = $("#zoneSelect");
    const previous = select.value;
    select.innerHTML = '<option value="">Select a district</option>' + state.zones
      .slice().sort((a, b) => a.name.localeCompare(b.name))
      .map((zone) => `<option value="${escapeHTML(zone.id)}">${escapeHTML(zone.name)}</option>`).join("");
    if (state.zones.some((zone) => zone.id === previous)) select.value = previous;
  }

  function renderPlanningSummary(zones) {
    const high = zones.filter((zone) => ["High", "Severe"].includes(zone.risk_level)).length;
    const elevated = zones.filter((zone) => zone.risk_level === "Elevated").length;
    const mean = zones.length ? Math.round(zones.reduce((total, zone) => total + zone.score, 0) / zones.length) : 0;
    $("#planningSummary").innerHTML = `<article class="planning-stat"><span>DISTRICTS HIGH OR SEVERE</span><b>${high}<small>of ${zones.length} districts</small></b></article><article class="planning-stat"><span>DISTRICTS ELEVATED</span><b>${elevated}<small>districts</small></b></article><article class="planning-stat"><span>AVERAGE SCREENING SCORE</span><b>${mean}<small>out of 100</small></b></article>`;
  }

  function renderPlanningTable(zones) {
    const body = $("#planningTable");
    body.innerHTML = zones.map((zone) => {
      const level = riskKey(zone.risk_level);
      return `<tr><td>${escapeHTML(zone.name)}</td><td><span class="level-pill ${level}">${escapeHTML(zone.risk_level)}</span></td><td><span class="score-cell"><b>${zone.score}</b><span class="score-track"><i style="width:${zone.score}%"></i></span></span></td><td><span class="input-factor">${Math.round(zone.vulnerability * 100)}<span> / 100</span></span></td><td><span class="input-factor">${Math.round(zone.drainage_stress * 100)}<span> / 100</span></span></td></tr>`;
    }).join("");
    renderPlanningSummary(zones);
  }

  function populateDistrictOptions(select, selectedId, includeBlank = false) {
    if (!select) return;
    const previous = selectedId || select.value;
    const blank = includeBlank ? '<option value="">Choose a district</option>' : "";
    select.innerHTML = blank + state.zones.slice().sort((a, b) => a.name.localeCompare(b.name))
      .map((zone) => `<option value="${escapeHTML(zone.id)}">${escapeHTML(zone.name)}</option>`).join("");
    if (state.zones.some((zone) => zone.id === previous)) select.value = previous;
    else if (includeBlank) select.value = "";
  }

  function setAuthMode(mode) {
    state.authMode = mode === "register" ? "register" : "login";
    const registering = state.authMode === "register";
    $("#loginForm").hidden = registering;
    $("#registerForm").hidden = !registering;
    [["#loginModeButton", !registering], ["#registerModeButton", registering]].forEach(([selector, active]) => {
      const button = $(selector);
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    $("#loginFeedback").textContent = "";
    $("#registerFeedback").textContent = "";
  }

  function updateNotificationStatus() {
    const status = $("#notificationStatus");
    if (!status) return;
    if (!window.isSecureContext || !("Notification" in window)) {
      status.textContent = "Browser alerts need HTTPS (or localhost). Live alert checks run while this page is open.";
    } else if (Notification.permission === "granted") {
      status.textContent = "Browser alerts are enabled. FloodLens checks your district while this page is open.";
    } else if (Notification.permission === "denied") {
      status.textContent = "Browser notifications are blocked in site settings. In-app alerts can still appear here.";
    } else {
      status.textContent = "Enable browser notifications to see a device alert while FloodLens is open.";
    }
  }

  function renderAccountPage() {
    populateDistrictOptions($("#registerDistrict"), "", true);
    const signedIn = Boolean(state.user);
    $("#authPanel").hidden = signedIn;
    $("#accountDashboard").hidden = !signedIn;
    if (!signedIn) {
      $("#accountTabLabel").textContent = "Account";
      setAuthMode(state.authMode);
      return;
    }
    const user = state.user;
    const initials = String(user.display_name || user.email || "FL").split(/[\s@._-]+/).filter(Boolean).slice(0, 2).map((part) => part[0].toUpperCase()).join("") || "FL";
    $("#accountInitials").textContent = initials;
    $("#accountName").textContent = user.display_name;
    $("#accountEmail").textContent = user.email;
    $("#accountTabLabel").textContent = user.display_name.split(/\s+/)[0] || "Account";
    populateDistrictOptions($("#alertDistrict"), user.alerts.zone_id);
    $("#rainAlertsEnabled").checked = Boolean(user.alerts.rain_enabled);
    $("#heatAlertsEnabled").checked = Boolean(user.alerts.heat_enabled);
    $("#rainThreshold").value = String(user.alerts.rain_threshold_mm_6h);
    $("#heatThreshold").value = String(user.alerts.heat_threshold_c);
    updateNotificationStatus();
  }

  function renderActiveAlerts() {
    const list = $("#activeAlerts");
    if (!list) return;
    if (!state.user) {
      list.innerHTML = '<div class="empty-state">Sign in to see alert matches for your district.</div>';
      $("#weatherAlertToast").hidden = true;
      state.activeToastId = null;
      return;
    }
    if (!state.alerts.length) {
      list.innerHTML = '<div class="empty-state">No alert conditions currently match your settings.</div>';
    } else {
      list.innerHTML = state.alerts.map((alert) => `<article class="account-alert-item"><b>${escapeHTML(alert.title)}</b><span>${escapeHTML(alert.detail)}</span></article>`).join("");
    }
    const toastAlert = state.alerts.find((alert) => !state.dismissedAlertIds.has(alert.id));
    const toast = $("#weatherAlertToast");
    if (!toastAlert) {
      toast.hidden = true;
      state.activeToastId = null;
      return;
    }
    state.activeToastId = toastAlert.id;
    $("#weatherAlertTitle").textContent = toastAlert.title;
    $("#weatherAlertDetail").textContent = toastAlert.detail;
    toast.hidden = false;
  }

  async function maybeSendBrowserNotifications(alerts) {
    if (!window.isSecureContext || !("Notification" in window) || Notification.permission !== "granted") return;
    for (const alert of alerts) {
      const key = `floodlens-alert:${state.user.id}:${alert.type}:${alert.zone_id}`;
      let lastSent = 0;
      try { lastSent = Number(localStorage.getItem(key)) || 0; } catch { /* Browser storage may be disabled. */ }
      if (Date.now() - lastSent < 6 * 60 * 60 * 1000) continue;
      const options = { body: alert.detail, tag: `floodlens-${alert.type}-${alert.zone_id}`, icon: "/assets/icon.svg" };
      try {
        const registration = "serviceWorker" in navigator ? await navigator.serviceWorker.getRegistration() : null;
        if (registration?.showNotification) await registration.showNotification(alert.title, options);
        else new Notification(alert.title, options);
        try { localStorage.setItem(key, String(Date.now())); } catch { /* Notification still appeared. */ }
      } catch (error) {
        console.info("Browser notification could not be shown", error);
      }
    }
  }

  async function refreshAccountAlerts() {
    if (!state.user) {
      state.alerts = [];
      renderActiveAlerts();
      return;
    }
    try {
      const data = await api("/api/auth/alerts");
      state.alerts = data.alerts || [];
      renderActiveAlerts();
      updateNotificationStatus();
      if (data.available) await maybeSendBrowserNotifications(state.alerts);
    } catch (error) {
      if (error.message.includes("Sign in")) {
        state.user = null;
        state.alerts = [];
        renderAccountPage();
        renderActiveAlerts();
      } else {
        console.info("District alert refresh was unavailable", error);
      }
    }
  }

  async function submitLogin(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const feedback = $("#loginFeedback");
    const button = $("#loginButton");
    if (!form.reportValidity()) return;
    const values = Object.fromEntries(new FormData(form).entries());
    button.disabled = true;
    feedback.textContent = "Signing in…";
    feedback.classList.remove("error");
    try {
      const data = await api("/api/auth/login", { method: "POST", body: JSON.stringify(values) });
      state.user = data.user;
      state.alerts = [];
      renderAccountPage();
      feedback.textContent = data.message;
      await refreshAccountAlerts();
    } catch (error) {
      feedback.textContent = error.message || "Could not sign in.";
      feedback.classList.add("error");
    } finally {
      button.disabled = false;
    }
  }

  async function submitRegistration(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const feedback = $("#registerFeedback");
    const button = $("#registerButton");
    if (!form.reportValidity()) return;
    const values = Object.fromEntries(new FormData(form).entries());
    button.disabled = true;
    feedback.textContent = "Creating account…";
    feedback.classList.remove("error");
    try {
      const data = await api("/api/auth/register", { method: "POST", body: JSON.stringify(values) });
      state.user = data.user;
      state.alerts = [];
      renderAccountPage();
      await refreshAccountAlerts();
    } catch (error) {
      feedback.textContent = error.message || "Could not create account.";
      feedback.classList.add("error");
    } finally {
      button.disabled = false;
    }
  }

  async function savePreferences(event) {
    event.preventDefault();
    const button = $("#savePreferencesButton");
    const feedback = $("#preferencesFeedback");
    const values = {
      zone_id: $("#alertDistrict").value,
      rain_enabled: $("#rainAlertsEnabled").checked,
      heat_enabled: $("#heatAlertsEnabled").checked,
      rain_threshold_mm_6h: Number($("#rainThreshold").value),
      heat_threshold_c: Number($("#heatThreshold").value),
    };
    button.disabled = true;
    feedback.classList.remove("error");
    feedback.textContent = "Saving…";
    try {
      const data = await api("/api/auth/preferences", { method: "PATCH", body: JSON.stringify(values) });
      state.user = data.user;
      renderAccountPage();
      feedback.textContent = data.message;
      await refreshAccountAlerts();
    } catch (error) {
      feedback.textContent = error.message || "Could not save alert settings.";
      feedback.classList.add("error");
    } finally {
      button.disabled = false;
    }
  }

  async function enableBrowserNotifications() {
    const status = $("#notificationStatus");
    if (!state.user) {
      status.textContent = "Sign in first to enable your district alerts.";
      return;
    }
    if (!window.isSecureContext || !("Notification" in window)) {
      updateNotificationStatus();
      return;
    }
    const permission = await Notification.requestPermission();
    updateNotificationStatus();
    if (permission === "granted") await refreshAccountAlerts();
  }

  async function refreshOverview() {
    const button = $("#refreshButton");
    button.disabled = true;
    button.classList.add("spinning");
    try {
      const data = await api("/api/overview", { headers: { "Cache-Control": "no-cache" } });
      const previousUserId = state.user?.id || null;
      const auth = await api("/api/auth/me");
      state.user = auth.user || null;
      renderOverview(data);
      if (!state.user || previousUserId !== state.user.id) renderAccountPage();
      await refreshAccountAlerts();
    } catch (error) {
      setConnection(false, "API unavailable");
      $("#weatherStatus").textContent = "Could not reach the FloodLens backend. Check that the server is running.";
      $("#updatedAt").textContent = "Connection failed";
      console.error("FloodLens overview error", error);
    } finally {
      button.disabled = false;
      button.classList.remove("spinning");
    }
  }

  let scenarioTimer = null;
  async function runScenario() {
    const value = Number($("#rainfallSlider").value);
    $("#rainfallValue").textContent = String(value);
    $("#scenarioStatus").textContent = "Updating…";
    try {
      const data = await api("/api/simulation", { method: "POST", body: JSON.stringify({ rainfall_mm_h: value }) });
      state.scenarioZones = data.zones;
      $("#scenarioHighCount").textContent = String(data.summary.high_attention_count);
      $("#scenarioStatus").textContent = "What-if only";
      renderPlanningTable(data.zones);
    } catch (error) {
      $("#scenarioStatus").textContent = "Scenario unavailable";
      console.error("FloodLens scenario error", error);
    }
  }

  function setView(viewName) {
    const views = { monitor: "monitorView", resident: "residentView", planning: "planningView", account: "accountView" };
    if (!views[viewName]) return;
    $$(".view-tab").forEach((button) => button.classList.toggle("active", button.dataset.view === viewName));
    Object.entries(views).forEach(([name, id]) => {
      const panel = document.getElementById(id);
      const active = name === viewName;
      panel.classList.toggle("active", active);
      panel.hidden = !active;
    });
    if (viewName === "planning") runScenario();
    if (viewName === "account") renderAccountPage();
    if (viewName === "monitor" && state.map) window.setTimeout(() => state.map.invalidateSize(), 80);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function setupNavigation() {
    $$(".view-tab").forEach((button) => button.addEventListener("click", () => setView(button.dataset.view)));
    $$('[data-goto]').forEach((button) => button.addEventListener("click", () => setView(button.dataset.goto)));
    $("#refreshButton").addEventListener("click", refreshOverview);
    $("#mapReset").addEventListener("click", () => {
      state.selectedZone = state.zones[0]?.id || null;
      renderMap(state.zones);
      if (state.map) state.map.fitBounds([[15.65, 76.85], [20.15, 81.85]], { padding: [18, 18], animate: true });
    });
    $("#dismissWeatherAlert").addEventListener("click", () => {
      if (state.activeToastId) state.dismissedAlertIds.add(state.activeToastId);
      renderActiveAlerts();
    });
    $$(".signal-choice").forEach((button) => button.addEventListener("click", () => setLayer(button.dataset.layer)));
    $("#rainfallSlider").addEventListener("input", () => {
      $("#rainfallValue").textContent = $("#rainfallSlider").value;
      window.clearTimeout(scenarioTimer);
      scenarioTimer = window.setTimeout(runScenario, 180);
    });
    const textarea = $('#reportForm textarea[name="details"]');
    textarea.addEventListener("input", () => { $("#charCount").textContent = `${textarea.value.length} / 600`; });
  }

  function setupAccount() {
    $$("[data-auth-mode]").forEach((button) => button.addEventListener("click", () => setAuthMode(button.dataset.authMode)));
    $("#loginForm").addEventListener("submit", submitLogin);
    $("#registerForm").addEventListener("submit", submitRegistration);
    $("#alertPreferencesForm").addEventListener("submit", savePreferences);
    $("#enableNotifications").addEventListener("click", enableBrowserNotifications);
    $("#logoutButton").addEventListener("click", async () => {
      const button = $("#logoutButton");
      button.disabled = true;
      try {
        await api("/api/auth/logout", { method: "POST" });
        state.user = null;
        state.alerts = [];
        renderAccountPage();
        renderActiveAlerts();
      } catch (error) {
        $("#preferencesFeedback").textContent = error.message || "Could not sign out.";
        $("#preferencesFeedback").classList.add("error");
      } finally {
        button.disabled = false;
      }
    });
  }

  function setupReportForm() {
    $("#reportForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = event.currentTarget;
      if (!form.reportValidity()) return;
      const values = Object.fromEntries(new FormData(form).entries());
      const button = $("#submitReport");
      const feedback = $("#formFeedback");
      button.disabled = true;
      feedback.classList.remove("error");
      feedback.textContent = "Sending report…";
      try {
        const result = await api("/api/reports", { method: "POST", body: JSON.stringify(values) });
        feedback.textContent = result.message || "Report shared successfully.";
        form.reset();
        $("#charCount").textContent = "0 / 600";
        await refreshOverview();
      } catch (error) {
        feedback.textContent = error.message || "Could not submit the report. Try again.";
        feedback.classList.add("error");
      } finally {
        button.disabled = false;
      }
    });
  }

  function setupInstallPrompt() {
    window.addEventListener("beforeinstallprompt", (event) => {
      event.preventDefault();
      state.installPrompt = event;
      $("#installButton").hidden = false;
    });
    $("#installButton").addEventListener("click", async () => {
      if (!state.installPrompt) return;
      state.installPrompt.prompt();
      await state.installPrompt.userChoice;
      state.installPrompt = null;
      $("#installButton").hidden = true;
    });
    if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost" || location.hostname === "127.0.0.1")) {
      navigator.serviceWorker.register("/sw.js").catch((error) => console.info("Offline shell was not registered", error));
    }
  }

  setupNavigation();
  setupAccount();
  setupReportForm();
  setupInstallPrompt();
  updateFieldClock();
  window.setInterval(updateFieldClock, 1000);
  refreshOverview();
  window.setInterval(refreshOverview, 5 * 60 * 1000);
})();
