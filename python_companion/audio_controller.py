from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

import psutil
import pythoncom
import win32gui
import win32process
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
from pycaw.constants import DEVICE_STATE
from pycaw.api.endpointvolume import IAudioEndpointVolume as IAudioEndpointVolumeType
from pycaw.pycaw import EDataFlow, ERole


@dataclass
class SliderState:
    last_value: int = -1
    last_apply_time: float = 0.0


class AudioController:
    def __init__(self, config: dict[str, Any]) -> None:
        self.logger = logging.getLogger(self.__class__.__name__)
        self.config = config
        self.slider_map: list[dict[str, Any]] = config.get("slider_mappings", [])
        self.state = {idx: SliderState() for idx in range(4)}

    def apply_slider(self, slider_index: int, raw_value: int) -> None:
        if slider_index >= len(self.slider_map):
            return

        mapping = self.slider_map[slider_index]
        min_delta = int(mapping.get("min_delta", 8))
        rate_limit_ms = int(mapping.get("rate_limit_ms", 40))
        now = time.time()

        slider_state = self.state[slider_index]
        if slider_state.last_value >= 0 and abs(raw_value - slider_state.last_value) < min_delta:
            return
        if (now - slider_state.last_apply_time) * 1000 < rate_limit_ms:
            return

        volume = max(0.0, min(1.0, raw_value / 4095.0))
        if mapping.get("invert", False):
            volume = 1.0 - volume

        target = str(mapping.get("target", "master"))
        try:
            if target == "master":
                self._set_master_volume(volume)
            elif target == "foreground_app":
                process_name = self._get_foreground_process_name()
                if process_name:
                    self._set_process_volume(process_name, volume)
            elif target == "process":
                process_name = mapping.get("process_name")
                if process_name:
                    self._set_process_volume(str(process_name), volume)
            else:
                self.logger.warning("Unknown slider target: %s", target)
        except Exception as exc:
            self.logger.warning("Audio apply failed for slider %d: %s", slider_index, exc)

        slider_state.last_value = raw_value
        slider_state.last_apply_time = now

    def toggle_microphone_mute(self, device_name: str | None = None) -> None:
        try:
            endpoint = self._get_capture_endpoint(device_name)
            current = bool(endpoint.GetMute())
            endpoint.SetMute(not current, None)
            self.logger.info("Microphone mute toggled to: %s", not current)
        except Exception as exc:
            self.logger.warning("Mic toggle failed: %s", exc)

    def _set_master_volume(self, volume: float) -> None:
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        endpoint = interface.QueryInterface(IAudioEndpointVolume)
        endpoint.SetMasterVolumeLevelScalar(volume, None)

    def _set_process_volume(self, process_name: str, volume: float) -> None:
        target = process_name.lower()
        sessions = AudioUtilities.GetAllSessions()
        matched = 0
        for session in sessions:
            if not session.Process:
                continue
            if session.Process.name().lower() == target:
                session.SimpleAudioVolume.SetMasterVolume(volume, None)
                matched += 1
        if matched == 0:
            self.logger.debug("No audio session for process %s", process_name)

    def _get_foreground_process_name(self) -> str | None:
        try:
            hwnd = win32gui.GetForegroundWindow()
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            return psutil.Process(pid).name()
        except Exception:
            return None

    def _get_capture_endpoint(self, preferred_name: str | None = None):
        pythoncom.CoInitialize()
        enumerator = AudioUtilities.GetDeviceEnumerator()
        device = enumerator.GetDefaultAudioEndpoint(EDataFlow.eCapture.value, ERole.eCommunications.value)

        if preferred_name:
            collection = enumerator.EnumAudioEndpoints(EDataFlow.eCapture.value, DEVICE_STATE.ACTIVE.value)
            for i in range(collection.GetCount()):
                d = collection.Item(i)
                if preferred_name.lower() in d.FriendlyName.lower():
                    device = d
                    break

        interface = device.Activate(IAudioEndpointVolumeType._iid_, CLSCTX_ALL, None)
        return interface.QueryInterface(IAudioEndpointVolumeType)
