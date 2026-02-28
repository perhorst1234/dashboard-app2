from __future__ import annotations

import logging
import threading
import time
from typing import Callable


class StatusTray:
    """Optional tray icon support. If pystray/Pillow is missing, it degrades gracefully."""

    def __init__(self, status_provider: Callable[[], dict[str, bool]]) -> None:
        self.logger = logging.getLogger(self.__class__.__name__)
        self.status_provider = status_provider
        self._enabled = False
        self._icon = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

        try:
            import pystray  # type: ignore
            from PIL import Image, ImageDraw

            self.pystray = pystray
            self.Image = Image
            self.ImageDraw = ImageDraw
            self._enabled = True
        except Exception:
            self.logger.info("System tray disabled (pystray/Pillow unavailable)")

    def start(self) -> None:
        if not self._enabled:
            return

        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._icon:
            self._icon.stop()

    def _run(self) -> None:
        image = self._build_image((120, 120, 120))
        self._icon = self.pystray.Icon("ESP32 Dashboard", image, "ESP32 Dashboard Companion")

        update_thread = threading.Thread(target=self._refresh_loop, daemon=True)
        update_thread.start()
        self._icon.run()

    def _refresh_loop(self) -> None:
        while not self._stop.is_set():
            status = self.status_provider()
            healthy = all(status.values()) if status else False
            color = (0, 170, 0) if healthy else (180, 120, 0)

            if self._icon:
                self._icon.icon = self._build_image(color)
                self._icon.title = (
                    f"Serial: {'OK' if status.get('serial') else 'DOWN'} | "
                    f"MQTT: {'OK' if status.get('mqtt') else 'DOWN'} | "
                    f"OBS: {'OK' if status.get('obs') else 'DOWN'}"
                )
            time.sleep(2)

    def _build_image(self, color: tuple[int, int, int]):
        image = self.Image.new("RGB", (64, 64), (30, 30, 30))
        draw = self.ImageDraw.Draw(image)
        draw.ellipse((8, 8, 56, 56), fill=color)
        return image
