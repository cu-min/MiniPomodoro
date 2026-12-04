<h1 align="center">MiniPomodoro</h1>

<p align="center">
  <b>ミニマルなクロスプラットフォーム作業時間トラッカー＆サイレント休憩ウィジェット。</b><br/>
  操作中に作業時間を自動計測 · ワンクリック無音休憩 · Node.js で Windows / macOS / Linux に対応。
</p>

<p align="center">
  <a href="./README.md">English</a> ·
  <a href="./README.zh-CN.md">简体中文</a> ·
  <b>日本語</b> ·
  <a href="./README.ko.md">한국어</a> ·
  <a href="./README.es.md">Español</a> ·
  <a href="./README.fr.md">Français</a>
</p>

<p align="center">
  <img src="./assets/preview.png" alt="MiniPomodoro プレビュー" width="840" />
</p>

## 主な機能

- **作業時間の自動トラッキング** — PC 操作中を自動で計測。デフォルト `5m` の無操作で自動一時停止（変更可能）し、操作再開で自動復帰します。
- **サイレント休憩タイマー** — 音や通知なしで `10m` の休憩カウントダウンを開始。終了後は自動で作業計測に戻ります。
- **時間別＆週間グラフ** — **今日** をクリックすると現在時刻と作業時間帯に合わせて動的に更新される時間別タイムライン、**今週** で月〜日の 7 日間グラフを表示します。
- **フローティングガラス UI** — 常に最前面の半透明カード（透明度 `45%–100%` 調整可）。ミニカプセルへ縮小、四辺・四隅のドラッグでリサイズでき、OS 言語に自動対応します。
- **完全ローカル＆シンプル** — アカウント不要・外部送信なし。トレイメニューには **ログイン時に起動** と **終了** のみを配置。

## クイックスタート

[Node.js 18+](https://nodejs.org/) が必要です。

```bash
git clone https://github.com/cu-min/MiniPomodoro.git
cd MiniPomodoro
npm install
npm start
```

ワンクリック起動にも対応：
- **Windows**：`start.bat` をダブルクリック（初回のみ自動で依存関係をインストール）
- **macOS / Linux**：`./start.sh` を実行
- **グローバル CLI**：`npm i -g .` 後、どこからでも `minipomodoro` で起動

## テスト実行

```bash
npm test
```

## License

[MIT](./LICENSE)
