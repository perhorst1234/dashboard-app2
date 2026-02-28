from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import serial
from serial.tools import list_ports


@dataclass
class DashboardFrame:
    sliders: list[int]
    buttons: list[int]


class SerialManager:
    def __init__(self, config: dict, frame_callback: Callable[[DashboardFrame], None]) -> None:
        self.logger = logging.getLogger(self.__class__.__name__)
        self.config = config
        self.frame_callback = frame_callback

        self._serial: serial.Serial | None = None
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self.connected = False

    def start(self) -> None:
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)
        self._close_port()

    def _worker_loop(self) -> None:
        reconnect_seconds = float(self.config.get("reconnect_interval_seconds", 2.0))
        while not self._stop_event.is_set():
            if not self._serial:
                try:
                    port_name = self._resolve_port()
                    self._serial = serial.Serial(
                        port=port_name,
                        baudrate=int(self.config.get("baudrate", 115200)),
                        timeout=float(self.config.get("read_timeout_seconds", 0.25)),
                    )
                    self.connected = True
                    self.logger.info("Connected to serial port %s", port_name)
                except Exception as exc:
                    self.connected = False
                    self.logger.warning("Serial connection failed: %s", exc)
                    time.sleep(reconnect_seconds)
                    continue

            try:
                line = self._serial.readline().decode("utf-8", errors="ignore").strip()
                if not line:
                    continue
                frame = self._parse_line(line)
                if frame:
                    self.frame_callback(frame)
            except (serial.SerialException, OSError) as exc:
                self.logger.warning("Serial disconnected: %s", exc)
                self.connected = False
                self._close_port()
                time.sleep(reconnect_seconds)
            except Exception:
                self.logger.exception("Unexpected serial loop error")

    def _resolve_port(self) -> str:
        override_port = self.config.get("port")
        if override_port:
            return str(override_port)

        vid = self.config.get("preferred_vid")
        pid = self.config.get("preferred_pid")

        for port in list_ports.comports():
            if vid is not None and pid is not None:
                if port.vid == int(vid) and port.pid == int(pid):
                    return port.device
            else:
                return port.device

        raise RuntimeError("No serial COM port found")

    def _parse_line(self, line: str) -> DashboardFrame | None:
        parts = line.split("|")
        if len(parts) != 20:
            self.logger.debug("Dropped malformed frame (%d tokens): %s", len(parts), line)
            return None

        try:
            values = [int(x) for x in parts]
        except ValueError:
            self.logger.debug("Dropped non-numeric frame: %s", line)
            return None

        sliders = values[:4]
        buttons = values[4:]

        if any(not 0 <= v <= 4095 for v in sliders):
            self.logger.debug("Dropped invalid slider values: %s", sliders)
            return None

        valid_buttons = {10000, 10001}
        if any(v not in valid_buttons for v in buttons):
            self.logger.debug("Dropped invalid button values: %s", buttons)
            return None

        return DashboardFrame(sliders=sliders, buttons=buttons)

    def _close_port(self) -> None:
        if self._serial:
            try:
                self._serial.close()
            except Exception:
                pass
        self._serial = None
