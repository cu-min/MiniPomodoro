<h1 align="center">MiniPomodoro</h1>

<p align="center">
  <b>极简跨平台桌面工作时长统计与静默休息挂件。</b><br/>
  有操作自动累计专注时长 · 一键静默休息 · 基于 Node.js，支持 Windows / macOS / Linux。
</p>

<p align="center">
  <a href="./README.md">English</a> ·
  <b>简体中文</b> ·
  <a href="./README.ja.md">日本語</a> ·
  <a href="./README.ko.md">한국어</a> ·
  <a href="./README.es.md">Español</a> ·
  <a href="./README.fr.md">Français</a>
</p>

<p align="center">
  <img src="./assets/preview.png" alt="MiniPomodoro 预览" width="840" />
</p>

## 核心功能

- **自动统计工作时长** — 电脑有操作即自动计时，默认 `5m` 无键鼠操作自动暂停（可调），回来后无缝续计。
- **静默休息番茄钟** — 一键开启 `10m` 静默休息倒计时，无提示音不打扰，结束自动切回工作统计。
- **今日时段 & 本周统计** — 点击 **今日** 展开按小时专注时间表（默认 `8:00–18:00`，按实际活跃自动扩展），点击 **本周** 查看周一至周日柱状图。
- **悬浮透明挂件** — 置顶磨砂黑玻璃卡片，支持设置透明度（`45%–100%`）、缩成扁平小胶囊、拖拽四边/四角自由缩放，并自动跟随系统语言。
- **纯本地零打扰** — 数据本地存储，无需账号、无联网上报；系统托盘仅保留 **开机自启** 与 **退出**。

## 快速开始

需要 [Node.js 18+](https://nodejs.org/)。

```bash
git clone https://github.com/cu-min/MiniPomodoro.git
cd MiniPomodoro
npm install
npm start
```

也可以一键启动：
- **Windows**：双击 `start.bat`（首次自动安装依赖并启动）
- **macOS / Linux**：运行 `./start.sh`
- **全局命令**：执行 `npm i -g .` 后，随时运行 `minipomodoro`

## 运行测试

```bash
npm test
```

## License

[MIT](./LICENSE)
