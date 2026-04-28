/**
 * Authentication Module
 * Handles login, register (Worker/NGO/Volunteer), Google auth.
 */

import { ui } from './ui.js';
import { api } from './api.js';

export const auth = {
  activeTab: 'login',
  activeRole: 'worker', // 'worker' | 'ngo' | 'volunteer'

  selectRole(role) {
    this.activeRole = role;
    document.querySelectorAll('.role-card').forEach(c => c.classList.remove('active'));
    document.getElementById(`role-${role}`)?.classList.add('active');

    // Show volunteer-specific fields only in register tab for volunteers
    const volFields = document.getElementById('volunteer-fields');
    if (volFields) {
      const showVol = role === 'volunteer' && this.activeTab === 'register';
      volFields.classList.toggle('hidden', !showVol);
    }
  },

  switchTab(tab) {
    this.activeTab = tab;
    const loginForm = document.getElementById('login-form');
    const regForm = document.getElementById('register-form');
    const tabLogin = document.getElementById('tab-login');
    const tabReg = document.getElementById('tab-register');

    if (tab === 'login') {
      loginForm?.classList.remove('hidden');
      regForm?.classList.add('hidden');
      tabLogin?.classList.add('active');
      tabReg?.classList.remove('active');
    } else {
      loginForm?.classList.add('hidden');
      regForm?.classList.remove('hidden');
      tabLogin?.classList.remove('active');
      tabReg?.classList.add('active');
    }

    // Refresh volunteer fields visibility
    this.selectRole(this.activeRole);
  },

  async login(e) {
    e.preventDefault();
    const email = document.getElementById('login-email').value.trim();
    const pass = document.getElementById('login-password').value;
    const errorEl = document.getElementById('login-error');

    errorEl.classList.add('hidden');
    ui.setLoading('login-btn', true);

    // Save role before auth to prevent race condition with onAuthStateChanged
    localStorage.setItem('seva_role', this.activeRole);

    try {
      await window._signIn(email, pass);
      ui.toast('Welcome back to SevaSetu!', 'success');
    } catch (err) {
      const msg = this._friendlyError(err.code);
      errorEl.textContent = msg;
      errorEl.classList.remove('hidden');
    } finally {
      ui.setLoading('login-btn', false);
    }
  },

  async register(e) {
    e.preventDefault();
    const name = document.getElementById('reg-name').value.trim();
    const email = document.getElementById('reg-email').value.trim();
    const pass = document.getElementById('reg-password').value;
    const errorEl = document.getElementById('register-error');

    errorEl.classList.add('hidden');
    ui.setLoading('register-btn', true);

    // Save role before auth to prevent race condition with onAuthStateChanged
    localStorage.setItem('seva_role', this.activeRole);

    try {
      const cred = await window._signUp(email, pass);
      await window._updateProfile(cred.user, { displayName: name });

      // If volunteer, auto-register volunteer profile
      if (this.activeRole === 'volunteer') {
        await this._registerVolunteerProfile(name, email);
      }

      ui.toast('Account created! Welcome to SevaSetu 🎉', 'success');
    } catch (err) {
      const msg = this._friendlyError(err.code) || err.message;
      errorEl.textContent = msg;
      errorEl.classList.remove('hidden');
    } finally {
      ui.setLoading('register-btn', false);
    }
  },

  async _registerVolunteerProfile(name, email) {
    // Wait a moment for auth state to propagate
    await new Promise(r => setTimeout(r, 1500));

    const phone = document.getElementById('reg-phone')?.value.trim() || null;
    const locationLabel = document.getElementById('reg-location-label')?.value.trim() || null;
    const skillsRaw = document.getElementById('reg-skills')?.value || '';
    const skills = skillsRaw.split(',').map(s => s.trim()).filter(Boolean);

    if (!skills.length) {
      skills.push('General Help');
    }

    // Use geolocation if available, otherwise use defaults
    let lat = 20.5937, lng = 78.9629; // Center of India as fallback
    try {
      const pos = await new Promise((res, rej) =>
        navigator.geolocation.getCurrentPosition(res, rej, { timeout: 5000 })
      );
      lat = pos.coords.latitude;
      lng = pos.coords.longitude;
    } catch (_) { /* use defaults */ }

    try {
      await api.registerVolunteer({
        name,
        email,
        phone,
        skills,
        latitude: lat,
        longitude: lng,
        location_label: locationLabel,
        is_available: true,
      });
    } catch (err) {
      console.warn('Auto volunteer registration failed:', err.message);
      // Non-fatal — they can complete profile later
    }
  },

  async googleLogin() {
    // Check if running from file:/// which causes Google Auth domain error
    if (window.location.protocol === 'file:') {
      ui.toast('Google Sign-In requires an HTTP server (localhost). Please start a local server to use this feature.', 'error', 6000);
      return;
    }

    // Save role before auth to prevent race condition with onAuthStateChanged
    localStorage.setItem('seva_role', this.activeRole);

    try {
      await window._googleLogin();
      ui.toast('Signed in with Google', 'success');
    } catch (err) {
      if (err.code === 'auth/unauthorized-domain') {
        ui.toast('Unauthorized Domain: Please run on localhost or add your domain to Firebase console.', 'error', 6000);
      } else if (err.code !== 'auth/popup-closed-by-user') {
        ui.toast(err.message, 'error');
      }
    }
  },

  async logout() {
    try {
      await window._signOut();
      localStorage.removeItem('seva_role');
      ui.toast('Logged out safely', 'info');
    } catch (err) {
      ui.toast(err.message, 'error');
    }
  },

  _friendlyError(code) {
    const map = {
      'auth/user-not-found': 'No account found with this email.',
      'auth/wrong-password': 'Incorrect password. Please try again.',
      'auth/invalid-credential': 'Invalid email or password.',
      'auth/email-already-in-use': 'This email is already registered.',
      'auth/weak-password': 'Password must be at least 6 characters.',
      'auth/too-many-requests': 'Too many attempts. Please wait a moment.',
      'auth/invalid-email': 'Please enter a valid email address.',
    };
    return map[code] || 'Authentication failed. Please try again.';
  },
};

// ── Toggle password visibility ─────────────────────────────────────────────
window.togglePassword = (inputId, btn) => {
  const input = document.getElementById(inputId);
  const show = input.type === 'password';
  input.type = show ? 'text' : 'password';
  btn.style.color = show ? 'var(--color-primary)' : '';
};

// ── Global bindings ────────────────────────────────────────────────────────
window.selectRole    = (r) => auth.selectRole(r);
window.switchTab     = (t) => auth.switchTab(t);
window.handleLogin   = (e) => auth.login(e);
window.handleRegister = (e) => auth.register(e);
window.handleGoogleLogin = () => auth.googleLogin();
window.handleLogout  = () => auth.logout();
