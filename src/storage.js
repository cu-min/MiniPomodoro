'use strict';

const fs = require('node:fs');
const path = require('node:path');

const DEFAULT_IDLE_MINUTES = 5;
const DEFAULT_BREAK_MINUTES = 10;
const DEFAULT_SCALE = 1.0;
const MIN_SCALE = 0.75;
const MAX_SCALE = 1.5;
const DEFAULT_OPACITY = 0.84;
const MIN_OPACITY = 0.45;
const MAX_OPACITY = 1.0;

function localDayKey(date = new Date()) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function weekDayKeys(reference = new Date()) {
  const day = reference.getDay(); // 0 = Sun, 1 = Mon ...
  const diffToMonday = (day + 6) % 7;
  const monday = new Date(
    reference.getFullYear(),
    reference.getMonth(),
    reference.getDate() - diffToMonday
  );
  const keys = [];
  for (let i = 0; i < 7; i++) {
    const dt = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + i);
    keys.push(localDayKey(dt));
  }
  return keys;
}

function defaultData() {
  return {
    daily_seconds: {},
    hourly_seconds: {},
    idle_minutes: DEFAULT_IDLE_MINUTES,
    break_minutes: DEFAULT_BREAK_MINUTES,
    anchor_right: null,
    anchor_top: null,
    anchor_bottom: null,
    collapsed: false,
    scale: DEFAULT_SCALE,
    opacity: DEFAULT_OPACITY,
    seen_tip: false,
  };
}

function sanitizeData(raw) {
  const data = defaultData();
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return data;

  if (raw.daily_seconds && typeof raw.daily_seconds === 'object' && !Array.isArray(raw.daily_seconds)) {
    for (const [k, v] of Object.entries(raw.daily_seconds)) {
      if (typeof k === 'string' && typeof v === 'number' && Number.isFinite(v) && v >= 0) {
        data.daily_seconds[k] = Math.floor(v);
      }
    }
  }

  if (raw.hourly_seconds && typeof raw.hourly_seconds === 'object' && !Array.isArray(raw.hourly_seconds)) {
    for (const [dayKey, hourMap] of Object.entries(raw.hourly_seconds)) {
      if (typeof dayKey === 'string' && hourMap && typeof hourMap === 'object' && !Array.isArray(hourMap)) {
        const clean = {};
        for (const [hk, hv] of Object.entries(hourMap)) {
          const hourNum = Number(hk);
          if (Number.isInteger(hourNum) && hourNum >= 0 && hourNum <= 23 && typeof hv === 'number' && Number.isFinite(hv) && hv >= 0) {
            clean[String(hourNum)] = Math.min(3600, Math.floor(hv));
          }
        }
        if (Object.keys(clean).length > 0) {
          data.hourly_seconds[dayKey] = clean;
        }
      }
    }
  }

  if (typeof raw.idle_minutes === 'number' && Number.isFinite(raw.idle_minutes)) {
    data.idle_minutes = Math.max(1, Math.min(60, Math.round(raw.idle_minutes)));
  }
  if (typeof raw.break_minutes === 'number' && Number.isFinite(raw.break_minutes)) {
    data.break_minutes = Math.max(1, Math.min(60, Math.round(raw.break_minutes)));
  }
  if (typeof raw.anchor_right === 'number' && Number.isFinite(raw.anchor_right)) {
    data.anchor_right = Math.round(raw.anchor_right);
  }
  if (typeof raw.anchor_top === 'number' && Number.isFinite(raw.anchor_top)) {
    data.anchor_top = Math.round(raw.anchor_top);
  }
  if (typeof raw.anchor_bottom === 'number' && Number.isFinite(raw.anchor_bottom)) {
    data.anchor_bottom = Math.round(raw.anchor_bottom);
  }
  if (typeof raw.collapsed === 'boolean') {
    data.collapsed = raw.collapsed;
  }
  if (typeof raw.scale === 'number' && Number.isFinite(raw.scale)) {
    data.scale = Math.round(Math.max(MIN_SCALE, Math.min(MAX_SCALE, raw.scale)) * 100) / 100;
  }
  if (typeof raw.opacity === 'number' && Number.isFinite(raw.opacity)) {
    data.opacity = Math.round(Math.max(MIN_OPACITY, Math.min(MAX_OPACITY, raw.opacity)) * 100) / 100;
  }
  if (typeof raw.seen_tip === 'boolean') {
    data.seen_tip = raw.seen_tip;
  }

  return data;
}

class Storage {
  constructor(filePath, legacyMigratePath = null) {
    this.filePath = filePath;
    this.legacyMigratePath = legacyMigratePath;
  }

  load() {
    let target = this.filePath;
    if (!fs.existsSync(target) && this.legacyMigratePath && fs.existsSync(this.legacyMigratePath)) {
      target = this.legacyMigratePath;
    }
    if (!fs.existsSync(target)) {
      return defaultData();
    }
    try {
      const text = fs.readFileSync(target, 'utf8');
      return sanitizeData(JSON.parse(text));
    } catch {
      return defaultData();
    }
  }

  save(data) {
    const dir = path.dirname(this.filePath);
    fs.mkdirSync(dir, { recursive: true });
    const tmp = `${this.filePath}.tmp`;
    fs.writeFileSync(tmp, JSON.stringify(sanitizeData(data), null, 2), 'utf8');
    fs.renameSync(tmp, this.filePath);
  }
}

module.exports = {
  DEFAULT_IDLE_MINUTES,
  DEFAULT_BREAK_MINUTES,
  DEFAULT_SCALE,
  MIN_SCALE,
  MAX_SCALE,
  DEFAULT_OPACITY,
  MIN_OPACITY,
  MAX_OPACITY,
  localDayKey,
  weekDayKeys,
  defaultData,
  sanitizeData,
  Storage,
};
