const DEFAULT_URL = 'http://127.0.0.1:8742';

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: 'memora-save-page',
    title: 'Save page to Memora',
    contexts: ['page', 'selection']
  });
  chrome.contextMenus.create({
    id: 'memora-save-link',
    title: 'Save link to Memora',
    contexts: ['link']
  });
});

async function getConfig() {
  const data = await chrome.storage.sync.get({
    memoraUrl: DEFAULT_URL,
    apiToken: ''
  });
  return {
    memoraUrl: (data.memoraUrl || DEFAULT_URL).replace(/\/$/, ''),
    apiToken: data.apiToken || ''
  };
}

function notify(title, message) {
  chrome.notifications.create({
    type: 'basic',
    iconUrl: 'icons/icon-128.png',
    title,
    message
  });
}

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  const { memoraUrl, apiToken } = await getConfig();
  if (!apiToken) {
    notify('Memora Authentication Required', 'Open Extension Options and paste your Memora API token from Settings.');
    chrome.runtime.openOptionsPage();
    return;
  }

  const targetUrl = info.linkUrl || info.pageUrl || (tab && tab.url);
  if (!targetUrl) return;

  const note = info.selectionText ? `Selected quote: "${info.selectionText.trim()}"` : '';

  try {
    const res = await fetch(`${memoraUrl}/api/resources/capture`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Memora-Token': apiToken
      },
      body: JSON.stringify({
        url: targetUrl,
        note,
        tags: [],
        allow_duplicate: true
      })
    });

    if (res.status === 401) {
      notify('Memora Auth Failed', 'Invalid API token. Update it in Extension Options.');
      return;
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      notify('Memora Capture Failed', err.detail || `HTTP ${res.status}`);
      return;
    }

    const data = await res.json();
    const dupText = data.duplicate_detected ? ' (duplicate noted)' : '';
    notify('Saved to Memora', `${data.item.title || targetUrl}${dupText}`);
  } catch (err) {
    notify('Memora Unreachable', 'Ensure Memora is running on your Mac.');
  }
});
