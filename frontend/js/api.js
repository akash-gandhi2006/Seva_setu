/**
 * SevaSetu API Service
 * All communication with the FastAPI backend.
 */

const API_BASE_URL = 'https://sevasetu-api-620891518376.us-central1.run.app';

export const api = {
  /** Authenticated fetch wrapper */
  async request(endpoint, options = {}) {
    const user = window._currentUser;
    if (!user) throw new Error('User not authenticated');

    const token = await user.getIdToken(/* forceRefresh */ false);
    const headers = { 'Authorization': `Bearer ${token}`, ...options.headers };

    let response;
    try {
      response = await fetch(`${API_BASE_URL}${endpoint}`, {
        ...options,
        headers,
        // No credentials mode needed — auth is via Authorization header, not cookies
        credentials: 'omit',
      });
    } catch (networkErr) {
      console.error('[SevaSetu] Network error:', networkErr);
      throw new Error('Cannot reach the server. Check your internet connection or try again later.');
    }

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: `HTTP ${response.status}` }));
      console.error(`[SevaSetu] API error ${response.status} on ${endpoint}:`, error);
      throw new Error(error.detail || `HTTP error ${response.status}`);
    }
    return response.json();
  },

  // ── Reports ────────────────────────────────────────────────────────────

  async uploadReport(file) {
    const formData = new FormData();
    formData.append('file', file);
    return this.request('/api/reports/upload', { method: 'POST', body: formData });
  },

  async getReports(statusFilter = null, limit = 100) {
    let url = `/api/reports?limit=${limit}`;
    if (statusFilter) url += `&status=${statusFilter}`;
    return this.request(url);
  },

  async getReport(id) {
    return this.request(`/api/reports/${id}`);
  },

  // ── Volunteers ─────────────────────────────────────────────────────────

  async registerVolunteer(data) {
    return this.request('/api/volunteers/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
  },

  async getMyProfile() {
    return this.request('/api/volunteers/me');
  },

  async getVolunteer(id) {
    return this.request(`/api/volunteers/${id}`);
  },

  async setAvailability(isAvailable) {
    return this.request('/api/volunteers/me/availability', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ is_available: isAvailable }),
    });
  },

  // ── Matching ───────────────────────────────────────────────────────────

  async matchVolunteers(reportId, radiusMiles = null) {
    let url = `/api/match/${reportId}`;
    if (radiusMiles) url += `?radius_miles=${radiusMiles}`;
    return this.request(url);
  },
};
