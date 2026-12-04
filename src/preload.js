'use strict';

const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('deskFocus', {
  getState: () => ipcRenderer.invoke('get-state'),
  onState: (handler) => {
    const wrapped = (_event, payload) => handler(payload);
    ipcRenderer.on('state-update', wrapped);
    return () => ipcRenderer.removeListener('state-update', wrapped);
  },
  resumeWork: () => ipcRenderer.send('action-work'),
  toggleRest: () => ipcRenderer.send('action-rest'),
  setCollapsed: (collapsed) => ipcRenderer.send('set-collapsed', Boolean(collapsed)),
  setThresholds: (idleMinutes, breakMinutes) => ipcRenderer.send('set-thresholds', { idleMinutes, breakMinutes }),
  setOpacity: (opacity, persist) => ipcRenderer.send('set-opacity', { opacity, persist: Boolean(persist) }),
  setLayoutPanels: (settingsOpen, drawerOpen) => ipcRenderer.send('set-layout-panels', { settingsOpen: Boolean(settingsOpen), drawerOpen: Boolean(drawerOpen) }),
  dismissTip: () => ipcRenderer.send('dismiss-tip'),
  stepScale: (delta) => ipcRenderer.send('step-scale', delta),
  dragStart: (screenX, screenY) => ipcRenderer.send('drag-start', { screenX, screenY }),
  dragMove: (screenX, screenY) => ipcRenderer.send('drag-move', { screenX, screenY }),
  dragEnd: () => ipcRenderer.send('drag-end'),
  resizeStart: (edge, screenX, screenY) => ipcRenderer.send('resize-start', { edge, screenX, screenY }),
  resizeMove: (screenX, screenY) => ipcRenderer.send('resize-move', { screenX, screenY }),
  resizeEnd: () => ipcRenderer.send('resize-end'),
  openContextMenu: () => ipcRenderer.send('open-context-menu'),
});
