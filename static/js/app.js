
// ===== STATE =====
let currentToken = null;
let selectedFile = null;
let selectedFormat = 'excel';
let totalConverted = 0;
let totalCoords = 0;
let totalPlacemarks = 0;
let currentBoqToken = null;
let currentBoundaryToken = null;
let currentDesignToken = null;
let map = null;
let mapLayerGroup = null;

// ===== DOM =====
const uploadZone = document.getElementById('uploadZone');
const fileInput = document.getElementById('fileInput');
const fileBar = document.getElementById('fileBar');
const processing = document.getElementById('processing');
const errorMsg = document.getElementById('errorMsg');
const results = document.getElementById('results');

// ===== SIDEBAR / NAVIGATION =====
function showPage(pageId) {
    // Hide all pages
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    // Show target page
    const page = document.getElementById('page-' + pageId);
    if (page) page.classList.add('active');

    // Update Nav
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
    const navItems = document.querySelectorAll('.nav-item');
    // Map pageId to list index if needed, or query by data-attribute
    const button = document.querySelector(`.nav-item[data-page="${pageId}"]`);
    if (button) button.classList.add('active');

    // Mobile: Close sidebar on selection
    if (window.innerWidth <= 768) {
        document.getElementById('sidebar').classList.add('-translate-x-full');
    }

    // Update Title
    const titles = {
        'dashboard': 'Dashboard',
        'converter': 'KML Converter',
        'homepass': 'HOMEPASS DATABASE',
        'cable-calc': 'Kalkulator Kabel',
        'pole-gen': 'KML Pole Automation',
        'dwg-automation': 'AutoCAD Automation',
        'boq': 'Generate BOQ',
        'boundary-gen': 'Boundary Generator'
    };
    const titleEl = document.getElementById('topbarTitle');
    if (titleEl) titleEl.innerText = titles[pageId] || pageId;

    if (pageId === 'boundary-gen') {
        setTimeout(() => {
            initBoundaryMap();
        }, 300);
    }
}

function toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    // We toggle the translate class. 
    // Default (mobile): -translate-x-full (hidden)
    // Toggled: remove -translate-x-full (visible)
    sidebar.classList.toggle('-translate-x-full');
}

// ===== CLOCK (Handled in index_modern.html inline script but good to have here too) =====
// Removed to avoid conflict/duplication

// ===== FORMAT TOGGLE =====
function setFormat(fmt) {
    selectedFormat = fmt;
    document.querySelectorAll('.format-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.format === fmt);
        // Tailwind styling for active state is handled via CSS or class swapping
        // In this app we might need to manually swap classes if using Tailwind only
        if (btn.dataset.format === fmt) {
            btn.classList.add('text-white', 'bg-slate-700');
            btn.classList.remove('text-slate-400');
        } else {
            btn.classList.remove('text-white', 'bg-slate-700');
            btn.classList.add('text-slate-400');
        }
    });
}

// ===== DRAG & DROP =====
if (uploadZone) {
    uploadZone.addEventListener('click', () => fileInput.click());

    uploadZone.addEventListener('dragover', e => {
        e.preventDefault();
        uploadZone.classList.add('border-brand-500', 'bg-slate-800/50'); // Tailwind hover style
    });

    uploadZone.addEventListener('dragleave', () => {
        uploadZone.classList.remove('border-brand-500', 'bg-slate-800/50');
    });

    uploadZone.addEventListener('drop', e => {
        e.preventDefault();
        uploadZone.classList.remove('border-brand-500', 'bg-slate-800/50');
        if (e.dataTransfer.files.length > 0) handleFile(e.dataTransfer.files[0]);
    });
}

if (fileInput) {
    fileInput.addEventListener('change', () => {
        if (fileInput.files.length > 0) handleFile(fileInput.files[0]);
    });
}

function handleFile(file) {
    if (!file.name.toLowerCase().endsWith('.kml')) {
        showError('Please select a .kml file');
        return;
    }
    selectedFile = file;
    document.getElementById('fileName').textContent = file.name;
    document.getElementById('fileSize').textContent = formatSize(file.size);
    uploadZone.classList.add('hidden');
    fileBar.classList.remove('hidden');
    fileBar.classList.add('flex'); // Ensure flex display
    hideError();
    results.classList.add('hidden');
}

// ===== CONVERT =====
async function convertFile() {
    if (!selectedFile) return;

    const btn = document.getElementById('convertBtn');
    const originalText = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<div class="spinner border-2 w-4 h-4 mr-2"></div> Converting...';

    fileBar.classList.add('hidden');
    fileBar.classList.remove('flex');
    processing.classList.remove('hidden');
    hideError();
    results.classList.add('hidden');

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('format', selectedFormat);

    try {
        const response = await fetch('/convert', { method: 'POST', body: formData });
        const data = await response.json();
        processing.classList.add('hidden');

        if (!response.ok || data.error) {
            showError(data.error || 'Conversion failed');
            fileBar.classList.remove('hidden');
            fileBar.classList.add('flex');
            btn.disabled = false;
            btn.innerHTML = originalText;
            return;
        }

        currentToken = data.token;

        // Update stats
        if (document.getElementById('statRows')) document.getElementById('statRows').textContent = data.total_rows.toLocaleString();
        if (document.getElementById('statPlacemarks')) document.getElementById('statPlacemarks').textContent = data.total_placemarks.toLocaleString();
        if (document.getElementById('statInputSize')) document.getElementById('statInputSize').textContent = data.file_size_kb + ' KB';
        if (document.getElementById('statTime')) document.getElementById('statTime').textContent = data.elapsed_seconds + 's';
        if (document.getElementById('outputSizeText')) document.getElementById('outputSizeText').textContent = `Output: ${data.output_size_kb} KB`;

        // Preview badge
        const pc = Math.min(data.total_rows, 50);
        if (document.getElementById('previewBadge'))
            document.getElementById('previewBadge').textContent =
                data.total_rows <= 50 ? `All ${data.total_rows} rows` : `First ${pc} of ${data.total_rows} rows`;

        // Preview table
        const tbody = document.getElementById('previewBody');
        tbody.innerHTML = '';
        data.preview.forEach((row, idx) => {
            const tr = document.createElement('tr');
            tr.className = 'hover:bg-white/5 transition-colors';
            const name = row.name || '-';
            const folder = row.folder || '-';
            tr.innerHTML = `
                <td class="px-6 py-3">${idx + 1}</td>
                <td class="px-6 py-3 font-medium text-white" title="${name}">${name}</td>
                <td class="px-6 py-3">${folder}</td>
                <td class="px-6 py-3 font-mono">${row.lat}</td>
                <td class="px-6 py-3 font-mono">${row.lon}</td>
            `;
            tbody.appendChild(tr);
        });

        results.classList.remove('hidden');

        // Update dashboard counters
        totalConverted++;
        totalCoords += data.total_rows;
        totalPlacemarks += data.total_placemarks;
        updateDashStats();

    } catch (err) {
        processing.classList.add('hidden');
        showError('Connection error: ' + err.message);
        fileBar.classList.remove('hidden');
        fileBar.classList.add('flex');
    }

    btn.disabled = false;
    btn.innerHTML = originalText;
}

// ===== DOWNLOAD =====
function downloadFile(fmt) {
    if (!currentToken) return;
    window.location.href = `/download/${currentToken}?format=${fmt}`;
}

// ===== RESET =====
function resetConverter() {
    selectedFile = null;
    currentToken = null;
    fileInput.value = '';

    uploadZone.classList.remove('hidden');
    fileBar.classList.add('hidden');
    fileBar.classList.remove('flex');

    processing.classList.add('hidden');
    results.classList.add('hidden');
    hideError();
}

// ===== DASHBOARD STATS =====
function updateDashStats() {
    if (document.getElementById('dashConverted')) document.getElementById('dashConverted').textContent = totalConverted;
    if (document.getElementById('dashCoords')) document.getElementById('dashCoords').textContent = totalCoords.toLocaleString();
    if (document.getElementById('dashPlacemarks')) document.getElementById('dashPlacemarks').textContent = totalPlacemarks.toLocaleString();
}

// ===== HELPERS =====
function showError(msg) {
    const errText = document.getElementById('errorText');
    if (errText) errText.textContent = msg;
    if (errorMsg) errorMsg.classList.remove('hidden');
}

function hideError() {
    if (errorMsg) errorMsg.classList.add('hidden');
}

function formatSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
}

// ===== BOQ, HOMEPASS, CABLE CALC, POLE GEN =====
// (Copying logic as involves simple fetch/dom manipulation, minor class adjustments for visibility)

async function generateBoq() {
    // ... existing logic but using classList.remove('hidden') instead of style.display ...
    // Since index_modern.html might still use style tags in some placeholders or user might not have updated BOQ page fully,
    // I will try to support both hidden class and display style.
    console.log("BOQ not fully implemented in modern UI yet");
}

// ... (Simulated Logic for other tools matching modern classes) ...

let currentHpToken = null;
async function generateHomepassDB() {
    const kmlFile = document.getElementById('hpFileInput').files[0];
    if (!kmlFile) { alert("Please select KML file"); return; }

    const loading = document.getElementById('hpProcessing');
    const resDiv = document.getElementById('hpResult');
    const errDiv = document.getElementById('hpError');

    loading.classList.remove('hidden');
    resDiv.classList.add('hidden');
    errDiv.classList.add('hidden');

    const formData = new FormData();
    formData.append('kml_file', kmlFile);

    try {
        const response = await fetch('/generate_homepass_db', { method: 'POST', body: formData });
        const result = await response.json();
        if (result.error) throw new Error(result.error);

        currentHpToken = result.token;
        resDiv.classList.remove('hidden');
    } catch (e) {
        errDiv.innerText = e.message;
        errDiv.classList.remove('hidden');
    } finally {
        loading.classList.add('hidden');
    }
}

function downloadHpFile() { // Updated name to match index_modern.html
    if (currentHpToken) window.location.href = `/download_homepass_db/${currentHpToken}`;
}

// POLE GEN
let currentPoleToken = null;
async function generatePoles() {
    const kmlFile = document.getElementById('poleFileInput').files[0];
    if (!kmlFile) { alert('Pilih file KML terlebih dahulu'); return; }

    const loading = document.getElementById('poleProcessing');
    const resDiv = document.getElementById('poleResult');
    const errDiv = document.getElementById('poleError');

    loading.classList.remove('hidden');
    resDiv.classList.add('hidden');
    errDiv.classList.add('hidden');

    const formData = new FormData();
    formData.append('kml_file', kmlFile);
    formData.append('distance', document.getElementById('poleDistance').value);
    formData.append('prefix', document.getElementById('polePrefix').value);
    formData.append('angle_threshold', document.getElementById('angleThreshold').value);

    try {
        const response = await fetch('/generate_poles', { method: 'POST', body: formData });
        const result = await response.json();
        if (result.error) throw new Error(result.error);

        currentPoleToken = result.token;
        document.getElementById('poleCount').textContent = `Total ${result.pole_count} tiang berhasil di-generate`;
        resDiv.classList.remove('hidden');
    } catch (e) {
        errDiv.innerText = e.message;
        errDiv.classList.remove('hidden');
    } finally {
        loading.classList.add('hidden');
    }
}

function downloadPoles() {
    if (currentPoleToken) window.location.href = `/download_poles/${currentPoleToken}`;
}

// CABLE CALC
function calculateSlack() {
    const input = parseFloat(document.getElementById('calcInput').value) || 0;
    // Simple 2% calc based on index_modern.html simple UI
    // The complex calculator was simplified in UI, let's just do simple logic for now or full if elements exist.

    // In index_modern.html I only put one input: calcInput.
    const res = input + (input * 0.02);
    document.getElementById('calcResult').innerText = res.toFixed(2) + ' m';
}


// ===== BOUNDARY GENERATOR =====
// ===== BOUNDARY GENERATOR =====
async function generateBoundaries() {
    const kmlFile = document.getElementById('boundaryFileInput').files[0];
    if (!kmlFile) { alert('Pilih file KML terlebih dahulu'); return; }

    const loading = document.getElementById('boundaryProcessing');
    const resDiv = document.getElementById('boundaryResult');
    const errDiv = document.getElementById('boundaryError');
    const useAi = document.getElementById('boundaryUseAi').checked;

    loading.classList.remove('hidden');
    resDiv.classList.add('hidden');
    errDiv.classList.add('hidden');

    const formData = new FormData();
    formData.append('kml_file', kmlFile);
    formData.append('use_ai', useAi);

    try {
        const response = await fetch('/generate_boundaries', { method: 'POST', body: formData });
        const result = await response.json();
        if (result.error) throw new Error(result.error);

        currentBoundaryToken = result.token;
        document.getElementById('boundaryCountText').textContent = `Created ${result.boundary_count} Boundaries`;

        // Render on Map
        if (result.geojson && mapLayerGroup) {
            drawBoundariesOnMap(result.geojson);
        }

        resDiv.classList.remove('hidden');
    } catch (e) {
        errDiv.innerText = e.message;
        errDiv.classList.remove('hidden');
    } finally {
        loading.classList.add('hidden');
    }
}

function downloadBoundaries() {
    if (currentBoundaryToken) window.location.href = `/download_boundaries/${currentBoundaryToken}`;
}

// Helper for Boundary Dropzone
const boundaryDropzone = document.getElementById('boundary-dropzone');
if (boundaryDropzone) {
    const boundaryInput = document.getElementById('boundaryFileInput');
    boundaryDropzone.addEventListener('click', () => boundaryInput.click());

    boundaryInput.addEventListener('change', () => {
        if (boundaryInput.files.length > 0) {
            const file = boundaryInput.files[0];
            const info = document.getElementById('boundaryFileInfo');
            if (info) {
                info.textContent = file.name;
                info.classList.remove('hidden');
            }
        }
    });
}

// ===== MAP LOGIC =====

function initBoundaryMap() {
    if (map) {
        map.invalidateSize();
        return;
    }

    // Initialize map
    map = L.map('boundaryMap').setView([-6.2088, 106.8456], 13); // Default Jakarta

    // Add OpenStreetMap tile layer
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors'
    }).addTo(map);

    mapLayerGroup = L.layerGroup().addTo(map);
}

function drawBoundariesOnMap(geojson) {
    if (!mapLayerGroup) return;
    mapLayerGroup.clearLayers();

    const geoLayer = L.geoJSON(geojson, {
        pointToLayer: function (feature, latlng) {
            // Style Points (Homepass)
            if (feature.properties.type === 'HOMEPASS') {
                return L.circleMarker(latlng, {
                    radius: 4,
                    fillColor: "#00ff00",
                    color: "#000",
                    weight: 1,
                    opacity: 1,
                    fillOpacity: 0.8
                });
            }
        },
        style: function (feature) {
            // Style Polygons (Boundary)
            if (feature.geometry.type === 'Polygon') {
                return {
                    color: '#ff0000',
                    weight: 2,
                    fillColor: '#ff0000',
                    fillOpacity: 0.1
                };
            }
        },
        onEachFeature: function (feature, layer) {
            if (feature.properties.name) {
                let popupContent = `<b>${feature.properties.name}</b>`;
                if (feature.properties.description) {
                    popupContent += `<br>${feature.properties.description}`;
                }
                if (feature.properties.boundary) {
                    popupContent += `<br><i>${feature.properties.boundary}</i>`;
                }
                layer.bindPopup(popupContent);
            }
        }
    }).addTo(mapLayerGroup);

    // Fit bounds
    if (geoLayer.getBounds().isValid()) {
        map.fitBounds(geoLayer.getBounds());
    }
}

