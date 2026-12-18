const DEFAULT_URL = 'http://127.0.0.1:8742';

document.addEventListener('DOMContentLoaded', async () => {
  const data = await chrome.storage.sync.get({ memoraUrl: DEFAULT_URL, apiToken: '' });
  document.getElementById('memora-url').value = data.memoraUrl || DEFAULT_URL;
  document.getElementById('api-token').value = data.apiToken || '';

  document.getElementById('options-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const memoraUrl = document.getElementById('memora-url').value.trim().replace(/\/$/, '');
    const apiToken = document.getElementById('api-token').value.trim();
    const statusEl = document.getElementById('opt-status');

    await chrome.storage.sync.set({ memoraUrl, apiToken });

    try {
      const res = await fetch(`${memoraUrl}/api/auth/verify`, {
        headers: { 'X-Memora-Token': apiToken }
      });
      if (res.ok) {
        statusEl.className = 'status status-ok';
        statusEl.textContent = 'Connected & authenticated with Memora v1.0!';
      } else {
        statusEl.className = 'status status-err';
        statusEl.textContent = `Authentication failed (HTTP ${res.status}). Check your token.`;
      }
    } catch {
      statusEl.className = 'status status-err';
      statusEl.textContent = 'Could not reach Memora server. Ensure Memora is running.';
    }
    statusEl.classList.remove('hidden');
  });
});
