# MiniPomodoro

一款极简、静默、挂在 Windows 桌面角落的 **工作时长自动记录器 + 极简番茄休息钟**（Python + PySide6）。

无需每次手动点「开始」：只要操作电脑就自动累计工作时长，长时间无操作自动暂停并扣除发呆空档；需要喘口气时一键进入 10 分钟静默休息倒计时。

![MiniPomodoro Preview](assets/preview.png)

## 核心功能

- **自动统计工作时长**：基于 Windows 原生 `GetLastInputInfo` 检测全局键鼠活动，默认 **5 分钟无操作自动暂停**，回来操作自动恢复。
- **今日时段 & 本周统计**：
  - 点击 **「今日」**：下拉展开今日按小时专注柱状图（默认 `8:00–18:00`，自动兼容更早/更晚时段），悬停查看每小时分钟数。
  - 点击 **「本周」**：下拉展开周一至周日 7 天专注统计。
- **极简番茄休息钟**：一键 **「休息 10m」** 进入翠绿静默倒计时，无吵闹提示音，到点自动恢复工作检测。
- **高颜值桌面悬浮体验**：
  - 支持在 **深色磨砂卡片** 与 **扁平悬浮小标签** 之间一键切换，默认停靠右下角并记住位置。
  - 直接拖拽卡片 **四边 / 四角** 自由缩放大小，右上角设置可调「离开 (无操作暂停)」「休息」时长与玻璃透明度。
  - 系统托盘右键仅保留 **开机自启** 与 **退出**，安静不打扰。

## 极简部署与运行

环境要求：Windows 10 / 11 + Python 3.10+

```bash
git clone https://github.com/cu-min/MiniPomodoro.git
cd MiniPomodoro
pip install -r requirements.txt
pythonw app.pyw
```

或者直接双击目录中的 **`启动桌面时钟.bat`** 运行（无黑框后台常驻）。

## 运行测试

```bash
python -m unittest test_tracker.py -v
```

## License

[MIT](LICENSE)
