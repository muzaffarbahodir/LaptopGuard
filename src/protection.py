"""
Фоновая защита (LaptopGuard.exe --run, задача планировщика при входе).

Смотрит в веб-камеру. Если лица владельца не видно дольше absent_sec: гасит экран,
закрывает его чёрной шторкой, блокирует физические клавиатуру и мышь и отключает
флешки. Открывает только узнанный владелец или аварийная фраза; чужое лицо не открывает.
"""

import ctypes
import faulthandler
import os
import sys
import time
import winreg

import cv2

import face_id
import input_guard
import overlay
import paths

CAMERA_INDEX = 0
POLL_INTERVAL_SEC = 0.2
PRESENT_CONFIRM_FRAMES = 1
REOFF_IDLE_SEC = 2            # трогали без владельца: погасить снова после стольких секунд без ввода
CAMERA_FAIL_RELEASE_SEC = 10  # камера не отдаёт кадры дольше - снять блокировку
CAMERA_REOPEN_SEC = 3
FLAG_TTL_SEC = 30

WM_SYSCOMMAND, SC_MONITORPOWER, HWND_BROADCAST = 0x0112, 0xF170, 0xFFFF
user32 = ctypes.windll.user32


def _monitor_power(state):
    user32.SendMessageTimeoutW(HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, state, 0x0002, 200, None)


def monitor_off():
    _monitor_power(2)


def monitor_wake():
    ctypes.windll.kernel32.SetThreadExecutionState(0x00000002)
    _monitor_power(-1)
    user32.mouse_event(0x0001, 1, 0, 0, 0)
    user32.mouse_event(0x0001, -1, 0, 0, 0)


def is_admin():
    return bool(ctypes.windll.shell32.IsUserAnAdmin())


def usb_storage(enable: bool) -> bool:
    """USB-накопители: Start=3 включены, 4 выключены (новые подключения)."""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\USBSTOR",
                            0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, "Start", 0, winreg.REG_DWORD, 3 if enable else 4)
        return True
    except OSError:
        return False


def set_flag(path):
    try:
        os.makedirs(paths.DATA_DIR, exist_ok=True)
        with open(path, "w") as fh:
            fh.write("1")
    except OSError:
        pass


def clear_flag(path):
    try:
        os.remove(path)
    except OSError:
        pass


def flag_active(path) -> bool:
    try:
        return time.time() - os.path.getmtime(path) < FLAG_TTL_SEC
    except OSError:
        return False


def main():
    cfg = paths.load_settings()
    absent_sec, grace_sec, match = cfg["absent_sec"], cfg["grace_sec"], cfg["match"]
    use_usb = cfg["usb"] and is_admin()
    templates = face_id.load_owner()

    def log(text):
        print(f"[{time.strftime('%H:%M:%S')}] {text}")

    def detect(frame):
        present, score = face_id.look(frame, templates)
        if templates is None:            # без обучения любое лицо считается владельцем
            return present, present, score
        return present, present and score >= match, score

    cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
    if not cap.isOpened():
        log("Камера пока недоступна, буду пробовать снова.")

    guard = input_guard.InputGuard()
    can_block = guard.code is not None and guard.start()
    if can_block:
        overlay.start(guard._active)
    else:
        log("ВНИМАНИЕ: аварийная фраза не задана - клавиатура и мышь НЕ блокируются.")
    if templates is None:
        log("ВНИМАНИЕ: лицо владельца не обучено - открывает ЛЮБОЕ лицо.")
    if cfg["usb"] and not is_admin():
        log("ВНИМАНИЕ: нет прав администратора - флешки НЕ отключаются.")

    away = False
    usb_off = False
    stranger_logged = False
    off_attempt = 0.0
    last_seen = last_match = time.time()
    present_streak = 0
    fail_since = 0.0
    last_reopen = 0.0

    def release():
        nonlocal usb_off
        guard.blocked = False
        clear_flag(paths.AWAY_FLAG)
        if usb_off:
            if flag_active(paths.SESSION_FLAG):
                log("Идёт сессия RustDesk -> флешки остаются отключёнными.")
            else:
                usb_storage(True)
            usb_off = False

    clear_flag(paths.AWAY_FLAG)
    log(f"Защита запущена (блокировка через {absent_sec} с, строгость {match}).")

    try:
        while True:
            guard.heartbeat = time.time()
            if away:
                set_flag(paths.AWAY_FLAG)
            ok, frame = cap.read()
            if not ok:
                now = time.time()
                fail_since = fail_since or now
                if away and now - fail_since >= CAMERA_FAIL_RELEASE_SEC:
                    release()
                    away = False
                    monitor_wake()
                    log("Камера не отдаёт кадры -> блокировка снята.")
                if now - last_reopen >= CAMERA_REOPEN_SEC:
                    last_reopen = now
                    cap.release()
                    cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
                time.sleep(POLL_INTERVAL_SEC)
                continue
            if fail_since:
                last_seen = max(last_seen, time.time())
                fail_since = 0.0

            any_face, owner, score = detect(frame)
            now = time.time()
            if owner:
                last_match = now
            # чтобы открыть - только владелец; за работой короткий поворот головы прощаем
            present = owner or (any_face and not away and now - last_match < grace_sec)
            if away and any_face and not owner and not stranger_logged:
                stranger_logged = True
                log(f"В кадре лицо, не похожее на владельца (сходство {score:.2f}) -> не открываю.")

            if present:
                last_seen = now
                present_streak += 1
            else:
                present_streak = 0

            if guard.unlocked_by_code:
                guard.unlocked_by_code = False
                release()
                monitor_wake()
                log("Введена аварийная фраза -> всё разблокировано.")

            if not away and now - last_seen >= absent_sec:
                away = True
                stranger_logged = False
                if can_block:
                    input_guard.set_english_layout()
                guard.blocked = can_block
                monitor_off()
                set_flag(paths.AWAY_FLAG)
                usb_off = use_usb and usb_storage(False)
                off_attempt = guard.last_attempt
                log(f"Владельца не видно -> экран погашен, "
                    f"ввод {'заблокирован' if can_block else 'НЕ блокируется'}, "
                    f"флешки {'отключены' if usb_off else 'не тронуты'}.")

            elif away and present_streak >= PRESENT_CONFIRM_FRAMES:
                away = False
                release()
                monitor_wake()
                log(f"Владелец узнан (сходство {score:.2f}) -> всё включено.")

            elif (away and guard.blocked and guard.last_attempt != off_attempt
                    and now - guard.last_attempt >= REOFF_IDLE_SEC):
                monitor_off()
                off_attempt = guard.last_attempt
                log("Трогали мышь/клавиатуру без владельца -> экран снова погашен.")

            time.sleep(POLL_INTERVAL_SEC)
    except KeyboardInterrupt:
        pass
    finally:
        release()
        cap.release()


def log_to_file():
    """Запуск без окна: события и ошибки пишутся в presence.log."""
    os.makedirs(paths.DATA_DIR, exist_ok=True)
    path = paths.PRESENCE_LOG
    if os.path.exists(path) and os.path.getsize(path) > 1_000_000:
        os.replace(path, path + ".old")
    sys.stdout = sys.stderr = open(path, "a", encoding="utf-8", buffering=1)
    faulthandler.enable(file=sys.stdout)
    print(f"--- запуск {time.strftime('%Y-%m-%d %H:%M:%S')}")


def run():
    if sys.stdout is None:
        log_to_file()
    main()
