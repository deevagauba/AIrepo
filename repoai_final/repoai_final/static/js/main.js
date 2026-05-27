function showToast(msg, type = 'info') {
  const c = document.getElementById('toast-container');
  const t = document.createElement('div');
  const icons = { success: 'fa-circle-check', error: 'fa-circle-exclamation', info: 'fa-circle-info' };
  t.className = `toast toast-${type}`;
  t.innerHTML = `<i class="fa-solid ${icons[type] || icons.info}"></i>${msg}`;
  c.appendChild(t);
  setTimeout(() => { t.style.opacity = '0'; t.style.transform = 'translateX(20px)'; t.style.transition = '0.3s'; setTimeout(() => t.remove(), 300); }, 3000);
}

// Auto-search from sessionStorage (used by history re-search)
window.addEventListener('DOMContentLoaded', () => {
  const q = sessionStorage.getItem('autoSearch');
  if (q && document.getElementById('searchInput')) {
    sessionStorage.removeItem('autoSearch');
    document.getElementById('searchInput').value = q;
    doSearch();
  }
  // URL param auto-search
  const params = new URLSearchParams(window.location.search);
  const pq = params.get('q');
  if (pq && document.getElementById('searchInput')) {
    document.getElementById('searchInput').value = pq;
    doSearch();
  }
});
