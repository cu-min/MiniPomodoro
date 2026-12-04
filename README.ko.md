<h1 align="center">MiniPomodoro</h1>

<p align="center">
  <b>미니멀 크로스플랫폼 데스크톱 작업 시간 트래커 & 무음 휴식 위젯.</b><br/>
  활동 중 자동 집중 시간 기록 · 원클릭 무음 휴식 · Node.js 기반 Windows / macOS / Linux 지원.
</p>

<p align="center">
  <a href="./README.md">English</a> ·
  <a href="./README.zh-CN.md">简体中文</a> ·
  <a href="./README.ja.md">日本語</a> ·
  <b>한국어</b> ·
  <a href="./README.es.md">Español</a> ·
  <a href="./README.fr.md">Français</a>
</p>

<p align="center">
  <img src="./assets/preview.png" alt="MiniPomodoro 미리보기" width="840" />
</p>

## 주요 기능

- **자동 작업 시간 측정** — 컴퓨터 사용 중 집중 시간을 자동 누적합니다. 기본 `5m` 동안 입력이 없으면 자동 일시정지(설정 가능)되며, 복귀 시 이어서 기록합니다.
- **무음 휴식 타이머** — 소리나 방해 없이 원클릭으로 `10m` 휴식을 시작하고, 종료 시 자동으로 작업 측정으로 돌아갑니다.
- **시간대별 & 주간 통계** — **오늘**을 클릭하면 현재 시각과 집중 구간에 따라 실시간으로 변하는 시간대별 타임라인, **주간**을 클릭하면 월~일 막대 차트를 확인할 수 있습니다.
- **플로팅 글래스 위젯** — 항상 위 반투명 카드(투명도 `45%–100%` 조절), 미니 캡슐 축소, 네 변/모서리 드래그 크기 조절, 시스템 언어 자동 감지 지원.
- **로컬 전용 프라이버시** — 계정이나 외부 전송 없이 로컬 JSON 저장. 트레이 메뉴는 **로그인 시 시작**과 **종료**만 간결하게 제공합니다.

## 빠른 시작

[Node.js 18+](https://nodejs.org/)가 필요합니다.

```bash
git clone https://github.com/cu-min/MiniPomodoro.git
cd MiniPomodoro
npm install
npm start
```

원클릭 실행:
- **Windows**: `start.bat` 더블클릭 (최초 실행 시 자동 설치)
- **macOS / Linux**: `./start.sh` 실행
- **전역 CLI**: `npm i -g .` 설치 후 어디서나 `minipomodoro` 실행

## 테스트

```bash
npm test
```

## License

[MIT](./LICENSE)
