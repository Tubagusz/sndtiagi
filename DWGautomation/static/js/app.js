/**
 * FTTH AutoCAD Automation - Frontend Logic
 * Handles file upload, data preview, AI analysis, DXF generation, and log streaming.
 */

// ===== State =====
let parsedData = null;
let eventSource = null;

// ===== DOM References =====
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const uploadProgress = document.getElementById('uploadProgress');
const progressFill = document.getElementById('progressFill');
const progressText = document.getElementById('progressText');
const statusBadge = document.getElementById('statusBadge');
const logPanel = document.getElementById('logPanel');
const logBody = document.getElementById('logBody');

// Sections
const previewSection = document.getElementById('previewSection');
const configSection = document.getElementById('configSection');
const aiSection = document.getElementById('aiSection');
const generateSection = document.getElementById('generateSection');

// ===== Initialize =====
document.addEventListener('DOMContentLoaded', () => {
    setupDropZone();
    setupTabs();
    setupLogStream();

    document.getElementById('toggleLogs').addEventListener('click', toggleLogPanel);
});

// ===== File Upload =====
function setupDropZone() {
    dropZone.addEventListener('click', () => fileInput.click());

    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('dragover');
    });

    dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('dragover');
    });

    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            uploadFile(files[0]);
        }
    });

    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            uploadFile(e.target.files[0]);
        }
    });
}

async function uploadFile(file) {
    const ext = file.name.split('.').pop().toLowerCase();
    if (!['kml', 'kmz'].includes(ext)) {
        showError('Hanya file KML dan KMZ yang didukung!');
        return;
    }

    setStatus('processing', 'Uploading...');
    showProgress(true);
    updateProgress(30, `Uploading ${file.name}...`);

    const formData = new FormData();
    formData.append('file', file);

    try {
        updateProgress(60, 'Parsing KML...');

        const response = await fetch('/api/upload-kml', {
            method: 'POST',
            body: formData,
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || 'Upload failed');
        }

        updateProgress(100, 'Done!');
        parsedData = data;

        setTimeout(() => {
            showProgress(false);
            displayPreview(data);
            setStatus('ready', 'Data Loaded');
        }, 500);

    } catch (error) {
        showProgress(false);
        setStatus('error', 'Error');
        showError(`Upload gagal: ${error.message}`);
    }
}

function showProgress(show) {
    uploadProgress.style.display = show ? 'block' : 'none';
}

function updateProgress(percent, text) {
    progressFill.style.width = `${percent}%`;
    progressText.textContent = text;
}

// ===== Data Preview =====
function displayPreview(data) {
    // Show sections
    previewSection.classList.remove('hidden');
    configSection.classList.remove('hidden');
    aiSection.classList.remove('hidden');
    generateSection.classList.remove('hidden');

    // Stats
    const summary = data.summary;
    const statsGrid = document.getElementById('statsGrid');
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
            <div class="stat-value">${formatNumber(summary.estimated_cable_length_m)}</div>
            <div class="stat-label">Est. Cable (m)</div>
        </div>
        ${Object.entries(summary.component_counts || {}).map(([type, count]) => `
            <div class="stat-card">
                <div class="stat-value">${count}</div>
                <div class="stat-label">${type.toUpperCase()}</div>
            </div>
        `).join('')}
    `;

    // Placemarks table
    const placemarksBody = document.querySelector('#placemarksTable tbody');
    placemarksBody.innerHTML = data.placemarks.map((pm, i) => `
        <tr>
            <td>${i + 1}</td>
            <td>${escapeHtml(pm.name)}</td>
            <td><span class="type-badge ${pm.type}">${pm.type}</span></td>
            <td>${escapeHtml(pm.folder)}</td>
            <td>${pm.latitude.toFixed(6)}</td>
            <td>${pm.longitude.toFixed(6)}</td>
        </tr>
    `).join('');

    // Routes table
    const routesBody = document.querySelector('#routesTable tbody');
    routesBody.innerHTML = (data.routes || []).map((r, i) => `
        <tr>
            <td>${i + 1}</td>
            <td>${escapeHtml(r.name)}</td>
            <td><span class="type-badge ${r.type}">${r.type}</span></td>
            <td>${escapeHtml(r.folder)}</td>
            <td>${r.num_points}</td>
        </tr>
    `).join('');

    // Folders list
    const folderList = document.getElementById('folderList');
    folderList.innerHTML = (data.folders || []).map(f =>
        `<li>📁 ${escapeHtml(f)}</li>`
    ).join('');

    // Scroll to preview
    previewSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ===== Tabs =====
function setupTabs() {
    document.querySelectorAll('.tab').forEach(tab => {
        tab.addEventListener('click', () => {
            const tabName = tab.dataset.tab;

            // Update active tab
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');

            // Update active content
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            document.getElementById(`tab-${tabName}`).classList.add('active');
        });
    });
}

// ===== AI Analysis =====
async function runAIAnalysis(type) {
    if (!parsedData) {
        showError('Upload KML file terlebih dahulu!');
        return;
    }

    setStatus('processing', 'AI Analyzing...');
    const aiResult = document.getElementById('aiResult');
    const aiResultBody = document.getElementById('aiResultBody');
    const aiModel = document.getElementById('aiModel');

    aiResult.classList.remove('hidden');
    aiResultBody.textContent = '⏳ Menunggu respons dari GROQ AI...';

    try {
        const response = await fetch('/api/ai-analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ type }),
        });

        const data = await response.json();

        if (data.status === 'success') {
            const content = data.analysis || data.suggestions || data.estimation || '';
            aiResultBody.textContent = content;
            aiModel.textContent = data.model || '';
            setStatus('ready', 'AI Done');
        } else if (data.status === 'unavailable') {
            aiResultBody.textContent = `⚠️ ${data.message}`;
            setStatus('ready', 'Ready');
        } else {
            throw new Error(data.message || data.error || 'AI analysis failed');
        }

    } catch (error) {
        aiResultBody.textContent = `❌ Error: ${error.message}`;
        setStatus('error', 'AI Error');
    }
}

// ===== DXF Generation =====
async function generateDXF() {
    if (!parsedData) {
        showError('Upload KML file terlebih dahulu!');
        return;
    }

    const generateBtn = document.getElementById('generateBtn');
    generateBtn.disabled = true;
    generateBtn.innerHTML = '<span class="spinner"></span> Generating...';
    setStatus('processing', 'Generating DXF...');

    const projectInfo = {
        project_name: document.getElementById('projectName').value,
        location: document.getElementById('projectLocation').value,
        designer: document.getElementById('designerName').value,
        dxf_scale: document.getElementById('dxfScale').value,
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
        const downloadSection = document.getElementById('downloadSection');
        downloadSection.classList.remove('hidden');
        document.getElementById('downloadFilename').textContent = data.filename;
        document.getElementById('downloadBtn').href = data.download_url;

        setStatus('ready', 'DXF Ready');

        // Show log panel automatically
        logPanel.classList.remove('hidden');

    } catch (error) {
        setStatus('error', 'Error');
        showError(`DXF generation gagal: ${error.message}`);
    } finally {
        generateBtn.disabled = false;
        generateBtn.innerHTML = `
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                <polyline points="14 2 14 8 20 8"/>
                <line x1="12" y1="18" x2="12" y2="12"/>
                <line x1="9" y1="15" x2="15" y2="15"/>
            </svg>
            Generate DXF File
        `;
    }
}

// ===== AutoLISP Generation =====
async function generateLISP() {
    if (!parsedData) {
        showError('Upload KML file terlebih dahulu!');
        return;
    }

    const btn = document.getElementById('generateLispBtn');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Generating LISP...';
    setStatus('processing', 'Generating AutoLISP...');

    // Show log panel
    logPanel.classList.remove('hidden');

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
        const downloadLispSection = document.getElementById('downloadLispSection');
        downloadLispSection.classList.remove('hidden');
        document.getElementById('downloadLispFilename').textContent = data.filename;
        document.getElementById('downloadLispBtn').href = data.download_url;

        setStatus('ready', 'LISP Ready');

    } catch (error) {
        setStatus('error', 'Error');
        showError(`AutoLISP generation gagal: ${error.message}`);
    } finally {
        btn.disabled = false;
        btn.innerHTML = `
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M16 18l6-6-6-6"/>
                <path d="M8 6l-6 6 6 6"/>
            </svg>
            Generate AutoLISP (.lsp)
        `;
    }
}

// ===== Log Streaming (SSE) =====
function setupLogStream() {
    eventSource = new EventSource('/api/logs');

    eventSource.onmessage = (event) => {
        const data = JSON.parse(event.data);
        if (data.heartbeat) return;

        addLogEntry(data.message);
    };

    eventSource.onerror = () => {
        // Retry after a delay
        setTimeout(() => {
            if (eventSource.readyState === EventSource.CLOSED) {
                setupLogStream();
            }
        }, 3000);
    };
}

function addLogEntry(message) {
    const entry = document.createElement('div');
    entry.className = 'log-entry';

    if (message.includes('✅') || message.includes('🎉')) {
        entry.classList.add('log-success');
    } else if (message.includes('❌')) {
        entry.classList.add('log-error');
    }

    entry.textContent = message;
    logBody.appendChild(entry);
    logBody.scrollTop = logBody.scrollHeight;
}

function clearLogs() {
    logBody.innerHTML = '<div class="log-entry log-info">Logs cleared.</div>';
}

function toggleLogPanel() {
    logPanel.classList.toggle('hidden');
}

// ===== UI Helpers =====
function setStatus(type, text) {
    statusBadge.className = `status-badge ${type}`;
    statusBadge.querySelector('span:last-child').textContent = text;
}

function showError(message) {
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

function formatNumber(num) {
    if (num >= 1000) {
        return (num / 1000).toFixed(1) + 'k';
    }
    return Math.round(num).toString();
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
