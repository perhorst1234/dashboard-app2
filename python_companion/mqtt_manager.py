from __future__ import annotations

import logging
from typing import Any

import paho.mqtt.client as mqtt


class MQTTManager:
    def __init__(self, config: dict[str, Any]) -> None:
        self.logger = logging.getLogger(self.__class__.__name__)
        self.config = config
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.connected = False

        username = config.get("username")
        password = config.get("password")
        if username:
            self.client.username_pw_set(username, password)

        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect

        if config.get("tls", {}).get("enabled", False):
            self.client.tls_set()

    def connect(self) -> None:
        host = self.config.get("host")
        port = int(self.config.get("port", 1883))
        keepalive = int(self.config.get("keepalive", 30))
        if not host:
            self.logger.info("MQTT disabled (host missing)")
            return
        try:
            self.client.reconnect_delay_set(min_delay=1, max_delay=30)
            self.client.connect_async(host, port, keepalive)
            self.client.loop_start()
        except Exception as exc:
            self.logger.warning("MQTT connect failed: %s", exc)

    def disconnect(self) -> None:
        try:
            self.client.loop_stop()
            self.client.disconnect()
        except Exception:
            pass
        self.connected = False

    def publish(self, topic: str, payload: str, retain: bool = False, qos: int = 0) -> None:
        try:
            result = self.client.publish(topic, payload, qos=qos, retain=retain)
            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                self.logger.warning("MQTT publish error (%s) for topic %s", result.rc, topic)
        except Exception as exc:
            self.logger.warning("MQTT publish failed: %s", exc)

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        self.connected = reason_code == 0
        if self.connected:
            self.logger.info("MQTT connected")
        else:
            self.logger.warning("MQTT connect refused: %s", reason_code)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.connected = False
        self.logger.warning("MQTT disconnected: %s", reason_code)
