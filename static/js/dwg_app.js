/**
 * FTTH AutoCAD Automation - Frontend Logic
 * Handles file upload, data preview, AI analysis, DXF generation, and log streaming.
 * Scoped to avoid conflicts with main KML Converter app.
 */

// ===== State =====
let dwgParsedData = null;
let dwgEventSource = null;

// ===== DOM References =====
// Note: IDs have been prefixed with 'dwg' in the HTML
const dwgDropZone = document.getElementById('dwgDropZone');
const dwgFileInput = document.getElementById('dwgFileInput');
const dwgUploadProgress = document.getElementById('dwgUploadProgress');
const dwgProgressFill = document.getElementById('dwgProgressFill');
const dwgProgressText = document.getElementById('dwgProgressText');
const dwgStatusBadge = document.getElementById('dwgStatusBadge');
const dwgLogPanel = document.getElementById('dwgLogPanel');
const dwgLogBody = document.getElementById('dwgLogBody');

// Sections
const dwgPreviewSection = document.getElementById('dwgPreviewSection');
const dwgConfigSection = document.getElementById('dwgConfigSection');
const dwgAiSection = document.getElementById('dwgAiSection');
const dwgGenerateSection = document.getElementById('dwgGenerateSection');

// ===== Initialize =====
function initDwgAutomation() {
    setupDwgDropZone();
    setupDwgTabs();
    setupDwgLogStream();

    const toggleLogsBtn = document.getElementById('dwgToggleLogs');
    if (toggleLogsBtn) {
        toggleLogsBtn.addEventListener('click', toggleDwgLogPanel);
    }
}

// Call init when the script is loaded or when the page is shown
// For this integration, we might want to call it when the tab is switched
document.addEventListener('DOMContentLoaded', initDwgAutomation);

// ===== File Upload =====
function setupDwgDropZone() {
    if (!dwgDropZone || !dwgFileInput) return;

    dwgDropZone.addEventListener('click', () => dwgFileInput.click());

    dwgDropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dwgDropZone.classList.add('dragover');
    });

    dwgDropZone.addEventListener('dragleave', () => {
        dwgDropZone.classList.remove('dragover');
    });

    dwgDropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dwgDropZone.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            uploadDwgFile(files[0]);
        }
    });

    dwgFileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            uploadDwgFile(e.target.files[0]);
        }
    });
}

async function uploadDwgFile(file) {
    const ext = file.name.split('.').pop().toLowerCase();
    if (!['kml', 'kmz'].includes(ext)) {
        showDwgError('Hanya file KML dan KMZ yang didukung!');
        return;
    }

    setDwgStatus('processing', 'Uploading...');
    showDwgProgress(true);
    updateDwgProgress(30, `Uploading ${file.name}...`);

    const formData = new FormData();
    formData.append('file', file);

    try {
        updateDwgProgress(60, 'Parsing KML...');

        const response = await fetch('/api/upload-kml', {
            method: 'POST',
            body: formData,
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || 'Upload failed');
        }

        updateDwgProgress(100, 'Done!');
        dwgParsedData = data;

        setTimeout(() => {
            showDwgProgress(false);
            displayDwgPreview(data);
            setDwgStatus('ready', 'Data Loaded');
        }, 500);

    } catch (error) {
        showDwgProgress(false);
        setDwgStatus('error', 'Error');
        showDwgError(`Upload gagal: ${error.message}`);
    }
}

function showDwgProgress(show) {
    if (dwgUploadProgress) dwgUploadProgress.style.display = show ? 'block' : 'none';
}

function updateDwgProgress(percent, text) {
    if (dwgProgressFill) dwgProgressFill.style.width = `${percent}%`;
    if (dwgProgressText) dwgProgressText.textContent = text;
}

// ===== Data Preview =====
function displayDwgPreview(data) {
    // Show sections
    if (dwgPreviewSection) dwgPreviewSection.classList.remove('hidden');
    if (dwgConfigSection) dwgConfigSection.classList.remove('hidden');
    if (dwgAiSection) dwgAiSection.classList.remove('hidden');
    if (dwgGenerateSection) dwgGenerateSection.classList.remove('hidden');

    // Stats
    const summary = data.summary;
    const statsGrid = document.getElementById('dwgStatsGrid');
    if (statsGrid) {
        statsGrid.innerHTML = `
            <div class="stat-card">
                <div class="stat-value">${summary.total_placemarks}</div>
                <div class="stat-label">Total Placemarks</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">${summary.total_routes}</div>
                <div class="stat-label">Cable Routes</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">${summary.total_folders}</div>
                <div class="stat-label">Folders</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">${formatDwgNumber(summary.estimated_cable_length_m)}</div>
                <div class="stat-label">Est. Cable (m)</div>
            </div>
            ${Object.entries(summary.component_counts || {}).map(([type, count]) => `
                <div class="stat-card">
                    <div class="stat-value">${count}</div>
                    <div class="stat-label">${type.toUpperCase()}</div>
                </div>
            `).join('')}
        `;
    }

    // Placemarks table
    const placemarksBody = document.querySelector('#dwgPlacemarksTable tbody');
    if (placemarksBody) {
        placemarksBody.innerHTML = data.placemarks.map((pm, i) => `
            <tr>
                <td>${i + 1}</td>
                <td>${escapeDwgHtml(pm.name)}</td>
                <td><span class="type-badge ${pm.type}">${pm.type}</span></td>
                <td>${escapeDwgHtml(pm.folder)}</td>
                <td>${pm.latitude.toFixed(6)}</td>
                <td>${pm.longitude.toFixed(6)}</td>
            </tr>
        `).join('');
    }

    // Routes table
    const routesBody = document.querySelector('#dwgRoutesTable tbody');
    if (routesBody) {
        routesBody.innerHTML = (data.routes || []).map((r, i) => `
            <tr>
                <td>${i + 1}</td>
                <td>${escapeDwgHtml(r.name)}</td>
                <td><span class="type-badge ${r.type}">${r.type}</span></td>
                <td>${escapeDwgHtml(r.folder)}</td>
                <td>${r.num_points}</td>
            </tr>
        `).join('');
    }

    // Folders list
    const folderList = document.getElementById('dwgFolderList');
    if (folderList) {
        folderList.innerHTML = (data.folders || []).map(f =>
            `<li>📁 ${escapeDwgHtml(f)}</li>`
        ).join('');
    }

    // Scroll to preview
    if (dwgPreviewSection) dwgPreviewSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ===== Tabs =====
function setupDwgTabs() {
    document.querySelectorAll('.dwg-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            const tabName = tab.dataset.tab;

            // Update active tab
            document.querySelectorAll('.dwg-tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');

            // Update active content
            document.querySelectorAll('.dwg-tab-content').forEach(c => c.classList.remove('active'));
            document.getElementById(`dwg-tab-${tabName}`).classList.add('active');
        });
    });
}

// ===== AI Analysis =====
async function runAIAnalysis(type) {
    if (!dwgParsedData) {
        showDwgError('Upload KML file terlebih dahulu!');
        return;
    }

    setDwgStatus('processing', 'AI Analyzing...');
    const aiResult = document.getElementById('dwgAiResult');
    const aiResultBody = document.getElementById('dwgAiResultBody');
    const aiModel = document.getElementById('dwgAiModel');

    if (aiResult) aiResult.classList.remove('hidden');
    if (aiResultBody) aiResultBody.textContent = '⏳ Menunggu respons dari GROQ AI...';

    try {
        const response = await fetch('/api/ai-analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ type }),
        });

        const data = await response.json();

        if (data.status === 'success') {
            const content = data.analysis || data.suggestions || data.estimation || '';
            if (aiResultBody) aiResultBody.textContent = content;
            if (aiModel) aiModel.textContent = data.model || '';
            setDwgStatus('ready', 'AI Done');
        } else if (data.status === 'unavailable') {
            if (aiResultBody) aiResultBody.textContent = `⚠️ ${data.message}`;
            setDwgStatus('ready', 'Ready');
        } else {
            throw new Error(data.message || data.error || 'AI analysis failed');
        }

    } catch (error) {
        if (aiResultBody) aiResultBody.textContent = `❌ Error: ${error.message}`;
        setDwgStatus('error', 'AI Error');
    }
}

// ===== DXF Generation =====
async function generateDXF() {
    if (!dwgParsedData) {
        showDwgError('Upload KML file terlebih dahulu!');
        return;
    }

    const generateBtn = document.getElementById('dwgGenerateBtn');
    if (generateBtn) {
        generateBtn.disabled = true;
        generateBtn.innerHTML = '<span class="spinner"></span> Generating...';
    }
    setDwgStatus('processing', 'Generating DXF...');

    const projectInfo = {
        project_name: document.getElementById('dwgProjectName').value,
        location: document.getElementById('dwgProjectLocation').value,
        designer: document.getElementById('dwgDesignerName').value,
        dxf_scale: document.getElementById('dwgDxfScale').value,
    };

    try {
        const response = await fetch('/api/generate-dxf', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(projectInfo),
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || 'Generation failed');
        }

        // Show download section
        const downloadSection = document.getElementById('dwgDownloadSection');
        if (downloadSection) downloadSection.classList.remove('hidden');
        document.getElementById('dwgDownloadFilename').textContent = data.filename;
        document.getElementById('dwgDownloadBtn').href = data.download_url;

        setDwgStatus('ready', 'DXF Ready');

        // Show log panel automatically
        if (dwgLogPanel) dwgLogPanel.classList.remove('hidden');

    } catch (error) {
        setDwgStatus('error', 'Error');
        showDwgError(`DXF generation gagal: ${error.message}`);
    } finally {
        if (generateBtn) {
            generateBtn.disabled = false;
            generateBtn.innerHTML = `
                Generate DXF File
            `;
        }
    }
}

// ===== AutoLISP Generation =====
async function generateLISP() {
    if (!dwgParsedData) {
        showDwgError('Upload KML file terlebih dahulu!');
        return;
    }

    const btn = document.getElementById('dwgGenerateLispBtn');
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner"></span> Generating LISP...';
    }
    setDwgStatus('processing', 'Generating AutoLISP...');

    // Show log panel
    if (dwgLogPanel) dwgLogPanel.classList.remove('hidden');

    try {
        const response = await fetch('/api/generate-lisp', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({}),
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || 'LISP generation failed');
        }

        // Show download section
        const downloadLispSection = document.getElementById('dwgDownloadLispSection');
        if (downloadLispSection) downloadLispSection.classList.remove('hidden');
        document.getElementById('dwgDownloadLispFilename').textContent = data.filename;
        document.getElementById('dwgDownloadLispBtn').href = data.download_url;

        setDwgStatus('ready', 'LISP Ready');

    } catch (error) {
        setDwgStatus('error', 'Error');
        showDwgError(`AutoLISP generation gagal: ${error.message}`);
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = `
                Generate AutoLISP (.lsp)
            `;
        }
    }
}

// ===== Log Streaming (SSE) =====
function setupDwgLogStream() {
    if (dwgEventSource) dwgEventSource.close();

    dwgEventSource = new EventSource('/api/logs');

    dwgEventSource.onmessage = (event) => {
        const data = JSON.parse(event.data);
        if (data.heartbeat) return;

        addDwgLogEntry(data.message);
    };

    dwgEventSource.onerror = () => {
        // Retry after a delay
        setTimeout(() => {
            if (dwgEventSource.readyState === EventSource.CLOSED) {
                setupDwgLogStream();
            }
        }, 3000);
    };
}

function addDwgLogEntry(message) {
    const entry = document.createElement('div');
    entry.className = 'log-entry';

    if (message.includes('✅') || message.includes('🎉')) {
        entry.classList.add('log-success');
    } else if (message.includes('❌')) {
        entry.classList.add('log-error');
    }

    entry.textContent = message;
    if (dwgLogBody) {
        dwgLogBody.appendChild(entry);
        dwgLogBody.scrollTop = dwgLogBody.scrollHeight;
    }
}

function clearDwgLogs() {
    if (dwgLogBody) dwgLogBody.innerHTML = '<div class="log-entry log-info">Logs cleared.</div>';
}

function toggleDwgLogPanel() {
    if (dwgLogPanel) dwgLogPanel.classList.toggle('hidden');
}

// ===== UI Helpers =====
function setDwgStatus(type, text) {
    if (dwgStatusBadge) {
        dwgStatusBadge.className = `status-badge ${type}`;
        dwgStatusBadge.querySelector('span:last-child').textContent = text;
    }
}

function showDwgError(message) {
    // Create a toast notification
    const toast = document.createElement('div');
    toast.style.cssText = `
        position: fixed;
        top: 80px;
        right: 24px;
        z-index: 1000;
        background: rgba(255, 68, 68, 0.15);
        border: 1px solid rgba(255, 68, 68, 0.3);
        color: #ff6b6b;
        padding: 14px 20px;
        border-radius: 12px;
        font-size: 0.88rem;
        backdrop-filter: blur(16px);
        animation: card-enter 0.3s ease-out;
        max-width: 400px;
    `;
    toast.textContent = `❌ ${message}`;
    document.body.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateY(-10px)';
        toast.style.transition = 'all 0.3s ease';
        setTimeout(() => toast.remove(), 300);
    }, 5000);
}

function formatDwgNumber(num) {
    if (num >= 1000) {
        return (num / 1000).toFixed(1) + 'k';
    }
    return Math.round(num).toString();
}

function escapeDwgHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
