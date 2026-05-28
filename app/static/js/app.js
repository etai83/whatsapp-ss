/**
 * Archive Lens — Shared app logic
 * Handles: auth guard, navigation, API client, shared utilities
 */

// ─── Configuration ────────────────────────────────────────────────────────────
const API_BASE = '';  // Same origin

// ─── API Client ───────────────────────────────────────────────────────────────
const api = {
  async get(path) {
    const r = await fetch(API_BASE + path, { credentials: 'include' });
    if (r.status === 401) { window.location.href = '/login'; throw new Error('Unauthorized'); }
    return r.json();
  },
  async post(path, body) {
    const r = await fetch(API_BASE + path, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (r.status === 401) { window.location.href = '/login'; throw new Error('Unauthorized'); }
    return r.json();
  },
  async patch(path, body) {
    const r = await fetch(API_BASE + path, {
      method: 'PATCH',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    return r.json();
  },
  async delete(path) {
    const r = await fetch(API_BASE + path, { method: 'DELETE', credentials: 'include' });
    return r.json();
  },
  async postForm(path, formData) {
    const r = await fetch(API_BASE + path, {
      method: 'POST',
      credentials: 'include',
      body: formData,
    });
    if (r.status === 401) { window.location.href = '/login'; throw new Error('Unauthorized'); }
    return r;  // Return raw response for SSE streams
  },
  async postStream(path, body) {
    const r = await fetch(API_BASE + path, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (r.status === 401) { window.location.href = '/login'; throw new Error('Unauthorized'); }
    return r;  // Return raw response for SSE streams
  }
};

// ─── Auth Guard ───────────────────────────────────────────────────────────────
async function checkAuth() {
  if (window.location.pathname === '/login') return;
  try {
    const status = await fetch('/api/auth/status', { credentials: 'include' });
    const data = await status.json();
    if (!data.authenticated) {
      window.location.href = '/login';
    }
  } catch (e) {
    // If server unreachable, allow access (dev mode)
  }
}

// ─── Navigation ───────────────────────────────────────────────────────────────
function setupNav() {
  const path = window.location.pathname;
  // Bottom nav links
  document.querySelectorAll('[data-nav]').forEach(el => {
    const target = el.getAttribute('data-nav');
    if (path === target || (target === '/' && path === '/')) {
      el.classList.add('nav-active');
    }
    el.addEventListener('click', (e) => {
      e.preventDefault();
      window.location.href = target;
    });
  });
}

// ─── Utilities ─────────────────────────────────────────────────────────────────
function timeAgo(isoString) {
  if (!isoString) return '';
  const date = new Date(isoString);
  const now = new Date();
  const diff = now - date;
  const mins = Math.floor(diff / 60000);
  if (mins < 60) return mins <= 1 ? 'just now' : `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return days === 1 ? 'yesterday' : `${days}d ago`;
}

function formatDate(isoString) {
  if (!isoString) return '';
  return new Date(isoString).toLocaleString('en-GB', {
    day: 'numeric', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit'
  });
}

function formatFileSize(bytes) {
  if (bytes < 1024) return bytes + ' B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str || '';
  return div.innerHTML;
}

function typeIcon(type) {
  const icons = {
    text: 'chat',
    image: 'image',
    voice_note: 'mic',
    document: 'description',
    link: 'link',
  };
  return icons[type] || 'chat';
}

function typeLabel(type) {
  const labels = {
    text: 'Text',
    image: 'Image',
    voice_note: 'Voice note',
    document: 'Document',
    link: 'Link',
  };
  return labels[type] || type;
}

// ─── SSE Stream Reader ─────────────────────────────────────────────────────────
async function* readSSEStream(response) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop();
    for (const line of lines) {
      if (line.startsWith('data: ')) {
        try {
          yield JSON.parse(line.slice(6));
        } catch (e) { /* skip malformed */ }
      }
    }
  }
}

// Initialize on every page
document.addEventListener('DOMContentLoaded', () => {
  checkAuth();
  setupNav();
});
