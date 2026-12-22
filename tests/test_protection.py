"""Сценарии защиты на имитации камеры, хуков и экрана: настоящий только цикл protection.main().
Запуск:  set LG_DATA=<пустая папка> & .venv\\Scripts\\python tests\\test_protection.py"""
import _thread
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np

import paths
import protection as p
import system

world = {"who": "owner", "cam": True}
events = []
results = []


def check(name, cond):
    results.append(cond)
    print(f"{'OK  ' if cond else 'FAIL'} {name}", flush=True)


class Guard:
    last = None

    def __init__(self):
        self.code = ("x",); self.blocked = False; self.unlocked_by_code = False
        self.last_attempt = 0.0; self.heartbeat = time.time(); Guard.last = self

    def start(self): return True
    def _active(self): return self.blocked


class Cap:
    def __init__(self, *a): pass
    def isOpened(self): return True
    def read(self): return (True, "frame") if world["cam"] else (False, None)
    def release(self): pass


p.cv2.VideoCapture = Cap
p.face_id.load_owner = lambda: np.zeros((1, 128), np.float32)
p.face_id.look = lambda f, t: {"owner": (True, 0.8), "stranger": (True, 0.1),
                               "nobody": (False, 0.0)}[world["who"]]
p.input_guard.InputGuard = Guard
p.input_guard.set_english_layout = lambda: None
p.overlay.start = lambda f: None
p.monitor_off = lambda: events.append("off")
p.monitor_wake = lambda: events.append("wake")
p.is_admin = lambda: True
p.usb_storage = lambda enable: events.append("usb_on" if enable else "usb_off") or True
p.CAMERA_FAIL_RELEASE_SEC = 2


def blocked():
    return Guard.last.blocked


def until(value, limit=8):
    t = time.time()
    while blocked() != value and time.time() - t < limit:
        time.sleep(0.05)
    return time.time() - t


def script():
    try:
        time.sleep(0.8); check("владелец - открыто", not blocked())
        world["who"] = "stranger"; time.sleep(1.5)
        check("поворот головы 1.5 с - не блокирует", not blocked())
        world["who"] = "owner"; time.sleep(0.5)
        world["who"] = "stranger"; d = until(True)
        check(f"сел чужой вместо владельца - блокирует за {d:.1f} с", blocked() and d < 4.6)
        time.sleep(2); check("чужой сидит - остаётся заблокировано", blocked())
        check("флешки отключены и есть отметка away", events[-1] == "usb_off" and os.path.exists(paths.AWAY_FLAG))
        world["who"] = "owner"; d = until(False)
        check(f"вернулся владелец - открывает за {d:.1f} с", not blocked() and d < 0.6)
        check("флешки включены, отметка снята", events[-1] in ("usb_on", "wake") and "usb_on" in events
              and not os.path.exists(paths.AWAY_FLAG))
        world["who"] = "nobody"; d = until(True)
        check(f"никого - блокирует за {d:.1f} с", blocked() and d < 1.6)
        n_on = events.count("usb_on")
        open(paths.SESSION_FLAG, "w").close()
        Guard.last.blocked = False; Guard.last.unlocked_by_code = True; time.sleep(0.6)
        check("аварийная фраза открывает; идёт RustDesk - флешки не включает",
              not blocked() and events.count("usb_on") == n_on)
        os.remove(paths.SESSION_FLAG)
        world["who"] = "owner"; time.sleep(0.5); world["who"] = "nobody"; until(True)
        world["cam"] = False; d = until(False)
        check(f"камера отвалилась - блокировка снята через {d:.1f} с", not blocked())
        world["cam"] = True; d = until(True)
        check("камера вернулась, никого - снова блокирует", blocked())
    finally:
        _thread.interrupt_main()


threading.Thread(target=script, daemon=True).start()
p.main()
check("после остановки всё открыто", not blocked())
import base64, json
s = system.rustdesk_config_string("rd.example.com", "KEY")
check("строка настроек RustDesk читается обратно",
      json.loads(base64.b64decode(s[::-1]))["host"] == "rd.example.com")
paths.save_settings({"rd_host": "rd.example.com"})
paths.save_settings({"absent_sec": 2.0})
check("сохранение настроек не стирает адрес сервера", paths.load_settings()["rd_host"] == "rd.example.com")
calls = []
system.rustdesk_installed = lambda: True
system.run = lambda cmd, timeout=60: calls.append(cmd[1]) or type("R", (), {"returncode": 0})()
paths.save_settings({"rd_host": ""})
system.rustdesk_apply("x" * 12)
check("без своего сервера настройки сервера RustDesk не меняются", calls == ["--password"])
os.remove(paths.SETTINGS_FILE)
print(f"{sum(results)}/{len(results)}")
sys.exit(0 if all(results) else 1)
