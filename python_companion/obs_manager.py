from __future__ import annotations

import logging
import threading
import time
from typing import Any

from obswebsocket import obsws, requests


class OBSManager:
    def __init__(self, config: dict[str, Any]) -> None:
        self.logger = logging.getLogger(self.__class__.__name__)
        self.config = config
        self._ws: obsws | None = None
        self.connected = False

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if not self.config.get("enabled", False):
            self.logger.info("OBS integration disabled")
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._reconnect_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)
        self._disconnect()

    def trigger_hotkey(self, hotkey_name: str) -> None:
        if not self._ws or not self.connected:
            self.logger.warning("OBS unavailable; hotkey skipped: %s", hotkey_name)
            return

        try:
            self._ws.call(requests.TriggerHotkeyByName(hotkeyName=hotkey_name))
            self.logger.info("OBS hotkey triggered: %s", hotkey_name)
        except Exception as exc:
            self.logger.warning("OBS hotkey failed (%s): %s", hotkey_name, exc)
            self.connected = False
            self._disconnect()

    def _reconnect_loop(self) -> None:
        retry = float(self.config.get("reconnect_interval_seconds", 5))
        while not self._stop_event.is_set():
            if not self.connected:
                try:
                    self._connect()
                except Exception as exc:
                    self.logger.warning("OBS reconnect failed: %s", exc)
            time.sleep(retry)

    def _connect(self) -> None:
        host = self.config.get("host", "127.0.0.1")
        port = int(self.config.get("port", 4455))
        password = self.config.get("password", "")

        self._ws = obsws(host, port, password)
        self._ws.connect()
        self.connected = True
        self.logger.info("Connected to OBS websocket at %s:%s", host, port)

    def _disconnect(self) -> None:
        if self._ws:
            try:
                self._ws.disconnect()
            except Exception:
                pass
        self._ws = None
        self.connected = False
