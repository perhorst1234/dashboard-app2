from __future__ import annotations

import logging
import signal
import threading
import time
from typing import Any

from audio_controller import AudioController
from button_manager import ButtonManager
from config_manager import ConfigManager
from mqtt_manager import MQTTManager
from obs_manager import OBSManager
from serial_manager import DashboardFrame, SerialManager
from tray_icon import StatusTray


class MainController:
    def __init__(self, config_path: str) -> None:
        self.config_manager = ConfigManager(config_path)
        self.config = self.config_manager.load()
        self.config_manager.setup_logging()

        self.logger = logging.getLogger(self.__class__.__name__)

        self.audio = AudioController(self.config["audio"])
        self.mqtt = MQTTManager(self.config.get("mqtt", {}))
        self.obs = OBSManager(self.config.get("obs", {}))
        self.buttons = ButtonManager(self.config["buttons"], self.audio, self.mqtt, self.obs)
        self.serial = SerialManager(self.config["serial"], self._on_frame)

        self._stop_event = threading.Event()
        self.tray = StatusTray(self._connection_status) if self.config.get("tray", {}).get("enabled", False) else None

    def run(self) -> None:
        self.logger.info("Starting ESP32 dashboard companion")
        self.mqtt.connect()
        self.obs.start()
        self.serial.start()
        if self.tray:
            self.tray.start()

        self._install_signal_handlers()

        try:
            while not self._stop_event.is_set():
                time.sleep(0.2)
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        self.logger.info("Shutting down")
        if self.tray:
            self.tray.stop()
        self.serial.stop()
        self.obs.stop()
        self.mqtt.disconnect()

    def stop(self) -> None:
        self._stop_event.set()

    def _on_frame(self, frame: DashboardFrame) -> None:
        for idx, raw in enumerate(frame.sliders):
            self.audio.apply_slider(idx, raw)
        self.buttons.handle_states(frame.buttons)

    def _connection_status(self) -> dict[str, bool]:
        return {
            "serial": self.serial.connected,
            "mqtt": self.mqtt.connected,
            "obs": self.obs.connected if self.config.get("obs", {}).get("enabled", False) else True,
        }

    def _install_signal_handlers(self) -> None:
        def _handler(sig, frame):
            self.stop()

        signal.signal(signal.SIGINT, _handler)
        signal.signal(signal.SIGTERM, _handler)
