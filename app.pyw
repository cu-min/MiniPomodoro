from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from tracker import FocusTracker
from ui import DeskFocusWindow


SERVER_NAME = "MiniPomodoroDeskSingleInstanceV1"


def notify_existing_instance() -> bool:
    socket = QLocalSocket()
    socket.connectToServer(SERVER_NAME)
    if socket.waitForConnected(250):
        socket.write(b"WAKE")
        socket.flush()
        socket.waitForBytesWritten(250)
        socket.close()
        return True
    return False


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    if notify_existing_instance():
        return 0

    QLocalServer.removeServer(SERVER_NAME)
    server = QLocalServer(app)
    server.listen(SERVER_NAME)

    tracker = FocusTracker()
    window = DeskFocusWindow(tracker, Path(__file__).resolve())
    window.show()

    def on_new_connection() -> None:
        conn = server.nextPendingConnection()
        if conn is not None:
            conn.waitForReadyRead(100)
            conn.close()
        window.wake_up()

    server.newConnection.connect(on_new_connection)
    exit_code = app.exec()
    tracker.save()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
