const { app, BrowserWindow, Menu, Tray, dialog, shell, nativeImage } = require('electron');
const { spawn, execFile } = require('child_process');
const fs = require('fs');
const http = require('http');
const path = require('path');

const BASE_URL = 'http://127.0.0.1:8742';
let mainWindow = null;
let tray = null;
let backendProc = null;
let isQuitting = false;

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.show();
      mainWindow.focus();
    }
  });
}

function getLogDir() {
  const localAppData = process.env.LOCALAPPDATA || path.join(app.getPath('home'), 'AppData', 'Local');
  const dir = path.join(localAppData, 'Memora', 'logs');
  fs.mkdirSync(dir, { recursive: true });
  return dir;
}

function checkHealth() {
  return new Promise((resolve) => {
    const req = http.get(`${BASE_URL}/api/health`, { timeout: 1200 }, (res) => {
      resolve(res.statusCode === 200);
    });
    req.on('error', () => resolve(false));
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function ensureBackendRunning() {
  if (await checkHealth()) return;

  const packagedExe = path.join(process.resourcesPath, 'memora-backend', process.platform === 'win32' ? 'memora-backend.exe' : 'memora-backend');
  const devExe = path.join(__dirname, '..', 'backend', 'dist', 'memora-backend', process.platform === 'win32' ? 'memora-backend.exe' : 'memora-backend');
  const exePath = fs.existsSync(packagedExe) ? packagedExe : devExe;

  if (!fs.existsSync(exePath)) {
    dialog.showErrorBox('Memora Backend Missing', `Could not locate backend executable at:\n${exePath}`);
    return;
  }

  const logStream = fs.createWriteStream(path.join(getLogDir(), 'memora-backend.log'), { flags: 'a' });
  backendProc = spawn(exePath, [], {
    cwd: path.dirname(exePath),
    env: {
      ...process.env,
      MEMORA_APP_VERSION: process.env.MEMORA_APP_VERSION || app.getVersion(),
    },
    windowsHide: true,
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  backendProc.stdout.pipe(logStream);
  backendProc.stderr.pipe(logStream);

  for (let i = 0; i < 60; i++) {
    if (await checkHealth()) return;
    await new Promise((r) => setTimeout(r, 250));
  }
}

function stopBackend() {
  if (!backendProc || backendProc.killed) return;
  const pid = backendProc.pid;
  if (process.platform === 'win32' && pid) {
    execFile('taskkill', ['/PID', String(pid), '/T', '/F'], () => {});
  } else {
    backendProc.kill('SIGTERM');
  }
  backendProc = null;
}

async function openNativeFilePicker() {
  if (!mainWindow) return;
  const res = await dialog.showOpenDialog(mainWindow, {
    title: 'Import Files to Memora',
    properties: ['openFile', 'multiSelections'],
  });
  if (res.canceled || res.filePaths.length === 0) return;

  const form = new FormData();
  for (const fp of res.filePaths) {
    const buf = fs.readFileSync(fp);
    form.append('files', new Blob([buf]), path.basename(fp));
  }
  form.append('allow_duplicate', 'true');

  try {
    const resp = await fetch(`${BASE_URL}/api/files/upload`, { method: 'POST', body: form });
    if (resp.ok) {
      mainWindow.loadURL(`${BASE_URL}/vault`);
    }
  } catch (err) {
    dialog.showErrorBox('Import Failed', String(err));
  }
}

function createMenu() {
  const template = [
    {
      label: 'File',
      submenu: [
        {
          label: 'Quick Capture',
          accelerator: 'CmdOrCtrl+N',
          click: () => mainWindow?.webContents.executeJavaScript("window.dispatchEvent(new CustomEvent('memora:open-capture'));"),
        },
        {
          label: 'Import Files...',
          accelerator: 'CmdOrCtrl+O',
          click: () => openNativeFilePicker(),
        },
        { type: 'separator' },
        {
          label: 'Quit Memora',
          accelerator: 'CmdOrCtrl+Q',
          click: () => {
            isQuitting = true;
            app.quit();
          },
        },
      ],
    },
    { role: 'editMenu' },
    {
      label: 'View',
      submenu: [
        { role: 'reload' },
        {
          label: 'Toggle Memora AI',
          accelerator: 'CmdOrCtrl+J',
          click: () =>
            mainWindow?.webContents.executeJavaScript(
              "window.dispatchEvent(new KeyboardEvent('keydown', { key: 'j', ctrlKey: true, metaKey: true }));"
            ),
        },
        { type: 'separator' },
        { role: 'togglefullscreen' },
      ],
    },
    { role: 'windowMenu' },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
}

function createTray() {
  const iconPath = path.join(__dirname, 'assets', 'icon.png');
  const img = nativeImage.createFromPath(iconPath).resize({ width: 16, height: 16 });
  tray = new Tray(img);
  tray.setToolTip('Memora — Personal Internet Memory');
  const loginSettings = app.getLoginItemSettings();

  const updateTrayMenu = () => {
    const cur = app.getLoginItemSettings();
    tray.setContextMenu(
      Menu.buildFromTemplate([
        {
          label: 'Open Memora',
          click: () => {
            mainWindow?.show();
            mainWindow?.focus();
          },
        },
        {
          label: 'Quick Capture',
          click: () => {
            mainWindow?.show();
            mainWindow?.webContents.executeJavaScript("window.dispatchEvent(new CustomEvent('memora:open-capture'));");
          },
        },
        {
          label: 'Start at Login',
          type: 'checkbox',
          checked: cur.openAtLogin,
          click: (item) => {
            app.setLoginItemSettings({ openAtLogin: item.checked });
            updateTrayMenu();
          },
        },
        { type: 'separator' },
        {
          label: 'Quit Memora',
          click: () => {
            isQuitting = true;
            app.quit();
          },
        },
      ])
    );
  };
  void loginSettings;
  updateTrayMenu();
  tray.on('double-click', () => {
    mainWindow?.show();
    mainWindow?.focus();
  });
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 840,
    backgroundColor: '#050505',
    icon: path.join(__dirname, 'assets', 'icon.png'),
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (!url.startsWith(BASE_URL)) {
      shell.openExternal(url);
      return { action: 'deny' };
    }
    return { action: 'allow' };
  });

  mainWindow.on('close', (e) => {
    if (!isQuitting && process.platform === 'win32') {
      e.preventDefault();
      mainWindow.hide();
    }
  });

  mainWindow.loadURL(BASE_URL);
}

app.whenReady().then(async () => {
  createMenu();
  await ensureBackendRunning();
  createWindow();
  createTray();
});

app.on('before-quit', () => {
  isQuitting = true;
  stopBackend();
});

app.on('window-all-closed', () => {
  if (process.platform !== 'win32') {
    app.quit();
  }
});
