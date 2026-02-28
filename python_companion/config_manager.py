from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import yaml


class ConfigManager:
    """Loads and validates JSON/YAML configuration for the companion app."""

    def __init__(self, config_path: str | Path) -> None:
        self.config_path = Path(config_path)
        self._config: dict[str, Any] = {}

    @property
    def config(self) -> dict[str, Any]:
        return self._config

    def load(self) -> dict[str, Any]:
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")

        suffix = self.config_path.suffix.lower()
        with self.config_path.open("r", encoding="utf-8") as f:
            if suffix == ".json":
                self._config = json.load(f)
            elif suffix in {".yaml", ".yml"}:
                self._config = yaml.safe_load(f) or {}
            else:
                raise ValueError("Unsupported config format; use .json/.yaml/.yml")

        self._validate_minimum_structure()
        return self._config

    def _validate_minimum_structure(self) -> None:
        required = ["serial", "audio", "buttons"]
        missing = [k for k in required if k not in self._config]
        if missing:
            raise ValueError(f"Missing required config sections: {', '.join(missing)}")

    def setup_logging(self) -> None:
        logging_cfg = self._config.get("logging", {})
        level_name = str(logging_cfg.get("level", "INFO")).upper()
        level = getattr(logging, level_name, logging.INFO)

        handlers: list[logging.Handler] = [logging.StreamHandler()]
        file_path = logging_cfg.get("file")
        if file_path:
            handlers.append(logging.FileHandler(file_path, encoding="utf-8"))

        logging.basicConfig(
            level=level,
            format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            handlers=handlers,
            force=True,
        )
