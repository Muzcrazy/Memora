const DEFAULT_URL = 'http://127.0.0.1:8742';

async function getConfig() {
  const data = await chrome.storage.sync.get({ memoraUrl: DEFAULT_URL, apiToken: '' });
  return {
    memoraUrl: (data.memoraUrl || DEFAULT_URL).replace(/\/$/, ''),
    apiToken: data.apiToken || ''
  };
}

function showStatus(ok, html) {
  const box = document.getElementById('status-box');
  box.className = `status ${ok ? 'status-ok' : 'status-err'}`;
  box.innerHTML = html;
  box.classList.remove('hidden');
}

document.addEventListener('DOMContentLoaded', async () => {
  document.getElementById('open-options').addEventListener('click', () => {
    chrome.runtime.openOptionsPage();
  });
  document.getElementById('go-options').addEventListener('click', (e) => {
    e.preventDefault();
    chrome.runtime.openOptionsPage();
  });

  const { memoraUrl, apiToken } = await getConfig();
  if (!apiToken) {
    document.getElementById('auth-warning').classList.remove('hidden');
  }

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const titleEl = document.getElementById('title');
  const urlEl = document.getElementById('url');
  const noteEl = document.getElementById('note');

  if (tab) {
    titleEl.value = tab.title || '';
    urlEl.value = tab.url || '';
    if (tab.id && tab.url && tab.url.startsWith('http')) {
      try {
        const [{ result }] = await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          func: () => window.getSelection().toString().trim()
        });
        if (result) {
          noteEl.value = `Selected quote: "${result}"`;
        }
      } catch {
        // Restricted chrome:// or extension pages
      }
    }
  }

  // Duplicate check
  if (apiToken && urlEl.value.startsWith('http')) {
    try {
      const res = await fetch(
        `${memoraUrl}/api/resources/check-duplicate?url=${encodeURIComponent(urlEl.value)}`,
        { headers: { 'X-Memora-Token': apiToken } }
      );
      if (res.ok) {
        const data = await res.json();
        if (data.duplicate && data.existing) {
          const dup = document.getElementById('dup-warning');
          dup.textContent = `Already saved as "${data.existing.title}". Saving again will add a new entry.`;
          dup.classList.remove('hidden');
        }
      }
    } catch {
      // ignore
    }
  }

  document.getElementById('capture-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('save-btn');
    btn.disabled = true;
    btn.textContent = 'Saving...';

    const cfg = await getConfig();
    if (!cfg.apiToken) {
      showStatus(false, 'Missing API token. Open Options to configure.');
      btn.disabled = false;
      btn.textContent = 'Save to Memora';
      return;
    }

    const tags = document
      .getElementById('tags')
      .value.split(',')
      .map((t) => t.trim())
      .filter(Boolean);

    try {
      const res = await fetch(`${cfg.memoraUrl}/api/resources/capture`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Memora-Token': cfg.apiToken
        },
        body: JSON.stringify({
          url: urlEl.value.trim(),
          note: noteEl.value.trim(),
          tags,
          allow_duplicate: true
        })
      });

      if (res.status === 401) {
        showStatus(false, 'Authentication failed (401). Check your API token in Options.');
      } else if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        showStatus(false, err.detail || `Failed (${res.status})`);
      } else {
        const data = await res.json();
        const itemUrl = `${cfg.memoraUrl}/resources/${data.item.id}`;
        showStatus(
          true,
          `Saved! <a href="${itemUrl}" target="_blank">Open in Memora</a>`
        );
      }
    } catch {
      showStatus(false, 'Could not connect to Memora on your Mac.');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Save to Memora';
    }
  });
});
