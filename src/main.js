'use strict';

const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { app, BrowserWindow, ipcMain, Menu, nativeImage, powerMonitor, screen, Tray } = require('electron');

const { MAX_OPACITY, MAX_SCALE, MIN_OPACITY, MIN_SCALE, Storage } = require('./storage');
const { FocusTracker, WorkState } = require('./tracker');
const { createTrayIconPng } = require('./trayIcon');
const { resolveLocale } = require('./i18n');

const BASE_SHADOW_PAD = 14;
const BASE_CARD_W = 328;
const BASE_CARD_H = 376;
const BASE_TUNE_H = 114;
const BASE_DRAWER_H = 166;
const BASE_PILL_PAD = 10;
const BASE_PILL_W = 162;
const BASE_PILL_H = 38;
const SCREEN_MARGIN = 18;

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
}

let mainWindow = null;
let tray = null;
let tracker = null;
let tickInterval = null;
let strings = resolveLocale('en');

let settingsOpen = false;
let drawerOpen = false;

let dragState = null;
let resizeState = null;

function linuxDesktopEntryPath() {
  return path.join(os.homedir(), '.config', 'autostart', 'minipomodoro.desktop');
}

function isAutostartEnabled() {
  if (process.platform === 'linux') {
    return fs.existsSync(linuxDesktopEntryPath());
  }
  try {
    return Boolean(app.getLoginItemSettings().openAtLogin);
  } catch {
    return false;
  }
}

function setAutostartEnabled(enabled) {
  if (process.platform === 'linux') {
    const file = linuxDesktopEntryPath();
    try {
      if (enabled) {
        fs.mkdirSync(path.dirname(file), { recursive: true });
        const execCmd = `"${process.execPath}" "${app.getAppPath()}"`;
        fs.writeFileSync(
          file,
          [
            '[Desktop Entry]',
            'Type=Application',
            'Name=MiniPomodoro',
            `Exec=${execCmd}`,
            'Hidden=false',
            'X-GNOME-Autostart-enabled=true',
          ].join('\n') + '\n',
          'utf8'
        );
      } else if (fs.existsSync(file)) {
        fs.unlinkSync(file);
      }
      return true;
    } catch {
      return false;
    }
  }

  try {
    const args = app.isPackaged ? [] : [app.getAppPath()];
    app.setLoginItemSettings({
      openAtLogin: Boolean(enabled),
      path: process.execPath,
      args,
    });
    return true;
  } catch {
    return false;
  }
}

function computeOuterSize(scale = tracker.data.scale, collapsed = tracker.data.collapsed) {
  const s = Math.max(MIN_SCALE, Math.min(MAX_SCALE, scale));
  if (collapsed) {
    const pad = Math.round(BASE_PILL_PAD * s);
    return {
      width: Math.round(BASE_PILL_W * s) + pad * 2,
      height: Math.round(BASE_PILL_H * s) + pad * 2,
      pad,
    };
  }
  const pad = Math.round(BASE_SHADOW_PAD * s);
  const gap = Math.max(6, Math.round(10 * s));
  const tuneH = settingsOpen ? Math.round(BASE_TUNE_H * s) + gap : 0;
  const drawerH = drawerOpen ? Math.round(BASE_DRAWER_H * s) + gap : 0;
  return {
    width: Math.round(BASE_CARD_W * s) + pad * 2,
    height: Math.round(BASE_CARD_H * s) + tuneH + drawerH + pad * 2,
    pad,
  };
}

function resolveWorkArea() {
  if (tracker.data.anchor_right !== null && tracker.data.anchor_bottom !== null) {
    const probe = { x: tracker.data.anchor_right - 40, y: tracker.data.anchor_bottom - 20 };
    const displays = screen.getAllDisplays();
    const matched = displays.find((d) => {
      const wa = d.workArea;
      return probe.x >= wa.x && probe.x <= wa.x + wa.width && probe.y >= wa.y && probe.y <= wa.y + wa.height;
    });
    if (matched) return matched.workArea;
  }
  return screen.getPrimaryDisplay().workArea;
}

function clampToWorkArea(x, y, width, height, pad, wa) {
  const minX = wa.x + 4 - pad;
  const maxX = wa.x + wa.width - width + pad - 4;
  const minY = wa.y + 4 - pad;
  const maxY = wa.y + wa.height - height + pad - 4;
  return {
    x: Math.round(Math.max(minX, Math.min(maxX, x))),
    y: Math.round(Math.max(minY, Math.min(maxY, y))),
  };
}

function applyWindowLayout() {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  const { width, height, pad } = computeOuterSize();
  const wa = resolveWorkArea();

  if (tracker.data.anchor_right === null || tracker.data.anchor_bottom === null) {
    tracker.data.anchor_right = wa.x + wa.width - SCREEN_MARGIN;
    tracker.data.anchor_bottom = wa.y + wa.height - SCREEN_MARGIN;
  }

  const rawX = tracker.data.anchor_right - width + pad;
  const rawY = tracker.data.anchor_bottom - height + pad;
  const { x, y } = clampToWorkArea(rawX, rawY, width, height, pad, wa);
  mainWindow.setBounds({ x, y, width, height }, false);
}

function saveCurrentAnchor() {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  const bounds = mainWindow.getBounds();
  const { pad } = computeOuterSize();
  tracker.data.anchor_right = bounds.x + bounds.width - pad;
  tracker.data.anchor_bottom = bounds.y + bounds.height - pad;
}

function formatCompact(sec) {
  const m = Math.max(0, Math.floor(sec / 60));
  if (m >= 60) {
    return `${Math.floor(m / 60)}h${String(m % 60).padStart(2, '0')}`;
  }
  return `${m}m`;
}

function currentSnapshot() {
  return { ...tracker.snapshot(), t: strings };
}

function broadcastState() {
  const snap = currentSnapshot();
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send('state-update', snap);
  }
  if (tray) {
    const label =
      snap.state === WorkState.WORKING
        ? strings.working
        : snap.state === WorkState.RESTING
          ? strings.resting
          : strings.away;
    tray.setToolTip(`MiniPomodoro · ${label} · ${formatCompact(snap.todaySeconds)}`);
  }
}

function setupTray() {
  const pngBuf = createTrayIconPng(32);
  let icon = nativeImage.createFromBuffer(pngBuf);
  if (process.platform === 'darwin') {
    icon = icon.resize({ width: 18, height: 18 });
  }
  tray = new Tray(icon);
  tray.setToolTip('MiniPomodoro');

  const rebuildMenu = () => {
    const menu = Menu.buildFromTemplate([
      {
        label: strings.trayAutostart,
        type: 'checkbox',
        checked: isAutostartEnabled(),
        click: (item) => {
          setAutostartEnabled(item.checked);
          rebuildMenu();
        },
      },
      {
        label: strings.trayQuit,
        click: () => {
          saveCurrentAnchor();
          tracker.save();
          app.quit();
        },
      },
    ]);
    tray.setContextMenu(menu);
  };
  rebuildMenu();

  tray.on('click', () => {
    if (!mainWindow || mainWindow.isDestroyed()) return;
    saveCurrentAnchor();
    tracker.data.collapsed = !tracker.data.collapsed;
    applyWindowLayout();
    tracker.save();
    mainWindow.show();
    mainWindow.focus();
    broadcastState();
  });
}

function createWindow() {
  const { width, height } = computeOuterSize();
  mainWindow = new BrowserWindow({
    width,
    height,
    minWidth: 1,
    minHeight: 1,
    frame: false,
    transparent: true,
    hasShadow: false,
    alwaysOnTop: true,
    skipTaskbar: true,
    resizable: false,
    maximizable: false,
    minimizable: false,
    fullscreenable: false,
    backgroundColor: '#00000000',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  mainWindow.setAlwaysOnTop(true, 'floating');
  mainWindow.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  mainWindow.loadFile(path.join(__dirname, 'renderer', 'index.html'));
  applyWindowLayout();

  mainWindow.webContents.on('did-finish-load', () => {
    broadcastState();
  });
}

function registerIpc() {
  ipcMain.handle('get-state', () => currentSnapshot());

  ipcMain.on('action-work', () => {
    tracker.resumeWork();
    broadcastState();
  });

  ipcMain.on('action-rest', () => {
    if (tracker.state === WorkState.RESTING) tracker.stopBreak(false);
    else tracker.startBreak();
    broadcastState();
  });

  ipcMain.on('set-collapsed', (_e, collapsed) => {
    saveCurrentAnchor();
    tracker.data.collapsed = Boolean(collapsed);
    applyWindowLayout();
    tracker.save();
    broadcastState();
  });

  ipcMain.on('set-thresholds', (_e, { idleMinutes, breakMinutes }) => {
    tracker.setThresholds(Number(idleMinutes), Number(breakMinutes));
    broadcastState();
  });

  ipcMain.on('set-opacity', (_e, { opacity, persist }) => {
    const val = Math.round(Math.max(MIN_OPACITY, Math.min(MAX_OPACITY, Number(opacity))) * 100) / 100;
    tracker.data.opacity = val;
    if (persist) tracker.save();
    broadcastState();
  });

  ipcMain.on('set-layout-panels', (_e, payload) => {
    saveCurrentAnchor();
    settingsOpen = Boolean(payload.settingsOpen);
    drawerOpen = Boolean(payload.drawerOpen);
    applyWindowLayout();
  });

  ipcMain.on('dismiss-tip', () => {
    tracker.data.seen_tip = true;
    tracker.save();
    broadcastState();
  });

  ipcMain.on('step-scale', (_e, delta) => {
    saveCurrentAnchor();
    const next = Math.round(Math.max(MIN_SCALE, Math.min(MAX_SCALE, tracker.data.scale + Number(delta))) * 100) / 100;
    tracker.data.scale = next;
    applyWindowLayout();
    tracker.save();
    broadcastState();
  });

  ipcMain.on('drag-start', (_e, { screenX, screenY }) => {
    if (!mainWindow) return;
    const b = mainWindow.getBounds();
    dragState = { startX: screenX, startY: screenY, winX: b.x, winY: b.y };
  });

  ipcMain.on('drag-move', (_e, { screenX, screenY }) => {
    if (!dragState || !mainWindow) return;
    const nx = Math.round(dragState.winX + (screenX - dragState.startX));
    const ny = Math.round(dragState.winY + (screenY - dragState.startY));
    mainWindow.setPosition(nx, ny, false);
  });

  ipcMain.on('drag-end', () => {
    if (!dragState) return;
    dragState = null;
    saveCurrentAnchor();
    tracker.save();
  });

  ipcMain.on('resize-start', (_e, { edge, screenX, screenY }) => {
    if (!mainWindow || tracker.data.collapsed) return;
    const b = mainWindow.getBounds();
    const { pad } = computeOuterSize();
    resizeState = {
      edge,
      startX: screenX,
      startY: screenY,
      startScale: tracker.data.scale,
      left: b.x + pad,
      top: b.y + pad,
      right: b.x + b.width - pad,
      bottom: b.y + b.height - pad,
      visW: b.width - pad * 2,
      visH: b.height - pad * 2,
    };
  });

  ipcMain.on('resize-move', (_e, { screenX, screenY }) => {
    if (!resizeState || !mainWindow) return;
    const dx = screenX - resizeState.startX;
    const dy = screenY - resizeState.startY;
    const { edge, startScale, visW, visH, left, right, top, bottom } = resizeState;

    const candidates = [];
    if (edge.includes('l')) candidates.push(startScale * Math.max(0.3, (visW - dx) / Math.max(1, visW)));
    else if (edge.includes('r')) candidates.push(startScale * Math.max(0.3, (visW + dx) / Math.max(1, visW)));
    if (edge.includes('t')) candidates.push(startScale * Math.max(0.3, (visH - dy) / Math.max(1, visH)));
    else if (edge.includes('b')) candidates.push(startScale * Math.max(0.3, (visH + dy) / Math.max(1, visH)));

    const rawScale = candidates.length > 0 ? candidates.reduce((a, b) => a + b, 0) / candidates.length : startScale;
    const nextScale = Math.round(Math.max(MIN_SCALE, Math.min(MAX_SCALE, rawScale)) * 100) / 100;
    if (nextScale === tracker.data.scale) return;

    tracker.data.scale = nextScale;
    const { width, height, pad } = computeOuterSize(nextScale, false);
    const newVisW = width - pad * 2;
    const newVisH = height - pad * 2;

    let visX;
    if (edge.includes('l')) visX = right - newVisW;
    else if (edge.includes('r')) visX = left;
    else visX = (left + right) / 2 - newVisW / 2;

    let visY;
    if (edge.includes('t')) visY = bottom - newVisH;
    else if (edge.includes('b')) visY = top;
    else visY = (top + bottom) / 2 - newVisH / 2;

    const wa = resolveWorkArea();
    const pos = clampToWorkArea(visX - pad, visY - pad, width, height, pad, wa);
    mainWindow.setBounds({ x: pos.x, y: pos.y, width, height }, false);
    broadcastState();
  });

  ipcMain.on('resize-end', () => {
    if (!resizeState) return;
    resizeState = null;
    saveCurrentAnchor();
    tracker.save();
  });

  ipcMain.on('open-context-menu', () => {
    if (!mainWindow) return;
    const menu = Menu.buildFromTemplate([
      {
        label: tracker.data.collapsed ? strings.ctxExpand : strings.ctxCollapse,
        click: () => {
          saveCurrentAnchor();
          tracker.data.collapsed = !tracker.data.collapsed;
          applyWindowLayout();
          tracker.save();
          broadcastState();
        },
      },
      {
        label: strings.ctxResetPos,
        click: () => {
          const wa = screen.getPrimaryDisplay().workArea;
          tracker.data.anchor_right = wa.x + wa.width - SCREEN_MARGIN;
          tracker.data.anchor_bottom = wa.y + wa.height - SCREEN_MARGIN;
          applyWindowLayout();
          tracker.save();
        },
      },
      { type: 'separator' },
      {
        label: strings.trayQuit,
        click: () => {
          saveCurrentAnchor();
          tracker.save();
          app.quit();
        },
      },
    ]);
    menu.popup({ window: mainWindow });
  });
}

app.on('second-instance', () => {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  saveCurrentAnchor();
  tracker.data.collapsed = false;
  applyWindowLayout();
  tracker.save();
  mainWindow.show();
  mainWindow.focus();
  broadcastState();
});

app.whenReady().then(() => {
  strings = resolveLocale(app.getLocale());
  if (process.platform === 'darwin' && app.dock) {
    app.dock.hide();
  }

  const dataPath = path.join(app.getPath('userData'), 'data.json');
  const legacyPath = path.join(app.getAppPath(), 'data.json');
  const storage = new Storage(dataPath, legacyPath);

  tracker = new FocusTracker({
    storage,
    idleProvider: () => {
      try {
        return powerMonitor.getSystemIdleTime();
      } catch {
        return 0;
      }
    },
  });

  registerIpc();
  setupTray();
  createWindow();

  tickInterval = setInterval(() => {
    tracker.tick();
    broadcastState();
  }, 1000);

  screen.on('display-removed', () => applyWindowLayout());
  screen.on('display-metrics-changed', () => applyWindowLayout());
});

app.on('before-quit', () => {
  if (tickInterval) clearInterval(tickInterval);
  if (tracker) {
    saveCurrentAnchor();
    tracker.save();
  }
});

app.on('window-all-closed', () => {
  // Keep alive while tray runs; explicit Quit exits cleanly.
});
