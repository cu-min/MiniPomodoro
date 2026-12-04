'use strict';

if (process.env.CI || process.env.MINIPOMODORO_SILENT_POSTINSTALL) {
  process.exit(0);
}

console.log('');
console.log('  MiniPomodoro ready (Windows / macOS / Linux)');
console.log('  ────────────────────────────────────────────');
console.log('  Launch now: npm start  (or npx minipomodoro)');
console.log('  Quick tips:');
console.log('    • Auto-tracks work time while active; pauses after 5m idle');
console.log('    • Click Today for hourly timeline, Week for 7-day breakdown');
console.log('    • Drag any edge/corner to resize; adjust opacity in Settings');
console.log('    • Right-click the tray icon to toggle Launch at login or Quit');
console.log('');
