#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { spawn, spawnSync } = require('node:child_process');

const appDir = path.resolve(__dirname, '..');

function resolveElectronBinary() {
  try {
    const bin = require('electron');
    if (typeof bin === 'string' && fs.existsSync(bin)) {
      return bin;
    }
  } catch {
    // Fall through to auto-install check.
  }

  const installScript = path.join(appDir, 'node_modules', 'electron', 'install.js');
  if (fs.existsSync(installScript)) {
    console.log('[MiniPomodoro] First launch: completing Electron runtime setup...');
    const res = spawnSync(process.execPath, [installScript], {
      cwd: appDir,
      stdio: 'inherit',
    });
    if (res.status !== 0) {
      console.error('[MiniPomodoro] Failed to download Electron runtime. Check network and retry.');
      process.exit(1);
    }
    delete require.cache[require.resolve('electron')];
    const bin = require('electron');
    if (typeof bin === 'string' && fs.existsSync(bin)) {
      return bin;
    }
  }

  console.error('[MiniPomodoro] Electron not found. Run "npm install" first.');
  process.exit(1);
}

const electronPath = resolveElectronBinary();
const attached = process.argv.includes('--attach');

if (attached) {
  const child = spawn(electronPath, [appDir], {
    stdio: 'inherit',
    windowsHide: false,
  });
  child.on('exit', (code) => process.exit(code ?? 0));
} else {
  const child = spawn(electronPath, [appDir], {
    detached: true,
    stdio: 'ignore',
    windowsHide: false,
  });
  child.unref();
  console.log('MiniPomodoro launched at bottom-right (you may close this terminal).');
}
