'use strict';

const { localDayKey, weekDayKeys } = require('./storage');

const WorkState = Object.freeze({
  WORKING: 'working',
  AWAY: 'away',
  RESTING: 'resting',
});

class FocusTracker {
  constructor({ storage, idleProvider, nowProvider, dateProvider }) {
    this.storage = storage;
    this.data = storage.load();
    this._getIdle = idleProvider || (() => 0);
    this._now = nowProvider || (() => Date.now() / 1000);
    this._date = dateProvider || (() => new Date());

    this.currentDay = localDayKey(this._date());
    this.state = WorkState.WORKING;
    this.sessionSeconds = 0;
    this.pendingSeconds = 0;
    this.breakEndSec = 0;
    this.breakTotalSeconds = this.data.break_minutes * 60;
    this.breakRemainingSeconds = 0;
    this.statusNotice = '';
    this._noticeUntilSec = 0;

    this._lastTickSec = this._now();
    this._lastSaveSec = this._lastTickSec;
    this._unsavedAcc = 0;
    this._fracAcc = 0;

    if (this._getIdle() >= this.idleThresholdSeconds) {
      this.state = WorkState.AWAY;
    }
  }

  get idleThresholdSeconds() {
    return this.data.idle_minutes * 60;
  }

  get graceSeconds() {
    // Active input within 45s counts live; 45s..threshold buffers until input resumes or away.
    return Math.min(45, this.idleThresholdSeconds * 0.4);
  }

  get todaySeconds() {
    return this.data.daily_seconds[this.currentDay] || 0;
  }

  get weekSeconds() {
    const keys = weekDayKeys(this._date());
    let sum = 0;
    for (const k of keys) {
      sum += this.data.daily_seconds[k] || 0;
    }
    return sum;
  }

  weekBreakdown() {
    const keys = weekDayKeys(this._date());
    return keys.map((k, i) => ({
      dayIndex: i,
      seconds: this.data.daily_seconds[k] || 0,
      isToday: k === this.currentDay,
    }));
  }

  todayHourlyBreakdown() {
    const nowDt = this._date();
    const currentHour = nowDt.getHours();
    const hourMap = this.data.hourly_seconds[this.currentDay] || {};
    const activeHours = Object.entries(hourMap)
      .filter(([, sec]) => sec > 0)
      .map(([h]) => Number(h));

    const endH = activeHours.length ? Math.max(currentHour, ...activeHours) : currentHour;
    let startH;
    let finalEndH = endH;
    if (endH < 7) {
      // Early morning (0:00–6:59): anchor at midnight so 0:00/1:00 focus always shows immediately.
      startH = 0;
      finalEndH = Math.max(endH, 5);
    } else {
      // Rolling 8-hour window ending at current hour, expanding up to 12h for earlier active work today.
      const rollingStart = endH - 7;
      const earliestActive = activeHours.length ? Math.min(...activeHours) : rollingStart;
      startH = Math.max(0, Math.max(endH - 11, Math.min(rollingStart, earliestActive)));
    }

    const list = [];
    for (let h = startH; h <= finalEndH; h++) {
      list.push({
        hour: h,
        seconds: hourMap[String(h)] || 0,
        isCurrent: h === currentHour,
      });
    }
    return list;
  }

  setThresholds(idleMinutes, breakMinutes) {
    if (Number.isFinite(idleMinutes)) {
      this.data.idle_minutes = Math.max(1, Math.min(60, Math.round(idleMinutes)));
    }
    if (Number.isFinite(breakMinutes)) {
      this.data.break_minutes = Math.max(1, Math.min(60, Math.round(breakMinutes)));
    }
    if (this.state !== WorkState.RESTING) {
      this.breakTotalSeconds = this.data.break_minutes * 60;
    }
    this.save();
  }

  startBreak() {
    this._commitPending();
    this.breakTotalSeconds = this.data.break_minutes * 60;
    this.breakRemainingSeconds = this.breakTotalSeconds;
    this.breakEndSec = this._now() + this.breakTotalSeconds;
    this.state = WorkState.RESTING;
    this.sessionSeconds = 0;
    this.statusNotice = '';
    this.save();
  }

  stopBreak(completed = false) {
    if (this.state !== WorkState.RESTING) return;
    this.breakRemainingSeconds = 0;
    this.breakEndSec = 0;
    const idleSec = this._getIdle();
    this.state = idleSec >= this.idleThresholdSeconds ? WorkState.AWAY : WorkState.WORKING;
    this.sessionSeconds = 0;
    if (completed) {
      this.statusNotice = 'break_done';
      this._noticeUntilSec = this._now() + 4;
    }
    this.save();
  }

  resumeWork() {
    if (this.state === WorkState.RESTING) {
      this.breakRemainingSeconds = 0;
      this.breakEndSec = 0;
    }
    this.state = WorkState.WORKING;
    this.pendingSeconds = 0;
    this.statusNotice = '';
    this.save();
  }

  save() {
    this.storage.save(this.data);
    this._lastSaveSec = this._now();
    this._unsavedAcc = 0;
  }

  _addWorkSeconds(sec) {
    if (sec <= 0) return;
    this._fracAcc += sec;
    const whole = Math.floor(this._fracAcc);
    if (whole > 0) {
      this._fracAcc -= whole;
      this.data.daily_seconds[this.currentDay] = (this.data.daily_seconds[this.currentDay] || 0) + whole;
      const hourKey = String(this._date().getHours());
      if (!this.data.hourly_seconds[this.currentDay]) {
        this.data.hourly_seconds[this.currentDay] = {};
      }
      const prevH = this.data.hourly_seconds[this.currentDay][hourKey] || 0;
      this.data.hourly_seconds[this.currentDay][hourKey] = Math.min(3600, prevH + whole);
      this._unsavedAcc += whole;
    }
    this.sessionSeconds += sec;
  }

  _commitPending() {
    if (this.pendingSeconds > 0) {
      this._addWorkSeconds(this.pendingSeconds);
      this.pendingSeconds = 0;
    }
  }

  tick() {
    const now = this._now();
    const delta = Math.max(0, now - this._lastTickSec);
    this._lastTickSec = now;

    if (this.statusNotice && now >= this._noticeUntilSec) {
      this.statusNotice = '';
    }

    const todayKey = localDayKey(this._date());
    if (todayKey !== this.currentDay) {
      this.pendingSeconds = 0;
      this._fracAcc = 0;
      this.sessionSeconds = 0;
      this.currentDay = todayKey;
      this.save();
    }

    // Skip sleep / hibernation jumps (>10s between 1s ticks).
    if (delta > 10) {
      this.pendingSeconds = 0;
      if (this.state === WorkState.RESTING) {
        const rem = Math.max(0, this.breakEndSec - now);
        if (rem <= 0) this.stopBreak(true);
        else this.breakRemainingSeconds = Math.ceil(rem);
        return;
      }
      const idleSec = this._getIdle();
      if (idleSec >= this.idleThresholdSeconds) {
        this.state = WorkState.AWAY;
        this.sessionSeconds = 0;
      } else {
        this.state = WorkState.WORKING;
      }
      return;
    }

    if (this.state === WorkState.RESTING) {
      const rem = this.breakEndSec - now;
      if (rem <= 0) {
        this.stopBreak(true);
      } else {
        this.breakRemainingSeconds = Math.ceil(rem);
      }
      return;
    }

    const idleSec = this._getIdle();
    if (idleSec >= this.idleThresholdSeconds) {
      if (this.state !== WorkState.AWAY) {
        this.state = WorkState.AWAY;
        this.pendingSeconds = 0;
        this.sessionSeconds = 0;
        this.save();
      }
      return;
    }

    if (this.state === WorkState.AWAY) {
      this.state = WorkState.WORKING;
      this.pendingSeconds = 0;
      this.sessionSeconds = 0;
    }

    if (idleSec < this.graceSeconds) {
      this._commitPending();
      this._addWorkSeconds(delta);
    } else {
      this.pendingSeconds += delta;
    }

    if (this._unsavedAcc >= 15 || (now - this._lastSaveSec >= 30 && this._unsavedAcc > 0)) {
      this.save();
    }
  }

  snapshot() {
    return {
      state: this.state,
      todaySeconds: this.todaySeconds,
      weekSeconds: this.weekSeconds,
      sessionSeconds: Math.floor(this.sessionSeconds),
      breakTotalSeconds: this.breakTotalSeconds,
      breakRemainingSeconds: this.breakRemainingSeconds,
      statusNotice: this.statusNotice,
      idleMinutes: this.data.idle_minutes,
      breakMinutes: this.data.break_minutes,
      scale: this.data.scale,
      opacity: this.data.opacity,
      collapsed: this.data.collapsed,
      seenTip: this.data.seen_tip,
      hourBars: this.todayHourlyBreakdown(),
      weekBars: this.weekBreakdown(),
    };
  }
}

module.exports = {
  WorkState,
  FocusTracker,
};
