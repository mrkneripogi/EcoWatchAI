/* ==========================================================================
   EcoWatch AI — front-end helpers
   Global object `EcoWatch` exposes the methods the templates call.
   ========================================================================== */
(function () {
  "use strict";

  const CATEGORY_COLORS = {
    Biodegradable: "#6B8E23",
    Recyclable: "#4F8A8B",
    Hazardous: "#B5532A",
    Residual: "#7A7A52",
  };
  const SEVERITY_COLORS = {
    Low: "#3f8a52",
    Moderate: "#c98a2b",
    High: "#b5532a",
  };
  const STATUS_COLORS = {
    Pending: "#c98a2b",
    "In Progress": "#3d7ea6",
    Scheduled: "#7a6aa8",
    Resolved: "#3f8a52",
    Rejected: "#b5532a",
  };
  const BRAND = ["#2c5440", "#6b8e23", "#8fae8f", "#4f8a8b", "#c98a2b", "#7a6aa8", "#b5532a", "#3d7ea6"];

  function pickColors(labels, kind) {
    return labels.map(function (l, i) {
      if (kind === "category") return CATEGORY_COLORS[l] || BRAND[i % BRAND.length];
      if (kind === "severity") return SEVERITY_COLORS[l] || BRAND[i % BRAND.length];
      if (kind === "status") return STATUS_COLORS[l] || BRAND[i % BRAND.length];
      return BRAND[i % BRAND.length];
    });
  }

  function guessKind(labels) {
    if (labels.some((l) => CATEGORY_COLORS[l])) return "category";
    if (labels.every((l) => SEVERITY_COLORS[l])) return "severity";
    if (labels.some((l) => STATUS_COLORS[l])) return "status";
    return "brand";
  }

  const EcoWatch = {
    /* ---- Image upload: drag/drop + preview ---- */
    initUpload: function () {
      const area = document.getElementById("uploadArea");
      const input = document.getElementById("imageInput");
      const preview = document.getElementById("imagePreview");
      const placeholder = document.getElementById("uploadPlaceholder");
      const clearBtn = document.getElementById("clearImage");
      if (!area || !input) return;

      area.addEventListener("click", function () { input.click(); });

      ["dragenter", "dragover"].forEach(function (ev) {
        area.addEventListener(ev, function (e) { e.preventDefault(); area.classList.add("dragover"); });
      });
      ["dragleave", "drop"].forEach(function (ev) {
        area.addEventListener(ev, function (e) { e.preventDefault(); area.classList.remove("dragover"); });
      });
      area.addEventListener("drop", function (e) {
        if (e.dataTransfer.files.length) { input.files = e.dataTransfer.files; showPreview(); }
      });
      input.addEventListener("change", showPreview);
      if (clearBtn) {
        clearBtn.addEventListener("click", function () {
          input.value = "";
          preview.hidden = true;
          if (placeholder) placeholder.hidden = false;
          clearBtn.hidden = true;
        });
      }

      function showPreview() {
        const file = input.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = function (e) {
          preview.src = e.target.result;
          preview.hidden = false;
          if (placeholder) placeholder.hidden = true;
          if (clearBtn) clearBtn.hidden = false;
        };
        reader.readAsDataURL(file);
      }
    },

    /* ---- Copy selected barangay coordinates into lat/lng fields ---- */
    initBarangayCoords: function () {
      const btn = document.getElementById("useBarangayCoords");
      const select = document.querySelector('select[name="barangay_id"]');
      const latField = document.getElementById("latField");
      const lngField = document.getElementById("lngField");
      if (!btn || !select || !latField || !lngField) return;

      btn.addEventListener("click", function () {
        const opt = select.options[select.selectedIndex];
        if (!opt || !opt.value) {
          alert("Please select a barangay first.");
          return;
        }
        const lat = opt.getAttribute("data-lat");
        const lng = opt.getAttribute("data-lng");
        if (lat && lat !== "None") latField.value = lat;
        if (lng && lng !== "None") lngField.value = lng;
      });
    },

    /* ---- Submit button spinner ---- */
    initSubmitSpinner: function () {
      const form = document.getElementById("reportForm");
      const btn = document.getElementById("submitBtn");
      if (!form || !btn) return;
      form.addEventListener("submit", function () {
        const label = btn.querySelector(".btn-label");
        const spinner = btn.querySelector(".btn-spinner");
        if (label) label.hidden = true;
        if (spinner) spinner.hidden = false;
        btn.disabled = true;
      });
    },

    /* ---- Bar chart ---- */
    renderBarChart: function (canvasId, dataObj, label, horizontal) {
      const el = document.getElementById(canvasId);
      if (!el || typeof Chart === "undefined") return;
      const labels = Object.keys(dataObj || {});
      const values = Object.values(dataObj || {});
      new Chart(el, {
        type: "bar",
        data: {
          labels: labels,
          datasets: [{
            label: label || "Count",
            data: values,
            backgroundColor: pickColors(labels, guessKind(labels)),
            borderRadius: 8,
            maxBarThickness: 46,
          }],
        },
        options: {
          indexAxis: horizontal ? "y" : "x",
          responsive: true,
          plugins: { legend: { display: false } },
          scales: {
            x: { grid: { display: !horizontal ? false : true }, ticks: { font: { size: 11 } } },
            y: { beginAtZero: true, grid: { color: "rgba(0,0,0,0.05)" }, ticks: { precision: 0, font: { size: 11 } } },
          },
        },
      });
    },

    /* ---- Doughnut chart ---- */
    renderDoughnut: function (canvasId, dataObj) {
      const el = document.getElementById(canvasId);
      if (!el || typeof Chart === "undefined") return;
      const labels = Object.keys(dataObj || {});
      const values = Object.values(dataObj || {});
      new Chart(el, {
        type: "doughnut",
        data: {
          labels: labels,
          datasets: [{
            data: values,
            backgroundColor: pickColors(labels, guessKind(labels)),
            borderWidth: 2,
            borderColor: "#f7f3ea",
          }],
        },
        options: {
          responsive: true,
          cutout: "62%",
          plugins: { legend: { position: "bottom", labels: { font: { size: 11 }, padding: 14, usePointStyle: true } } },
        },
      });
    },

    /* ---- Monthly trend line ---- */
    renderTrend: function (canvasId, trends) {
      const el = document.getElementById(canvasId);
      if (!el || typeof Chart === "undefined") return;
      const labels = (trends || []).map(function (t) { return t.month; });
      const values = (trends || []).map(function (t) { return t.count; });
      new Chart(el, {
        type: "line",
        data: {
          labels: labels,
          datasets: [{
            label: "Reports",
            data: values,
            borderColor: "#2c5440",
            backgroundColor: "rgba(107,142,35,0.18)",
            fill: true,
            tension: 0.35,
            pointBackgroundColor: "#6b8e23",
            pointRadius: 4,
          }],
        },
        options: {
          responsive: true,
          plugins: { legend: { display: false } },
          scales: {
            x: { grid: { display: false }, ticks: { font: { size: 11 } } },
            y: { beginAtZero: true, grid: { color: "rgba(0,0,0,0.05)" }, ticks: { precision: 0, font: { size: 11 } } },
          },
        },
      });
    },

    /* ---- Leaflet map with report markers ---- */
    initMap: function (divId, apiUrl, center, zoom) {
      const el = document.getElementById(divId);
      if (!el || typeof L === "undefined") return;
      const map = L.map(divId).setView(center || [14.49, 121.01], zoom || 13);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(map);

      fetch(apiUrl)
        .then(function (r) { return r.json(); })
        .then(function (points) {
          if (!Array.isArray(points) || !points.length) return;
          const bounds = [];
          points.forEach(function (p) {
            if (p.lat == null || p.lng == null) return;
            const color = CATEGORY_COLORS[p.category] || "#2c5440";
            const marker = L.circleMarker([p.lat, p.lng], {
              radius: 9, fillColor: color, color: "#fff", weight: 2, fillOpacity: 0.85,
            }).addTo(map);
            marker.bindPopup(
              "<strong>" + (p.ticket_no || "Report") + "</strong><br>" +
              (p.title || "") + "<br>" +
              "<em>" + (p.category || "Unclassified") + " · " + (p.severity || "") + "</em><br>" +
              "Status: " + (p.status || "")
            );
            bounds.push([p.lat, p.lng]);
          });
          if (bounds.length) map.fitBounds(bounds, { padding: [40, 40], maxZoom: 15 });
        })
        .catch(function () { /* ignore map errors */ });
    },

    /* ---- Sysadmin: show/hide barangay field based on role ---- */
    initRoleToggle: function () {
      const select = document.getElementById("roleSelect");
      const field = document.getElementById("barangayField");
      if (!select || !field) return;
      function update() {
        field.style.display = select.value === "barangay_admin" ? "" : "none";
      }
      select.addEventListener("change", update);
      update();
    },

    /* ---- Resident coordinates map picker ---- */
    initPickerMap: function (divId, latInputId, lngInputId) {
      const el = document.getElementById(divId);
      const latField = document.getElementById(latInputId);
      const lngField = document.getElementById(lngInputId);
      if (!el || !latField || !lngField || typeof L === "undefined") return;

      // Initial center
      let initialLat = parseFloat(latField.value) || 14.49;
      let initialLng = parseFloat(lngField.value) || 121.01;
      
      const map = L.map(divId).setView([initialLat, initialLng], 13);
      
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(map);

      // Create a marker (draggable) at initial position
      let marker = L.marker([initialLat, initialLng], { draggable: true }).addTo(map);

      // Update fields function
      function updateFields(lat, lng) {
        latField.value = lat.toFixed(6);
        lngField.value = lng.toFixed(6);
      }

      // Update input fields on drag end
      marker.on("dragend", function (e) {
        const pos = marker.getLatLng();
        updateFields(pos.lat, pos.lng);
      });

      // Update marker and input fields on map click
      map.on("click", function (e) {
        const pos = e.latlng;
        marker.setLatLng(pos);
        updateFields(pos.lat, pos.lng);
      });

      // Listen to Barangay select change to center the map on the select barangay centroid
      const barangaySelect = document.querySelector('select[name="barangay_id"]');
      if (barangaySelect) {
        barangaySelect.addEventListener("change", function () {
          const opt = barangaySelect.options[barangaySelect.selectedIndex];
          if (!opt || !opt.value) return;
          const lat = parseFloat(opt.getAttribute("data-lat"));
          const lng = parseFloat(opt.getAttribute("data-lng"));
          if (!isNaN(lat) && !isNaN(lng)) {
            const newPos = [lat, lng];
            map.setView(newPos, 14);
            marker.setLatLng(newPos);
            updateFields(lat, lng);
          }
        });
      }
    },
  };

  /* ---- Global wiring: reveal-on-scroll + mobile nav ---- */
  document.addEventListener("DOMContentLoaded", function () {
    const reveals = document.querySelectorAll(".reveal");
    if ("IntersectionObserver" in window) {
      const obs = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("visible");
            obs.unobserve(entry.target);
          }
        });
      }, { threshold: 0.08 });
      reveals.forEach(function (r) { obs.observe(r); });
    } else {
      reveals.forEach(function (r) { r.classList.add("visible"); });
    }

    const navToggle = document.getElementById("navToggle");
    const navLinks = document.getElementById("navLinks");
    if (navToggle && navLinks) {
      navToggle.addEventListener("click", function () { navLinks.classList.toggle("open"); });
    }
  });

  window.EcoWatch = EcoWatch;
})();
