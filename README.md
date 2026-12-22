# LaptopGuard

[Русская версия](README.ru.md)

Locks a Windows laptop when its owner is no longer in front of the webcam, and unlocks it when they return.

- **You walk away:** the screen turns off, a black overlay covers it, the physical keyboard and mouse are blocked, and newly inserted USB drives are disabled.
- **Someone else sits down:** it stays locked.
- **You come back:** it unlocks in about a second.
- **The camera misses you:** type your emergency phrase.

Recognition runs on the laptop (OpenCV YuNet + SFace). Frames are not saved or uploaded; only face embeddings are stored.

> **This is a convenience layer, not a security boundary.** A photo of the owner will likely unlock it. Keep a Windows password. See [SECURITY.md](SECURITY.md).

The interface is currently in Russian.

## Requirements

Windows 10/11 x64, a webcam, administrator rights. Building needs Python 3.12 in `PATH`.

## Build

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

This creates a virtual environment, downloads the two models from [OpenCV Zoo](https://github.com/opencv/opencv_zoo) (SHA-256 verified) and produces `dist\LaptopGuard-Setup.exe`. The exe is unsigned, so SmartScreen will warn on first run.

## RustDesk (optional)

If [RustDesk](https://github.com/rustdesk/rustdesk) is installed, LaptopGuard can set its permanent password, point it at your own server, and disable USB storage during remote sessions. Session detection is a TCP heuristic and can miss some connections.

## Development

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\get_models.ps1
$env:LG_DATA = "$env:TEMP\lg-test"; New-Item -ItemType Directory -Force $env:LG_DATA | Out-Null
.\.venv\Scripts\python.exe tests\test_protection.py
```

The tests fake the camera, input hooks, screen and USB switch, so they do not need administrator rights.

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Third-party components are listed in [THIRD_PARTY.md](THIRD_PARTY.md).
