/**
 * UI Utilities — toast, loading states, helpers
 */

export const ui = {
  _toastTimer: null,

  toast(message, type = 'info', duration = 4000) {
    const toast = document.getElementById('toast');
    const msg = document.getElementById('toast-msg');
    const icon = document.getElementById('toast-icon');

    const icons = { success: '✅', error: '❌', info: 'ℹ️', warning: '⚠️' };
    icon.textContent = icons[type] || 'ℹ️';
    msg.textContent = message;

    toast.className = `toast ${type}`;
    toast.classList.add('show');
    toast.classList.remove('hidden');

    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => {
      toast.classList.remove('show');
    }, duration);
  },

  setLoading(btnId, loading) {
    const btn = document.getElementById(btnId);
    if (!btn) return;
    const text = btn.querySelector('.btn-text');
    const loader = btn.querySelector('.btn-loader');
    btn.disabled = loading;
    if (text) text.style.opacity = loading ? '0.5' : '1';
    if (loader) loader.classList.toggle('hidden', !loading);
  },

  updateUserDisplay(user, role = '') {
    const nameEl = document.getElementById('user-name');
    const avatarEl = document.getElementById('user-avatar');
    const roleEl = document.getElementById('user-role-label');

    const name = user.displayName || user.email?.split('@')[0] || 'User';
    const initials = name.split(' ').map(n => n[0]).slice(0, 2).join('').toUpperCase();

    if (nameEl) nameEl.textContent = name;
    if (avatarEl) {
      if (user.photoURL) {
        avatarEl.innerHTML = `<img src="${user.photoURL}" style="width:100%;height:100%;border-radius:10px;object-fit:cover;" alt="avatar" />`;
      } else {
        avatarEl.textContent = initials;
      }
    }

    const roleLabels = {
      worker: '🏗️ Field Worker',
      ngo: '🏢 NGO Coordinator',
      volunteer: '🤝 Volunteer',
    };
    if (roleEl) roleEl.textContent = roleLabels[role] || '👤 User';
  },

  formatDate(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
  },

  formatDateTime(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    return d.toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  },

  timeAgo(iso) {
    if (!iso) return '—';
    const diff = Date.now() - new Date(iso).getTime();
    const m = Math.floor(diff / 60000);
    if (m < 1) return 'just now';
    if (m < 60) return `${m}m ago`;
    const h = Math.floor(m / 60);
    if (h < 24) return `${h}h ago`;
    const d = Math.floor(h / 24);
    return `${d}d ago`;
  },

  urgencyColor(u) {
    const colors = { 1: '#10b981', 2: '#3b82f6', 3: '#f59e0b', 4: '#f97316', 5: '#ef4444' };
    return colors[u] || '#8b949e';
  },

  urgencyLabel(u) {
    const labels = { 1: 'Low', 2: 'Moderate', 3: 'Elevated', 4: 'High', 5: '🚨 Critical' };
    return labels[u] || '—';
  },

  renderSpinner() {
    return `<div class="spinner"></div>`;
  },

  renderEmpty(icon, title, desc, action = '') {
    return `
      <div class="empty-state">
        <div class="empty-icon">${icon}</div>
        <div class="empty-title">${title}</div>
        <div class="empty-desc">${desc}</div>
        ${action ? `<div style="margin-top:20px;">${action}</div>` : ''}
      </div>
    `;
  },

  renderSkillTags(skills = []) {
    if (!skills.length) return '<span class="text-muted">No skills listed</span>';
    return skills.map(s => `<span class="skill-tag">${s}</span>`).join('');
  },

  renderBadge(status) {
    const classes = {
      open: 'badge-open',
      assigned: 'badge-assigned',
      resolved: 'badge-resolved',
    };
    const icons = { open: '🔵', assigned: '🟣', resolved: '🟢' };
    return `<span class="badge ${classes[status] || ''}">${icons[status] || ''} ${status}</span>`;
  },

  renderUrgencyBar(level, maxPips = 5) {
    const color = this.urgencyColor(level);
    const pips = Array.from({ length: maxPips }, (_, i) =>
      `<div class="urgency-pip" style="${i < level ? `background:${color}` : ''}"></div>`
    ).join('');
    return `<div class="urgency-bar">${pips}</div>`;
  },

  // ── Modal helpers ──────────────────────────────────────────────────────

  showModal(titleHtml, contentHtml) {
    document.getElementById('modal-content').innerHTML = `
      <div class="modal-title">${titleHtml}</div>
      ${contentHtml}
    `;
    document.getElementById('modal-overlay').classList.remove('hidden');
    document.body.style.overflow = 'hidden';
  },
};

window.closeModal = () => {
  document.getElementById('modal-overlay').classList.add('hidden');
  document.body.style.overflow = '';
};
