/* ═══════════════════════════════════════════════════════
   DevSuggestions — Frontend Application Logic
   ═══════════════════════════════════════════════════════ */

const API = '';
let state = { connected: false, suggestions: [], currentFilter: 'all', currentDraft: null };

// ── DOM References ──────────────────────────────────
const $ = (id) => document.getElementById(id);
const loadingScreen = $('loading-screen');
const appContainer = $('app');
const repoInput = $('repo-path-input');
const repoUrlInput = $('repo-url-input');
const togglePath = $('toggle-path');
const toggleUrl = $('toggle-url');
const btnConnect = $('btn-connect');
const btnAnalyze = $('btn-analyze');
const btnSuggest = $('btn-suggest');
const welcomeState = $('welcome-state');
const connectedDash = $('connected-dashboard');
const suggestionsList = $('suggestions-list');
const filesTbody = $('files-tbody');
const diffModal = $('diff-modal');
const toastContainer = $('toast-container');

let connectionMode = 'path';

// ── Initialization ──────────────────────────────────
window.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => {
        loadingScreen.classList.add('hidden');
        appContainer.classList.remove('hidden');
    }, 1200);
    setupEventListeners();
    checkHealth();
});

function setupEventListeners() {
    // Navigation
    document.querySelectorAll('.nav-item').forEach(btn => {
        btn.addEventListener('click', () => switchView(btn.dataset.view));
    });

    // Toggle Input Modes
    if (togglePath && toggleUrl) {
        togglePath.addEventListener('click', () => setInputMode('path'));
        toggleUrl.addEventListener('click', () => setInputMode('url'));
    }

    // Connect
    btnConnect.addEventListener('click', connectRepo);
    repoInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') connectRepo(); });
    if (repoUrlInput) {
        repoUrlInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') connectRepo(); });
    }

    // Actions
    btnAnalyze.addEventListener('click', analyzeRepo);
    btnSuggest.addEventListener('click', generateSuggestions);

    // Filters
    document.querySelectorAll('.filter-btn').forEach(btn => {
        btn.addEventListener('click', () => filterSuggestions(btn.dataset.filter));
    });

    // File search
    const fileSearch = $('file-search');
    if (fileSearch) fileSearch.addEventListener('input', (e) => filterFiles(e.target.value));

    // Modal
    $('modal-close').addEventListener('click', closeModal);
    $('modal-apply').addEventListener('click', applyChange);
    $('modal-reject').addEventListener('click', rejectChange);
    document.querySelector('.modal-backdrop')?.addEventListener('click', closeModal);

    // Mobile menu
    $('menu-toggle').addEventListener('click', () => {
        $('sidebar').classList.toggle('open');
    });
}

function setInputMode(mode) {
    connectionMode = mode;
    togglePath.classList.toggle('active', mode === 'path');
    toggleUrl.classList.toggle('active', mode === 'url');
    
    if (mode === 'path') {
        repoInput.classList.remove('hidden');
        repoUrlInput.classList.add('hidden');
    } else {
        repoInput.classList.add('hidden');
        repoUrlInput.classList.remove('hidden');
    }
}

// ── API Helpers ──────────────────────────────────────
async function apiGet(path) {
    const res = await fetch(API + path);
    if (!res.ok) { const err = await res.json().catch(() => ({})); throw new Error(err.detail || res.statusText); }
    return res.json();
}

async function apiPost(path, body) {
    const res = await fetch(API + path, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
    });
    if (!res.ok) { const err = await res.json().catch(() => ({})); throw new Error(err.detail || res.statusText); }
    return res.json();
}

// ── Health Check ────────────────────────────────────
async function checkHealth() {
    try {
        const data = await apiGet('/api/health');
        if (data.connected) {
            repoInput.value = data.repo_path;
            state.connected = true;
            showConnected();
            await refreshDashboard();
        }
    } catch (e) { /* API not ready yet */ }
}

// ── Connect ─────────────────────────────────────────
async function connectRepo() {
    let path = '';
    let endpoint = '/api/connect';
    let payload = {};

    if (connectionMode === 'path') {
        path = repoInput.value.trim();
        if (!path) { toast('Please enter a local repository path', 'error'); return; }
        payload = { path };
    } else {
        path = repoUrlInput.value.trim();
        if (!path) { toast('Please enter a GitHub repository URL', 'error'); return; }
        endpoint = '/api/connect-url';
        payload = { url: path };
    }

    btnConnect.disabled = true;
    btnConnect.innerHTML = '<span class="spinner"></span> <span>Connecting...</span>';

    try {
        const data = await apiPost(endpoint, payload);
        state.connected = true;
        toast(`Connected to ${data.repo.name}`, 'success');
        showConnected();
        updateRepoInfo(data.repo);
    } catch (e) {
        toast(e.message, 'error');
    } finally {
        btnConnect.disabled = false;
        btnConnect.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 13a5 5 0 007.54.54l3-3a5 5 0 00-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 00-7.54-.54l-3 3a5 5 0 007.07 7.07l1.71-1.71"/></svg><span>Link</span>`;
    }
}

function showConnected() {
    welcomeState.classList.add('hidden');
    connectedDash.classList.remove('hidden');
    const statusEl = $('repo-status');
    statusEl.innerHTML = '<div class="status-dot connected"></div><span>Connected</span>';
}

// ── Dashboard ───────────────────────────────────────
function updateRepoInfo(repo) {
    $('repo-name-display').textContent = repo.name || 'Repository';
    $('branch-display').textContent = repo.active_branch || 'main';
    $('total-files').textContent = repo.total_files || 0;

    // Render commits
    const commitsList = $('commits-list');
    if (repo.recent_commits && repo.recent_commits.length) {
        commitsList.innerHTML = repo.recent_commits.map(c => `
            <div class="commit-row">
                <span class="commit-hash">${c.hash}</span>
                <span class="commit-msg">${escHtml(c.message)}</span>
                <span class="commit-author">${escHtml(c.author)}</span>
                <span class="commit-date">${formatDate(c.date)}</span>
            </div>
        `).join('');
    }
}

async function refreshDashboard() {
    try {
        const repo = await apiGet('/api/repo/info');
        updateRepoInfo(repo);
    } catch (e) { /* silent */ }
}

// ── Analyze ─────────────────────────────────────────
async function analyzeRepo() {
    btnAnalyze.disabled = true;
    btnAnalyze.innerHTML = '<span class="spinner"></span> Analyzing...';

    try {
        const data = await apiGet('/api/analyze');
        toast('Analysis complete!', 'success');
        btnSuggest.disabled = false;
        updateAnalysis(data);
    } catch (e) {
        toast(`Analysis failed: ${e.message}`, 'error');
    } finally {
        btnAnalyze.disabled = false;
        btnAnalyze.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg> Analyze Repository`;
    }
}

function updateAnalysis(analysis) {
    const summary = analysis.summary || {};
    const cats = summary.categories || {};
    $('total-issues').textContent = summary.total_issues || 0;

    // Severity bars
    const sevCounts = { critical: 0, high: 0, medium: 0, low: 0 };
    // Count from all categories
    const allItems = [
        ...(analysis.stale_files || []),
        ...(analysis.missing_docs || []),
        ...(analysis.large_files || []),
        ...(analysis.complex_functions || []),
        ...(analysis.missing_tests || []),
        ...(analysis.code_quality || []),
        ...(analysis.security_hints || []),
    ];
    allItems.forEach(i => { const s = i.severity || 'low'; sevCounts[s] = (sevCounts[s] || 0) + 1; });
    if (analysis.readme_analysis?.severity) sevCounts[analysis.readme_analysis.severity]++;

    const maxSev = Math.max(...Object.values(sevCounts), 1);
    ['critical', 'high', 'medium', 'low'].forEach(s => {
        const bar = $(`sev-${s}`);
        const count = $(`sev-${s}-count`);
        if (bar) bar.style.width = `${(sevCounts[s] / maxSev) * 100}%`;
        if (count) count.textContent = sevCounts[s];
    });

    // Category grid
    const catLabels = {
        stale_files: ['⏰', 'Stale Files'], missing_docs: ['📝', 'Missing Docs'],
        large_files: ['📦', 'Large Files'], complex_functions: ['🔧', 'Complexity'],
        missing_tests: ['🧪', 'Missing Tests'], readme_issues: ['📖', 'README'],
        dependency_issues: ['📦', 'Dependencies'], code_quality_issues: ['✨', 'Quality'],
        security_hints: ['🔒', 'Security'],
    };
    const catGrid = $('category-grid');
    const entries = Object.entries(cats).filter(([_, v]) => v > 0);
    if (entries.length) {
        catGrid.innerHTML = entries.map(([k, v]) => {
            const [icon, label] = catLabels[k] || ['📋', k];
            return `<div class="cat-item"><span class="cat-icon">${icon}</span><span>${label}</span><span class="cat-count">${v}</span></div>`;
        }).join('');
    }
}

// ── Suggestions ─────────────────────────────────────
async function generateSuggestions() {
    btnSuggest.disabled = true;
    btnSuggest.innerHTML = '<span class="spinner"></span> Generating...';

    try {
        const data = await apiGet('/api/suggestions');
        state.suggestions = data.suggestions || [];
        $('suggestion-count').textContent = data.total || 0;
        $('total-suggestions').textContent = data.total || 0;
        renderSuggestions(state.suggestions);
        toast(`Generated ${data.total} suggestions`, 'success');
        switchView('suggestions');
    } catch (e) {
        toast(`Failed: ${e.message}`, 'error');
    } finally {
        btnSuggest.disabled = false;
        btnSuggest.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg> Generate Suggestions`;
    }
}

function renderSuggestions(suggestions) {
    if (!suggestions.length) {
        suggestionsList.innerHTML = '<div class="empty-state"><p>No suggestions found. Your code looks great! 🎉</p></div>';
        return;
    }
    suggestionsList.innerHTML = suggestions.map(s => `
        <div class="suggestion-card glass-card ${s.status}" data-id="${s.id}" onclick="viewSuggestion('${s.id}')">
            <span class="sug-icon">${s.icon || '💡'}</span>
            <div class="sug-body">
                <div class="sug-title">${escHtml(s.title)}</div>
                <div class="sug-desc">${escHtml(s.description)}</div>
                <div class="sug-meta">
                    <span class="sug-severity ${s.severity}">${s.severity}</span>
                    <span class="sug-file">${escHtml(s.file || '')}</span>
                </div>
            </div>
            <span class="sug-status ${s.status}">${s.status}</span>
        </div>
    `).join('');
}

function filterSuggestions(filter) {
    state.currentFilter = filter;
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.toggle('active', b.dataset.filter === filter));

    let filtered = state.suggestions;
    if (filter === 'pending') filtered = filtered.filter(s => s.status === 'pending');
    else if (filter === 'applied') filtered = filtered.filter(s => s.status === 'applied');
    else if (['critical', 'high', 'medium'].includes(filter)) filtered = filtered.filter(s => s.severity === filter);

    renderSuggestions(filtered);
}

// ── View Suggestion / Draft ─────────────────────────
async function viewSuggestion(id) {
    try {
        const draft = await apiPost('/api/generate-change', { suggestion_id: id });
        state.currentDraft = draft;
        showDiffModal(draft);
    } catch (e) {
        toast(`Failed to generate draft: ${e.message}`, 'error');
    }
}

function showDiffModal(draft) {
    $('modal-title').textContent = draft.description || 'Draft Change';
    $('modal-meta').innerHTML = `
        <strong>File:</strong> <code>${escHtml(draft.file)}</code> &nbsp;|&nbsp;
        <strong>Action:</strong> ${draft.action || 'review'}
        ${draft.note ? `<br><em>${escHtml(draft.note)}</em>` : ''}
    `;

    const diffContent = $('diff-content');
    if (draft.diff_lines && draft.diff_lines.length) {
        diffContent.innerHTML = draft.diff_lines.slice(0, 80).map(d => {
            if (d.type === 'add') return `<span class="diff-line-add">+ ${escHtml(d.content || '')}</span>`;
            if (d.type === 'remove') return `<span class="diff-line-remove">- ${escHtml(d.content || '')}</span>`;
            return `<span class="diff-line-unchanged">  ${escHtml(d.content || '')}</span>`;
        }).join('');
    } else {
        const preview = draft.modified || draft.original || 'No changes to display.';
        diffContent.innerHTML = `<span class="diff-line-unchanged">${escHtml(preview.substring(0, 2000))}</span>`;
    }

    diffModal.classList.remove('hidden');
}

function closeModal() { diffModal.classList.add('hidden'); state.currentDraft = null; }

async function applyChange() {
    if (!state.currentDraft) return;
    try {
        await apiPost('/api/apply-change', {
            suggestion_id: state.currentDraft.suggestion_id,
            file_path: state.currentDraft.file,
        });
        const s = state.suggestions.find(x => x.id === state.currentDraft.suggestion_id);
        if (s) s.status = 'applied';
        $('total-applied').textContent = state.suggestions.filter(x => x.status === 'applied').length;
        toast('Change applied!', 'success');
        closeModal();
        renderSuggestions(state.suggestions);
    } catch (e) { toast(e.message, 'error'); }
}

async function rejectChange() {
    if (!state.currentDraft) return;
    try {
        await apiPost('/api/reject-change', {
            suggestion_id: state.currentDraft.suggestion_id,
            file_path: state.currentDraft.file,
        });
        const s = state.suggestions.find(x => x.id === state.currentDraft.suggestion_id);
        if (s) s.status = 'rejected';
        toast('Change rejected', 'info');
        closeModal();
        renderSuggestions(state.suggestions);
    } catch (e) { toast(e.message, 'error'); }
}

// ── Files View ──────────────────────────────────────
async function loadFiles() {
    try {
        const data = await apiGet('/api/files');
        state.files = data.files || [];
        renderFiles(state.files);
    } catch (e) { toast(`Failed to load files: ${e.message}`, 'error'); }
}

function renderFiles(files) {
    if (!files.length) {
        filesTbody.innerHTML = '<tr><td colspan="5" class="empty-text">No files found</td></tr>';
        return;
    }
    filesTbody.innerHTML = files.map(f => `
        <tr>
            <td><span class="file-name">${escHtml(f.path)}</span></td>
            <td><span class="file-ext">${escHtml(f.extension || '—')}</span></td>
            <td>${f.lines || '—'}</td>
            <td>${f.size ? formatSize(f.size) : '—'}</td>
            <td>${f.modified ? formatDate(f.modified) : '—'}</td>
        </tr>
    `).join('');
}

function filterFiles(query) {
    if (!state.files) return;
    const q = query.toLowerCase();
    const filtered = q ? state.files.filter(f => f.path.toLowerCase().includes(q)) : state.files;
    renderFiles(filtered);
}

// ── History View ────────────────────────────────────
async function loadHistory() {
    try {
        const repo = await apiGet('/api/repo/info');
        const commits = repo.recent_commits || [];
        const historyList = $('history-list');
        if (commits.length) {
            historyList.innerHTML = commits.map(c => `
                <div class="history-item">
                    <span class="history-hash">${c.hash}</span>
                    <span class="history-msg">${escHtml(c.message)}</span>
                    <span class="history-author">${escHtml(c.author)}</span>
                    <span class="history-files">${c.files_changed || 0} files</span>
                </div>
            `).join('');
        }
    } catch (e) { /* silent */ }
}

// ── Navigation ──────────────────────────────────────
function switchView(view) {
    document.querySelectorAll('.nav-item').forEach(n => n.classList.toggle('active', n.dataset.view === view));
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    const target = $(`view-${view}`);
    if (target) target.classList.add('active');
    $('page-title').textContent = { dashboard: 'Dashboard', suggestions: 'Suggestions', files: 'Files', history: 'History' }[view] || view;

    // Lazy load data
    if (view === 'files' && state.connected) loadFiles();
    if (view === 'history' && state.connected) loadHistory();

    // Close mobile sidebar
    $('sidebar').classList.remove('open');
}

// ── Toast ───────────────────────────────────────────
function toast(message, type = 'info') {
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.textContent = message;
    toastContainer.appendChild(el);
    setTimeout(() => { el.style.opacity = '0'; setTimeout(() => el.remove(), 300); }, 3500);
}

// ── Utilities ───────────────────────────────────────
function escHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

function formatDate(iso) {
    try { return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }); }
    catch { return iso; }
}

function formatSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

// Make viewSuggestion globally accessible
window.viewSuggestion = viewSuggestion;
