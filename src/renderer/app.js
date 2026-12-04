(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const CIRCUMFERENCE = 2 * Math.PI * 79;

  const DEFAULT_STRINGS = {
    lang: 'en',
    working: 'Work',
    resting: 'Break',
    away: 'Away',
    work: 'Work',
    end: 'End',
    today: 'Today',
    week: 'Week',
    idle: 'Idle',
    idleTip: 'Auto-pause after no mouse/keyboard input',
    breakLabel: 'Break',
    opacityTip: 'Glass opacity',
    settingsTip: 'Settings',
    collapseTip: 'Minimize to pill',
    expandTip: 'Expand card',
    breakBtnTip: 'Start silent break',
    firstTip: 'Drag any edge to resize · Right-click tray for Launch at login',
    weekdays: ['M', 'T', 'W', 'T', 'F', 'S', 'S'],
    weekdaysFull: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
  };

  const ICONS = {
    timer: '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8.5" r="5"/><path d="M8 5.8V8.5l1.8 1.2M6.2 2h3.6"/></svg>',
    cup: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 6.2h7.4v3.4a3.2 3.2 0 0 1-3.2 3.2h-1A3.2 3.2 0 0 1 3 9.6V6.2Z"/><path d="M10.4 7h1.4a1.5 1.5 0 0 1 0 3h-1.4"/><path d="M5.4 3.4c0 .7.5.9.5 1.6M7.9 3.4c0 .7.5.9.5 1.6"/></svg>',
    pause: '<svg viewBox="0 0 16 16" aria-hidden="true"><line x1="6" y1="4" x2="6" y2="12"/><line x1="10" y1="4" x2="10" y2="12"/></svg>',
    check: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 8.5L6.6 11.5L12.5 4.8"/></svg>',
    stop: '<rect x="4.2" y="4.2" width="7.6" height="7.6" rx="1.6" fill="currentColor"/>',
    cupBtn: '<path d="M3 6.2h7.4v3.4a3.2 3.2 0 0 1-3.2 3.2h-1A3.2 3.2 0 0 1 3 9.6V6.2Z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/><path d="M10.4 7h1.4a1.5 1.5 0 0 1 0 3h-1.4" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><path d="M5.4 3.4c0 .7.5.9.5 1.6M7.9 3.4c0 .7.5.9.5 1.6" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>',
    clock: '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="5.5"/><path d="M8 4.8V8l2.2 1.4"/></svg>',
    calendar: '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="2.5" y="3.5" width="11" height="10" rx="2"/><path d="M2.5 6.8h11M5.5 2.2v2.4M10.5 2.2v2.4"/></svg>',
  };

  let currentState = null;
  let strings = DEFAULT_STRINGS;
  let settingsOpen = false;
  let drawerOpen = false;
  let drawerMode = 'today'; // 'today' | 'week'
  let lastHeroText = '';
  let lastSubKey = '';
  let lastRestMode = null;
  let tipTimeout = null;
  let morphingMode = false;

  function formatHms(sec) {
    const s = Math.max(0, Math.floor(sec));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const r = s % 60;
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
  }

  function formatMs(sec) {
    const s = Math.max(0, Math.floor(sec));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
  }

  function formatCompact(sec) {
    const mins = Math.max(0, Math.floor(sec / 60));
    if (mins >= 60) {
      return `${Math.floor(mins / 60)}h${String(mins % 60).padStart(2, '0')}`;
    }
    return `${mins}m`;
  }

  function formatHuman(sec) {
    const mins = Math.max(0, Math.floor(sec / 60));
    if (mins >= 60) {
      return `${Math.floor(mins / 60)}h ${String(mins % 60).padStart(2, '0')}m`;
    }
    return `${mins}m`;
  }

  function applyStaticStrings(t) {
    strings = t || DEFAULT_STRINGS;
    document.documentElement.lang = strings.lang || 'en';
    $('pill').setAttribute('aria-label', strings.expandTip);
    $('btnTune').title = strings.settingsTip;
    $('btnCollapse').title = strings.collapseTip;
    $('rowIdle').title = strings.idleTip;
    $('lblIdle').textContent = strings.idle;
    $('rowBreak').title = strings.breakLabel;
    $('lblBreak').textContent = strings.breakLabel;
    $('rowOpacity').title = strings.opacityTip;
    $('btnRest').title = strings.breakBtnTip;
    $('tabToday').title = strings.today;
    $('lblToday').textContent = strings.today;
    $('tabWeek').title = strings.week;
    $('lblWeek').textContent = strings.week;
    $('firstTip').textContent = strings.firstTip;
  }

  function addClickRipple(btn, e) {
    const rect = btn.getBoundingClientRect();
    const dot = document.createElement('span');
    dot.className = 'ripple';
    const sz = Math.max(rect.width, rect.height) * 0.6;
    dot.style.width = `${sz}px`;
    dot.style.height = `${sz}px`;
    dot.style.left = `${e.clientX - rect.left - sz / 2}px`;
    dot.style.top = `${e.clientY - rect.top - sz / 2}px`;
    btn.appendChild(dot);
    setTimeout(() => dot.remove(), 400);
  }

  function updateRing(progress, isResting, isAway) {
    const p = Math.max(0, Math.min(1, progress));
    const offset = CIRCUMFERENCE * (1 - p);
    const arc = $('ringArc');
    const glow = $('ringGlow');
    arc.style.strokeDasharray = CIRCUMFERENCE;
    arc.style.strokeDashoffset = offset;
    glow.style.strokeDasharray = CIRCUMFERENCE;
    glow.style.strokeDashoffset = offset;

    if (isResting) {
      $('gradStop1').setAttribute('stop-color', '#10b981');
      $('gradStop2').setAttribute('stop-color', '#5eead4');
      $('tipMid').setAttribute('stop-color', '#34d399');
    } else if (isAway) {
      $('gradStop1').setAttribute('stop-color', '#475569');
      $('gradStop2').setAttribute('stop-color', '#64748b');
      $('tipMid').setAttribute('stop-color', '#64748b');
    } else {
      $('gradStop1').setAttribute('stop-color', '#38bdf8');
      $('gradStop2').setAttribute('stop-color', '#818cf8');
      $('tipMid').setAttribute('stop-color', '#38bdf8');
    }

    const theta = -Math.PI / 2 + Math.PI * 2 * p;
    const tipX = 96 + 79 * Math.cos(theta);
    const tipY = 96 + 79 * Math.sin(theta);
    $('ringTip').setAttribute('cx', tipX.toFixed(2));
    $('ringTip').setAttribute('cy', tipY.toFixed(2));
  }

  function renderChart(animateRise = false) {
    if (!currentState) return;
    const isToday = drawerMode === 'today';
    const header = $('drawerHeader');
    header.classList.toggle('week-mode', !isToday);

    const barsEl = $('chartBars');
    const tipEl = $('chartTip');
    tipEl.classList.add('hidden');

    let items;
    let maxSec;
    if (isToday) {
      const hours = currentState.hourBars || [];
      const startH = hours.length ? hours[0].hour : 8;
      const endH = hours.length ? hours[hours.length - 1].hour : 18;
      $('drawerTitle').innerHTML = `${ICONS.clock}<span>${startH}:00–${endH}:00</span>`;
      $('drawerSummary').textContent = formatHuman(currentState.todaySeconds);
      maxSec = Math.max(1800, ...hours.map((h) => h.seconds));
      items = hours.map((h) => ({
        label: String(h.hour),
        seconds: h.seconds,
        isCur: h.isCurrent,
        tip: `${String(h.hour).padStart(2, '0')}:00 · ${Math.floor(h.seconds / 60)}m`,
      }));
    } else {
      const days = currentState.weekBars || [];
      $('drawerTitle').innerHTML = `${ICONS.calendar}<span>7d</span>`;
      $('drawerSummary').textContent = `${(currentState.weekSeconds / 3600).toFixed(1)}h`;
      maxSec = Math.max(60, ...days.map((d) => d.seconds));
      items = days.map((d, idx) => {
        const di = Number.isInteger(d.dayIndex) ? d.dayIndex : idx;
        return {
          label: strings.weekdays[di] || String(di + 1),
          seconds: d.seconds,
          isCur: d.isToday,
          tip: `${strings.weekdaysFull[di] || ''} · ${formatHuman(d.seconds)}`,
        };
      });
    }

    barsEl.style.gridTemplateColumns = `repeat(${items.length}, 1fr)`;
    barsEl.replaceChildren();

    items.forEach((item, idx) => {
      const col = document.createElement('div');
      col.className = `bar-col${item.isCur ? ' current' : ''}${isToday && items.length > 9 ? ' slim' : ''}`;

      const track = document.createElement('div');
      track.className = 'bar-track';

      if (item.seconds > 0) {
        const fill = document.createElement('div');
        fill.className = `bar-fill${animateRise ? ' rise' : ''}`;
        const pct = Math.max(12, Math.min(100, (item.seconds / maxSec) * 100));
        fill.style.height = `${pct.toFixed(1)}%`;
        if (animateRise) {
          fill.style.animationDelay = `${idx * 28}ms`;
        }
        track.appendChild(fill);
      }

      const lbl = document.createElement('span');
      lbl.className = 'bar-label';
      lbl.textContent = item.label;

      col.append(track, lbl);
      col.addEventListener('mouseenter', () => {
        tipEl.textContent = item.tip;
        tipEl.classList.remove('hidden');
        const colRect = col.getBoundingClientRect();
        const wrapRect = barsEl.getBoundingClientRect();
        const relX = (colRect.left + colRect.width / 2 - wrapRect.left) / (currentState.scale || 1);
        const clamped = Math.max(48, Math.min(240, relX));
        tipEl.style.left = `${clamped}px`;
      });
      col.addEventListener('mouseleave', () => {
        tipEl.classList.add('hidden');
      });

      barsEl.appendChild(col);
    });
  }

  function render(state) {
    const prevCollapsed = currentState ? currentState.collapsed : null;
    currentState = state;
    if (state.t && state.t !== strings) {
      applyStaticStrings(state.t);
    }

    document.body.dataset.state = state.state;
    document.body.dataset.mode = state.collapsed ? 'pill' : 'card';
    document.documentElement.style.setProperty('--s', String(state.scale || 1));
    document.documentElement.style.setProperty('--glass-a', String(state.opacity || 0.84));

    const pillEl = $('pill');
    const cardShellEl = $('cardShell');
    pillEl.classList.remove('morph-out');
    cardShellEl.classList.remove('morph-out');
    pillEl.classList.toggle('hidden', !state.collapsed);
    cardShellEl.classList.toggle('hidden', state.collapsed);

    if (prevCollapsed !== null && prevCollapsed !== state.collapsed) {
      const incoming = state.collapsed ? pillEl : cardShellEl;
      incoming.classList.remove('morph-in');
      void incoming.offsetWidth;
      incoming.classList.add('morph-in');
    }

    const isResting = state.state === 'resting';
    const isWorking = state.state === 'working';
    const isAway = state.state === 'away';

    const stateLabel = isResting ? strings.resting : isWorking ? strings.working : strings.away;
    $('statusText').textContent = stateLabel;
    $('pillStateText').textContent = stateLabel;

    let heroText;
    let subHtml;
    let subKey;
    let progress;
    let pillTime;

    if (isResting) {
      heroText = formatMs(state.breakRemainingSeconds);
      subKey = 'rest';
      subHtml = ICONS.cup;
      progress = state.breakRemainingSeconds / Math.max(1, state.breakTotalSeconds);
      pillTime = heroText;
      $('btnWork').classList.remove('active');
      $('btnWorkLabel').textContent = strings.work;
      $('btnRest').classList.add('active');
      $('btnRestLabel').textContent = strings.end;
    } else {
      heroText = formatHms(state.todaySeconds);
      if (state.statusNotice === 'break_done') {
        subKey = 'done';
        subHtml = ICONS.check;
      } else if (isWorking) {
        const sessMin = Math.floor(state.sessionSeconds / 60);
        subKey = `w-${sessMin}`;
        subHtml = `${ICONS.timer}<span>${sessMin}m</span>`;
      } else {
        subKey = 'away';
        subHtml = ICONS.pause;
      }
      progress = state.todaySeconds > 0 ? ((state.todaySeconds % 3600) / 3600 || 1) : 1;
      pillTime = formatCompact(state.todaySeconds);
      $('btnWork').classList.toggle('active', isWorking);
      $('btnWorkLabel').textContent = strings.work;
      $('btnRest').classList.remove('active');
      $('btnRestLabel').textContent = `${state.breakMinutes}m`;
    }

    if (lastRestMode !== isResting) {
      lastRestMode = isResting;
      $('btnRestIcon').innerHTML = isResting ? ICONS.stop : ICONS.cupBtn;
    }

    const timeEl = $('heroTime');
    timeEl.classList.toggle('compact-digits', isResting);
    if (heroText !== lastHeroText) {
      lastHeroText = heroText;
      timeEl.textContent = heroText;
      timeEl.classList.remove('tick-pop');
      void timeEl.offsetWidth;
      timeEl.classList.add('tick-pop');
    }
    if (subKey !== lastSubKey) {
      lastSubKey = subKey;
      $('heroSub').innerHTML = subHtml;
    }
    $('pillTime').textContent = pillTime;

    updateRing(progress, isResting, isAway);

    $('dockTodayVal').textContent = formatCompact(state.todaySeconds);
    $('dockWeekVal').textContent = `${(state.weekSeconds / 3600).toFixed(1)}h`;
    $('idleVal').textContent = `${state.idleMinutes}m`;
    $('breakVal').textContent = `${state.breakMinutes}m`;
    const opPct = Math.round((state.opacity || 0.84) * 100);
    $('opacitySlider').value = String(opPct);
    $('opacityVal').textContent = `${opPct}%`;

    $('tabToday').classList.toggle('open', drawerOpen && drawerMode === 'today');
    $('tabWeek').classList.toggle('open', drawerOpen && drawerMode === 'week');

    if (drawerOpen) {
      renderChart(false);
    }

    // One-time onboarding micro-tip
    if (!state.seenTip && !state.collapsed && prevCollapsed === null) {
      $('firstTip').classList.remove('hidden');
      clearTimeout(tipTimeout);
      tipTimeout = setTimeout(() => {
        $('firstTip').classList.add('hidden');
        window.deskFocus?.dismissTip();
      }, 8500);
    } else if (state.seenTip) {
      $('firstTip').classList.add('hidden');
    }
  }

  function syncPanels() {
    $('tuneBar').classList.toggle('hidden', !settingsOpen);
    $('btnTune').classList.toggle('active', settingsOpen);
    $('drawer').classList.toggle('hidden', !drawerOpen);
    $('tabToday').classList.toggle('open', drawerOpen && drawerMode === 'today');
    $('tabWeek').classList.toggle('open', drawerOpen && drawerMode === 'week');
    window.deskFocus?.setLayoutPanels(settingsOpen, drawerOpen);
  }

  // Controls
  $('btnTune').addEventListener('click', () => {
    settingsOpen = !settingsOpen;
    syncPanels();
  });

  function requestModeSwitch(targetCollapsed) {
    if (morphingMode) return;
    morphingMode = true;
    const outgoing = targetCollapsed ? $('cardShell') : $('pill');
    outgoing.classList.remove('morph-in');
    outgoing.classList.add('morph-out');
    setTimeout(() => {
      morphingMode = false;
      window.deskFocus?.setCollapsed(targetCollapsed);
    }, 110);
  }

  $('btnCollapse').addEventListener('click', () => {
    requestModeSwitch(true);
  });

  $('btnWork').addEventListener('click', (e) => {
    addClickRipple($('btnWork'), e);
    window.deskFocus?.resumeWork();
  });

  $('btnRest').addEventListener('click', (e) => {
    addClickRipple($('btnRest'), e);
    window.deskFocus?.toggleRest();
  });

  $('tabToday').addEventListener('click', () => {
    if (drawerOpen && drawerMode === 'today') {
      drawerOpen = false;
      syncPanels();
      return;
    }
    drawerMode = 'today';
    drawerOpen = true;
    syncPanels();
    renderChart(true);
  });

  $('tabWeek').addEventListener('click', () => {
    if (drawerOpen && drawerMode === 'week') {
      drawerOpen = false;
      syncPanels();
      return;
    }
    drawerMode = 'week';
    drawerOpen = true;
    syncPanels();
    renderChart(true);
  });

  $('idleMinus').addEventListener('click', () => {
    if (!currentState) return;
    window.deskFocus?.setThresholds(Math.max(1, currentState.idleMinutes - 1), currentState.breakMinutes);
  });
  $('idlePlus').addEventListener('click', () => {
    if (!currentState) return;
    window.deskFocus?.setThresholds(Math.min(60, currentState.idleMinutes + 1), currentState.breakMinutes);
  });
  $('breakMinus').addEventListener('click', () => {
    if (!currentState) return;
    window.deskFocus?.setThresholds(currentState.idleMinutes, Math.max(1, currentState.breakMinutes - 1));
  });
  $('breakPlus').addEventListener('click', () => {
    if (!currentState) return;
    window.deskFocus?.setThresholds(currentState.idleMinutes, Math.min(60, currentState.breakMinutes + 1));
  });

  $('opacitySlider').addEventListener('input', (e) => {
    const pct = Number(e.target.value);
    $('opacityVal').textContent = `${pct}%`;
    document.documentElement.style.setProperty('--glass-a', String(pct / 100));
    window.deskFocus?.setOpacity(pct / 100, false);
  });
  $('opacitySlider').addEventListener('change', (e) => {
    const pct = Number(e.target.value);
    window.deskFocus?.setOpacity(pct / 100, true);
  });

  $('firstTip').addEventListener('click', () => {
    clearTimeout(tipTimeout);
    $('firstTip').classList.add('hidden');
    window.deskFocus?.dismissTip();
  });

  // Ctrl + Wheel zoom shortcut
  window.addEventListener('wheel', (e) => {
    if (e.ctrlKey) {
      e.preventDefault();
      window.deskFocus?.stepScale(e.deltaY < 0 ? 0.05 : -0.05);
    }
  }, { passive: false });

  // Right-click menu
  window.addEventListener('contextmenu', (e) => {
    e.preventDefault();
    window.deskFocus?.openContextMenu();
  });

  // 8-Direction Edge/Corner Resizing (RAF-throttled, DIP cursor tracked in main process)
  let activeResizeEdge = '';
  let resizeRaf = 0;
  document.querySelectorAll('.rz').forEach((el) => {
    el.addEventListener('mouseenter', () => $('card').classList.add('resizing-hover'));
    el.addEventListener('mouseleave', () => {
      if (!activeResizeEdge) $('card').classList.remove('resizing-hover');
    });
    el.addEventListener('pointerdown', (e) => {
      if (e.button !== 0) return;
      activeResizeEdge = el.dataset.edge;
      el.setPointerCapture(e.pointerId);
      window.deskFocus?.resizeStart(activeResizeEdge);
      e.stopPropagation();
    });
    el.addEventListener('pointermove', () => {
      if (!activeResizeEdge || resizeRaf) return;
      resizeRaf = requestAnimationFrame(() => {
        resizeRaf = 0;
        if (activeResizeEdge) window.deskFocus?.resizeMove();
      });
    });
    el.addEventListener('pointerup', (e) => {
      if (!activeResizeEdge) return;
      activeResizeEdge = '';
      if (resizeRaf) {
        cancelAnimationFrame(resizeRaf);
        resizeRaf = 0;
      }
      $('card').classList.remove('resizing-hover');
      try { el.releasePointerCapture(e.pointerId); } catch {}
      window.deskFocus?.resizeEnd();
    });
  });

  // Smooth Window Dragging (card background + collapsed pill click-to-expand)
  let dragging = false;
  let dragMoved = false;
  let dragStartX = 0;
  let dragStartY = 0;
  let dragRaf = 0;

  window.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || activeResizeEdge) return;
    if (e.target.closest('button, input, .rz, .first-tip')) return;
    dragging = true;
    dragMoved = false;
    dragStartX = e.screenX;
    dragStartY = e.screenY;
    window.deskFocus?.dragStart();
  });

  window.addEventListener('pointermove', (e) => {
    if (!dragging) return;
    if (!dragMoved && Math.hypot(e.screenX - dragStartX, e.screenY - dragStartY) > 5) {
      dragMoved = true;
    }
    if (dragMoved && !dragRaf) {
      dragRaf = requestAnimationFrame(() => {
        dragRaf = 0;
        if (dragging && dragMoved) window.deskFocus?.dragMove();
      });
    }
  });

  window.addEventListener('pointerup', () => {
    if (!dragging) return;
    const wasDrag = dragMoved;
    dragging = false;
    dragMoved = false;
    if (dragRaf) {
      cancelAnimationFrame(dragRaf);
      dragRaf = 0;
    }
    window.deskFocus?.dragEnd();
    if (!wasDrag && currentState?.collapsed) {
      requestModeSwitch(false);
    }
  });

  // Bootstrap IPC state (also exposes preview hook for automated visual verification)
  window.__applyPreviewState = (mockState, opts = {}) => {
    settingsOpen = Boolean(opts.settingsOpen);
    drawerOpen = Boolean(opts.drawerOpen);
    if (opts.drawerMode) drawerMode = opts.drawerMode;
    $('tuneBar').classList.toggle('hidden', !settingsOpen);
    $('btnTune').classList.toggle('active', settingsOpen);
    $('drawer').classList.toggle('hidden', !drawerOpen);
    applyStaticStrings(mockState.t || DEFAULT_STRINGS);
    render(mockState);
    if (drawerOpen) renderChart(false);
  };

  applyStaticStrings(DEFAULT_STRINGS);

  if (window.deskFocus) {
    window.deskFocus.onState(render);
    window.deskFocus.onScale?.((scale) => {
      if (currentState) currentState.scale = scale;
      document.documentElement.style.setProperty('--s', String(scale || 1));
    });
    window.deskFocus.getState().then(render);
  }
})();
