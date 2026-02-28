# ESP32 Dashboard Companion (Python 3.11, Windows 11)

Production-oriented Windows service/app that reads USB serial frames from ESP32 and maps sliders/buttons to Windows audio, OBS, MQTT, and automation actions.

## Features

- Serial auto-detect with optional COM override.
- Continuous threaded serial parsing with auto-reconnect on USB disconnect.
- 4 slider mappings (`0..4095`) to:
  - Master volume
  - Foreground app volume
  - Fixed process volume (e.g. `Discord.exe`)
- 16 button mappings (`10000/10001`) with state-change debounce.
- Actions:
  - `mic_toggle`
  - `audio_output_switch`
  - `spatial_audio_toggle`
  - `obs_hotkey`
  - `mqtt_publish`
  - `custom_command`
  - `wake_on_lan`
- OBS reconnect loop (non-fatal when OBS is offline).
- MQTT reconnect via paho async loop.
- Optional system tray status icon (Serial/MQTT/OBS).
- Config-first architecture (YAML/JSON) with no critical hardcoded behavior.

## ESP32 Serial Protocol

Each line must be:

`S1|S2|S3|S4|B1|B2|...|B16`

- `S1..S4`: integers `0..4095`
- `B1..B16`: `10000` (OFF), `10001` (ON)

Invalid lines are dropped safely and do not crash the app.

## Project Structure

- `main.py` - startup entrypoint
- `main_controller.py` - lifecycle orchestration
- `config_manager.py` - config load + logging setup
- `serial_manager.py` - serial read thread + reconnect + parser
- `audio_controller.py` - pycaw + foreground-process audio control
- `mqtt_manager.py` - MQTT connection/publish/reconnect
- `obs_manager.py` - OBS websocket reconnect/hotkeys
- `button_manager.py` - debounce + action dispatch
- `tray_icon.py` - optional tray indicator

## Installation (Windows 11)

1. Install Python 3.11 (x64).
2. Open PowerShell in this folder.
3. Create and activate a virtual environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

4. Install dependencies:

```powershell
pip install --upgrade pip
pip install -r requirements.txt
```

5. Copy and edit config:

```powershell
copy .\config.example.yaml .\config.yaml
notepad .\config.yaml
```

6. Start app:

```powershell
python .\main.py --config .\config.yaml
```

## Notes on specific actions

- `audio_output_switch` and `spatial_audio_toggle` are command-driven by config.
  - Use your own PowerShell script or external utility command in `params.command`.
- `custom_command` supports string command or list command from config.
- `wake_on_lan` sends broadcast magic packets.

## Stability behavior

The app is designed to keep running when:

- serial is unplugged/replugged,
- MQTT broker is down/restarts,
- OBS websocket is offline,
- mapped target process does not exist.

All these conditions are logged but not fatal.
