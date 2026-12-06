let currentCase = null;
let currentFilter = 'ALL';
let currentPage = 1;
let selectedRegionId = null;

const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('fileInput');
const selectedFileBadge = document.getElementById('selectedFileBadge');
const loadingBar = document.getElementById('loadingBar');
const loadingText = document.getElementById('loadingText');
const errorBanner = document.getElementById('errorBanner');
const dashboard = document.getElementById('dashboard');

function showError(msg) {
  errorBanner.textContent = msg;
  errorBanner.classList.remove('hidden');
}

function clearError() {
  errorBanner.classList.add('hidden');
  errorBanner.textContent = '';
}

function setLoading(isLoading, msg) {
  if (isLoading) {
    loadingText.textContent = msg || 'Running forensic analysis...';
    loadingBar.classList.remove('hidden');
  } else {
    loadingBar.classList.add('hidden');
  }
}

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

async function parseJsonSafe(res) {
  const text = await res.text();
  if (!text) {
    throw new Error(`Server returned an empty response (HTTP ${res.status}).`);
  }
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error(`Unexpected response from server (HTTP ${res.status}): ${text.slice(0, 160)}`);
  }
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (HTTP ${res.status}).`);
  }
  return data;
}

async function uploadAndAnalyze(file) {
  clearError();
  selectedFileBadge.textContent = `Selected: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
  selectedFileBadge.classList.remove('hidden');
  setLoading(true, `Analyzing ${file.name} across Content, Formatting, Metadata, ELA & Gemma 4...`);

  try {
    const form = new FormData();
    form.append('file', file);
    const res = await fetch('/api/analyze', { method: 'POST', body: form });
    const data = await parseJsonSafe(res);
    renderCase(data);
    await loadHistory();
  } catch (err) {
    showError(err.message);
  } finally {
    setLoading(false);
  }
}

async function runDemo(sampleKey, label) {
  clearError();
  setLoading(true, `Running calibrated benchmark: ${label}...`);
  try {
    const res = await fetch(`/api/demo/${sampleKey}`, { method: 'POST' });
    const data = await parseJsonSafe(res);
    renderCase(data);
    await loadHistory();
  } catch (err) {
    showError(err.message);
  } finally {
    setLoading(false);
  }
}

async function loadHistory() {
  const strip = document.getElementById('historyStrip');
  try {
    const res = await fetch('/api/cases?limit=10');
    const data = await parseJsonSafe(res);
    const cases = data.cases || [];
    if (!cases.length) {
      strip.innerHTML = '<div class="empty-muted">No recent cases yet. Upload a document or run a benchmark above.</div>';
      return;
    }
    strip.innerHTML = cases.map(c => `
      <div class="history-card" onclick="openSavedCase(${c.id})">
        <div class="history-top">
          <span class="history-name" title="${escapeHtml(c.filename)}">${escapeHtml(c.filename)}</span>
          <button class="history-del" title="Delete" onclick="event.stopPropagation(); deleteSavedCase(${c.id})">✕</button>
        </div>
        <div class="history-top">
          <span class="cat-pill sev-${escapeHtml(c.severity)}">${escapeHtml(c.severity)}</span>
          <span class="history-meta">${c.total_findings} findings</span>
        </div>
        <div class="history-meta">${escapeHtml(c.formatted_time || '')}</div>
      </div>
    `).join('');
  } catch {
    strip.innerHTML = '<div class="empty-muted">Could not load history.</div>';
  }
}

window.openSavedCase = async function(caseId) {
  clearError();
  try {
    const res = await fetch(`/api/cases/${caseId}`);
    const data = await parseJsonSafe(res);
    renderCase(data);
  } catch (err) {
    showError(err.message);
  }
};

window.deleteSavedCase = async function(caseId) {
  await fetch(`/api/cases/${caseId}`, { method: 'DELETE' });
  await loadHistory();
};

function renderCase(c) {
  currentCase = c;
  currentFilter = 'ALL';
  currentPage = 1;
  selectedRegionId = null;

  dashboard.classList.remove('hidden');

  const doc = c.document || {};
  const summary = c.summary || {};
  const sev = summary.severity || 'LOW';

  const badge = document.getElementById('overallBadge');
  badge.className = `concern-badge sev-${sev}`;
  badge.textContent = `${sev} CONCERN`;

  document.getElementById('docTitle').textContent = doc.filename || 'Document';
  document.getElementById('docMetaLine').textContent =
    `${doc.file_type || 'PDF'} • ${doc.pages || 1} page(s) • ${doc.file_size || ''} • SHA-256: ${doc.short_sha256 || ''}`;

  document.getElementById('metricTotal').textContent = summary.total_findings ?? 0;
  document.getElementById('metricHigh').textContent = summary.high ?? 0;
  document.getElementById('metricMed').textContent = summary.medium ?? 0;
  document.getElementById('metricLow').textContent = summary.low ?? 0;
  document.getElementById('metricCoverage').textContent = `${summary.checks_completed ?? 0}/${summary.checks_total ?? 10}`;

  // Categories
  const cats = c.categories || {};
  const catNames = { content: 'Content', format: 'Formatting', metadata: 'Metadata', visual: 'Visual / ELA' };
  document.getElementById('categoriesGrid').innerHTML = Object.entries(catNames).map(([key, label]) => {
    const info = cats[key] || { severity: 'CLEAN', findings: 0 };
    return `
      <div class="cat-card">
        <div>
          <div class="cat-name">${label}</div>
          <div class="cat-count">${info.findings}</div>
        </div>
        <span class="cat-pill sev-${escapeHtml(info.severity)}">${escapeHtml(info.severity)}</span>
      </div>
    `;
  }).join('');

  // Evidence filters
  document.querySelectorAll('.filter-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.sev === 'ALL');
  });
  renderEvidence();

  // Gemma AI Assessment
  document.getElementById('aiSourceTag').textContent = c.ai_source || 'Gemma 4';
  document.getElementById('aiAssessmentText').textContent = c.ai_assessment || 'No AI assessment available.';

  // Hypotheses
  const hyps = c.hypotheses || [];
  document.getElementById('hypothesesList').innerHTML = hyps.length
    ? hyps.map(h => `
        <div class="mini-item">
          <div>
            <strong>${escapeHtml(h.title)}</strong>
            <div class="history-meta">Evidence: ${(h.evidence || []).join(', ')}</div>
          </div>
          <span class="cat-pill sev-${escapeHtml(h.severity)}">${escapeHtml(h.severity)}</span>
        </div>
      `).join('')
    : '<div class="empty-muted">No tampering hypotheses generated.</div>';

  // Origin Indicators
  const origin = c.origin_indicators || {};
  const originBadge = (val) => val === 'DETECTED' ? 'sev-HIGH' : (val === 'POSSIBLE' ? 'sev-ELEVATED' : 'sev-CLEAN');
  document.getElementById('originIndicators').innerHTML = `
    <div class="mini-item">
      <span>Synthetic / AI Indicators</span>
      <span class="cat-pill ${originBadge(origin.synthetic_ai)}">${escapeHtml(origin.synthetic_ai || 'NOT DETECTED')}</span>
    </div>
    <div class="mini-item">
      <span>Image Manipulation</span>
      <span class="cat-pill ${originBadge(origin.image_manipulation)}">${escapeHtml(origin.image_manipulation || 'NOT DETECTED')}</span>
    </div>
  `;

  // Page switcher & visual preview
  const totalPages = Math.min(doc.pages || 1, 10);
  const switcher = document.getElementById('pageSwitcher');
  switcher.innerHTML = Array.from({ length: totalPages }, (_, i) => i + 1).map(p => `
    <button class="filter-btn ${p === 1 ? 'active' : ''}" onclick="selectPage(${p})">P${p}</button>
  `).join('');
  updatePagePreview();
  renderRegions();

  // Checklist
  const recs = c.recommendations || [];
  document.getElementById('checklist').innerHTML = recs.map(r => `
    <label class="check-item">
      <input type="checkbox" />
      <span>${escapeHtml(r)}</span>
    </label>
  `).join('');

  // Export links
  const cid = c.id;
  if (cid) {
    document.getElementById('exportPdfBtn').href = `/api/cases/${cid}/export/pdf`;
    document.getElementById('exportMdBtn').href = `/api/cases/${cid}/export/markdown`;
    document.getElementById('exportJsonBtn').href = `/api/cases/${cid}/export/json`;
  }

  // Metadata & SHA-256
  const rawMeta = c.raw_metadata || {};
  const metaLines = Object.entries(rawMeta)
    .filter(([, v]) => v)
    .map(([k, v]) => `${escapeHtml(k)}: ${escapeHtml(v)}`)
    .join('<br/>') || 'No embedded metadata fields.';
  document.getElementById('fileDetailsBox').innerHTML = `
    <strong>SHA-256:</strong> ${escapeHtml(doc.sha256 || 'N/A')}<br/>
    <strong>Size:</strong> ${escapeHtml(doc.file_size || 'N/A')}<br/>
    <hr style="border-color: rgba(255,255,255,0.08); margin: 8px 0;"/>
    ${metaLines}
  `;

  dashboard.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderEvidence() {
  if (!currentCase) return;
  const list = document.getElementById('evidenceList');
  const items = (currentCase.evidence || []).filter(e =>
    currentFilter === 'ALL' ? true : e.severity === currentFilter
  );
  if (!items.length) {
    list.innerHTML = '<div class="empty-muted">No evidence items match this filter.</div>';
    return;
  }
  list.innerHTML = items.map(e => `
    <div class="ev-card ev-${escapeHtml(e.severity)}">
      <div class="ev-head">
        <div><span class="ev-id">[${escapeHtml(e.id)}]</span><span class="ev-title">${escapeHtml(e.title)}</span></div>
        <span class="cat-pill sev-${escapeHtml(e.severity)}">${escapeHtml(e.severity)}</span>
      </div>
      <div class="ev-meta">${escapeHtml((e.category || '').toUpperCase())} &bull; Page ${e.page || 1} &bull; ${escapeHtml(e.region || 'Document')}</div>
      <div class="ev-desc">${escapeHtml(e.description)}</div>
    </div>
  `).join('');
}

window.selectPage = function(pageNum) {
  currentPage = pageNum;
  document.querySelectorAll('#pageSwitcher .filter-btn').forEach((btn, idx) => {
    btn.classList.toggle('active', idx + 1 === pageNum);
  });
  updatePagePreview();
};

function updatePagePreview() {
  if (!currentCase || !currentCase.id) return;
  const img = document.getElementById('pagePreviewImg');
  const qs = selectedRegionId ? `?highlight=${encodeURIComponent(selectedRegionId)}` : '';
  img.src = `/api/cases/${currentCase.id}/page/${currentPage}${qs}`;
}

function renderRegions() {
  if (!currentCase) return;
  const regions = currentCase.regions || [];
  const box = document.getElementById('regionsList');
  if (!regions.length) {
    box.innerHTML = '<div class="empty-muted">No suspicious visual regions flagged by ELA.</div>';
    return;
  }
  box.innerHTML = regions.map(r => `
    <div class="region-item ${selectedRegionId === r.id ? 'active' : ''}" onclick="focusRegion('${escapeHtml(r.id)}', ${r.page || 1})">
      <div class="history-top">
        <strong>${escapeHtml(r.id)} (Page ${r.page || 1})</strong>
        <span class="cat-pill sev-${escapeHtml(r.severity)}">${escapeHtml(r.severity)}</span>
      </div>
      <div class="history-meta">${escapeHtml(r.reason || '')} &bull; [${r.x}, ${r.y}, ${r.width}x${r.height}]</div>
    </div>
  `).join('');
}

window.focusRegion = function(regionId, pageNum) {
  selectedRegionId = regionId;
  selectPage(pageNum);
  renderRegions();
};

// Event listeners
dropzone.addEventListener('click', () => fileInput.click());
dropzone.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') fileInput.click(); });
dropzone.addEventListener('dragover', (e) => { e.preventDefault(); dropzone.classList.add('dragover'); });
dropzone.addEventListener('dragleave', () => dropzone.classList.remove('dragover'));
dropzone.addEventListener('drop', (e) => {
  e.preventDefault();
  dropzone.classList.remove('dragover');
  if (e.dataTransfer.files.length) uploadAndAnalyze(e.dataTransfer.files[0]);
});
fileInput.addEventListener('change', () => {
  if (fileInput.files.length) uploadAndAnalyze(fileInput.files[0]);
});

document.querySelectorAll('[data-demo]').forEach(btn => {
  btn.addEventListener('click', () => runDemo(btn.dataset.demo, btn.innerText.replace(/\s+/g, ' ')));
});

document.getElementById('evidenceFilters').addEventListener('click', (e) => {
  if (!e.target.classList.contains('filter-btn')) return;
  currentFilter = e.target.dataset.sev;
  document.querySelectorAll('#evidenceFilters .filter-btn').forEach(b => b.classList.remove('active'));
  e.target.classList.add('active');
  renderEvidence();
});

document.getElementById('refreshHistoryBtn').addEventListener('click', loadHistory);

loadHistory();
