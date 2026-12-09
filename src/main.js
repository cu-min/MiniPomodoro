'use strict';

const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { app, BrowserWindow, ipcMain, Menu, nativeImage, powerMonitor, screen, Tray } = require('electron');

const { MAX_OPACITY, MAX_SCALE, MIN_OPACITY, MIN_SCALE, Storage } = require('./storage');
const { FocusTracker, WorkState } = require('./tracker');
const { createTrayIconPng } = require('./trayIcon');
const { resolveLocale } = require('./i18n');

const BASE_SHADOW_PAD = 2;
const BASE_CARD_W = 328;
const BASE_CARD_H = 364;
const BASE_TUNE_H = 114;
const BASE_DRAWER_H = 166;
const BASE_PILL_PAD = 2;
const BASE_PILL_W = 162;
const BASE_PILL_H = 38;
const PILL_BTN_Y_OFFSET = 11; // Aligns pill expand-arrow center (19) with card collapse-button center (30)
const SCREEN_MARGIN = 18;

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
}

let mainWindow = null;
let tray = null;
let rebuildTrayMenu = null;
let tracker = null;
let tickInterval = null;
let strings = resolveLocale('en');
let isQuitting = false;
let lastTrayClickAt = 0;

let settingsOpen = false;
let drawerOpen = false;

let dragState = null;
let resizeState = null;
let animTimer = null;

function cancelBoundsAnim() {
  if (animTimer) {
    clearInterval(animTimer);
    animTimer = null;
  }
}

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
    const pad = Math.max(1, Math.round(BASE_PILL_PAD * s));
    return {
      width: Math.round(BASE_PILL_W * s) + pad * 2,
      height: Math.round(BASE_PILL_H * s) + pad * 2,
      pad,
    };
  }
  const pad = Math.max(1, Math.round(BASE_SHADOW_PAD * s));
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
  if (tracker.data.anchor_right !== null && (tracker.data.anchor_top !== null || tracker.data.anchor_bottom !== null)) {
    const probeY = tracker.data.anchor_top !== null ? tracker.data.anchor_top + 20 : tracker.data.anchor_bottom - 20;
    const probe = { x: tracker.data.anchor_right - 40, y: probeY };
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

function computeTargetBounds(scale = tracker.data.scale, collapsed = tracker.data.collapsed) {
  const s = Math.max(MIN_SCALE, Math.min(MAX_SCALE, scale));
  const { width, height, pad } = computeOuterSize(s, collapsed);
  const wa = resolveWorkArea();
  if (tracker.data.anchor_right === null) {
    tracker.data.anchor_right = wa.x + wa.width - SCREEN_MARGIN;
  }
  if (tracker.data.anchor_top === null) {
    const cardOuter = computeOuterSize(s, false);
    const cardVisH = cardOuter.height - cardOuter.pad * 2;
    if (tracker.data.anchor_bottom !== null) {
      tracker.data.anchor_top = tracker.data.anchor_bottom - cardVisH;
    } else {
      tracker.data.anchor_top = wa.y + wa.height - SCREEN_MARGIN - cardVisH;
    }
  }
  const rawX = tracker.data.anchor_right - width + pad;
  const visTop = collapsed ? tracker.data.anchor_top + Math.round(PILL_BTN_Y_OFFSET * s) : tracker.data.anchor_top;
  const rawY = visTop - pad;
  const { x, y } = clampToWorkArea(rawX, rawY, width, height, pad, wa);
  return { x, y, width, height };
}

function applyWindowLayout(animate = false, fromScale = null, toScale = null, durationMs = 150) {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  cancelBoundsAnim();
  const target = computeTargetBounds();

  if (!animate || !mainWindow.isVisible()) {
    mainWindow.setBounds(target, false);
    if (toScale !== null && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send('scale-update', toScale);
    }
    return;
  }

  const start = mainWindow.getBounds();
  const startAt = Date.now();
  const lerp = (a, b, t) => a + (b - a) * t;

  animTimer = setInterval(() => {
    if (!mainWindow || mainWindow.isDestroyed()) {
      cancelBoundsAnim();
      return;
    }
    const rawT = Math.min(1, (Date.now() - startAt) / Math.max(1, durationMs));
    const ease = 1 - Math.pow(1 - rawT, 3);
    mainWindow.setBounds(
      {
        x: Math.round(lerp(start.x, target.x, ease)),
        y: Math.round(lerp(start.y, target.y, ease)),
        width: Math.round(lerp(start.width, target.width, ease)),
        height: Math.round(lerp(start.height, target.height, ease)),
      },
      false
    );
    if (fromScale !== null && toScale !== null) {
      const curScale = Math.round(lerp(fromScale, toScale, ease) * 1000) / 1000;
      mainWindow.webContents.send('scale-update', curScale);
    }
    if (rawT >= 1) {
      cancelBoundsAnim();
      mainWindow.setBounds(target, false);
      if (toScale !== null) {
        mainWindow.webContents.send('scale-update', toScale);
      }
    }
  }, 16);
}

function saveCurrentAnchor() {
  if (!mainWindow || mainWindow.isDestroyed() || !mainWindow.isVisible()) return;
  const bounds = mainWindow.getBounds();
  const s = Math.max(MIN_SCALE, Math.min(MAX_SCALE, tracker.data.scale));
  const { pad } = computeOuterSize();
  tracker.data.anchor_right = bounds.x + bounds.width - pad;
  const visTop = bounds.y + pad;
  tracker.data.anchor_top = tracker.data.collapsed ? visTop - Math.round(PILL_BTN_Y_OFFSET * s) : visTop;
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

function quitApp() {
  isQuitting = true;
  cancelBoundsAnim();
  saveCurrentAnchor();
  if (tracker) tracker.save();
  app.quit();
}

function isWindowVisible() {
  return Boolean(mainWindow && !mainWindow.isDestroyed() && mainWindow.isVisible() && !mainWindow.isMinimized());
}

function hideToTray() {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  cancelBoundsAnim();
  saveCurrentAnchor();
  tracker.save();
  mainWindow.hide();
  if (rebuildTrayMenu) rebuildTrayMenu();
}

function showWidget(expand = false) {
  if (!mainWindow || mainWindow.isDestroyed()) {
    if (expand) tracker.data.collapsed = false;
    createWindow();
    if (rebuildTrayMenu) rebuildTrayMenu();
    return;
  }
  if (expand) tracker.data.collapsed = false;
  applyWindowLayout(false);
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.show();
  mainWindow.setAlwaysOnTop(true, 'floating');
  mainWindow.focus();
  tracker.save();
  broadcastState();
  if (rebuildTrayMenu) rebuildTrayMenu();
}

function showAndFocusWindow(expandIfHidden = true) {
  if (!isWindowVisible()) {
    showWidget(expandIfHidden);
    return;
  }
  saveCurrentAnchor();
  tracker.data.collapsed = !tracker.data.collapsed;
  applyWindowLayout(false);
  tracker.save();
  mainWindow.setAlwaysOnTop(true, 'floating');
  mainWindow.show();
  mainWindow.focus();
  broadcastState();
}

function setupTray() {
  const pngBuf = createTrayIconPng(32);
  let icon = nativeImage.createFromBuffer(pngBuf);
  if (process.platform === 'darwin') {
    icon = icon.resize({ width: 18, height: 18 });
  }
  tray = new Tray(icon);
  tray.setToolTip('MiniPomodoro');

  rebuildTrayMenu = () => {
    const visible = isWindowVisible();
    const menu = Menu.buildFromTemplate([
      {
        label: visible ? strings.trayHide : strings.trayShow,
        click: () => {
          if (isWindowVisible()) hideToTray();
          else showWidget(false);
        },
      },
      {
        label: strings.trayAutostart,
        type: 'checkbox',
        checked: isAutostartEnabled(),
        click: (item) => {
          setAutostartEnabled(item.checked);
          rebuildTrayMenu();
        },
      },
      {
        label: strings.trayQuit,
        click: () => quitApp(),
      },
    ]);
    tray.setContextMenu(menu);
  };
  rebuildTrayMenu();

  tray.on('click', () => {
    const now = Date.now();
    if (now - lastTrayClickAt < 220) return;
    lastTrayClickAt = now;
    showAndFocusWindow(true);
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
    thickFrame: false,
    roundedCorners: false,
    hasShadow: false,
    show: false,
    autoHideMenuBar: true,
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

  mainWindow.setMenu(null);
  mainWindow.setAlwaysOnTop(true, 'floating');
  mainWindow.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  mainWindow.loadFile(path.join(__dirname, 'renderer', 'index.html'));
  applyWindowLayout(false);

  mainWindow.once('ready-to-show', () => {
    if (!mainWindow || mainWindow.isDestroyed()) return;
    applyWindowLayout(false);
    mainWindow.show();
    if (rebuildTrayMenu) rebuildTrayMenu();
  });

  mainWindow.on('show', () => {
    if (rebuildTrayMenu) rebuildTrayMenu();
  });

  mainWindow.on('hide', () => {
    if (rebuildTrayMenu) rebuildTrayMenu();
  });

  mainWindow.on('close', (e) => {
    if (!isQuitting) {
      e.preventDefault();
      hideToTray();
    }
  });

  mainWindow.on('closed', () => {
    mainWindow = null;
  });

  mainWindow.webContents.on('did-finish-load', () => {
    broadcastState();
    if (rebuildTrayMenu) rebuildTrayMenu();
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
    applyWindowLayout(false);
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
    applyWindowLayout(true, null, null, 170);
  });

  ipcMain.on('dismiss-tip', () => {
    tracker.data.seen_tip = true;
    tracker.save();
    broadcastState();
  });

  ipcMain.on('step-scale', (_e, delta) => {
    saveCurrentAnchor();
    const prevScale = tracker.data.scale;
    const next = Math.round(Math.max(MIN_SCALE, Math.min(MAX_SCALE, prevScale + Number(delta))) * 100) / 100;
    if (next === prevScale) return;
    tracker.data.scale = next;
    applyWindowLayout(true, prevScale, next, 130);
    tracker.save();
  });

  ipcMain.on('drag-start', () => {
    if (!mainWindow) return;
    cancelBoundsAnim();
    const pt = screen.getCursorScreenPoint();
    const b = mainWindow.getBounds();
    dragState = { startX: pt.x, startY: pt.y, winX: b.x, winY: b.y };
  });

  ipcMain.on('drag-move', () => {
    if (!dragState || !mainWindow) return;
    const pt = screen.getCursorScreenPoint();
    const nx = Math.round(dragState.winX + (pt.x - dragState.startX));
    const ny = Math.round(dragState.winY + (pt.y - dragState.startY));
    mainWindow.setPosition(nx, ny, false);
  });

  ipcMain.on('drag-end', () => {
    if (!dragState) return;
    dragState = null;
    saveCurrentAnchor();
    tracker.save();
  });

  ipcMain.on('resize-start', (_e, { edge }) => {
    if (!mainWindow || tracker.data.collapsed) return;
    cancelBoundsAnim();
    const pt = screen.getCursorScreenPoint();
    const b = mainWindow.getBounds();
    const { pad } = computeOuterSize();
    resizeState = {
      edge,
      startX: pt.x,
      startY: pt.y,
      startScale: tracker.data.scale,
      left: b.x + pad,
      top: b.y + pad,
      right: b.x + b.width - pad,
      bottom: b.y + b.height - pad,
      visW: b.width - pad * 2,
      visH: b.height - pad * 2,
    };
  });

  ipcMain.on('resize-move', () => {
    if (!resizeState || !mainWindow) return;
    const pt = screen.getCursorScreenPoint();
    const dx = pt.x - resizeState.startX;
    const dy = pt.y - resizeState.startY;
    const { edge, startScale, visW, visH, left, right, top, bottom } = resizeState;

    const candidates = [];
    if (edge.includes('l')) candidates.push(startScale * Math.max(0.3, (visW - dx) / Math.max(1, visW)));
    else if (edge.includes('r')) candidates.push(startScale * Math.max(0.3, (visW + dx) / Math.max(1, visW)));
    if (edge.includes('t')) candidates.push(startScale * Math.max(0.3, (visH - dy) / Math.max(1, visH)));
    else if (edge.includes('b')) candidates.push(startScale * Math.max(0.3, (visH + dy) / Math.max(1, visH)));

    const rawScale = candidates.length > 0 ? candidates.reduce((a, b) => a + b, 0) / candidates.length : startScale;
    const nextScale = Math.round(Math.max(MIN_SCALE, Math.min(MAX_SCALE, rawScale)) * 1000) / 1000;
    if (Math.abs(nextScale - tracker.data.scale) < 0.002) return;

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
    mainWindow.webContents.send('scale-update', nextScale);
  });

  ipcMain.on('resize-end', () => {
    if (!resizeState) return;
    resizeState = null;
    tracker.data.scale = Math.round(tracker.data.scale * 100) / 100;
    saveCurrentAnchor();
    tracker.save();
    broadcastState();
  });

  ipcMain.on('open-context-menu', () => {
    if (!mainWindow) return;
    const menu = Menu.buildFromTemplate([
      {
        label: tracker.data.collapsed ? strings.ctxExpand : strings.ctxCollapse,
        click: () => {
          saveCurrentAnchor();
          tracker.data.collapsed = !tracker.data.collapsed;
          applyWindowLayout(false);
          tracker.save();
          broadcastState();
        },
      },
      {
        label: strings.ctxResetPos,
        click: () => {
          const wa = screen.getPrimaryDisplay().workArea;
          const cardOuter = computeOuterSize(tracker.data.scale, false);
          const cardVisH = cardOuter.height - cardOuter.pad * 2;
          tracker.data.anchor_right = wa.x + wa.width - SCREEN_MARGIN;
          tracker.data.anchor_top = wa.y + wa.height - SCREEN_MARGIN - cardVisH;
          tracker.data.anchor_bottom = wa.y + wa.height - SCREEN_MARGIN;
          applyWindowLayout(true, null, null, 160);
          tracker.save();
        },
      },
      {
        label: strings.trayHide,
        click: () => hideToTray(),
      },
      { type: 'separator' },
      {
        label: strings.trayQuit,
        click: () => quitApp(),
      },
    ]);
    menu.popup({ window: mainWindow });
  });
}

app.on('second-instance', () => {
  if (!mainWindow || mainWindow.isDestroyed()) {
    tracker.data.collapsed = false;
    createWindow();
    return;
  }
  saveCurrentAnchor();
  tracker.data.collapsed = false;
  applyWindowLayout(false);
  tracker.save();
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.show();
  mainWindow.setAlwaysOnTop(true, 'floating');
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

  screen.on('display-removed', () => applyWindowLayout(false));
  screen.on('display-metrics-changed', () => applyWindowLayout(false));
});

app.on('before-quit', () => {
  isQuitting = true;
  cancelBoundsAnim();
  if (tickInterval) clearInterval(tickInterval);
  if (tracker) {
    saveCurrentAnchor();
    tracker.save();
  }
});

app.on('window-all-closed', () => {
  // Keep alive while tray runs; explicit Quit exits cleanly.
});
