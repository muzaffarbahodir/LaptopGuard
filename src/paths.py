"""Где что лежит, имена задач и настройки по умолчанию."""

import json
import os
import sys

APP_NAME = "LaptopGuard"
TITLE = "Защита ноутбука"
VERSION = "1.0.0"

FROZEN = getattr(sys, "frozen", False)
RES = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
MODELS = os.path.join(RES, "models")
SCRIPTS = os.path.join(RES, "scripts")

INSTALL_DIR = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), APP_NAME)
INSTALLED_EXE = os.path.join(INSTALL_DIR, APP_NAME + ".exe")
DATA_DIR = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), APP_NAME)
if not FROZEN and os.environ.get("LG_DATA"):      # только для разработки
    DATA_DIR = os.environ["LG_DATA"]

SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
UNLOCK_FILE = os.path.join(DATA_DIR, "unlock.json")
OWNER_FILE = os.path.join(DATA_DIR, "owner_face.npz")
PRESENCE_LOG = os.path.join(DATA_DIR, "presence.log")
WATCHER_LOG = os.path.join(DATA_DIR, "watcher.log")
AWAY_FLAG = os.path.join(DATA_DIR, "away.flag")
SESSION_FLAG = os.path.join(DATA_DIR, "session.flag")

TASK_PROTECT = "LaptopGuard Protection"
TASK_WATCH = "LaptopGuard USB Watcher"

DEFAULTS = {
    "absent_sec": 1.0,   # владельца не видно столько секунд - блокировка
    "grace_sec": 3.0,    # за работой столько терпим лицо, которое не узнаётся (поворот головы)
    "match": 0.45,       # строгость узнавания владельца (косинусное сходство)
    "usb": True,         # отключать флешки при блокировке и во время сессии RustDesk
    "rd_host": "",       # свой сервер RustDesk; пусто - не менять настройки сервера
    "rd_key": "",        # открытый ключ этого сервера
}


def load_settings():
    cfg = dict(DEFAULTS)
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as fh:
            cfg.update({k: v for k, v in json.load(fh).items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    return cfg


def save_settings(cfg):
    """Записывает переданные ключи, остальные настройки сохраняются."""
    full = load_settings()
    full.update(cfg)
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(SETTINGS_FILE, "w", encoding="utf-8") as fh:
        json.dump({k: full[k] for k in DEFAULTS}, fh, indent=1)


def self_command(*args):
    """Команда запуска этой же программы: exe после сборки, python app.py при разработке."""
    if FROZEN:
        return [sys.executable, *args]
    return [sys.executable, os.path.join(RES, "app.py"), *args]
