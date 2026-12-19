// Clear Air Window - Main Application Logic
// All weather, air quality, forecast and comparison data comes from the Clear Air Window API.

const API_BASE = window.SARDI_API_BASE || "/";

const state = {
    currentLocation: null,
    currentWeather: null,
    currentAirQuality: null,
    forecastHours: [],
    comparisonItems: [],
    selectedView: "dashboard",
    init: false,
};

// DOM Elements
const elements = {
    // Dashboard
    dashUpdated: document.getElementById("dash-updated"),
    dashLocation: document.getElementById("dash-location"),
    dashTemp: document.getElementById("dash-temp"),
    dashAqi: document.getElementById("dash-aqi"),
    dashPm25: document.getElementById("dash-pm25"),
    dashWind: document.getElementById("dash-wind"),
    dashCondition: document.getElementById("dash-condition"),
    dashRecommendation: document.getElementById("dash-recommendation"),
    dashBestWindow: document.getElementById("dash-best-window"),
    dashReliability: document.getElementById("dash-reliability"),

    // Grounds
    addGroundForm: document.getElementById("add-ground-form"),
    groundName: document.getElementById("ground-name"),
    groundCity: document.getElementById("ground-city"),
    groundLat: document.getElementById("ground-lat"),
    groundLon: document.getElementById("ground-lon"),
    groundDesc: document.getElementById("ground-desc"),
    groundList: document.getElementById("ground-list"),
    groundCount: document.getElementById("ground-count"),

    // Compare
    btnRunCompare: document.getElementById("btn-run-compare"),
    compareResults: document.getElementById("compare-results"),

    // Forecast
    forecastLocation: document.getElementById("forecast-location"),
    forecastChart: document.getElementById("forecast-chart"),
    forecastTimeline: document.getElementById("forecast-timeline"),

    // Reliability
    reliabilityContent: document.getElementById("reliability-content"),

    // Settings
    settingsLat: document.getElementById("settings-lat"),
    settingsLon: document.getElementById("settings-lon"),
    btnSaveSettings: document.getElementById("btn-save-settings"),
    settingsDataInfo: document.getElementById("settings-data-info"),

    // Loading
    loadingOverlay: document.getElementById("loading-overlay"),
    loadingText: document.getElementById("loading-text"),
};

// State keys for localStorage
const STORAGE_KEYS = {
    lastLocation: "clear_air_window_last_location",
    savedGrounds: "clear_air_window_grounds",
    settings: "clear_air_window_settings",
};

// View navigation
function navigateTo(view) {
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    document.querySelectorAll(".nav-btn").forEach((btn) => btn.classList.remove("active"));
    document.getElementById(`view-${view}`).classList.add("active");
    document.querySelector(`nav .nav-btn[data-view="${view}"]`).classList.add("active");
    state.selectedView = view;
    updateGroundCount();
    hideLoading();
}

// Format helpers
function formatValue(value, unit) {
    if (value === null || value === undefined || isNaN(value)) return "--";
    if (typeof value === "string" && value.length === 0) return "--";
    return `${value}${unit}`;
}

function formatAqi(aqi) {
    if (aqi === null || aqi === undefined || isNaN(aqi)) return "--";
    return `${Number(aqi)}`;
}

function formatPercent(value) {
    if (value === null || value === undefined || isNaN(value)) return "--";
    return `${Math.round(value)}%`;
}

function formatTime(timeStr) {
    if (!timeStr || String(timeStr).length < 10) return "--";
    const hour = Number(String(timeStr).slice(11, 13));
    if (Number.isNaN(hour)) return "--";
    if (hour === 0) return "12 AM";
    if (hour === 12) return "12 PM";
    return hour > 12 ? `${hour - 12} PM` : `${hour} AM`;
}

function formatDate(isoStr) {
    if (!isoStr) return "--";
    try {
        const d = new Date(isoStr);
        if (isNaN(d.getTime())) return "--";
        return `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}/${d.getFullYear()}`;
    } catch {
        return "--";
    }
}

// Show loading
function showLoading(text = "Loading...") {
    state.loading = true;
    elements.loadingOverlay.hidden = false;
    elements.loadingText.textContent = text;
}

// Hide loading
function hideLoading() {
    state.loading = false;
    elements.loadingOverlay.hidden = true;
}

// Update dashboard current conditions
function updateDashboardConditions() {
    if (!state.currentWeather && !state.currentAirQuality) {
        showDashboardLoading("conditions");
        return;
    }

    const weather = state.currentWeather;
    const aq = state.currentAirQuality;

    elements.dashUpdated.textContent = `Updated ${formatDate(aq?.fetched_at)}`;
    elements.dashLocation.textContent = state.currentLocation?.name || "--";

    elements.dashTemp.textContent = formatValue(weather?.temperature_c, "°C");
    elements.dashAqi.textContent = aq?.us_aqi !== null && aq?.us_aqi !== undefined ? `AQI ${Number(aq.us_aqi)}` : "--";
    elements.dashPm25.textContent = formatValue(aq?.pm2_5, " µg/m³");
    elements.dashWind.textContent = formatValue(weather?.wind_speed_kmh, " km/h");
    elements.dashCondition.textContent = weather?.condition || "--";

    hideDashboardLoading("conditions");
}

// Show/hide dashboard loading
function showDashboardLoading(section) {
    const el = elements.dashRecommendation;
    if (section === "conditions") {
        el.innerHTML = `<p class="loading-text">Checking conditions...</p>`;
    }
}

function hideDashboardLoading(section) {}

// Update recommendation
function updateRecommendation() {
    if (!state.currentWeather || !state.currentAirQuality) {
        elements.dashRecommendation.innerHTML = `<p class="loading-text">Loading recommendation...</p>`;
        return;
    }

    const weather = state.currentWeather;
    const aq = state.currentAirQuality;
    const aqi = aq.us_aqi;

    let recHtml = "";
    let recClass = "";
    let reasons = [];
    let explanation = "";

    if (aqi === null || aqi === undefined) {
        recClass = "limited_info";
        recHtml = `<span class="rec-type limited_info">Limited information</span>`;
        reasons.push("Air quality data is not available right now.");
        reasons.push("Recommendations use weather data only.");
        explanation = "Air quality data is not available. This is a modelled forecast from Open-Meteo. Conditions may vary. Check before outdoor activity.";
    } else {
        const aqiNum = Number(aqi);
        if (aqiNum <= 50) {
            recClass = "relatively_better";
            recHtml = `<span class="rec-type relatively_better">Relatively better conditions</span>`;
            reasons.push(`Air quality is Good (US AQI ${aqiNum}).`);
            reasons.push("Air quality is relatively good for outdoor activity.");
            explanation = `Great conditions for outdoor practice! Air quality is good and the temperature feels comfortable. Stay hydrated.`;
        } else if (aqiNum <= 100) {
            recClass = "relatively_better";
            recHtml = `<span class="rec-type relatively_better">Relatively better conditions</span>`;
            reasons.push(`Air quality is Moderate (US AQI ${aqiNum}).`);
            reasons.push("Air quality is moderate. Take normal precautions.");
            explanation = `Conditions are acceptable for outdoor practice. Monitor air quality and keep duration moderate.`;
        } else if (aqiNum <= 150) {
            recClass = "caution";
            recHtml = `<span class="rec-type caution">Conditions requiring caution</span>`;
            reasons.push(`Air quality is Unhealthy for sensitive groups (US AQI ${aqiNum}).`);
            reasons.push("Limit outdoor time, especially for children and sensitive individuals.");
            explanation = `Use caution for outdoor practice. Limit duration, take frequent breaks, and ensure sensitive individuals are monitored.`;
        } else if (aqiNum <= 200) {
            recClass = "postpone";
            recHtml = `<span class="rec-type postpone">Consider another time or location</span>`;
            reasons.push(`Air quality is Unhealthy (US AQI ${aqiNum}).`);
            reasons.push("Consider postponing outdoor practice or moving indoors.");
            explanation = `Air quality is unhealthy. Consider moving the practice indoors or to a location with better conditions.`;
        } else {
            recClass = "postpone";
            recHtml = `<span class="rec-type postpone">Consider another time or location</span>`;
            reasons.push(`Air quality is Very Unhealthy (US AQI ${aqiNum}).`);
            reasons.push("Move activity indoors where possible.");
            explanation = `Air quality is very unhealthy. Consider postponing outdoor practice and moving activities indoors.`;
        }

        // Add temperature note
        if (weather && weather.temperature_c !== null) {
            const temp = Number(weather.temperature_c);
            if (temp < 5) {
                reasons.push(`Temperature is low (${temp}°C). Dress warmly.`);
            } else if (temp > 35) {
                reasons.push(`Temperature is high (${temp}°C). Stay hydrated.`);
            }
        }

        // Add wind note
        if (weather && weather.wind_speed_kmh !== null) {
            const wind = Number(weather.wind_speed_kmh);
            if (wind > 30) {
                reasons.push(`Wind is strong (${wind} km/h).`);
            }
        }

        explanation = `${RECOMMENDATION_LABELS[recClass]}. Score assessment completed. This is a relative comparison, not a guarantee of safe conditions.`;
    }

    elements.dashRecommendation.innerHTML = `
        <div class="rec-type ${recClass}" style="--rec-type: ${recClass}">${recHtml}</div>
        ${reasons.map(r => `<div class="rec-reasons"><li>${r}</li></div>`).join("")}
        <div class="rec-explanation">${explanation}</div>
    `;
}

// Update best window
function updateBestWindow() {
    if (!state.forecastHours || state.forecastHours.length === 0) {
        elements.dashBestWindow.innerHTML = `<p class="loading-text">Loading...</p>`;
        return;
    }

    // Find the most comfortable hours using rules
    // Look for consecutive hours with good conditions
    let bestStart = "--";
    let bestEnd = "--";

    // Simple approach: look for the hour with the best AQI and comfortable temp
    let bestScore = -1;
    let bestIdx = -1;

    for (let i = 0; i < state.forecastHours.length; i++) {
        const hour = state.forecastHours[i];
        let score = 0;

        // Score based on AQI
        if (hour.aqi !== null && hour.aqi !== undefined) {
            const aqi = Number(hour.aqi);
            if (aqi <= 50) score += 30;
            else if (aqi <= 100) score += 15;
            else if (aqi <= 150) score += 5;
            else score -= 20;
        } else {
            score -= 10; // Missing AQI
        }

        // Score based on temperature (15-30°C is ideal)
        if (hour.temperature_c !== null && hour.temperature_c !== undefined) {
            const temp = Number(hour.temperature_c);
            if (temp >= 15 && temp <= 30) score += 20;
            else if (temp >= 5 && temp < 15) score += 5;
            else if (temp > 30 && temp <= 35) score += 5;
            else if (temp < 5 || temp > 35) score -= 10;
        }

        // Score based on wind
        if (hour.wind_speed_kmh !== null && hour.wind_speed_kmh !== undefined) {
            const wind = Number(hour.wind_speed_kmh);
            if (wind <= 15) score += 10;
            else if (wind > 30) score -= 10;
        }

        if (score > bestScore) {
            bestScore = score;
            bestIdx = i;
        }
    }

    if (bestIdx >= 0 && bestIdx < state.forecastHours.length) {
        const startHour = state.forecastHours[bestIdx];
        bestStart = formatTime(startHour.time);
        
        // Find a reasonable end window (next 1-2 hours with good conditions)
        for (let j = bestIdx + 1; j < Math.min(bestIdx + 3, state.forecastHours.length); j++) {
            const endHour = state.forecastHours[j];
            if (endHour && endHour.time && String(endHour.time).length >= 13) {
                bestEnd = formatTime(endHour.time);
                break;
            }
        }
    }

    if (bestStart !== "--") {
        elements.dashBestWindow.innerHTML = `
            <div class="best-window-time">${bestStart}${bestEnd !== "--" ? ` – ${bestEnd}` : ""}</div>
            <div class="best-window-note">Relatively more comfortable for practice.</div>
            <p class="best-window-note" style="font-style: italic; color: #8a9bb5;">
                This is not a guarantee of safe outdoor conditions. Check current data.
            </p>
        `;
    } else {
        elements.dashBestWindow.innerHTML = `
            <p class="loading-text">No comfortable window found in forecast</p>
        `;
    }
}

// Update reliability
function updateReliability() {
    if (!state.currentAirQuality && !state.currentWeather) {
        elements.dashReliability.innerHTML = `<p class="loading-text">Loading...</p>`;
        return;
    }

    const aq = state.currentAirQuality;
    const weather = state.currentWeather;
    const now = new Date();

    let relHtml = `
        <div class="rel-section">
            <h4>Data Source</h4>
            <p>Weather & Air Quality: Open-Meteo model forecast</p>
        </div>
        <div class="rel-section">
            <h4>Freshness</h4>
            <p>Weather data: ${weather && weather.time ? formatUpdated(weather.time) : "Unknown"}</p>
            <p>Air quality: ${aq && aq.time ? formatUpdated(aq.time) : "Unknown"}</p>
        </div>
    `;

    // Data source type
    relHtml += `
        <div class="rel-badge high">High confidence</div>
        <p class="rel-limitations">
            Air quality values are modelled forecasts from Open-Meteo, not direct station observations.
            Distance to monitoring stations cannot be verified from current data.
        </p>
    `;

    // Freshness
    if (aq && aq.time) {
        const aqAge = minutesSince(aq.time, now);
        relHtml += `<div class="rel-item"><span class="rel-label">Air quality age</span><span class="rel-value">${aqAge !== null ? `${aqAge} minutes` : "unknown"}</span></div>`;
    }

    if (weather && weather.time) {
        const weatherAge = minutesSince(weather.time, now);
        relHtml += `<div class="rel-item"><span class="rel-label">Weather age</span><span class="rel-value">${weatherAge !== null ? `${weatherAge} minutes` : "unknown"}</span></div>`;
    }

    elements.dashReliability.innerHTML = relHtml;
}

// Helper: format updated time
function formatUpdated(isoStr) {
    if (!isoStr) return "--";
    const d = new Date(isoStr);
    if (isNaN(d.getTime())) return "--";
    return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

// Helper: minutes since
function minutesSince(isoStr, now) {
    if (!isoStr) return null;
    try {
        const parsed = new Date(isoStr.replace("Z", "+00:00"));
        if (isNaN(parsed.getTime())) return null;
        const seconds = (now - parsed) / 1000;
        return Math.max(0, Math.round(seconds / 60));
    } catch {
        return null;
    }
}

// RECOMMENDATION LABELS - must match CSS
const RECOMMENDATION_LABELS = {
    relatively_better: "Relatively better conditions",
    caution: "Conditions requiring caution",
    limited_info: "Limited or unreliable information",
    postpone: "Consider another time or location",
};

// Add ground form handler
elements.addGroundForm.addEventListener("submit", async (e) => {
    e.preventDefault();

    const ground = {
        name: elements.groundName.value.trim(),
        city: elements.groundCity.value.trim(),
        latitude: Number(elements.groundLat.value),
        longitude: Number(elements.groundLon.value),
        description: elements.groundDesc.value.trim() || null,
    };

    // Validation
    if (!ground.name || !ground.city || isNaN(ground.latitude) || isNaN(ground.longitude)) {
        alert("Please fill in all required fields with valid values.");
        return;
    }

    if (Math.abs(ground.latitude) > 90 || Math.abs(ground.longitude) > 180) {
        alert("Coordinates are out of valid range.");
        return;
    }

    showLoading("Adding ground...");
    try {
        const response = await fetch(`${API_BASE}api/grounds`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(ground),
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || "Failed to add ground");
        }

        const created = await response.json();
        addGroundToList(created);
        elements.addGroundForm.reset();
        showToast(`Ground "${created.name}" added successfully!`);
    } catch (error) {
        console.error("Error adding ground:", error);
        alert(error.message || "Failed to add ground. Please try again.");
    } finally {
        hideLoading();
    }
});

// Add ground to DOM list
function addGroundToList(ground) {
    const item = document.createElement("div");
    item.className = "ground-item";
    item.innerHTML = `
        <div class="ground-item-header">
            <span class="ground-item-name">${escapeHtml(ground.name)}</span>
            <span class="ground-item-city">${escapeHtml(ground.city)}</span>
        </div>
        <div class="ground-item-coords">Lat: ${ground.latitude.toFixed(4)}, Lon: ${ground.longitude.toFixed(4)}</div>
        ${ground.description ? `<div class="ground-item-desc">${escapeHtml(ground.description)}</div>` : ""}
        <button class="btn-delete" onclick="deleteGround('${ground.id}')">Remove</button>
    `;

    elements.groundList.insertBefore(item, elements.groundList.firstChild);
    updateGroundCount();
}

// Delete ground
function deleteGround(groundId) {
    if (confirm("Are you sure you want to remove this ground?")) {
        fetch(`${API_BASE}api/grounds/${groundId}`, { method: "DELETE" })
            .then((res) => {
                if (!res.ok) alert("Failed to delete ground");
                else {
                    // Remove from DOM
                    const items = elements.groundList.querySelectorAll(".ground-item");
                    for (const item of items) {
                        if (item.querySelector(".ground-item-name").textContent.replace(" (Sample)", "") ===
                            groundId.replace("Ground_", "")) {
                            item.remove();
                            break;
                        }
                    }
                    updateGroundCount();
                    showToast("Ground removed.");
                }
            })
            .catch(() => alert("Error deleting ground"));
    }
}

// Update ground count
function updateGroundCount() {
    const count = elements.groundList.querySelectorAll(".ground-item").length;
    elements.groundCount.textContent = count;
}

// Show toast
function showToast(message) {
    // Create toast if not exists
    let toast = document.querySelector(".toast");
    if (!toast) {
        toast = document.createElement("div");
        toast.className = "toast";
        toast.style.position = "fixed";
        toast.style.bottom = "24px";
        toast.style.left = "50%";
        toast.style.transform = "translateX(-50%)";
        toast.style.background = "#0d1a2a";
        toast.style.color = "#e8f0fa";
        toast.style.padding = "12px 24px";
        toast.style.borderRadius = "8px";
        toast.style.zIndex = "1001";
        toast.style.boxShadow = "0 4px 12px rgba(0,0,0,0.3)";
        document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.style.opacity = "1";
    setTimeout(() => {
        toast.style.opacity = "0";
        setTimeout(() => toast.remove(), 500);
    }, 3000);
}

// Escape HTML
function escapeHtml(text) {
    if (typeof text !== "string") return String(text);
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

// Load saved grounds from localStorage
function loadSavedGrounds() {
    const saved = localStorage.getItem(STORAGE_KEYS.savedGrounds);
    if (saved) {
        const grounds = JSON.parse(saved);
        grounds.forEach(g => addGroundToList(g));
    }
    updateGroundCount();
}

// Save grounds to localStorage
function saveGrounds() {
    const items = elements.groundList.querySelectorAll(".ground-item");
    const grounds = [];
    items.forEach(item => {
        const name = item.querySelector(".ground-item-name")?.textContent || "";
        const city = item.querySelector(".ground-item-city")?.textContent || "";
        grounds.push({ name, city });
    });
    localStorage.setItem(STORAGE_KEYS.savedGrounds, JSON.stringify(grounds));
}

// Load settings from localStorage
function loadSettings() {
    const saved = localStorage.getItem(STORAGE_KEYS.settings);
    if (saved) {
        const s = JSON.parse(saved);
        elements.settingsLat.value = s.lat || "28.6139";
        elements.settingsLon.value = s.lon || "77.2090";
    }
    updateDataInfo();
}

// Save settings to localStorage
function saveSettings() {
    const lat = Number(elements.settingsLat.value);
    const lon = Number(elements.settingsLon.value);
    if (!isNaN(lat) && !isNaN(lon)) {
        localStorage.setItem(STORAGE_KEYS.settings, JSON.stringify({ lat, lon }));
        showToast("Settings saved!");
    } else {
        alert("Please enter valid coordinates.");
    }
}

// Update data info
function updateDataInfo() {
    if (!state.currentLocation) {
        elements.settingsDataInfo.textContent = "No location set.";
        return;
    }
    elements.settingsDataInfo.textContent = `Location: ${state.currentLocation.name} (lat: ${state.currentLocation.lat}, lon: ${state.currentLocation.lon})`;
}

// Fetch current conditions
async function fetchCurrentConditions(lat, lon) {
    showLoading("Fetching conditions...");
    try {
        const response = await fetch(`${API_BASE}api/weather?latitude=${lat}&longitude=${lon}&timezone=auto`);
        if (!response.ok) throw new Error("Weather API error");

        const weatherData = await response.json();
        state.currentWeather = weatherData.current;
        elements.dashTemp.textContent = formatValue(weatherData.current.temperature_c, "°C");
        elements.dashCondition.textContent = weatherData.current.condition || "--";

        // Fetch air quality
        const aqResponse = await fetch(`${API_BASE}api/air-quality?latitude=${lat}&longitude=${lon}&timezone=auto`);
        if (!aqResponse.ok) throw new Error("Air quality API error");

        const aqData = await aqResponse.json();
        state.currentAirQuality = aqData.current;
        elements.dashAqi.textContent = aqData.current.us_aqi !== null ? `AQI ${Number(aqData.current.us_aqi)}` : "--";
        elements.dashPm25.textContent = formatValue(aqData.current.pm2_5, " µg/m³");

        state.currentLocation = {
            name: `${weatherData.location?.city || "Current"}`, // We'll use the lat/lon for now
            lat,
            lon,
        };

        updateDashboardConditions();
        updateRecommendation();
        updateBestWindow();
        updateReliability();
        updateDataInfo();

        // Save location
        saveLocation(lat, lon);
    } catch (error) {
        console.error("Error fetching conditions:", error);
        showError("Failed to fetch data. Please check your location and try again.");
    } finally {
        hideLoading();
    }
}

// Save location
function saveLocation(lat, lon) {
    localStorage.setItem(STORAGE_KEYS.lastLocation, JSON.stringify({ lat, lon }));
    state.currentLocation = { name: "Current Location", lat, lon };
}

// Fetch reliability
async function fetchReliability(lat, lon) {
    try {
        const response = await fetch(`${API_BASE}api/reliability?latitude=${lat}&longitude=${lon}&timezone=auto`);
        if (!response.ok) throw new Error("Reliability API error");

        const data = await response.json();
        renderReliability(data);
    } catch (error) {
        console.error("Error fetching reliability:", error);
        elements.reliabilityContent.innerHTML = `<p class="loading-text">Reliability info unavailable</p>`;
    }
}

// Show error
function showError(message) {
    elements.dashRecommendation.innerHTML = `<p class="panel-warning">${message}</p>`;
    elements.dashBestWindow.innerHTML = `<p class="panel-warning">${message}</p>`;
    elements.dashReliability.innerHTML = `<p class="panel-warning">${message}</p>`;
}

// Initialize the app
function init() {
    // Check for saved state
    const savedLoc = localStorage.getItem(STORAGE_KEYS.lastLocation);
    const savedGrounds = localStorage.getItem(STORAGE_KEYS.savedGrounds);

    if (savedGrounds) loadSavedGrounds();
    if (savedLoc) {
        const loc = JSON.parse(savedLoc);
        elements.dashLocation.textContent = `${loc.name} (saved)`;
    }

    // Initialize views
    navigateTo("dashboard");

    // Set up view navigation
    document.querySelectorAll(".nav-btn").forEach((btn) => {
        btn.addEventListener("click", () => navigateTo(btn.dataset.view));
    });

    // Load weather for default location
    const defaultLat = Number(elements.settingsLat?.value) || 28.6139;
    const defaultLon = Number(elements.settingsLon?.value) || 77.2090;
    fetchCurrentConditions(defaultLat, defaultLon);
    fetchForecast(defaultLat, defaultLon);
    fetchReliability(defaultLat, defaultLon);
    loadSavedGrounds();

    // Save settings on change
    if (elements.settingsLat) {
        elements.settingsLat.addEventListener("change", saveSettings);
        elements.settingsLon.addEventListener("change", saveSettings);
    }

    if (elements.btnSaveSettings) {
        elements.btnSaveSettings.addEventListener("click", saveSettings);
    }
}

// Initialize immediately since script is at the end of body
if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
} else {
    init();
}

// API globals
window.fetchCurrentConditions = fetchCurrentConditions;
window.updateRecommendation = updateRecommendation;
window.updateBestWindow = updateBestWindow;
window.updateReliability = updateReliability;
window.updateDashboardConditions = updateDashboardConditions;
window.updateGroundCount = updateGroundCount;
window.showToast = showToast;
window.formatAqi = formatAqi;