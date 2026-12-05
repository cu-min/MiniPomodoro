'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const { Storage, localDayKey } = require('../src/storage');
const { FocusTracker, WorkState } = require('../src/tracker');
const { createTrayIconPng } = require('../src/trayIcon');
const { resolveLocale } = require('../src/i18n');

function makeEnv(startDate = new Date(2026, 11, 4, 14, 0, 0)) {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'minipomodoro-test-'));
  const filePath = path.join(tmpDir, 'data.json');
  let nowSec = 1000;
  let currentDate = new Date(startDate.getTime());
  let idleSec = 0;

  const advance = (sec) => {
    nowSec += sec;
    currentDate = new Date(currentDate.getTime() + sec * 1000);
  };

  const makeTracker = (legacyPath = null) =>
    new FocusTracker({
      storage: new Storage(filePath, legacyPath),
      idleProvider: () => idleSec,
      nowProvider: () => nowSec,
      dateProvider: () => currentDate,
    });

  return {
    tmpDir,
    filePath,
    advance,
    setIdle: (v) => { idleSec = v; },
    getIdle: () => idleSec,
    setDate: (d) => { currentDate = new Date(d.getTime()); },
    makeTracker,
    cleanup: () => fs.rmSync(tmpDir, { recursive: true, force: true }),
  };
}

test('defaults, work accumulation, hourly buckets, and persistence', () => {
  const env = makeEnv();
  try {
    const t = env.makeTracker();
    assert.equal(t.data.idle_minutes, 5);
    assert.equal(t.data.break_minutes, 10);
    assert.equal(t.data.opacity, 0.84);
    assert.equal(t.data.scale, 1.0);
    assert.equal(t.state, WorkState.WORKING);

    for (let i = 0; i < 65; i++) {
      env.advance(1);
      env.setIdle(0.5);
      t.tick();
    }
    assert.equal(t.todaySeconds, 65);
    assert.equal(t.weekSeconds, 65);

    const hours = new Map(t.todayHourlyBreakdown().map((h) => [h.hour, h.seconds]));
    assert.equal(hours.get(14), 65);
    assert.equal(Math.min(...hours.keys()), 7);
    assert.equal(Math.max(...hours.keys()), 14);

    t.setThresholds(7, 12);
    t.data.opacity = 0.65;
    t.data.scale = 1.15;
    t.save();

    const t2 = env.makeTracker();
    assert.equal(t2.todaySeconds, 65);
    assert.equal(t2.data.idle_minutes, 7);
    assert.equal(t2.data.break_minutes, 12);
    assert.equal(t2.data.opacity, 0.65);
    assert.equal(t2.data.scale, 1.15);
  } finally {
    env.cleanup();
  }
});

test('reading pause flushes on resume, 5m away drops pending tail', () => {
  const env = makeEnv();
  try {
    const t = env.makeTracker();

    // 120s without input -> buffered while still WORKING
    for (let i = 0; i < 120; i++) {
      env.advance(1);
      env.setIdle(env.getIdle() + 1);
      t.tick();
    }
    assert.equal(t.state, WorkState.WORKING);
    assert.ok(t.todaySeconds < 120);

    // Input resumes before 300s -> full reading time committed
    env.advance(1);
    env.setIdle(0);
    t.tick();
    assert.equal(t.todaySeconds, 121);

    // Walk away >= 300s -> transitions to AWAY and discards tentative tail
    const before = t.todaySeconds;
    for (let i = 0; i < 310; i++) {
      env.advance(1);
      env.setIdle(env.getIdle() + 1);
      t.tick();
    }
    assert.equal(t.state, WorkState.AWAY);
    assert.ok(t.todaySeconds - before <= 46);

    const frozen = t.todaySeconds;
    for (let i = 0; i < 600; i++) {
      env.advance(1);
      env.setIdle(env.getIdle() + 1);
      t.tick();
    }
    assert.equal(t.todaySeconds, frozen);

    // Return to PC
    env.advance(1);
    env.setIdle(0);
    t.tick();
    assert.equal(t.state, WorkState.WORKING);
    assert.equal(t.todaySeconds, frozen + 1);
  } finally {
    env.cleanup();
  }
});

test('sleep jump does not count sleep time and midnight rollover splits days', () => {
  const env = makeEnv(new Date(2026, 11, 4, 23, 59, 55));
  try {
    const t = env.makeTracker();
    for (let i = 0; i < 4; i++) {
      env.advance(1);
      t.tick();
    }
    assert.equal(t.todaySeconds, 4);

    // Cross midnight by 3 seconds
    env.advance(3);
    t.tick();
    assert.equal(t.currentDay, '2026-12-05');
    assert.equal(t.todaySeconds, 3);
    assert.equal(t.weekSeconds, 7);

    // Simulate 2-hour sleep
    env.advance(7200);
    env.setIdle(0);
    t.tick();
    assert.equal(t.todaySeconds, 3);
  } finally {
    env.cleanup();
  }
});

test('silent 10m break countdown and resumeWork early return', () => {
  const env = makeEnv();
  try {
    const t = env.makeTracker();
    t.startBreak();
    assert.equal(t.state, WorkState.RESTING);
    assert.equal(t.breakRemainingSeconds, 600);

    for (let i = 0; i < 599; i++) {
      env.advance(1);
      t.tick();
    }
    assert.equal(t.state, WorkState.RESTING);
    assert.equal(t.breakRemainingSeconds, 1);
    assert.equal(t.todaySeconds, 0);

    env.advance(1);
    t.tick();
    assert.equal(t.state, WorkState.WORKING);
    assert.equal(t.statusNotice, 'break_done');

    // Early return via resumeWork()
    t.startBreak();
    assert.equal(t.state, WorkState.RESTING);
    t.resumeWork();
    assert.equal(t.state, WorkState.WORKING);
    assert.equal(t.breakRemainingSeconds, 0);
  } finally {
    env.cleanup();
  }
});

test('legacy data.json migrates automatically and tray icon produces valid PNG', () => {
  const env = makeEnv();
  try {
    const legacyPath = path.join(env.tmpDir, 'legacy.json');
    const todayKey = localDayKey(new Date(2026, 11, 4));
    fs.writeFileSync(legacyPath, JSON.stringify({ daily_seconds: { [todayKey]: 1800 }, opacity: 0.72 }), 'utf8');

    const t = env.makeTracker(legacyPath);
    assert.equal(t.todaySeconds, 1800);
    assert.equal(t.data.opacity, 0.72);

    const png = createTrayIconPng(32);
    assert.deepEqual(png.subarray(0, 4), Buffer.from([137, 80, 78, 71]));
    assert.ok(png.length > 200);

    assert.equal(t.weekBreakdown().length, 7);
    assert.equal(t.weekBreakdown()[0].dayIndex, 0);
    assert.equal(resolveLocale('en-US').working, 'Work');
    assert.equal(resolveLocale('en-US').trayHide, 'Hide to tray');
    assert.equal(resolveLocale('zh-CN').working, '工作中');
    assert.equal(resolveLocale('zh-CN').trayHide, '隐藏到托盘');
    assert.equal(resolveLocale('ja-JP').working, '作業中');
    assert.equal(resolveLocale('ko-KR').working, '작업');
    assert.equal(resolveLocale('es-ES').working, 'Activo');
    assert.equal(resolveLocale('fr-FR').working, 'Actif');
    assert.equal(resolveLocale('de-DE').working, 'Work');

    t.data.anchor_right = 1880;
    t.data.anchor_top = 520;
    t.save();
    const tReload = env.makeTracker();
    assert.equal(tReload.data.anchor_right, 1880);
    assert.equal(tReload.data.anchor_top, 520);
  } finally {
    env.cleanup();
  }
});

test('dynamic hourly window adapts to midnight, noon, and active workday span', () => {
  // 00:44 AM: hour 0 focus must be visible immediately (0:00–5:00), never clipped off
  const envMidnight = makeEnv(new Date(2026, 11, 5, 0, 44, 0));
  try {
    const t = envMidnight.makeTracker();
    for (let i = 0; i < 60; i++) {
      envMidnight.advance(1);
      t.tick();
    }
    const bars = t.todayHourlyBreakdown();
    assert.deepEqual(bars.map((b) => b.hour), [0, 1, 2, 3, 4, 5]);
    assert.equal(bars[0].seconds, 60);
    assert.equal(bars[0].isCurrent, true);
  } finally {
    envMidnight.cleanup();
  }

  // 12:30 PM: rolling 8-hour window (5:00–12:00)
  const envNoon = makeEnv(new Date(2026, 11, 5, 12, 30, 0));
  try {
    const t = envNoon.makeTracker();
    envNoon.advance(1);
    t.tick();
    const bars = t.todayHourlyBreakdown();
    assert.deepEqual(bars.map((b) => b.hour), [5, 6, 7, 8, 9, 10, 11, 12]);
  } finally {
    envNoon.cleanup();
  }

  // 17:30 PM with earlier work at 9:00: expands to include 9..17
  const envLate = makeEnv(new Date(2026, 11, 5, 9, 10, 0));
  try {
    const t = envLate.makeTracker();
    for (let i = 0; i < 10; i++) {
      envLate.advance(1);
      t.tick();
    }
    envLate.setDate(new Date(2026, 11, 5, 17, 30, 0));
    const bars = t.todayHourlyBreakdown();
    assert.equal(bars[0].hour, 9);
    assert.equal(bars[bars.length - 1].hour, 17);
  } finally {
    envLate.cleanup();
  }
});
