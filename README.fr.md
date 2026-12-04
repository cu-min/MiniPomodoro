<h1 align="center">MiniPomodoro</h1>

<p align="center">
  <b>Widget minimaliste de suivi du temps de travail et de pauses silencieuses.</b><br/>
  Suivi automatique d'activité · Pause silencieuse en un clic · Windows, macOS et Linux via Node.js.
</p>

<p align="center">
  <a href="./README.md">English</a> ·
  <a href="./README.zh-CN.md">简体中文</a> ·
  <a href="./README.ja.md">日本語</a> ·
  <a href="./README.ko.md">한국어</a> ·
  <a href="./README.es.md">Español</a> ·
  <b>Français</b>
</p>

<p align="center">
  <img src="./assets/preview.png" alt="Aperçu de MiniPomodoro" width="840" />
</p>

## Fonctionnalités

- **Suivi automatique du travail** — Comptabilise votre temps actif en continu ; se met en pause après `5m` d'inactivité (configurable) et reprend automatiquement à votre retour.
- **Pause silencieuse** — Minuteur de pause `10m` en un clic, sans son ni notification intrusive, avec reprise automatique.
- **Vues horaire et hebdomadaire** — Cliquez sur **Jour** pour une chronologie horaire dynamique (adaptée à l'heure actuelle et à votre activité) ou sur **Sem.** pour le graphique sur 7 jours.
- **Widget flottant en verre fumé** — Toujours au premier plan avec opacité réglable (`45%–100%`), mode pilule compacte, redimensionnement par tous les bords et langue adaptée automatiquement au système.
- **100 % local et privé** — Stockage JSON hors ligne, sans compte ni télémétrie. Menu système épuré : **Lancer au démarrage** et **Quitter**.

## Démarrage rapide

Nécessite [Node.js 18+](https://nodejs.org/).

```bash
git clone https://github.com/cu-min/MiniPomodoro.git
cd MiniPomodoro
npm install
npm start
```

Ou lancement direct :
- **Windows** : Double-cliquez sur `start.bat` (installation automatique au premier lancement)
- **macOS / Linux** : Lancez `./start.sh`
- **CLI globale** : `npm i -g .` puis lancez `minipomodoro`

## Tests

```bash
npm test
```

## License

[MIT](./LICENSE)
