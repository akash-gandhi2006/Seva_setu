/**
 * Main Application Entry Point
 */

import './auth.js';
import { api } from './api.js';
import { ui } from './ui.js';
import { router } from './router.js';

// ── Role-based Navigation Configuration ──
const NAV_CONFIG = {
  worker: [
    { id: 'dashboard', icon: '📊', label: 'Dashboard' },
    { id: 'upload', icon: '📤', label: 'Upload Report', section: 'ACTIONS' },
    { id: 'reports', icon: '📋', label: 'My Reports' },
  ],
  ngo: [
    { id: 'dashboard', icon: '📊', label: 'Command Center' },
    { id: 'reports', icon: '📋', label: 'All Reports', section: 'OPERATIONS', badge: 'reports-badge' },
    { id: 'volunteers', icon: '🤝', label: 'Network' },
  ],
  volunteer: [
    { id: 'dashboard', icon: '📊', label: 'Overview' },
    { id: 'reports', icon: '📋', label: 'Open Opportunities', section: 'OPPORTUNITIES' },
    { id: 'my-profile', icon: '👤', label: 'My Profile', section: 'SETTINGS' },
  ]
};

window.showAuth = () => {
  document.getElementById('auth-overlay').classList.remove('hidden');
  document.getElementById('app-shell').classList.add('hidden');
  
  // Pause any polling
  router._managePolling();
};

window.showApp = async (user) => {
  document.getElementById('auth-overlay').classList.add('hidden');
  document.getElementById('app-shell').classList.remove('hidden');
  
  const role = localStorage.getItem('seva_role') || 'worker';
  
  ui.updateUserDisplay(user, role);
  buildSidebar(role);
  
  // Initial navigation
  await router.navigate('dashboard');
};

function buildSidebar(role) {
  const navContainer = document.getElementById('sidebar-nav');
  const items = NAV_CONFIG[role] || NAV_CONFIG['worker'];
  
  let html = '';
  let currentSection = '';

  items.forEach((item, idx) => {
    if (item.section && item.section !== currentSection) {
      html += `<div class="nav-section-label">${item.section}</div>`;
      currentSection = item.section;
    } else if (idx === 0) {
      html += `<div class="nav-section-label">OVERVIEW</div>`;
    }

    const badgeHtml = item.badge ? `<span class="nav-badge" id="${item.badge}">—</span>` : '';
    
    html += `
      <a href="#" class="nav-item" data-page="${item.id}" onclick="navigate('${item.id}', this); event.preventDefault();">
        <span class="nav-icon" style="font-size:18px;">${item.icon}</span>
        <span class="nav-text">${item.label}</span>
        ${badgeHtml}
      </a>
    `;
  });

  navContainer.innerHTML = html;
}

window.toggleSidebar = () => {
  document.getElementById('sidebar').classList.toggle('collapsed');
};

// Global error handler
window.addEventListener('unhandledrejection', (event) => {
  console.error('Unhandled rejection:', event.reason);
  ui.toast(event.reason.message || 'An unexpected error occurred', 'error');
});

// Expose navigate globally
window.navigate = (p, e) => router.navigate(p, e);
