<h1 align="center">MiniPomodoro</h1>

<p align="center">
  <b>Minimalist cross-platform desktop focus tracker & silent break widget.</b><br/>
  Auto-tracks real active work time · One-click silent break · Runs on Windows, macOS & Linux via Node.js.
</p>

<p align="center">
  <b>English</b> ·
  <a href="./README.zh-CN.md">简体中文</a> ·
  <a href="./README.ja.md">日本語</a> ·
  <a href="./README.ko.md">한국어</a> ·
  <a href="./README.es.md">Español</a> ·
  <a href="./README.fr.md">Français</a>
</p>

<p align="center">
  <img src="./assets/preview.png" alt="MiniPomodoro preview" width="840" />
</p>

## Features

- **Automatic Work Tracking** — Counts active work time while you use your computer; pauses automatically after `5m` of inactivity (configurable) and resumes when you return.
- **Silent Break Timer** — One-click `10m` break countdown with zero sounds or pop-ups, returning seamlessly to tracking when done.
- **Hourly & Weekly Visuals** — Click **Today** for a live rolling hourly focus timeline (adapts to the current time of day & active hours) or **Week** for a 7-day Mon–Sun bar chart.
- **Floating Glass Widget** — Always-on-top translucent dark glass with adjustable opacity (`45%–100%`), collapses into a flat capsule pill, resizes from any edge or corner, and adapts to your OS language (`EN / 中文 / 日本語 / 한국어 / ES / FR`).
- **Local & Private** — 100% offline JSON storage, zero accounts, zero telemetry. Right-click the tray icon for **Launch at login** or **Quit**.

## Quick Start

Requires [Node.js 18+](https://nodejs.org/).

```bash
git clone https://github.com/cu-min/MiniPomodoro.git
cd MiniPomodoro
npm install
npm start
```

Or launch directly:
- **Windows**: Double-click `start.bat` (auto-installs on first run)
- **macOS / Linux**: Run `./start.sh`
- **Global CLI**: `npm i -g .` then run `minipomodoro` anywhere

## Verification

```bash
npm test
```

## License

[MIT](./LICENSE)
