from __future__ import annotations

import argparse

from main_controller import MainController


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ESP32 Dashboard PC Companion")
    parser.add_argument("-c", "--config", default="config.yaml", help="Path to config file (yaml/json)")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    app = MainController(args.config)
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
