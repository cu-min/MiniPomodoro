'use strict';

const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('deskFocus', {
  getState: () => ipcRenderer.invoke('get-state'),
  onState: (handler) => {
    const wrapped = (_event, payload) => handler(payload);
    ipcRenderer.on('state-update', wrapped);
    return () => ipcRenderer.removeListener('state-update', wrapped);
  },
  onScale: (handler) => {
    const wrapped = (_event, scale) => handler(scale);
    ipcRenderer.on('scale-update', wrapped);
    return () => ipcRenderer.removeListener('scale-update', wrapped);
  },
  resumeWork: () => ipcRenderer.send('action-work'),
  toggleRest: () => ipcRenderer.send('action-rest'),
  setCollapsed: (collapsed) => ipcRenderer.send('set-collapsed', Boolean(collapsed)),
  setThresholds: (idleMinutes, breakMinutes) => ipcRenderer.send('set-thresholds', { idleMinutes, breakMinutes }),
  setOpacity: (opacity, persist) => ipcRenderer.send('set-opacity', { opacity, persist: Boolean(persist) }),
  setLayoutPanels: (settingsOpen, drawerOpen) => ipcRenderer.send('set-layout-panels', { settingsOpen: Boolean(settingsOpen), drawerOpen: Boolean(drawerOpen) }),
  dismissTip: () => ipcRenderer.send('dismiss-tip'),
  stepScale: (delta) => ipcRenderer.send('step-scale', delta),
  dragStart: () => ipcRenderer.send('drag-start'),
  dragMove: () => ipcRenderer.send('drag-move'),
  dragEnd: () => ipcRenderer.send('drag-end'),
  resizeStart: (edge) => ipcRenderer.send('resize-start', { edge }),
  resizeMove: () => ipcRenderer.send('resize-move'),
  resizeEnd: () => ipcRenderer.send('resize-end'),
  openContextMenu: () => ipcRenderer.send('open-context-menu'),
});
