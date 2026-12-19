// Clear Air Window - Main Application Logic

// Local run: "/". AWS Amplify: set window.CLEAR_AIR_API_BASE in config.js.
const API_BASE_RAW =
    (typeof window !== "undefined" && window.CLEAR_AIR_API_BASE) || "/";
const API_BASE = API_BASE_RAW.endsWith("/") ? API_BASE_RAW : API_BASE_RAW + "/";

function apiAssetUrl(url) {
    if (!url) return "";
    if (url.charAt(0) === "/" && API_BASE !== "/" && url.indexOf("/uploads/") === 0) {
        return API_BASE + url.slice(1);
    }
    return url;
}

const state = {
    currentLocation: null,
    locationOn: false,
    currentWeather: null,
    currentAirQuality: null,
    forecastHours: [],
    comparisonItems: [],
    selectedView: "dashboard",
    reliabilityData: null,
};

const elements = {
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
    addGroundForm: document.getElementById("add-ground-form"),
    groundName: document.getElementById("ground-name"),
    groundCity: document.getElementById("ground-city"),
    groundLat: document.getElementById("ground-lat"),
    groundLon: document.getElementById("ground-lon"),
    groundDesc: document.getElementById("ground-desc"),
    groundImageFile: document.getElementById("ground-image-file"),
    groundImageUrl: document.getElementById("ground-image-url"),
    imagePreview: document.getElementById("image-preview"),
    btnFindNearMe: document.getElementById("btn-find-near-me"),
    btnManualLocation: document.getElementById("btn-manual-location"),
    simGroundSelect: document.getElementById("sim-ground-select"),
    btnRunSimulator: document.getElementById("btn-run-simulator"),
    simResults: document.getElementById("sim-results"),
    planGroundSelect: document.getElementById("plan-ground-select"),
    planDate: document.getElementById("plan-date"),
    planTime: document.getElementById("plan-time"),
    planNotes: document.getElementById("plan-notes"),
    addPlanForm: document.getElementById("add-plan-form"),
    planList: document.getElementById("plan-list"),
    planCount: document.getElementById("plan-count"),
    groundList: document.getElementById("ground-list"),
    groundCount: document.getElementById("ground-count"),
    btnRunCompare: document.getElementById("btn-run-compare"),
    compareResults: document.getElementById("compare-results"),
    forecastLocation: document.getElementById("forecast-location"),
    forecastChart: document.getElementById("forecast-chart"),
    forecastTimeline: document.getElementById("forecast-timeline"),
    weatherScene: document.getElementById("weather-scene"),
    reliabilityContent: document.getElementById("reliability-content"),
    settingsLat: document.getElementById("settings-lat"),
    settingsLon: document.getElementById("settings-lon"),
    btnSaveSettings: document.getElementById("btn-save-settings"),
    settingsDataInfo: document.getElementById("settings-data-info"),
    settingsDataSummary: document.getElementById("settings-data-summary"),
    btnDeleteLocation: document.getElementById("btn-delete-location"),
    loadingOverlay: document.getElementById("loading-overlay"),
    loadingText: document.getElementById("loading-text"),
};

const STORAGE_KEYS = {
    lastLocation: "clear_air_window_last_location",
    savedGrounds: "clear_air_window_grounds",
    settings: "clear_air_window_settings",
};

function navigateTo(view) {
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    document.querySelectorAll(".nav-btn").forEach((btn) => btn.classList.remove("active"));
    var viewEl = document.getElementById("view-" + view);
    if (viewEl) viewEl.classList.add("active");
    var navBtn = document.querySelector('nav .nav-btn[data-view="' + view + '"]');
    if (navBtn) navBtn.classList.add("active");
    state.selectedView = view;
    updateGroundCount();
    hideLoading();

    if (view === "settings") {
        updateDataInfo();
    }
    if (view === "live") {
        initLiveView();
    }
    if (view === "map") {
        setTimeout(function () {
            initMap();
            if (mapInstance) mapInstance.invalidateSize();
        }, 100);
    }
}

function formatValue(value, unit) {
    if (value === null || value === undefined || isNaN(value)) return "--";
    if (typeof value === "string" && value.length === 0) return "--";
    return value + unit;
}

function distanceKm(lat1, lon1, lat2, lon2) {
    var R = 6371;
    var dLat = (lat2 - lat1) * Math.PI / 180;
    var dLon = (lon2 - lon1) * Math.PI / 180;
    var a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
        Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
        Math.sin(dLon / 2) * Math.sin(dLon / 2);
    var c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    return R * c;
}

function formatAqi(aqi) {
    if (aqi === null || aqi === undefined || isNaN(aqi)) return "--";
    return "" + Number(aqi);
}

function formatPercent(value) {
    if (value === null || value === undefined || isNaN(value)) return "--";
    return Math.round(value) + "%";
}

function formatTime(timeStr) {
    if (!timeStr || String(timeStr).length < 10) return "--";
    const hour = Number(String(timeStr).slice(11, 13));
    if (Number.isNaN(hour)) return "--";
    if (hour === 0) return "12 AM";
    if (hour === 12) return "12 PM";
    return hour > 12 ? (hour - 12) + " PM" : hour + " AM";
}

function formatDate(isoStr) {
    if (!isoStr) return "--";
    try {
        const d = new Date(isoStr);
        if (isNaN(d.getTime())) return "--";
        return String(d.getDate()).padStart(2, "0") + "/" + String(d.getMonth() + 1).padStart(2, "0") + "/" + d.getFullYear();
    } catch (e) {
        return "--";
    }
}

function showLoading(text) {
    if (text === undefined) text = "Loading...";
    state.loading = true;
    if (elements.loadingOverlay) elements.loadingOverlay.hidden = false;
    if (elements.loadingText) elements.loadingText.textContent = text;
}

function hideLoading() {
    state.loading = false;
    if (elements.loadingOverlay) elements.loadingOverlay.hidden = true;
}

function updateDashboardConditions() {
    if (!state.currentWeather && !state.currentAirQuality) return;

    const weather = state.currentWeather;
    const aq = state.currentAirQuality;

    if (elements.dashUpdated) elements.dashUpdated.textContent = "Updated " + formatDate(aq ? aq.fetched_at : null);
    if (elements.dashLocation) elements.dashLocation.textContent = (state.currentLocation && state.currentLocation.name) || "--";
    if (elements.dashTemp) elements.dashTemp.textContent = formatValue(weather ? weather.temperature_c : null, " °C");
    if (elements.dashAqi) elements.dashAqi.textContent = (aq && aq.us_aqi !== null && aq.us_aqi !== undefined) ? "AQI " + Number(aq.us_aqi) : "--";
    if (elements.dashPm25) elements.dashPm25.textContent = formatValue(aq ? aq.pm2_5 : null, " ug/m3");
    if (elements.dashWind) elements.dashWind.textContent = formatValue(weather ? weather.wind_speed_kmh : null, " km/h");
    if (elements.dashCondition) elements.dashCondition.textContent = (weather && weather.condition) || "--";

    // Update live AQI gauge
    var gaugeEl = document.getElementById("dash-gauge");
    var gaugeValueEl = document.getElementById("dash-gauge-value");
    var gaugeStatusEl = document.getElementById("dash-gauge-status");
    if (gaugeEl && aq && aq.us_aqi !== null && aq.us_aqi !== undefined) {
        var aqiNum = Number(aq.us_aqi);
        if (gaugeValueEl) gaugeValueEl.textContent = aqiNum;
        var color = "#66bb6a";
        var status = "Good";
        if (aqiNum > 200) { color = "#9c27b0"; status = "Very Unhealthy"; }
        else if (aqiNum > 150) { color = "#ef5350"; status = "Unhealthy"; }
        else if (aqiNum > 100) { color = "#ff9800"; status = "Unhealthy for Sensitive"; }
        else if (aqiNum > 50) { color = "#ffeb3b"; status = "Moderate"; }
        gaugeEl.style.borderColor = color;
        if (gaugeStatusEl) gaugeStatusEl.textContent = status;
    }
}

function updateRecommendation() {
    if (!state.currentWeather || !state.currentAirQuality) {
        if (elements.dashRecommendation) {
            elements.dashRecommendation.innerHTML = '<p class="loading-text">Loading recommendation...</p>';
        }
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
        recHtml = '<span class="rec-type limited_info">Limited information</span>';
        reasons.push("Air quality data is not available right now.");
        reasons.push("Recommendations use weather data only.");
        explanation = "Air quality data is not available. This is a modelled forecast from Open-Meteo. Conditions may vary. Check before outdoor activity.";
    } else {
        const aqiNum = Number(aqi);
        if (aqiNum <= 50) {
            recClass = "relatively_better";
            recHtml = '<span class="rec-type relatively_better">Relatively better conditions</span>';
            reasons.push("Air quality is Good (US AQI " + aqiNum + ").");
            reasons.push("Air quality is relatively good for outdoor activity.");
            explanation = "Great conditions for outdoor practice! Air quality is good and the temperature feels comfortable. Stay hydrated.";
        } else if (aqiNum <= 100) {
            recClass = "relatively_better";
            recHtml = '<span class="rec-type relatively_better">Relatively better conditions</span>';
            reasons.push("Air quality is Moderate (US AQI " + aqiNum + ").");
            reasons.push("Air quality is moderate. Take normal precautions.");
            explanation = "Conditions are acceptable for outdoor practice. Monitor air quality and keep duration moderate.";
        } else if (aqiNum <= 150) {
            recClass = "caution";
            recHtml = '<span class="rec-type caution">Conditions requiring caution</span>';
            reasons.push("Air quality is Unhealthy for sensitive groups (US AQI " + aqiNum + ").");
            reasons.push("Limit outdoor time, especially for children and sensitive individuals.");
            explanation = "Use caution for outdoor practice. Limit duration, take frequent breaks, and ensure sensitive individuals are monitored.";
        } else if (aqiNum <= 200) {
            recClass = "postpone";
            recHtml = '<span class="rec-type postpone">Consider another time or location</span>';
            reasons.push("Air quality is Unhealthy (US AQI " + aqiNum + ").");
            reasons.push("Consider postponing outdoor practice or moving indoors.");
            explanation = "Air quality is unhealthy. Consider moving the practice indoors or to a location with better conditions.";
        } else {
            recClass = "postpone";
            recHtml = '<span class="rec-type postpone">Consider another time or location</span>';
            reasons.push("Air quality is Very Unhealthy (US AQI " + aqiNum + ").");
            reasons.push("Move activity indoors where possible.");
            explanation = "Air quality is very unhealthy. Consider postponing outdoor practice and moving activities indoors.";
        }

        if (weather && weather.temperature_c !== null) {
            const temp = Number(weather.temperature_c);
            if (temp < 5) {
                reasons.push("Temperature is low (" + temp + "C). Dress warmly.");
            } else if (temp > 35) {
                reasons.push("Temperature is high (" + temp + "C). Stay hydrated.");
            }
        }

        if (weather && weather.wind_speed_kmh !== null) {
            const wind = Number(weather.wind_speed_kmh);
            if (wind > 30) {
                reasons.push("Wind is strong (" + wind + " km/h).");
            }
        }
    }

    if (elements.dashRecommendation) {
        elements.dashRecommendation.innerHTML = 
            '<div class="rec-type ' + recClass + '">' + recHtml + '</div>' +
            reasons.map(function (r) { return '<div class="rec-reasons"><li>' + r + '</li></div>'; }).join("") +
            '<div class="rec-explanation">' + explanation + '</div>';
    }
}

function updateBestWindow() {
    if (!state.locationOn || !state.currentLocation) {
        if (elements.dashBestWindow) {
            elements.dashBestWindow.innerHTML = '<p class="loading-text">Set location to see best practice window</p><div class="breeze"></div>';
        }
        return;
    }
    if (!state.forecastHours || state.forecastHours.length === 0) {
        if (elements.dashBestWindow) {
            elements.dashBestWindow.innerHTML = '<p class="loading-text">Loading forecast...</p><div class="breeze"></div>';
        }
        return;
    }

    let bestScore = -1;
    let bestIdx = -1;

    for (let i = 0; i < state.forecastHours.length; i++) {
        const hour = state.forecastHours[i];
        let score = 0;

        if (hour.aqi !== null && hour.aqi !== undefined) {
            const aqi = Number(hour.aqi);
            if (aqi <= 50) score += 30;
            else if (aqi <= 100) score += 15;
            else if (aqi <= 150) score += 5;
            else score -= 20;
        } else {
            score -= 10;
        }

        if (hour.temperature_c !== null && hour.temperature_c !== undefined) {
            const temp = Number(hour.temperature_c);
            if (temp >= 15 && temp <= 30) score += 20;
            else if (temp >= 5 && temp < 15) score += 5;
            else if (temp > 30 && temp <= 35) score += 5;
            else if (temp < 5 || temp > 35) score -= 10;
        }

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
        const bestStart = formatTime(startHour.time);
        let bestEnd = "--";

        for (let j = bestIdx + 1; j < Math.min(bestIdx + 3, state.forecastHours.length); j++) {
            const endHour = state.forecastHours[j];
            if (endHour && endHour.time && String(endHour.time).length >= 13) {
                bestEnd = formatTime(endHour.time);
                break;
            }
        }

        if (elements.dashBestWindow) {
            elements.dashBestWindow.innerHTML =
                '<div class="best-window-time">' + bestStart + (bestEnd !== "--" ? " - " + bestEnd : "") + '</div>' +
                '<div class="best-window-note">Relatively more comfortable for practice.</div>' +
                '<p class="best-window-note" style="font-style: italic; color: #8a9bb5;">This is not a guarantee of safe outdoor conditions. Check current data.</p>' +
                '<div class="breeze"></div>';
        }
    } else {
        if (elements.dashBestWindow) {
            elements.dashBestWindow.innerHTML = '<p class="loading-text">No comfortable window found in forecast</p><div class="breeze"></div>';
        }
    }
}

function updateReliability() {
    if (!state.currentAirQuality && !state.currentWeather) {
        if (elements.dashReliability) {
            elements.dashReliability.innerHTML = '<p class="loading-text">Loading...</p>';
        }
        return;
    }

    const aq = state.currentAirQuality;
    const weather = state.currentWeather;
    const now = new Date();

    let relHtml = '<div class="rel-section"><h4>Data Source</h4><p>Weather and Air Quality: Open-Meteo model forecast</p></div>';
    relHtml += '<div class="rel-section"><h4>Freshness</h4>';
    relHtml += '<p>Weather: ' + (weather && weather.temperature_c !== null && weather.temperature_c !== undefined ? weather.temperature_c + ' °C · ' : '') + (weather && weather.time ? formatUpdated(weather.time) : "Unknown") + '</p>';
    relHtml += '<p>Air quality: ' + (aq && aq.us_aqi !== null && aq.us_aqi !== undefined ? 'AQI ' + aq.us_aqi + ' · ' : '') + (aq && aq.time ? formatUpdated(aq.time) : "Unknown") + '</p></div>';
    relHtml += '<div class="rel-badge medium">Medium confidence</div>';
    relHtml += '<p class="rel-limitations">Air quality values are modelled forecasts from Open-Meteo, not direct station observations. Distance to monitoring stations cannot be verified from current data.</p>';

    if (aq && aq.time) {
        const aqAge = minutesSince(aq.time, now);
        relHtml += '<div class="rel-item"><span class="rel-label">Air quality age</span><span class="rel-value">' + (aqAge !== null ? aqAge + " minutes" : "unknown") + '</span></div>';
    }

    if (weather && weather.time) {
        const weatherAge = minutesSince(weather.time, now);
        relHtml += '<div class="rel-item"><span class="rel-label">Weather age</span><span class="rel-value">' + (weatherAge !== null ? weatherAge + " minutes" : "unknown") + '</span></div>';
    }

    if (elements.dashReliability) {
        elements.dashReliability.innerHTML = relHtml;
    }
}

function formatUpdated(isoStr) {
    if (!isoStr) return "--";
    const d = new Date(isoStr);
    if (isNaN(d.getTime())) return "--";
    return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
}

function minutesSince(isoStr, now) {
    if (!isoStr) return null;
    try {
        const parsed = new Date(isoStr.replace("Z", "+00:00"));
        if (isNaN(parsed.getTime())) return null;
        const seconds = (now - parsed) / 1000;
        return Math.max(0, Math.round(seconds / 60));
    } catch (e) {
        return null;
    }
}

function refreshGroundList() {
    if (!elements.groundList) return;
    if (!state.locationOn || !state.currentLocation) {
        elements.groundList.innerHTML = '<p class="empty-state">Enable location to see nearby grounds.</p>';
        updateGroundCount();
        return;
    }
    fetch(API_BASE + "api/grounds")
        .then(function (res) { return res.json(); })
        .then(function (data) {
            var grounds = (data.grounds || []).filter(function (g) {
                if (g.latitude === null || g.latitude === undefined || g.longitude === null || g.longitude === undefined) return false;
                return distanceKm(state.currentLocation.lat, state.currentLocation.lon, g.latitude, g.longitude) <= 100;
            });
            elements.groundList.innerHTML = "";
            if (grounds.length === 0) {
                elements.groundList.innerHTML = '<p class="empty-state">No grounds within 100 km. Add one above.</p>';
                updateGroundCount();
                return;
            }
            grounds.forEach(function (g) { addGroundToList(g); });
            updateGroundCount();
        })
        .catch(function (e) {
            console.error("Error loading grounds:", e);
            updateGroundCount();
        });
}

function updateGroundCount() {
    if (!elements.groundList) return;
    const count = elements.groundList.querySelectorAll(".ground-item").length;
    if (elements.groundCount) elements.groundCount.textContent = count;
}

function escapeHtml(text) {
    if (typeof text !== "string") return String(text);
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function loadSavedGrounds() {
    const saved = localStorage.getItem(STORAGE_KEYS.savedGrounds);
    if (saved) {
        try {
            const grounds = JSON.parse(saved);
            grounds.forEach(function (g) { addGroundToList(g); });
        } catch (e) {
            console.error("Error loading saved grounds:", e);
        }
    }
    updateGroundCount();
}

function addGroundToList(ground) {
    if (!elements.groundList) return;
    // Avoid duplicate cards for the same ground
    if (ground.id && elements.groundList.querySelector('.ground-item[data-id="' + ground.id + '"]')) return;
    const item = document.createElement("div");
    item.className = "ground-item";
    if (ground.id) item.setAttribute("data-id", ground.id);
    item.innerHTML =
        (ground.image_url ? '<img class="ground-item-image" src="' + escapeHtml(apiAssetUrl(ground.image_url)) + '" alt="' + escapeHtml(ground.name) + '">' : '') +
        '<div class="ground-item-body">' +
        '<div class="ground-item-header">' +
        '<span class="ground-item-name">' + escapeHtml(ground.name) + '</span>' +
        '<span class="ground-item-city">' + escapeHtml(ground.city) + '</span>' +
        '</div>' +
        '<div class="ground-item-coords">Lat: ' + (ground.latitude || 0).toFixed(4) + ', Lon: ' + (ground.longitude || 0).toFixed(4) + '</div>' +
        (ground.description ? '<div class="ground-item-desc">' + escapeHtml(ground.description) + '</div>' : '') +
        '</div>' +
        '<button type="button" class="btn-delete ground-delete-btn">Delete</button>';

    var deleteBtn = item.querySelector(".ground-delete-btn");
    if (deleteBtn) {
        deleteBtn.addEventListener("click", function () {
            deleteGround(ground.id, ground.name);
        });
    }

    elements.groundList.insertBefore(item, elements.groundList.firstChild);
    updateGroundCount();
}

function removeGroundFromStorage(groundId, groundName) {
    var saved = localStorage.getItem(STORAGE_KEYS.savedGrounds);
    if (!saved) return;
    try {
        var list = JSON.parse(saved);
        if (!Array.isArray(list)) return;
        var kept = list.filter(function (g) {
            if (groundId && g.id === groundId) return false;
            if (!groundId && groundName && g.name === groundName) return false;
            return true;
        });
        localStorage.setItem(STORAGE_KEYS.savedGrounds, JSON.stringify(kept));
    } catch (e) {
        console.error("Error updating saved grounds:", e);
    }
}

function deleteGround(groundId, groundName) {
    if (!groundId && !groundName) return;
    if (!confirm("Are you sure you want to delete this ground?")) return;

    function removeGroundCard(removedFromServer) {
        if (elements.groundList) {
            var el = null;
            if (groundId) {
                el = elements.groundList.querySelector('.ground-item[data-id="' + groundId + '"]');
            }
            if (!el && groundName) {
                elements.groundList.querySelectorAll(".ground-item").forEach(function (card) {
                    var nameEl = card.querySelector(".ground-item-name");
                    if (!el && nameEl && nameEl.textContent === groundName) el = card;
                });
            }
            if (el) el.remove();
        }
        removeGroundFromStorage(groundId, groundName);
        updateGroundCount();
        refreshMapMarkers();
        if (typeof populateGroundSelects === "function") populateGroundSelects();
        showToast(removedFromServer ? "Ground deleted." : "Ground removed from the list.");
    }

    if (!groundId) {
        removeGroundCard(true);
        return;
    }

    fetch(API_BASE + "api/grounds/" + encodeURIComponent(groundId), { method: "DELETE" })
        .then(function (res) {
            if (res.ok || res.status === 404) {
                removeGroundCard(true);
                return;
            }
            alert("Failed to delete ground");
        })
        .catch(function () { alert("Error deleting ground"); });
}

function showToast(message) {
    let toast = document.querySelector(".toast");
    if (!toast) {
        toast = document.createElement("div");
        toast.className = "toast";
        toast.style.position = "fixed";
        toast.style.bottom = "24px";
        toast.style.left = "50%";
        toast.style.transform = "translateX(-50%)";
        toast.style.background = "#ffffff";
        toast.style.color = "#0a1628";
        toast.style.padding = "12px 24px";
        toast.style.borderRadius = "8px";
        toast.style.zIndex = "1001";
        toast.style.boxShadow = "0 4px 12px rgba(0,0,0,0.3)";
        document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.style.opacity = "1";
    setTimeout(function () {
        toast.style.opacity = "0";
        setTimeout(function () { toast.remove(); }, 500);
    }, 3000);
}

function showError(message) {
    if (elements.dashRecommendation) elements.dashRecommendation.innerHTML = '<p class="panel-warning">' + message + '</p>';
    if (elements.dashBestWindow) elements.dashBestWindow.innerHTML = '<p class="panel-warning">' + message + '</p>';
    if (elements.dashReliability) elements.dashReliability.innerHTML = '<p class="panel-warning">' + message + '</p>';
}

function isGoodWeather(weather, aq) {
    var code = (weather && weather.weather_code !== null && weather.weather_code !== undefined) ? Number(weather.weather_code) : null;
    var aqi = (aq && aq.us_aqi !== null && aq.us_aqi !== undefined) ? Number(aq.us_aqi) : null;
    if (code !== null && (code >= 45 || code >= 51 || code >= 61 || code >= 71 || code >= 95)) return false;
    if (aqi !== null && aqi > 150) return false;
    return true;
}

function isNightTime() {
    var h = new Date().getHours();
    return h < 6 || h >= 18;
}

function updateWeatherScene() {
    var scene = elements.weatherScene || document.getElementById('weather-scene');
    if (!scene) return;
    var weather = state.currentWeather;
    var aq = state.currentAirQuality;
    var night = isNightTime();

    // Always show a weather picture. If no data yet, show a calm day/night scene.
    if (!state.locationOn || !state.currentLocation || (!weather && !aq)) {
        scene.className = 'weather-scene scene-good';
        scene.style.setProperty('--weather-background', night
            ? 'linear-gradient(180deg, #1a2a4a 0%, #2c3e5a 100%)'
            : 'linear-gradient(180deg, #87CEEB 0%, #FFFFFF 100%)');
        scene.innerHTML =
            '<div class="scene-sky">' +
                (night ? '<div class="scene-moon"></div>' : '<div class="scene-sun"></div>') +
                '<div class="scene-cloud scene-cloud-1"></div>' +
                '<div class="scene-cloud scene-cloud-2"></div>' +
            '</div>' +
            '<div class="scene-ground scene-ground-good"></div>' +
            '<div class="breeze"></div>' +
            '<div class="scene-label scene-label-good">Set location to see live weather</div>';
        return;
    }

    var good = isGoodWeather(weather, aq);
    var condition = (weather && weather.condition) ? String(weather.condition).toLowerCase() : '';
    var badReason = 'rain';
    if (condition.indexOf('fog') !== -1) badReason = 'fog';
    else if (condition.indexOf('snow') !== -1) badReason = 'snow';
    else if (condition.indexOf('rain') !== -1 || condition.indexOf('drizzle') !== -1 || condition.indexOf('shower') !== -1) badReason = 'rain';
    else if (condition.indexOf('thunder') !== -1) badReason = 'storm';

    if (good) {
        scene.className = 'weather-scene scene-good';
        scene.style.setProperty('--weather-background', night
            ? 'linear-gradient(180deg, #1a2a4a 0%, #2c3e5a 100%)'
            : 'linear-gradient(180deg, #87CEEB 0%, #FFFFFF 100%)');
        scene.innerHTML =
            '<div class="scene-sky scene-sky-good">' +
                (night ? '<div class="scene-moon"></div>' : '<div class="scene-sun"></div>') +
                '<div class="scene-cloud scene-cloud-1"></div>' +
                '<div class="scene-cloud scene-cloud-2"></div>' +
            '</div>' +
            '<div class="scene-ground scene-ground-good"></div>' +
            '<svg class="cartoon cartoon-batsman" viewBox="0 0 60 90" width="52" height="78">' +
                '<circle cx="30" cy="18" r="14" fill="#ffcc80"/>' +
                '<circle cx="24" cy="16" r="2" fill="#333"/>' +
                '<circle cx="36" cy="16" r="2" fill="#333"/>' +
                '<path d="M 22 24 Q 30 30 38 24" stroke="#333" stroke-width="2" fill="none" stroke-linecap="round"/>' +
                '<rect x="22" y="34" width="16" height="26" rx="4" fill="#1a7f37"/>' +
                '<rect x="24" y="60" width="5" height="22" rx="2" fill="#0a1628"/>' +
                '<rect x="31" y="60" width="5" height="22" rx="2" fill="#0a1628"/>' +
                '<rect x="38" y="36" width="18" height="4" rx="2" fill="#8d6e63"/>' +
            '</svg>' +
            '<svg class="cartoon cartoon-teammate cartoon-teammate-1" viewBox="0 0 60 90" width="44" height="66">' +
                '<circle cx="30" cy="18" r="14" fill="#ffcc80"/>' +
                '<circle cx="24" cy="16" r="2" fill="#333"/>' +
                '<circle cx="36" cy="16" r="2" fill="#333"/>' +
                '<path d="M 22 24 Q 30 30 38 24" stroke="#333" stroke-width="2" fill="none" stroke-linecap="round"/>' +
                '<rect x="22" y="34" width="16" height="26" rx="4" fill="#2e9e5b"/>' +
                '<rect x="24" y="60" width="5" height="22" rx="2" fill="#0a1628"/>' +
                '<rect x="31" y="60" width="5" height="22" rx="2" fill="#0a1628"/>' +
            '</svg>' +
            '<svg class="cartoon cartoon-teammate cartoon-teammate-2" viewBox="0 0 60 90" width="44" height="66">' +
                '<circle cx="30" cy="18" r="14" fill="#ffcc80"/>' +
                '<circle cx="24" cy="16" r="2" fill="#333"/>' +
                '<circle cx="36" cy="16" r="2" fill="#333"/>' +
                '<path d="M 22 24 Q 30 30 38 24" stroke="#333" stroke-width="2" fill="none" stroke-linecap="round"/>' +
                '<rect x="22" y="34" width="16" height="26" rx="4" fill="#2e9e5b"/>' +
                '<rect x="24" y="60" width="5" height="22" rx="2" fill="#0a1628"/>' +
                '<rect x="31" y="60" width="5" height="22" rx="2" fill="#0a1628"/>' +
            '</svg>' +
            '<div class="scene-ball"></div>' +
            '<div class="breeze"></div>' +
            '<div class="scene-label scene-label-good">Great weather! Time to play cricket</div>';
    } else {
        scene.className = 'weather-scene scene-bad';
        scene.style.setProperty('--weather-background', night
            ? 'linear-gradient(180deg, #2a2a3a 0%, #3a3a4a 100%)'
            : 'linear-gradient(180deg, #b0bec5 0%, #78909c 100%)');
        var drops = '';
        for (var i = 0; i < 18; i++) {
            drops += '<div class="rain-drop" style="left:' + (5 + i * 5) + '%;animation-delay:' + (i * 0.12) + 's"></div>';
        }
        scene.innerHTML =
            '<div class="scene-sky scene-sky-bad">' +
                '<div class="scene-fog"></div>' +
            '</div>' +
            '<div class="scene-ground scene-ground-bad"></div>' +
            drops +
            '<svg class="cartoon cartoon-sadboy" viewBox="0 0 60 90" width="52" height="78">' +
                '<circle cx="30" cy="18" r="14" fill="#ffcc80"/>' +
                '<circle cx="24" cy="16" r="2" fill="#333"/>' +
                '<circle cx="36" cy="16" r="2" fill="#333"/>' +
                '<path d="M 22 28 Q 30 22 38 28" stroke="#333" stroke-width="2" fill="none" stroke-linecap="round"/>' +
                '<rect x="22" y="34" width="16" height="26" rx="4" fill="#546e7a"/>' +
                '<rect x="24" y="60" width="5" height="22" rx="2" fill="#0a1628"/>' +
                '<rect x="31" y="60" width="5" height="22" rx="2" fill="#0a1628"/>' +
            '</svg>' +
            '<div class="sadboy-umbrella">☂</div>' +
            '<div class="scene-home">🏠</div>' +
            '<div class="breeze"></div>' +
            '<div class="scene-label scene-label-bad">Bad weather - heading home</div>';
    }
}

async function fetchCurrentConditions(lat, lon) {
    showLoading("Fetching conditions...");
    try {
        const response = await fetch(API_BASE + "api/weather?latitude=" + lat + "&longitude=" + lon + "&timezone=auto");
        if (!response.ok) throw new Error("Weather API error");

        const weatherData = await response.json();
        state.currentWeather = weatherData.current;
        if (elements.dashTemp) elements.dashTemp.textContent = formatValue(weatherData.current.temperature_c, " °C");
        if (elements.dashCondition) elements.dashCondition.textContent = weatherData.current.condition || "--";

        const aqResponse = await fetch(API_BASE + "api/air-quality?latitude=" + lat + "&longitude=" + lon + "&timezone=auto");
        if (!aqResponse.ok) throw new Error("Air quality API error");

        const aqData = await aqResponse.json();
        state.currentAirQuality = aqData.current;
        if (elements.dashAqi) elements.dashAqi.textContent = (aqData.current.us_aqi !== null && aqData.current.us_aqi !== undefined) ? "AQI " + Number(aqData.current.us_aqi) : "--";
        if (elements.dashPm25) elements.dashPm25.textContent = formatValue(aqData.current.pm2_5, " ug/m3");

        state.currentLocation = { name: "Current Location", lat: lat, lon: lon };

        updateDashboardConditions();
        updateRecommendation();
        updateBestWindow();
        updateReliability();
        updateWeatherScene();
        updateDataInfo();
        if (state.reliabilityData) renderReliability(state.reliabilityData);
    } catch (error) {
        console.error("Error fetching conditions:", error);
        showError("Failed to fetch data. Please check your location and try again.");
    } finally {
        hideLoading();
    }
}

async function fetchForecast(lat, lon) {
    try {
        const response = await fetch(API_BASE + "api/forecast?latitude=" + lat + "&longitude=" + lon + "&timezone=auto&hours=12");
        if (!response.ok) throw new Error("Forecast API error");

        const data = await response.json();
        state.forecastHours = data.hourly || [];

        if (elements.forecastLocation) {
            if (elements.forecastLocation.options.length === 0) {
                var opt = document.createElement("option");
                opt.value = "default";
                elements.forecastLocation.appendChild(opt);
            }
            elements.forecastLocation.options[0].textContent = "Location: " + lat.toFixed(4) + ", " + lon.toFixed(4);
        }

        if (elements.forecastTimeline) {
            elements.forecastTimeline.innerHTML = "";
            state.forecastHours.forEach(function (hour) {
                const div = document.createElement("div");
                div.className = "forecast-hour";
                div.innerHTML = '<div class="forecast-time">' + formatTime(hour.time) + '</div>' +
                    '<div class="forecast-temp">' + formatValue(hour.temperature_c, " °C") + '</div>' +
                    '<div class="forecast-aqi">AQI ' + (hour.aqi !== null ? Number(hour.aqi) : "--") + '</div>';
                elements.forecastTimeline.appendChild(div);
            });
        }

        renderForecastChart(state.forecastHours);
        updateBestWindow();
    } catch (error) {
        console.error("Error fetching forecast:", error);
    }
}

async function fetchReliability(lat, lon) {
    try {
        const response = await fetch(API_BASE + "api/reliability?latitude=" + lat + "&longitude=" + lon + "&timezone=auto");
        if (!response.ok) throw new Error("Reliability API error");

        const data = await response.json();
        state.reliabilityData = data;
        if (elements.reliabilityContent) {
            renderReliability(data);
        }
    } catch (error) {
        console.error("Error fetching reliability:", error);
        if (elements.reliabilityContent) {
            elements.reliabilityContent.innerHTML = '<p class="loading-text">Reliability info unavailable</p>';
        }
    }
}

function renderReliability(data) {
    if (!elements.reliabilityContent || !data) return;
    const rel = data.reliability || {};
    const weather = state.currentWeather;
    const aq = state.currentAirQuality;
    let html = '<div class="rel-section"><h4>Data Source</h4><p>' + (rel.data_source_type || "modelled_forecast") + '</p></div>';
    html += '<div class="rel-section"><h4>Current Readings</h4><div class="rel-readings">' +
        '<div class="rel-reading"><span class="rel-reading-label">Temperature</span><span class="rel-reading-value">' + formatValue(weather ? weather.temperature_c : null, " °C") + '</span></div>' +
        '<div class="rel-reading"><span class="rel-reading-label">Air Quality (US AQI)</span><span class="rel-reading-value">' + formatAqi(aq ? aq.us_aqi : null) + '</span></div>' +
        '<div class="rel-reading"><span class="rel-reading-label">PM2.5</span><span class="rel-reading-value">' + formatValue(aq ? aq.pm2_5 : null, " µg/m³") + '</span></div>' +
        '<div class="rel-reading"><span class="rel-reading-label">Wind Speed</span><span class="rel-reading-value">' + formatValue(weather ? weather.wind_speed_kmh : null, " km/h") + '</span></div>' +
        '</div></div>';
    html += '<div class="rel-section"><h4>Freshness</h4>';
    html += '<p>Weather: ' + (rel.freshness ? rel.freshness.weather_age_minutes : "--") + ' min ago</p>';
    html += '<p>Air quality: ' + (rel.freshness ? rel.freshness.air_quality_age_minutes : "--") + ' min ago</p></div>';
    html += '<div class="rel-badge ' + (rel.confidence ? rel.confidence.key : "medium") + '">' + (rel.confidence ? rel.confidence.label : "Medium confidence") + '</div>';
    if (rel.limitations) {
        html += '<p class="rel-limitations">' + rel.limitations.join(" ") + '</p>';
    }
    elements.reliabilityContent.innerHTML = html;
}

let forecastChart = null;

function renderForecastChart(hours) {
    var canvas = elements.forecastChart;
    var emptyEl = document.getElementById("forecast-chart-empty");
    if (!canvas) return;
    if (!hours || hours.length === 0) {
        if (emptyEl) emptyEl.hidden = false;
        canvas.style.display = "none";
        return;
    }
    if (emptyEl) emptyEl.hidden = true;
    canvas.style.display = "block";
    if (typeof Chart === "undefined") return;

    var labels = hours.map(function (h) { return formatTime(h.time); });
    var temps = hours.map(function (h) { return h.temperature_c; });
    var aqis = hours.map(function (h) { return h.aqi; });

    if (!forecastChart) {
        forecastChart = new Chart(canvas, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [
                    {
                        type: "line",
                        label: "Temperature (°C)",
                        data: temps,
                        borderColor: "#2e9e5b",
                        backgroundColor: "rgba(46, 158, 91, 0.12)",
                        tension: 0.4,
                        fill: true,
                        yAxisID: "y",
                    },
                    {
                        type: "bar",
                        label: "US AQI",
                        data: aqis,
                        backgroundColor: "rgba(59, 130, 246, 0.35)",
                        borderColor: "#3b82f6",
                        borderWidth: 1,
                        yAxisID: "y1",
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { labels: { color: "#0a1628" } } },
                scales: {
                    x: { ticks: { color: "#64748b" }, grid: { color: "rgba(10, 22, 40, 0.06)" } },
                    y: {
                        position: "left",
                        title: { display: true, text: "°C", color: "#2e9e5b" },
                        ticks: { color: "#64748b" },
                        grid: { color: "rgba(10, 22, 40, 0.06)" },
                    },
                    y1: {
                        position: "right",
                        title: { display: true, text: "AQI", color: "#3b82f6" },
                        ticks: { color: "#64748b" },
                        grid: { drawOnChartArea: false },
                    },
                },
            },
        });
    } else {
        forecastChart.data.labels = labels;
        forecastChart.data.datasets[0].data = temps;
        forecastChart.data.datasets[1].data = aqis;
        forecastChart.update();
    }
}

function loadSettings() {
    let savedLat = null;
    let savedLon = null;
    const saved = localStorage.getItem(STORAGE_KEYS.settings);
    if (saved) {
        try {
            const s = JSON.parse(saved);
            if (elements.settingsLat) elements.settingsLat.value = s.lat || "28.6139";
            if (elements.settingsLon) elements.settingsLon.value = s.lon || "77.2090";
            savedLat = Number(s.lat);
            savedLon = Number(s.lon);
        } catch (e) {
            console.error("Error loading settings:", e);
        }
    }
    updateDataInfo();
    if (savedLat !== null && savedLon !== null && !isNaN(savedLat) && !isNaN(savedLon) && !state.currentLocation) {
        setLocationAndLoad(savedLat, savedLon, "Saved Location");
    }
}

function setLocationAndLoad(lat, lon, name) {
    state.currentLocation = { name: name || "Saved Location", lat: lat, lon: lon };
    state.locationOn = true;
    populateGroundSelects();
    refreshMapMarkers();
    refreshGroundList();
    if (mapInstance) mapInstance.setView([lat, lon], 12);
    updateDataInfo();
    fetchCurrentConditions(lat, lon);
    fetchForecast(lat, lon);
    fetchReliability(lat, lon);
}

function saveSettings() {
    const lat = Number(elements.settingsLat ? elements.settingsLat.value : "28.6139");
    const lon = Number(elements.settingsLon ? elements.settingsLon.value : "77.2090");
    if (isNaN(lat) || isNaN(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) {
        alert("Please enter valid coordinates.");
        return;
    }
    localStorage.setItem(STORAGE_KEYS.settings, JSON.stringify({ lat: lat, lon: lon }));
    setLocationAndLoad(lat, lon, "Saved Location");
    showToast("Settings saved!");
}

function updateDataInfo() {
    const infoEl = elements.settingsDataInfo;
    const summaryEl = elements.settingsDataSummary;
    const delBtn = elements.btnDeleteLocation;
    if (!state.currentLocation) {
        if (infoEl) infoEl.textContent = "No location set.";
        if (summaryEl) summaryEl.innerHTML = "";
        if (delBtn) delBtn.hidden = true;
        return;
    }
    const lat = Number(state.currentLocation.lat);
    const lon = Number(state.currentLocation.lon);
    if (infoEl) infoEl.textContent = "Location: Latitude " + lat.toFixed(4) + ", Longitude " + lon.toFixed(4);
    if (delBtn) delBtn.hidden = false;
    if (summaryEl) {
        const w = state.currentWeather;
        const aq = state.currentAirQuality;
        const rows = [
            { label: "Temperature", value: formatValue(w ? w.temperature_c : null, " \u00b0C") },
            { label: "Air Quality (US AQI)", value: formatAqi(aq ? aq.us_aqi : null) },
            { label: "PM2.5", value: formatValue(aq ? aq.pm2_5 : null, " \u00b5g/m\u00b3") },
            { label: "Wind Speed", value: formatValue(w ? w.wind_speed_kmh : null, " km/h") },
            { label: "Condition", value: (w && w.condition) ? escapeHtml(w.condition) : "--" },
        ];
        let html = '<div class="data-info-grid">';
        rows.forEach(function (r) {
            html += '<div class="data-info-row"><span class="data-info-label">' + r.label + '</span><span class="data-info-value">' + r.value + '</span></div>';
        });
        html += '</div>';
        if (aq && aq.fetched_at) {
            html += '<p class="data-info-updated">Last updated: ' + formatDate(aq.fetched_at) + '</p>';
        } else if (state.locationOn) {
            html += '<p class="data-info-updated">Loading weather and air quality...</p>';
        }
        summaryEl.innerHTML = html;
    }
}

function deleteSavedLocation() {
    if (!confirm("Delete the saved location and its loaded data?")) return;
    localStorage.removeItem(STORAGE_KEYS.settings);
    localStorage.removeItem(STORAGE_KEYS.lastLocation);
    state.currentLocation = null;
    state.locationOn = false;
    state.currentWeather = null;
    state.currentAirQuality = null;
    state.forecastHours = [];
    state.reliabilityData = null;
    if (elements.dashLocation) elements.dashLocation.textContent = "--";
    if (elements.dashTemp) elements.dashTemp.textContent = "--";
    if (elements.dashAqi) elements.dashAqi.textContent = "--";
    if (elements.dashPm25) elements.dashPm25.textContent = "--";
    if (elements.dashWind) elements.dashWind.textContent = "--";
    if (elements.dashCondition) elements.dashCondition.textContent = "--";
    if (elements.dashUpdated) elements.dashUpdated.textContent = "--";
    if (elements.forecastTimeline) elements.forecastTimeline.innerHTML = "";
    renderForecastChart([]);
    populateGroundSelects();
    refreshMapMarkers();
    refreshGroundList();
    initLiveView();
    updateDataInfo();
    showToast("Saved location deleted.");
}

function formatPlanDate(dateStr) {
    if (!dateStr) return "--";
    var parts = String(dateStr).split("-");
    if (parts.length !== 3) return dateStr;
    var d = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
    if (isNaN(d.getTime())) return dateStr;
    var months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    return d.getDate() + " " + months[d.getMonth()] + " " + d.getFullYear();
}

function formatPlanTime(timeStr) {
    if (!timeStr) return "--";
    var parts = String(timeStr).split(":");
    if (parts.length < 2) return timeStr;
    var h = Number(parts[0]);
    if (isNaN(h)) return timeStr;
    var suffix = h >= 12 ? "PM" : "AM";
    var h12 = h % 12;
    if (h12 === 0) h12 = 12;
    return h12 + ":" + parts[1] + " " + suffix;
}

// Live Cricket Analysis State
const liveState = {
    image: null,
    points: [],
    canvas: null,
    ctx: null,
    charts: {},
    bound: false,
    locations: [],
};

function initLiveView() {
    var emptyEl = document.getElementById("live-empty");
    var contentEl = document.getElementById("live-content");
    var hasLocation = !!(state.locationOn && state.currentLocation);

    if (emptyEl) emptyEl.style.display = hasLocation ? "none" : "";
    if (contentEl) contentEl.style.display = hasLocation ? "" : "none";
    if (!hasLocation) return;

    var canvas = document.getElementById("live-canvas");
    if (!canvas) return;
    liveState.canvas = canvas;
    liveState.ctx = canvas.getContext("2d");

    // Set canvas size to match the visible container width
    resizeLiveCanvas();
    if (!window._liveResizeBound) {
        window._liveResizeBound = true;
        window.addEventListener("resize", function () {
            if (document.getElementById("view-live") && document.getElementById("view-live").classList.contains("active")) {
                resizeLiveCanvas();
            }
        });
    }

    if (liveState.bound) {
        populateLiveLocations();
        return;
    }
    liveState.bound = true;

    // Image upload handler
    var imageInput = document.getElementById("live-image-input");
    if (imageInput) {
        imageInput.addEventListener("change", function (e) {
            var file = e.target.files[0];
            if (!file) return;
            var reader = new FileReader();
            reader.onload = function (ev) {
                var img = new Image();
                img.onload = function () {
                    liveState.image = img;
                    liveState.points = [];
                    updatePointCount();
                    resizeLiveCanvas();
                    fetchLiveData();
                };
                img.src = ev.target.result;
            };
            reader.readAsDataURL(file);
        });
    }

    // Data location selector
    var liveLocationSelect = document.getElementById("live-location-select");
    if (liveLocationSelect) {
        liveLocationSelect.addEventListener("change", function () {
            fetchLiveData();
        });
    }

    // Add point button
    var addPointBtn = document.getElementById("add-point-btn");
    if (addPointBtn) {
        addPointBtn.addEventListener("click", function () {
            var count = liveState.points.length;
            var point = {
                x: 0.3 + ((count % 3) * 0.2),
                y: 0.5 + (Math.floor(count / 3) % 2) * 0.15,
                label: "Point " + (count + 1),
            };
            liveState.points.push(point);
            updatePointCount();
            drawLiveCanvas();
        });
    }

    // Canvas click to add points
    canvas.addEventListener("click", function (e) {
        var rect = canvas.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        var x = (e.clientX - rect.left) / rect.width;
        var y = (e.clientY - rect.top) / rect.height;
        x = Math.max(0.02, Math.min(0.98, x));
        y = Math.max(0.04, Math.min(0.98, y));
        var point = { x: x, y: y, label: "Point " + (liveState.points.length + 1) };
        liveState.points.push(point);
        updatePointCount();
        drawLiveCanvas();
    });

    // Create charts
    createLiveCharts();

    // Load locations and fetch real data
    populateLiveLocations();
}

function resizeLiveCanvas() {
    var canvas = document.getElementById("live-canvas");
    if (!canvas) return;
    liveState.canvas = canvas;
    liveState.ctx = canvas.getContext("2d");
    var width = canvas.clientWidth || canvas.parentElement.clientWidth || 600;
    canvas.width = Math.max(280, Math.round(width));
    canvas.height = canvas.clientHeight || 400;
    drawLiveCanvas();
}

function drawLiveCanvas() {
    var canvas = liveState.canvas;
    var ctx = liveState.ctx;
    if (!canvas || !ctx) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Draw image if loaded
    if (liveState.image) {
        ctx.drawImage(liveState.image, 0, 0, canvas.width, canvas.height);
    } else {
        ctx.fillStyle = "#1a2a3a";
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.fillStyle = "#8a9bb5";
        ctx.font = "16px Inter, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText("Upload a ground image to begin", canvas.width / 2, canvas.height / 2);
    }

    // Draw points (stored as fractions of canvas size, so they follow the image)
    liveState.points.forEach(function (point) {
        var px = point.x * canvas.width;
        var py = point.y * canvas.height;
        ctx.beginPath();
        ctx.arc(px, py, 8, 0, 2 * Math.PI);
        ctx.fillStyle = "#4fc3f7";
        ctx.fill();
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 2;
        ctx.stroke();

        ctx.fillStyle = "#ffffff";
        ctx.font = "12px Inter, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(point.label, px, py - 12);
    });
}

function updatePointCount() {
    var el = document.getElementById("point-count");
    if (el) el.textContent = liveState.points.length;
}

function createLiveCharts() {
    // Temperature chart placeholder - will be updated with real data
    var tempEl = document.getElementById("temp-chart");
    if (tempEl && typeof Chart !== "undefined") {
        liveState.charts.temp = new Chart(tempEl, {
            type: "line",
            data: {
                labels: ["10AM", "11AM", "12PM", "1PM", "2PM", "3PM"],
                datasets: [{
                    label: "Temperature (C)",
                    data: [],
                    borderColor: "#4fc3f7",
                    backgroundColor: "rgba(79, 195, 247, 0.1)",
                    tension: 0.4,
                    fill: true,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { labels: { color: "#e8f0fa" } } },
                scales: {
                    x: { ticks: { color: "#8a9bb5" }, grid: { color: "rgba(255,255,255,0.05)" } },
                    y: { ticks: { color: "#8a9bb5" }, grid: { color: "rgba(255,255,255,0.05)" } },
                },
            },
        });
    }

    // AQI chart placeholder - will be updated with real data
    var aqiEl = document.getElementById("aqi-chart");
    if (aqiEl && typeof Chart !== "undefined") {
        liveState.charts.aqi = new Chart(aqiEl, {
            type: "bar",
            data: {
                labels: ["10AM", "11AM", "12PM", "1PM", "2PM", "3PM"],
                datasets: [{
                    label: "US AQI",
                    data: [],
                    backgroundColor: "rgba(239, 83, 80, 0.6)",
                    borderColor: "#ef5350",
                    borderWidth: 1,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { labels: { color: "#e8f0fa" } } },
                scales: {
                    x: { ticks: { color: "#8a9bb5" }, grid: { color: "rgba(255,255,255,0.05)" } },
                    y: { ticks: { color: "#8a9bb5" }, grid: { color: "rgba(255,255,255,0.05)" } },
                },
            },
        });
    }

    // Wind chart placeholder - will be updated with real data
    var windEl = document.getElementById("wind-chart");
    if (windEl && typeof Chart !== "undefined") {
        liveState.charts.wind = new Chart(windEl, {
            type: "line",
            data: {
                labels: ["10AM", "11AM", "12PM", "1PM", "2PM", "3PM"],
                datasets: [{
                    label: "Wind Speed (km/h)",
                    data: [],
                    borderColor: "#66bb6a",
                    backgroundColor: "rgba(102, 187, 106, 0.1)",
                    tension: 0.4,
                    fill: true,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { labels: { color: "#e8f0fa" } } },
                scales: {
                    x: { ticks: { color: "#8a9bb5" }, grid: { color: "rgba(255,255,255,0.05)" } },
                    y: { ticks: { color: "#8a9bb5" }, grid: { color: "rgba(255,255,255,0.05)" } },
                },
            },
        });
    }
}

function renderLiveLocationOptions(select, selected) {
    select.innerHTML = "";
    liveState.locations.forEach(function (loc) {
        var opt = document.createElement("option");
        opt.value = loc.value;
        opt.textContent = loc.name;
        select.appendChild(opt);
    });
    if (selected && liveState.locations.some(function (l) { return l.value === selected; })) {
        select.value = selected;
    }
}

function populateLiveLocations() {
    var select = document.getElementById("live-location-select");
    if (!select || !state.locationOn || !state.currentLocation) return;
    var previous = select.value;

    var locs = [{
        value: "current",
        name: "Current Location (" + Number(state.currentLocation.lat).toFixed(4) + ", " + Number(state.currentLocation.lon).toFixed(4) + ")",
        lat: state.currentLocation.lat,
        lon: state.currentLocation.lon,
    }];
    liveState.locations = locs;
    renderLiveLocationOptions(select, previous);

    fetch(API_BASE + "api/grounds")
        .then(function (res) { return res.json(); })
        .then(function (data) {
            var grounds = (data.grounds || []).filter(function (g) {
                if (g.latitude === null || g.latitude === undefined || g.longitude === null || g.longitude === undefined) return false;
                return distanceKm(state.currentLocation.lat, state.currentLocation.lon, g.latitude, g.longitude) <= 100;
            });
            grounds.forEach(function (g) {
                locs.push({
                    value: "ground:" + g.id,
                    name: g.name + " (" + g.city + ")",
                    lat: g.latitude,
                    lon: g.longitude,
                });
            });
            renderLiveLocationOptions(select, previous);
            fetchLiveData();
        })
        .catch(function (e) {
            console.error("Error loading grounds for live view:", e);
            fetchLiveData();
        });
}

function getSelectedLiveLocation() {
    var select = document.getElementById("live-location-select");
    if (select && liveState.locations.length) {
        var chosen = liveState.locations.find(function (l) { return l.value === select.value; });
        if (chosen) return chosen;
    }
    if (liveState.locations.length) return liveState.locations[0];
    if (state.currentLocation) {
        return {
            name: "Current Location",
            lat: state.currentLocation.lat,
            lon: state.currentLocation.lon,
        };
    }
    return null;
}

async function fetchLiveData() {
    if (!state.locationOn || !state.currentLocation) return;
    var loc = getSelectedLiveLocation();
    if (!loc) return;
    var note = document.getElementById("live-data-note");
    if (note) note.textContent = "Fetching Open-Meteo data for " + loc.name + "...";
    try {
        var forecastResp = await fetch(
            API_BASE + "api/forecast?latitude=" + encodeURIComponent(loc.lat) +
            "&longitude=" + encodeURIComponent(loc.lon) + "&timezone=auto&hours=6"
        );
        if (!forecastResp.ok) throw new Error("Forecast request failed: " + forecastResp.status);
        var forecastData = await forecastResp.json();

        var hourly = forecastData.hourly || [];
        var labels = hourly.map(function (h) {
            return h.time ? h.time.split("T")[1] : "";
        });
        var temps = hourly.map(function (h) { return h.temperature_c; });
        var aqis = hourly.map(function (h) { return h.aqi; });
        var winds = hourly.map(function (h) { return h.wind_speed_kmh; });

        if (liveState.charts.temp) {
            liveState.charts.temp.data.labels = labels;
            liveState.charts.temp.data.datasets[0].data = temps;
            liveState.charts.temp.update();
        }

        if (liveState.charts.aqi) {
            liveState.charts.aqi.data.labels = labels;
            liveState.charts.aqi.data.datasets[0].data = aqis;
            liveState.charts.aqi.update();
        }

        if (liveState.charts.wind) {
            liveState.charts.wind.data.labels = labels;
            liveState.charts.wind.data.datasets[0].data = winds;
            liveState.charts.wind.update();
        }

        if (note) {
            var fetchedTime = forecastData.fetched_at ? formatUpdated(forecastData.fetched_at) : "";
            note.textContent = "Charts show Open-Meteo modelled forecast data for " + loc.name +
                " (latitude " + Number(loc.lat).toFixed(4) + ", longitude " + Number(loc.lon).toFixed(4) + ")" +
                (fetchedTime ? ", fetched at " + fetchedTime : "") +
                ". The uploaded image and marks are not analysed and do not change these values.";
        }
    } catch (err) {
        console.error("Failed to update live charts:", err);
        if (note) note.textContent = "Could not fetch live data for " + loc.name + ". Check that the server is running and try again.";
    }
}

let mapInstance = null;
let mapMarkers = [];

function initMap() {
    if (mapInstance) { mapInstance.invalidateSize(); return; }
    var container = document.getElementById("map-container");
    if (!container || typeof L === "undefined") return;
    mapInstance = L.map("map-container", {
        zoomControl: true,
        scrollWheelZoom: true,
        doubleClickZoom: true,
        touchZoom: true,
        boxZoom: true,
        keyboard: true,
    }).setView([28.6139, 77.2090], 10);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
        maxZoom: 19,
    }).addTo(mapInstance);
    setTimeout(function () { if (mapInstance) mapInstance.invalidateSize(); }, 150);

    // Click to add ground
    mapInstance.on("click", function (e) {
        var lat = e.latlng.lat;
        var lon = e.latlng.lng;
        if (confirm("Add a ground at " + lat.toFixed(4) + ", " + lon.toFixed(4) + "?")) {
            var name = prompt("Ground name:");
            if (name) {
                var city = prompt("City:") || "Unknown";
                var ground = {
                    name: name,
                    city: city,
                    latitude: lat,
                    longitude: lon,
                    description: "Added from map",
                    image_url: null,
                };
                fetch(API_BASE + "api/grounds", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(ground),
                })
                    .then(function (res) { return res.json(); })
                    .then(function (created) {
                        addGroundToList(created);
                        addMapMarker(created);
                        showToast("Ground added!");
                    })
                    .catch(function () { alert("Failed to add ground."); });
            }
        }
    });

    // Add existing grounds
    refreshMapMarkers();

    // Pan controls
    document.querySelectorAll(".map-pan-btn").forEach(function (btn) {
        btn.addEventListener("click", function () {
            if (!mapInstance) return;
            var dir = btn.getAttribute("data-dir");
            var dx = 0, dy = 0;
            var step = 100;
            if (dir === "up") dy = -step;
            if (dir === "down") dy = step;
            if (dir === "left") dx = -step;
            if (dir === "right") dx = step;
            mapInstance.panBy([dx, dy], { animate: true });
        });
    });
}

function addMapMarker(ground) {
    if (!mapInstance || typeof L === "undefined") return;
    var marker = L.marker([ground.latitude, ground.longitude]).addTo(mapInstance);
    var popupContent = "<b>" + escapeHtml(ground.name) + "</b><br>" + escapeHtml(ground.city) + "<br>Lat: " + ground.latitude.toFixed(4) + ", Lon: " + ground.longitude.toFixed(4);
    if (ground.image_url) {
        popupContent += "<br><img src='" + ground.image_url + "' style='max-width:150px;margin-top:8px;'>";
    }
    popupContent += "<br><button type='button' class='btn-delete map-delete-btn' onclick='deleteGround(\"" + ground.id + "\")'>Delete Ground</button>";
    marker.bindPopup(popupContent);
    mapMarkers.push({ id: ground.id, marker: marker });
}

function refreshMapMarkers() {
    if (!mapInstance) return;
    // Clear existing markers
    mapMarkers.forEach(function (m) { mapInstance.removeLayer(m.marker); });
    mapMarkers = [];
    // Fetch grounds
    if (!state.locationOn || !state.currentLocation) {
        return;
    }
    fetch(API_BASE + "api/grounds")
        .then(function (res) { return res.json(); })
        .then(function (data) {
            var grounds = data.grounds || [];
            var nearby = grounds.filter(function (g) {
                if (g.latitude === null || g.longitude === null) return false;
                return distanceKm(state.currentLocation.lat, state.currentLocation.lon, g.latitude, g.longitude) <= 100;
            });
            nearby.forEach(function (g) { addMapMarker(g); });
        })
        .catch(function (e) { console.error("Error loading grounds for map:", e); });
}

function findGroundsNearMe() {
    if (!navigator.geolocation) {
        alert("Geolocation is not supported by your browser. Please set your location manually.");
        return;
    }

    showLoading("Getting your location...");
    navigator.geolocation.getCurrentPosition(
        function (position) {
            hideLoading();
            var lat = position.coords.latitude;
            var lon = position.coords.longitude;
            state.currentLocation = { name: "Your Location", lat: lat, lon: lon };
            state.locationOn = true;
            showToast("Location found! Lat: " + lat.toFixed(4) + ", Lon: " + lon.toFixed(4));
            populateGroundSelects();
            refreshMapMarkers();
            refreshGroundList();

            // Update map if available
            if (mapInstance) {
                mapInstance.setView([lat, lon], 12);
                L.marker([lat, lon], { icon: L.icon({ iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png", iconSize: [25, 41] }) })
                    .addTo(mapInstance)
                    .bindPopup("Your approximate location")
                    .openPopup();
            }

            // Fetch conditions for this location
            fetchCurrentConditions(lat, lon);
            fetchForecast(lat, lon);
            fetchReliability(lat, lon);

            // Save location
            localStorage.setItem(STORAGE_KEYS.lastLocation, JSON.stringify({ lat: lat, lon: lon }));
        },
        function (error) {
            hideLoading();
            var msg = "Unable to get your location. ";
            switch (error.code) {
                case error.PERMISSION_DENIED:
                    msg += "Permission denied. Please enable location access or set manually.";
                    break;
                case error.POSITION_UNAVAILABLE:
                    msg += "Location unavailable. Please set manually.";
                    break;
                case error.TIMEOUT:
                    msg += "Location request timed out. Please try again.";
                    break;
                default:
                    msg += "Unknown error. Please set manually.";
            }
            alert(msg);
        },
        { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 }
    );
}

function runPracticeSimulator() {
    var select = elements.simGroundSelect;
    if (!select) return;
    var groundId = select.value;
    if (!groundId) {
        alert("Please select a ground.");
        return;
    }

    var checkboxes = document.querySelectorAll("#view-simulator input[type='checkbox']:checked");
    var hours = [];
    checkboxes.forEach(function (cb) { hours.push(Number(cb.value)); });
    if (hours.length === 0) {
        alert("Please select at least one time.");
        return;
    }

    showLoading("Running simulation...");
    fetch(API_BASE + "api/grounds")
        .then(function (res) { return res.json(); })
        .then(function (data) {
            var ground = (data.grounds || []).find(function (g) { return g.id === groundId; });
            if (!ground) throw new Error("Ground not found");
            return fetch(API_BASE + "api/forecast?latitude=" + ground.latitude + "&longitude=" + ground.longitude + "&timezone=auto&hours=24");
        })
        .then(function (res) { return res.json(); })
        .then(function (forecastData) {
            hideLoading();
            var hourly = forecastData.hourly || [];
            var results = [];
            hours.forEach(function (h) {
                var hourData = hourly.find(function (row) {
                    if (!row.time) return false;
                    var hour = Number(row.time.split("T")[1].split(":")[0]);
                    return hour === h;
                });
                if (hourData) {
                    results.push({ hour: h, data: hourData });
                }
            });

            if (elements.simResults) {
                var html = "<h3>Simulation Results</h3>";
                html += "<table class='sim-table'><tr><th>Time</th><th>AQI (US)</th><th>Temp</th><th>Wind</th><th>Assessment</th></tr>";
                results.forEach(function (r) {
                    var aqi = r.data.aqi;
                    var assessment = "--";
                    if (aqi !== null && aqi !== undefined) {
                        if (aqi <= 50) assessment = "Relatively better";
                        else if (aqi <= 100) assessment = "Moderate";
                        else if (aqi <= 150) assessment = "Caution";
                        else assessment = "Consider postponing";
                    }
                    html += "<tr>";
                    html += "<td>" + (r.hour > 12 ? (r.hour - 12) + " PM" : r.hour + " AM") + "</td>";
                    html += "<td>" + (aqi !== null ? aqi : "--") + "</td>";
                    html += "<td>" + (r.data.temperature_c !== null ? r.data.temperature_c + " C" : "--") + "</td>";
                    html += "<td>" + (r.data.wind_speed_kmh !== null ? r.data.wind_speed_kmh + " km/h" : "--") + "</td>";
                    html += "<td>" + assessment + "</td>";
                    html += "</tr>";
                });
                html += "</table>";
                html += "<p class='sim-note'>Lower AQI values indicate relatively better conditions. This is not a guarantee of safe outdoor conditions.</p>";
                elements.simResults.innerHTML = html;
            }
        })
        .catch(function (e) {
            hideLoading();
            console.error("Simulator error:", e);
            alert("Failed to run simulation.");
        });
}

function loadPracticePlans() {
    fetch(API_BASE + "api/practice-plans")
        .then(function (res) { return res.json(); })
        .then(function (data) {
            var plans = data.plans || [];
            if (elements.planList) {
                elements.planList.innerHTML = "";
                if (plans.length === 0) {
                    elements.planList.innerHTML = '<p class="empty-state">No practice plans yet. Create one above.</p>';
                } else {
                    plans.forEach(function (plan) {
                        var div = document.createElement("div");
                        div.className = "plan-item";
                        div.innerHTML = "<div class='plan-item-main'>" +
                            "<div class='plan-ground'>" + escapeHtml(plan.ground_name || "Unknown ground") + "</div>" +
                            "<div class='plan-fields'>" +
                                "<div class='plan-field'><span class='plan-field-label'>Date</span><span class='plan-field-value'>" + escapeHtml(formatPlanDate(plan.date)) + "</span></div>" +
                                "<div class='plan-field'><span class='plan-field-label'>Time</span><span class='plan-field-value'>" + escapeHtml(formatPlanTime(plan.time)) + "</span></div>" +
                            "</div>" +
                            (plan.notes ? "<div class='plan-notes'><span class='plan-field-label'>Notes</span><span class='plan-notes-text'>" + escapeHtml(plan.notes) + "</span></div>" : "") +
                        "</div>" +
                        "<div class='plan-actions'><button type='button' class='btn-delete' onclick='deletePracticePlan(\"" + plan.id + "\")'>Delete</button></div>";
                        elements.planList.appendChild(div);
                    });
                }
            }
            if (elements.planCount) elements.planCount.textContent = plans.length;
        })
        .catch(function (e) { console.error("Error loading plans:", e); });
}

function deletePracticePlan(planId) {
    if (confirm("Delete this practice plan?")) {
        fetch(API_BASE + "api/practice-plans/" + planId, { method: "DELETE" })
            .then(function (res) {
                if (res.ok) {
                    loadPracticePlans();
                    showToast("Plan deleted.");
                } else {
                    alert("Failed to delete plan.");
                }
            })
            .catch(function () { alert("Error deleting plan."); });
    }
}

function populateGroundSelects() {
    [elements.simGroundSelect, elements.planGroundSelect].forEach(function (select) {
        if (!select) return;
        if (!state.locationOn || !state.currentLocation) {
            select.innerHTML = "<option value=''>Enable location to see nearby grounds</option>";
            return;
        }
    });
    if (!state.locationOn || !state.currentLocation) return;

    fetch(API_BASE + "api/grounds")
        .then(function (res) { return res.json(); })
        .then(function (data) {
            var grounds = data.grounds || [];
            var nearby = grounds.filter(function (g) {
                if (g.latitude === null || g.longitude === null) return false;
                return distanceKm(state.currentLocation.lat, state.currentLocation.lon, g.latitude, g.longitude) <= 100;
            });
            [elements.simGroundSelect, elements.planGroundSelect].forEach(function (select) {
                if (!select) return;
                var current = select.value;
                select.innerHTML = "<option value=''>Select a ground</option>";
                nearby.forEach(function (g) {
                    var opt = document.createElement("option");
                    opt.value = g.id;
                    opt.textContent = g.name + " (" + g.city + ")";
                    select.appendChild(opt);
                });
                if (current) select.value = current;
            });
        })
        .catch(function (e) { console.error("Error loading grounds:", e); });
}

function uploadGroundImageWithData(ground, file) {
    showLoading("Uploading image...");
    fetch(API_BASE + "api/grounds", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(ground),
    })
        .then(function (res) { return res.json(); })
        .then(function (created) {
            // Upload the image to the created ground
            var formData = new FormData();
            formData.append("file", file);
            return fetch(API_BASE + "api/grounds/" + created.id + "/image", {
                method: "POST",
                body: formData,
            })
                .then(function (res) { return res.json(); })
                .then(function (imgData) {
                    created.image_url = imgData.image_url;
                    addGroundToList(created);
                    elements.addGroundForm.reset();
                    showToast('Ground "' + created.name + '" added successfully!');
                });
        })
        .catch(function (error) {
            console.error("Error adding ground:", error);
            alert(error.message || "Failed to add ground. Please try again.");
        })
        .finally(function () { hideLoading(); });
}

function createSnow() {
    var container = document.getElementById("snow-bg");
    if (!container) return;

    var layers = [
        { count: 40, cls: "snow-flake snow-flake-sm", anim: "snowFall1", durMin: 8, durMax: 14, driftRange: 60 },
        { count: 30, cls: "snow-flake snow-flake-md", anim: "snowFall2", durMin: 6, durMax: 11, driftRange: 80 },
        { count: 20, cls: "snow-flake snow-flake-lg", anim: "snowFall3", durMin: 5, durMax: 9, driftRange: 100 }
    ];
    var symbols = ["\u2744", "\u2745", "\u2746"];
    var colors = ["snow-flake-white", "snow-flake-blue"];

    layers.forEach(function (layer) {
        for (var i = 0; i < layer.count; i++) {
            var flake = document.createElement("div");
            flake.className = layer.cls + " " + colors[Math.floor(Math.random() * colors.length)];
            flake.textContent = symbols[Math.floor(Math.random() * symbols.length)];
            flake.style.left = (Math.random() * 100) + "vw";
            var dur = layer.durMin + Math.random() * (layer.durMax - layer.durMin);
            flake.style.animationName = layer.anim;
            flake.style.animationDuration = dur + "s";
            flake.style.animationDelay = (Math.random() * dur) + "s";
            flake.style.animationTimingFunction = "linear";
            flake.style.animationIterationCount = "infinite";
            var drift = (Math.random() * 2 - 1) * layer.driftRange;
            flake.style.setProperty("--drift" + layer.anim.slice(-1), drift + "px");
            container.appendChild(flake);
        }
    });
}

function init() {
    createSnow();
    // Set up view navigation
    document.querySelectorAll(".nav-btn").forEach(function (btn) {
        btn.addEventListener("click", function () { navigateTo(btn.dataset.view); });
    });

    // Load settings
    loadSettings();

    // Initialize views
    navigateTo("dashboard");
    updateWeatherScene();
    renderForecastChart([]);

    // Do not fetch conditions without live location; show null until location is on
    // Auto-refresh live data every 60 seconds (only when location is on)
    setInterval(function () {
        if (!state.locationOn || !state.currentLocation) return;
        fetchCurrentConditions(state.currentLocation.lat, state.currentLocation.lon);
    }, 60000);

    if (elements.btnSaveSettings) {
        elements.btnSaveSettings.addEventListener("click", saveSettings);
    }
    if (elements.btnDeleteLocation) {
        elements.btnDeleteLocation.addEventListener("click", deleteSavedLocation);
    }

    // Add ground form handler
    if (elements.addGroundForm) {
        elements.addGroundForm.addEventListener("submit", async function (e) {
            e.preventDefault();

            const ground = {
                name: elements.groundName.value.trim(),
                city: elements.groundCity.value.trim(),
                latitude: Number(elements.groundLat.value),
                longitude: Number(elements.groundLon.value),
                description: elements.groundDesc.value.trim() || null,
                image_url: elements.groundImage ? elements.groundImage.value.trim() || null : null,
            };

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
                const response = await fetch(API_BASE + "api/grounds", {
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
                showToast('Ground "' + created.name + '" added successfully!');
            } catch (error) {
                console.error("Error adding ground:", error);
                alert(error.message || "Failed to add ground. Please try again.");
            } finally {
                hideLoading();
            }
        });
    }

    // Run compare button
    if (elements.btnRunCompare) {
        elements.btnRunCompare.addEventListener("click", async function () {
            if (!state.locationOn || !state.currentLocation) {
                alert("Enable location first to compare nearby grounds.");
                return;
            }
            showLoading("Comparing grounds...");
            try {
                const response = await fetch(API_BASE + "api/compare", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        ground_ids: [],
                        latitude: state.currentLocation.lat,
                        longitude: state.currentLocation.lon,
                    }),
                });

                if (!response.ok) throw new Error("Compare API error");

                const data = await response.json();
                var items = data.items || [];
                items = items.filter(function (item) {
                    if (item.latitude === null || item.longitude === null) return false;
                    return distanceKm(state.currentLocation.lat, state.currentLocation.lon, item.latitude, item.longitude) <= 100;
                });
                state.comparisonItems = items;

                if (elements.compareResults) {
                    elements.compareResults.innerHTML = "";
                    if (state.comparisonItems.length === 0) {
                        elements.compareResults.innerHTML = '<p class="empty-state">No grounds found within 100 km of your location.</p>';
                    }
                    state.comparisonItems.forEach(function (item) {
                        const div = document.createElement("div");
                        div.className = "compare-item";
                        var imgHtml = '';
                        if (item.image_url) {
                            imgHtml = '<img src="' + item.image_url + '" class="compare-image" alt="' + escapeHtml(item.ground_name) + '">';
                        } else {
                            imgHtml = '<div class="compare-image-placeholder">No Image</div>';
                        }
                        div.innerHTML = imgHtml +
                            '<div class="compare-name">' + escapeHtml(item.ground_name) + '</div>' +
                            '<div class="compare-city">' + escapeHtml(item.city) + '</div>' +
                            (item.latitude !== null ? '<div class="compare-location">Lat: ' + Number(item.latitude).toFixed(4) + ', Lon: ' + Number(item.longitude).toFixed(4) + '</div>' : '') +
                            '<div class="compare-station-distance">Monitoring station distance: ' + ((item.reliability && item.reliability.station_distance_km) !== null ? item.reliability.station_distance_km + ' km' : 'unavailable') + '</div>' +
                            '<div class="compare-aqi">AQI: ' + (item.air_quality && item.air_quality.us_aqi !== null ? item.air_quality.us_aqi : "--") + '</div>' +
                            '<div class="compare-temp">Temp: ' + formatValue(item.weather ? item.weather.temperature_c : null, " C") + '</div>' +
                            '<div class="compare-wind">Wind: ' + formatValue(item.weather ? item.weather.wind_speed_kmh : null, " km/h") + '</div>';
                        elements.compareResults.appendChild(div);
                    });
                }
            } catch (error) {
                console.error("Error comparing grounds:", error);
            } finally {
                hideLoading();
            }
        });
    }

    // Find near me button
    if (elements.btnFindNearMe) {
        elements.btnFindNearMe.addEventListener("click", function () { findGroundsNearMe(); });
    }

    // Manual location button
    if (elements.btnManualLocation) {
        elements.btnManualLocation.addEventListener("click", function () {
            var lat = prompt("Enter latitude:");
            var lon = prompt("Enter longitude:");
            if (lat && lon) {
                var latNum = Number(lat);
                var lonNum = Number(lon);
                if (!isNaN(latNum) && !isNaN(lonNum) && Math.abs(latNum) <= 90 && Math.abs(lonNum) <= 180) {
                    state.currentLocation = { name: "Your Location", lat: latNum, lon: lonNum };
                    state.locationOn = true;
                    showToast("Location set: " + latNum.toFixed(4) + ", " + lonNum.toFixed(4));
                    populateGroundSelects();
                    refreshMapMarkers();
                    refreshGroundList();
                    fetchCurrentConditions(latNum, lonNum);
                    fetchForecast(latNum, lonNum);
                    fetchReliability(latNum, lonNum);
                    if (mapInstance) mapInstance.setView([latNum, lonNum], 12);
                } else {
                    alert("Invalid coordinates.");
                }
            }
        });
    }

    // Run simulator
    if (elements.btnRunSimulator) {
        elements.btnRunSimulator.addEventListener("click", function () { runPracticeSimulator(); });
    }

    // Image preview handler
    if (elements.groundImageFile) {
        elements.groundImageFile.addEventListener("change", function (e) {
            var file = e.target.files[0];
            if (!file || !elements.imagePreview) return;
            var reader = new FileReader();
            reader.onload = function (ev) {
                elements.imagePreview.innerHTML = '<img src="' + ev.target.result + '" alt="Preview">';
                elements.imagePreview.hidden = false;
            };
            reader.readAsDataURL(file);
        });
    }

    // Load practice plans
    loadPracticePlans();

    // Add plan form handler
    if (elements.addPlanForm) {
        elements.addPlanForm.addEventListener("submit", async function (e) {
            e.preventDefault();
            var plan = {
                ground_id: elements.planGroundSelect.value,
                date: elements.planDate.value,
                time: elements.planTime.value,
                notes: elements.planNotes.value.trim() || null,
            };
            if (!plan.ground_id || !plan.date || !plan.time) {
                alert("Please fill in all required fields.");
                return;
            }
            showLoading("Saving plan...");
            try {
                const response = await fetch(API_BASE + "api/practice-plans", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(plan),
                });
                if (!response.ok) throw new Error("Failed to save plan");
                const created = await response.json();
                elements.addPlanForm.reset();
                loadPracticePlans();
                showToast("Practice plan saved!");
            } catch (error) {
                console.error("Error saving plan:", error);
                alert(error.message || "Failed to save plan.");
            } finally {
                hideLoading();
            }
        });
    }
    setInterval(loadPracticePlans, 30000);

    // Initialize ground selects
    populateGroundSelects();
    setInterval(populateGroundSelects, 30000);
    refreshGroundList();

    // Do not init map while hidden; init lazily when map view opens

    // Navigate to map view handler
    var mapNavBtn = document.querySelector('nav .nav-btn[data-view="map"]');
    if (mapNavBtn) {
        mapNavBtn.addEventListener("click", function () {
            setTimeout(initMap, 100);
            if (mapInstance) mapInstance.invalidateSize();
        });
    }
}

// Initialize on DOM ready
if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
} else {
    init();
}

// Expose globals
window.deleteGround = deleteGround;
window.deletePracticePlan = deletePracticePlan;
window.showToast = showToast;
window.navigate = navigateTo;
