from __future__ import annotations

import logging
import shlex
import socket
import subprocess
import time
from typing import Any


class ButtonManager:
    def __init__(self, config: dict[str, Any], audio, mqtt, obs) -> None:
        self.logger = logging.getLogger(self.__class__.__name__)
        self.config = config
        self.audio = audio
        self.mqtt = mqtt
        self.obs = obs

        self.button_mappings: dict[int, dict[str, Any]] = {
            int(item["index"]): item for item in config.get("mappings", [])
        }
        self._last_states = {idx: 10000 for idx in range(16)}
        self._last_trigger_ts: dict[int, float] = {}

    def handle_states(self, states: list[int]) -> None:
        for i, value in enumerate(states):
            prev = self._last_states.get(i, 10000)
            if value == prev:
                continue

            self._last_states[i] = value
            mapping = self.button_mappings.get(i)
            if not mapping:
                continue

            trigger_on = int(mapping.get("trigger_on", 10001))
            if value != trigger_on:
                continue

            debounce_ms = int(mapping.get("debounce_ms", 150))
            now = time.time()
            if (now - self._last_trigger_ts.get(i, 0)) * 1000 < debounce_ms:
                continue

            self._last_trigger_ts[i] = now
            self._execute_action(i, mapping)

    def _execute_action(self, button_index: int, mapping: dict[str, Any]) -> None:
        action = str(mapping.get("action", "")).strip().lower()
        params = mapping.get("params", {})

        try:
            if action == "mic_toggle":
                self.audio.toggle_microphone_mute(params.get("device_name"))
            elif action == "audio_output_switch":
                self._run_command(params.get("command"), shell=True)
            elif action == "spatial_audio_toggle":
                self._run_command(params.get("command"), shell=True)
            elif action == "obs_hotkey":
                self.obs.trigger_hotkey(str(params.get("hotkey_name", "")))
            elif action == "mqtt_publish":
                self.mqtt.publish(
                    topic=str(params.get("topic", "")),
                    payload=str(params.get("payload", "1")),
                    retain=bool(params.get("retain", False)),
                    qos=int(params.get("qos", 0)),
                )
            elif action == "custom_command":
                self._run_command(params.get("command"), shell=bool(params.get("shell", False)))
            elif action == "wake_on_lan":
                self._wake_on_lan(str(params.get("mac", "")), int(params.get("port", 9)))
            else:
                self.logger.warning("Unsupported button action: %s", action)
        except Exception as exc:
            self.logger.warning("Button %d action failed (%s): %s", button_index + 1, action, exc)

    def _run_command(self, command: str | list[str] | None, shell: bool = False) -> None:
        if not command:
            return
        if isinstance(command, str):
            args = command if shell else shlex.split(command)
        else:
            args = command

        subprocess.Popen(args, shell=shell)

    def _wake_on_lan(self, mac: str, port: int = 9) -> None:
        clean_mac = mac.replace(":", "").replace("-", "")
        if len(clean_mac) != 12:
            raise ValueError(f"Invalid MAC: {mac}")

        packet = bytes.fromhex("FF" * 6 + clean_mac * 16)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.sendto(packet, ("255.255.255.255", port))
