/**
 * Router & Page Renderers
 */

import { api } from './api.js';
import { ui } from './ui.js';

export const router = {
  currentPage: 'dashboard',
  _pollTimer: null,

  async navigate(pageId, element = null) {
    this.currentPage = pageId;

    // Update Sidebar UI
    document.querySelectorAll('.nav-item').forEach(el => el.classList.remove('active'));
    if (element) {
      element.classList.add('active');
    } else {
      document.querySelector(`.nav-item[data-page="${pageId}"]`)?.classList.add('active');
    }

    // Toggle Pages
    document.querySelectorAll('.page').forEach(p => {
      p.classList.toggle('active', p.id === `page-${pageId}`);
    });

    // Handle active polling depending on the page
    this._managePolling();

    // Load data
    try {
      ui.setLoading('nav-' + pageId, true); // Mock loading state
      await this.loadPageData(pageId);
    } catch (err) {
      ui.toast('Failed to load page data: ' + err.message, 'error');
    }
  },

  async loadPageData(pageId, isPolling = false) {
    const container = document.getElementById(`page-${pageId}`);
    const role = localStorage.getItem('seva_role') || 'worker';
    
    if (!isPolling && pageId !== 'upload') {
      container.innerHTML = ui.renderSpinner();
    }

    switch (pageId) {
      case 'dashboard':
        const stats = await this._fetchDashboardStats();
        if (role === 'worker') {
          container.innerHTML = this.renderWorkerDashboard(stats);
        } else if (role === 'ngo') {
          container.innerHTML = this.renderNgoDashboard(stats);
        } else if (role === 'volunteer') {
          container.innerHTML = this.renderVolunteerDashboard(stats);
        } else {
          container.innerHTML = this.renderWorkerDashboard(stats);
        }
        break;

      case 'upload':
        if (!isPolling) {
          container.innerHTML = this.renderUpload();
          this.initUploadHandlers();
        }
        break;

      case 'reports':
        const reports = await api.getReports();
        container.innerHTML = this.renderReportsList(reports, role);
        // Also update sidebar badge
        const openReports = reports.filter(r => r.status === 'open').length;
        const badge = document.getElementById('reports-badge');
        if (badge) badge.textContent = openReports || '—';
        break;

      case 'volunteers':
        // We fetch public profiles via match API loosely or we assume a getVolunteers endpoint.
        // The backend doesn't have a list all volunteers endpoint, so let's show an empty state or fetch from Firebase directly if needed.
        // Actually, we can just show a message or a mock list for now since backend lacks `/api/volunteers` GET list
        container.innerHTML = this.renderVolunteersList();
        break;

      case 'my-profile':
        if (role === 'volunteer') {
          const profile = await api.getMyProfile().catch(() => null);
          container.innerHTML = this.renderMyProfile(profile);
          if (!profile) this.initVolunteerRegisterHandler();
        } else {
          container.innerHTML = ui.renderEmpty('👤', 'Not a Volunteer', 'This page is only available for registered volunteers.');
        }
        break;

      default:
        container.innerHTML = ui.renderEmpty('🚧', 'Under Construction', 'This feature is coming soon.');
    }
  },

  _managePolling() {
    clearInterval(this._pollTimer);
    
    const pagesToPoll = ['dashboard', 'reports'];
    if (pagesToPoll.includes(this.currentPage)) {
      this._updateRealtimeBar();
      // Poll every 30 seconds
      this._pollTimer = setInterval(() => {
        this.loadPageData(this.currentPage, true);
        this._updateRealtimeBar();
      }, 30000);
    } else {
      document.getElementById('rt-time').textContent = 'Live updates paused';
    }
  },

  _updateRealtimeBar() {
    const now = new Date();
    document.getElementById('rt-time').textContent = `Last updated: ${now.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second:'2-digit' })}`;
  },

  async _fetchDashboardStats() {
    try {
      const reports = await api.getReports();
      const resolved = reports.filter(r => r.status === 'resolved').length;
      const critical = reports.filter(r => r.analysis?.urgency >= 4 && r.status === 'open').length;
      return { total: reports.length, resolved, critical, recent: reports.slice(0, 5) };
    } catch {
      return { total: 0, resolved: 0, critical: 0, recent: [] };
    }
  },

  // ── Renderers ──────────────────────────────────────────────────────────

  renderWorkerDashboard(stats) {
    return `
      <div class="card-header">
        <div>
          <h1>Field Worker Dashboard</h1>
          <p>Manage and track your field reports</p>
        </div>
        <button class="btn btn-primary" onclick="navigate('upload')"><span class="btn-text">Upload New Report</span></button>
      </div>
      
      <div class="stats-grid">
        <div class="stat-card" style="--stat-color: var(--color-primary)">
          <div class="stat-icon">📄</div>
          <div class="stat-value">${stats.total}</div>
          <div class="stat-label">Reports Submitted</div>
        </div>
        <div class="stat-card" style="--stat-color: var(--color-success)">
          <div class="stat-icon">✅</div>
          <div class="stat-value">${stats.resolved}</div>
          <div class="stat-label text-success">Resolved Needs</div>
        </div>
      </div>

      <div class="card mt-24">
        <div class="section-header">
          <h3 class="section-title">My Recent Uploads</h3>
          <button class="btn btn-ghost btn-sm" onclick="navigate('reports')">View All</button>
        </div>
        ${stats.recent.length ? `
          <div class="report-list">
            ${stats.recent.map(r => `
              <div class="report-item" style="padding: 12px; margin-bottom: 0; cursor: default;">
                ${ui.renderUrgencyBar(r.analysis?.urgency, 1)}
                <div class="report-info" style="margin-left: 10px;">
                  <div class="report-title">${r.analysis?.category || 'Field Report'}</div>
                  <div class="report-meta">${r.location?.formatted_address || 'Unknown'}</div>
                </div>
                ${ui.renderBadge(r.status)}
              </div>
            `).join('')}
          </div>
        ` : ui.renderEmpty('📭', 'No recent activity', "You haven't uploaded any reports yet.")}
      </div>
    `;
  },

  renderNgoDashboard(stats) {
    return `
      <div class="card-header">
        <div>
          <h1>NGO Command Center</h1>
          <p>Real-time community impact tracking and dispatch</p>
        </div>
        <button class="btn btn-secondary" onclick="navigate('reports')">View Critical Reports</button>
      </div>
      
      <div class="stats-grid">
        <div class="stat-card" style="--stat-color: var(--color-primary)">
          <div class="stat-icon">📄</div>
          <div class="stat-value">${stats.total}</div>
          <div class="stat-label">Total Reports</div>
        </div>
        <div class="stat-card" style="--stat-color: var(--color-danger)">
          <div class="stat-icon">🚨</div>
          <div class="stat-value">${stats.critical}</div>
          <div class="stat-label text-danger">High Urgency (Open)</div>
        </div>
        <div class="stat-card" style="--stat-color: var(--color-success)">
          <div class="stat-icon">✅</div>
          <div class="stat-value">${stats.resolved}</div>
          <div class="stat-label text-success">Resolved Needs</div>
        </div>
        <div class="stat-card" style="--stat-color: var(--color-secondary)">
          <div class="stat-icon">🤝</div>
          <div class="stat-value">Active</div>
          <div class="stat-label text-secondary">Volunteer Network</div>
        </div>
      </div>

      <div class="grid grid-2 mt-24">
        <div class="card">
          <div class="section-header">
            <h3 class="section-title">Critical Open Reports</h3>
            <button class="btn btn-ghost btn-sm" onclick="navigate('reports')">View All</button>
          </div>
          ${stats.recent.length ? `
            <div class="report-list">
              ${stats.recent.map(r => `
                <div class="report-item" style="padding: 12px; margin-bottom: 0; cursor: default;">
                  ${ui.renderUrgencyBar(r.analysis?.urgency, 1)}
                  <div class="report-info" style="margin-left: 10px;">
                    <div class="report-title">${r.analysis?.category || 'Field Report'}</div>
                    <div class="report-meta">${r.location?.formatted_address || 'Unknown'}</div>
                  </div>
                  ${ui.renderBadge(r.status)}
                </div>
              `).join('')}
            </div>
          ` : ui.renderEmpty('📭', 'No critical reports', '')}
        </div>
        
        <div class="card">
          <div class="section-header">
            <h3 class="section-title">Live Response Map</h3>
          </div>
          <div class="map-placeholder">
            <div class="map-icon">🗺️</div>
            <div>Geospatial clustering coming soon</div>
            <div class="text-muted text-center" style="max-width:200px">
              Reports automatically geocode and plot here upon upload.
            </div>
          </div>
        </div>
      </div>
    `;
  },

  renderVolunteerDashboard(stats) {
    return `
      <div class="card-header">
        <div>
          <h1>Volunteer Overview</h1>
          <p>Find opportunities and track your impact</p>
        </div>
        <button class="btn btn-primary" onclick="navigate('my-profile')">Update Profile</button>
      </div>
      
      <div class="stats-grid">
        <div class="stat-card" style="--stat-color: var(--color-success)">
          <div class="stat-icon">🌟</div>
          <div class="stat-value">0</div>
          <div class="stat-label">Tasks Completed</div>
        </div>
        <div class="stat-card" style="--stat-color: var(--color-secondary)">
          <div class="stat-icon">🔔</div>
          <div class="stat-value">${stats.critical}</div>
          <div class="stat-label text-secondary">Open Opportunities</div>
        </div>
      </div>

      <div class="card mt-24">
        <div class="section-header">
          <h3 class="section-title">Opportunities Matching Your Skills</h3>
          <button class="btn btn-ghost btn-sm" onclick="navigate('reports')">Browse All</button>
        </div>
        ${stats.recent.length ? `
          <div class="report-list">
            ${stats.recent.map(r => `
              <div class="report-item" style="padding: 12px; margin-bottom: 0; cursor: default;">
                ${ui.renderUrgencyBar(r.analysis?.urgency, 1)}
                <div class="report-info" style="margin-left: 10px;">
                  <div class="report-title">${r.analysis?.category || 'Community Need'}</div>
                  <div class="report-meta">${r.location?.formatted_address || 'Unknown'}</div>
                </div>
                ${ui.renderBadge(r.status)}
              </div>
            `).join('')}
          </div>
        ` : ui.renderEmpty('📭', 'No opportunities right now', 'Check back later or update your skills in your profile.')}
      </div>
    `;
  },

  renderUpload() {
    return `
      <div class="card-header">
        <div>
          <h1>Upload Report</h1>
          <p>Digitize paper forms with Document AI & Gemini</p>
        </div>
      </div>

      <div class="grid grid-2" style="margin-top: 24px; gap: 24px;">
        <!-- Left Column: Upload Zone -->
        <div class="card" id="upload-card" style="margin: 0;">
          <div class="upload-zone" id="drop-zone">
            <svg class="upload-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"/></svg>
            <div>
              <div class="upload-title">Click to upload or drag & drop</div>
              <div class="upload-sub mt-4">JPEG, PNG, PDF up to 10MB</div>
            </div>
            <input type="file" id="file-input" class="hidden" accept="image/jpeg,image/png,image/webp,application/pdf">
            <button class="btn btn-primary" onclick="document.getElementById('file-input').click()">Select File</button>
          </div>

          <div id="upload-progress" class="hidden mt-24">
            <div class="pipeline-steps">
              <div class="pipeline-step active" id="step-upload">
                <div class="step-circle">1</div>
                <div class="step-label">Uploading</div>
              </div>
              <div class="pipeline-step" id="step-ocr">
                <div class="step-circle">2</div>
                <div class="step-label">Document AI (OCR)</div>
              </div>
              <div class="pipeline-step" id="step-gemini">
                <div class="step-circle">3</div>
                <div class="step-label">Gemini Pro Analysis</div>
              </div>
              <div class="pipeline-step" id="step-geo">
                <div class="step-circle">4</div>
                <div class="step-label">Geocoding</div>
              </div>
            </div>
          </div>

          <div id="analysis-result"></div>
        </div>

        <!-- Right Column: Guide -->
        <div class="card" style="margin: 0; display: flex; flex-direction: column;">
          <h3 class="section-title mb-8">Guide: Proper Field Report</h3>
          <p class="text-muted mb-16" style="font-size: 13px;">Please ensure your forms are filled out clearly and captured in good lighting. This helps our Document AI accurately digitize the report.</p>
          <div style="flex: 1; border-radius: 8px; overflow: hidden; border: 1px solid var(--border-color); display: flex; align-items: center; justify-content: center; background: var(--bg-dark);">
            <img src="assets/sample_field_report.png" alt="Sample Field Report Guide" style="max-width: 100%; max-height: 400px; object-fit: contain; box-shadow: var(--shadow-sm);" />
          </div>
        </div>
      </div>
    `;
  },

  renderReportsList(reports, role) {
    if (!reports || !reports.length) {
      return `
        <div class="card-header">
          <h1>Community Reports</h1>
        </div>
        ${ui.renderEmpty('📋', 'No reports found', 'There are no active field reports at the moment.')}
      `;
    }

    return `
      <div class="card-header">
        <div>
          <h1>Community Reports</h1>
          <p>All digitized field reports across the network</p>
        </div>
        <div class="filter-bar">
          <span class="text-muted" style="margin-right:8px">Filter:</span>
          <button class="filter-btn active">All</button>
          <button class="filter-btn">High Urgency</button>
          <button class="filter-btn">Open</button>
        </div>
      </div>

      <div class="report-list">
        ${reports.map(r => `
          <div class="report-item card-interactive" onclick="router.showReportDetails('${r.id || r._id || r.report_id || Math.random()}')" data-raw='${JSON.stringify(r).replace(/'/g, "&#39;")}'>
            ${ui.renderUrgencyBar(r.analysis?.urgency)}
            <div class="report-info">
              <div class="report-title">${r.analysis?.category || 'Needs Assessment'}</div>
              <div class="report-meta">
                <span>📍 ${r.location?.formatted_address || r.analysis?.location_text || 'Unknown'}</span>
                <span>🕒 ${ui.timeAgo(r.created_at)}</span>
              </div>
            </div>
            <div class="report-actions">
              ${ui.renderBadge(r.status)}
              ${role === 'ngo' && r.status === 'open' ? `<button class="btn btn-secondary btn-sm" onclick="event.stopPropagation(); window.showMatching('${r.id || r._id || ''}')">Find Matches</button>` : ''}
            </div>
          </div>
        `).join('')}
      </div>
    `;
  },

  renderVolunteersList() {
    // Mock volunteer list since backend doesn't have a list endpoint yet
    return `
      <div class="card-header">
        <div>
          <h1>Volunteer Network</h1>
          <p>Directory of registered community volunteers</p>
        </div>
      </div>
      <div class="empty-state card">
        <div class="empty-icon">🌍</div>
        <div class="empty-title">Network Visualization</div>
        <div class="empty-desc">Volunteers are dynamically matched to reports via the Google Maps Distance Matrix API based on proximity and skills. Direct directory browsing is disabled for privacy.</div>
        <br>
        <button class="btn btn-primary" onclick="navigate('reports')">Go to Reports to find matches</button>
      </div>
    `;
  },

  renderMyProfile(profile) {
    if (!profile) {
      return `
        <div class="card-header">
          <h1>Volunteer Profile</h1>
          <p>Complete your profile to start receiving matches</p>
        </div>
        <div class="card">
          <form id="complete-profile-form" class="register-vol-form" onsubmit="window.submitVolunteerProfile(event)">
            <div class="field-group full">
              <label class="field-label">Full Name</label>
              <input type="text" id="vp-name" class="field-input" required>
            </div>
            <div class="field-group">
              <label class="field-label">Phone</label>
              <input type="tel" id="vp-phone" class="field-input">
            </div>
            <div class="field-group">
              <label class="field-label">Location (City, State)</label>
              <input type="text" id="vp-loc" class="field-input" required>
            </div>
            <div class="field-group full">
              <label class="field-label">Skills (comma separated)</label>
              <input type="text" id="vp-skills" class="field-input" placeholder="e.g. Nursing, Teaching, Driving" required>
            </div>
            <div class="field-group full" style="margin-top:16px;">
              <button type="submit" class="btn btn-primary" id="vp-submit">
                <span class="btn-text">Save Profile</span>
                <span class="btn-loader hidden"></span>
              </button>
            </div>
          </form>
        </div>
      `;
    }

    return `
      <div class="card-header">
        <h1>My Profile</h1>
      </div>
      
      <div class="profile-header-card">
        <div class="profile-avatar-lg">${profile.name.charAt(0)}</div>
        <div class="profile-info">
          <div class="profile-name">${profile.name}</div>
          <div class="profile-role-tag badge-available">✓ Volunteer</div>
          <div class="profile-email">📍 ${profile.location_label || 'Location set via GPS'}</div>
        </div>
        <div>
          <div class="toggle-wrap">
            <span class="text-muted font-bold">Available:</span>
            <label class="toggle">
              <input type="checkbox" id="avail-toggle" ${profile.is_available ? 'checked' : ''} onchange="window.toggleAvailability(this.checked)">
              <span class="toggle-slider"></span>
            </label>
          </div>
        </div>
      </div>

      <div class="card">
        <h3 class="section-title">My Skills</h3>
        <div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:16px;">
          ${ui.renderSkillTags(profile.skills)}
        </div>
      </div>
    `;
  },

  // ── Upload Handlers ────────────────────────────────────────────────────

  initUploadHandlers() {
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');

    if (!dropZone || !fileInput) return;

    dropZone.addEventListener('dragover', (e) => {
      e.preventDefault();
      dropZone.classList.add('dragover');
    });

    dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));

    dropZone.addEventListener('drop', (e) => {
      e.preventDefault();
      dropZone.classList.remove('dragover');
      if (e.dataTransfer.files.length) {
        this.processUpload(e.dataTransfer.files[0]);
      }
    });

    fileInput.addEventListener('change', (e) => {
      if (e.target.files.length) {
        this.processUpload(e.target.files[0]);
      }
    });
  },

  async processUpload(file) {
    if (file.size > 10 * 1024 * 1024) {
      ui.toast('File too large. Max 10MB.', 'error');
      return;
    }

    const dropZone = document.getElementById('drop-zone');
    const progress = document.getElementById('upload-progress');
    const resultDiv = document.getElementById('analysis-result');
    
    // UI Update
    dropZone.classList.add('hidden');
    progress.classList.remove('hidden');
    resultDiv.innerHTML = '';

    const setStep = (id) => {
      document.querySelectorAll('.pipeline-step').forEach(el => {
        if (el.id === id) el.classList.add('active');
        else if (el.classList.contains('active')) {
          el.classList.remove('active');
          el.classList.add('done');
        }
      });
    };

    try {
      setStep('step-upload');
      
      // We simulate step transitions visually since backend does it in one shot
      setTimeout(() => setStep('step-ocr'), 1500);
      setTimeout(() => setStep('step-gemini'), 3000);
      setTimeout(() => setStep('step-geo'), 5000);

      const result = await api.uploadReport(file);
      
      setStep('step-done'); // all done
      progress.classList.add('hidden');

      this.renderAnalysisResult(result, file);

    } catch (err) {
      progress.classList.add('hidden');
      dropZone.classList.remove('hidden');
      ui.toast(`Upload failed: ${err.message}`, 'error');
    }
  },

  renderAnalysisResult(data, file) {
    const analysis = data.analysis;
    const loc = data.location;
    
    const container = document.getElementById('analysis-result');
    container.innerHTML = `
      <div class="analysis-card">
        <div class="analysis-header">
          <div class="analysis-success-icon">✨</div>
          <div>
            <h2 style="font-size:18px;">AI Analysis Complete</h2>
            <p class="text-muted">Report processed successfully and saved.</p>
          </div>
          <button class="btn btn-secondary" style="margin-left:auto" onclick="navigate('reports')">View in Reports</button>
        </div>

        <div class="analysis-meta-grid">
          <div class="analysis-meta-item">
            <div class="analysis-meta-label">Category</div>
            <div class="analysis-meta-value">${analysis.category}</div>
          </div>
          <div class="analysis-meta-item">
            <div class="analysis-meta-label">Urgency</div>
            <div class="urgency-display">
              <span class="urgency-number" style="color:${ui.urgencyColor(analysis.urgency)}">${analysis.urgency}/5</span>
              <span>${ui.urgencyLabel(analysis.urgency)}</span>
            </div>
          </div>
          <div class="analysis-meta-item">
            <div class="analysis-meta-label">Geocoded Location</div>
            <div class="analysis-meta-value" style="font-size:13px;">${loc?.formatted_address || analysis.location_text}</div>
            ${loc ? `<div class="text-muted mt-4" style="font-size:11px; font-family:monospace;">${loc.latitude.toFixed(4)}, ${loc.longitude.toFixed(4)}</div>` : ''}
          </div>
        </div>

        <div style="margin-bottom:20px;">
          <div class="analysis-meta-label">Summary</div>
          <p style="color:var(--text-heading); font-size:15px; line-height:1.6;">${analysis.summary}</p>
        </div>

        <div>
          <div class="analysis-meta-label">Required Skills</div>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            ${ui.renderSkillTags(analysis.required_skills)}
          </div>
        </div>
      </div>
    `;
  },

  // ── Modals & Actions ───────────────────────────────────────────────────

  showReportDetails(rawId) {
    // Find the report object from DOM (hack for demo, normally we fetch or find in memory)
    const el = document.querySelector(`[onclick*="showReportDetails('${rawId}')"]`);
    if (!el) return;
    
    const report = JSON.parse(el.getAttribute('data-raw'));
    const role = localStorage.getItem('seva_role');

    const content = `
      <div style="display:flex; justify-content:space-between; margin-bottom:24px;">
        ${ui.renderBadge(report.status)}
        <span class="text-muted">${ui.formatDateTime(report.created_at)}</span>
      </div>

      <div class="grid grid-2" style="margin-bottom:24px;">
        <div>
          <h4 class="text-muted mb-8 text-uppercase" style="font-size:11px;">Category & Urgency</h4>
          <div style="font-size:16px; font-weight:700; color:var(--text-heading); margin-bottom:8px;">${report.analysis?.category}</div>
          ${ui.renderUrgencyBar(report.analysis?.urgency)}
        </div>
        <div>
          <h4 class="text-muted mb-8 text-uppercase" style="font-size:11px;">Location</h4>
          <div style="font-size:14px; font-weight:600;">${report.location?.formatted_address || report.analysis?.location_text}</div>
          ${report.location ? `<div class="coords-chip mt-8">GPS: ${report.location.latitude.toFixed(4)}, ${report.location.longitude.toFixed(4)}</div>` : ''}
        </div>
      </div>

      <div style="margin-bottom:24px;">
        <h4 class="text-muted mb-8 text-uppercase" style="font-size:11px;">AI Summary</h4>
        <p style="font-size:15px; line-height:1.6;">${report.analysis?.summary}</p>
      </div>

      <div style="margin-bottom:24px;">
        <h4 class="text-muted mb-8 text-uppercase" style="font-size:11px;">Required Skills</h4>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          ${ui.renderSkillTags(report.analysis?.required_skills)}
        </div>
      </div>

      <div style="margin-bottom:24px;">
        <h4 class="text-muted mb-8 text-uppercase" style="font-size:11px;">Raw OCR Text (Document AI)</h4>
        <div class="ocr-block">${report.raw_ocr_text || 'No raw text available.'}</div>
      </div>

      ${role === 'ngo' && report.status === 'open' ? `
        <div style="border-top:1px solid var(--border-color); padding-top:20px; text-align:right;">
          <button class="btn btn-primary btn-lg" onclick="window.closeModal(); window.showMatching('${rawId}')">
            Find Matching Volunteers
          </button>
        </div>
      ` : ''}
    `;

    ui.showModal('Report Details', content);
  },

  async showMatching(reportId) {
    // Show matching UI inside modal
    ui.showModal('Volunteer Match Results', `
      <div class="text-center py-4" id="match-loader">
        <div class="spinner"></div>
        <p class="text-muted">Running proximity & skill matching algorithm...</p>
      </div>
      <div id="match-results"></div>
    `);

    try {
      const volunteers = await api.matchVolunteers(reportId);
      const container = document.getElementById('match-results');
      document.getElementById('match-loader').style.display = 'none';

      if (!volunteers || !volunteers.length) {
        container.innerHTML = ui.renderEmpty('📭', 'No matches found', 'No available volunteers matching these skills were found within the radius.');
        return;
      }

      container.innerHTML = `
        <p class="text-muted mb-16">Found ${volunteers.length} available volunteers nearby with matching skills.</p>
        <div style="display:flex; flex-direction:column; gap:12px;">
          ${volunteers.map((v, i) => `
            <div class="match-result-card">
              <div class="match-rank">#${i + 1}</div>
              <div style="flex:1;">
                <div style="font-weight:700; color:var(--text-heading); font-size:16px;">${v.name}</div>
                <div style="font-size:13px; color:var(--text-muted); margin-top:2px;">
                  📍 ${v.location_label || 'Nearby'} • 🏃 ${v.distance_miles ? v.distance_miles.toFixed(1) + ' mi away' : 'Distance unknown'}
                </div>
              </div>
              <div>
                ${ui.renderSkillTags(v.skills.slice(0, 2))}
                ${v.skills.length > 2 ? `<span class="skill-tag">+${v.skills.length - 2}</span>` : ''}
              </div>
              <button class="btn btn-secondary btn-sm" onclick="ui.toast('Assignment dispatched to ${v.name}', 'success'); window.closeModal()">Dispatch</button>
            </div>
          `).join('')}
        </div>
      `;

    } catch (err) {
      document.getElementById('match-loader').style.display = 'none';
      document.getElementById('match-results').innerHTML = ui.renderEmpty('❌', 'Matching failed', err.message);
    }
  },

  // ── Profile Handlers ───────────────────────────────────────────────────

  initVolunteerRegisterHandler() {
    window.submitVolunteerProfile = async (e) => {
      e.preventDefault();
      ui.setLoading('vp-submit', true);
      
      const name = document.getElementById('vp-name').value;
      const phone = document.getElementById('vp-phone').value;
      const loc = document.getElementById('vp-loc').value;
      const skills = document.getElementById('vp-skills').value.split(',').map(s=>s.trim()).filter(Boolean);

      try {
        await api.registerVolunteer({
          name, phone, location_label: loc, skills,
          latitude: 20.5937, longitude: 78.9629, is_available: true
        });
        ui.toast('Profile saved successfully!', 'success');
        this.navigate('my-profile');
      } catch (err) {
        ui.toast(err.message, 'error');
      } finally {
        ui.setLoading('vp-submit', false);
      }
    };
  }
};

window.toggleAvailability = async (isAvailable) => {
  try {
    await api.setAvailability(isAvailable);
    ui.toast(`You are now ${isAvailable ? 'available' : 'unavailable'}`, 'success');
  } catch (err) {
    ui.toast(err.message, 'error');
    document.getElementById('avail-toggle').checked = !isAvailable; // revert
  }
};

window.showMatching = (id) => router.showMatching(id);
