<h1 align="center">MiniPomodoro</h1>

<p align="center">
  <b>Rastreador minimalista de tiempo de trabajo y temporizador de pausas silenciosas para escritorio.</b><br/>
  Registro automático de actividad · Pausa silenciosa en un clic · Windows, macOS y Linux con Node.js.
</p>

<p align="center">
  <a href="./README.md">English</a> ·
  <a href="./README.zh-CN.md">简体中文</a> ·
  <a href="./README.ja.md">日本語</a> ·
  <a href="./README.ko.md">한국어</a> ·
  <b>Español</b> ·
  <a href="./README.fr.md">Français</a>
</p>

<p align="center">
  <img src="./assets/preview.png" alt="Vista previa de MiniPomodoro" width="840" />
</p>

## Características

- **Registro automático** — Cuenta tu tiempo activo mientras usas el equipo; se pausa tras `5m` de inactividad (configurable) y se reanuda al volver.
- **Pausa silenciosa** — Cuenta regresiva de `10m` en un clic, sin sonidos ni ventanas emergentes, volviendo al trabajo automáticamente.
- **Estadísticas por hora y semana** — Haz clic en **Hoy** para ver una línea temporal dinámica por horas (adaptada a la hora actual y tus horas activas) o en **Sem.** para el gráfico de lunes a domingo.
- **Widget flotante translúcido** — Siempre visible con opacidad ajustable (`45%–100%`), modo cápsula compacta, redimensionado desde cualquier borde o esquina e idioma automático según el sistema.
- **100% local y privado** — Guardado local en JSON, sin cuentas ni telemetría. Menú de bandeja con solo **Iniciar con el sistema** y **Salir**.

## Inicio rápido

Requiere [Node.js 18+](https://nodejs.org/).

```bash
git clone https://github.com/cu-min/MiniPomodoro.git
cd MiniPomodoro
npm install
npm start
```

O inicia en un clic:
- **Windows**: Doble clic en `start.bat` (instala dependencias automáticamente la primera vez)
- **macOS / Linux**: Ejecuta `./start.sh`
- **CLI global**: `npm i -g .` y ejecuta `minipomodoro` desde cualquier lugar

## Pruebas

```bash
npm test
```

## License

[MIT](./LICENSE)
