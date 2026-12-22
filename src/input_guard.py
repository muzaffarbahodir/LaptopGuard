"""
Блокировка физических клавиатуры и мыши (низкоуровневые хуки Windows).

- Программный ввод (RustDesk и т.п.) пропускается всегда.
- Ctrl+Alt+Del и экраны UAC/входа Windows перехватить нельзя - это нормально.
- Если процесс завершится, Windows сама снимет хуки и ввод вернётся.
- Если основной цикл завис дольше WATCHDOG_SEC, ввод тоже пропускается.
"""

import ctypes
import ctypes.wintypes as wt
import hashlib
import hmac
import json
import os
import threading
import time

import paths

CODE_FILE = paths.UNLOCK_FILE
ITERATIONS = 20000
WATCHDOG_SEC = 15

WH_KEYBOARD_LL, WH_MOUSE_LL = 13, 14
WM_KEYDOWN, WM_SYSKEYDOWN = 0x0100, 0x0104
LLKHF_INJECTED, LLMHF_INJECTED = 0x10, 0x01
VK_SHIFT, VK_LSHIFT, VK_RSHIFT, VK_CAPITAL = 0x10, 0xA0, 0xA1, 0x14

# Клавиши переводятся в символы по английской (US) раскладке,
# поэтому фраза срабатывает при любой включённой раскладке.
PLAIN = {0xBA: ";", 0xBB: "=", 0xBC: ",", 0xBD: "-", 0xBE: ".", 0xBF: "/", 0xC0: "`",
         0xDB: "[", 0xDC: "\\", 0xDD: "]", 0xDE: "'", 0x20: " "}
SHIFTED = {0xBA: ":", 0xBB: "+", 0xBC: "<", 0xBD: "_", 0xBE: ">", 0xBF: "?", 0xC0: "~",
           0xDB: "{", 0xDC: "|", 0xDD: "}", 0xDE: '"', 0x20: " "}
NUMPAD = {0x6A: "*", 0x6B: "+", 0x6D: "-", 0x6E: ".", 0x6F: "/",
          **{0x60 + i: str(i) for i in range(10)}}


def key_to_char(vk, shift, caps):
    if 0x41 <= vk <= 0x5A:
        c = chr(vk)
        return c if shift != caps else c.lower()
    if 0x30 <= vk <= 0x39:
        return ")!@#$%^&*("[vk - 0x30] if shift else chr(vk)
    if vk in NUMPAD:
        return NUMPAD[vk]
    return (SHIFTED if shift else PLAIN).get(vk, "")


def hash_code(code, salt):
    return hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), salt, ITERATIONS)


def save_code(code):
    salt = os.urandom(16)
    os.makedirs(os.path.dirname(CODE_FILE), exist_ok=True)
    with open(CODE_FILE, "w", encoding="utf-8") as fh:
        json.dump({"salt": salt.hex(), "hash": hash_code(code, salt).hex(), "length": len(code)}, fh)


def load_code():
    try:
        with open(CODE_FILE, encoding="utf-8") as fh:
            d = json.load(fh)
        return bytes.fromhex(d["salt"]), bytes.fromhex(d["hash"]), int(d["length"])
    except (OSError, ValueError, KeyError):
        return None


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wt.DWORD), ("scanCode", wt.DWORD), ("flags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wt.POINT), ("mouseData", wt.DWORD), ("flags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wt.WPARAM, wt.LPARAM)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wt.HINSTANCE, wt.DWORD]
user32.SetWindowsHookExW.restype = wt.HHOOK
user32.CallNextHookEx.argtypes = [wt.HHOOK, ctypes.c_int, wt.WPARAM, wt.LPARAM]
user32.CallNextHookEx.restype = ctypes.c_ssize_t
kernel32.GetModuleHandleW.restype = wt.HMODULE


def set_english_layout():
    """Переключает активное окно на английскую (US) раскладку."""
    user32.LoadKeyboardLayoutW.restype = wt.HKL
    user32.GetForegroundWindow.restype = wt.HWND
    user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    hkl = user32.LoadKeyboardLayoutW("00000409", 1)
    if hkl:
        user32.PostMessageW(user32.GetForegroundWindow(), 0x0050, 0, hkl)  # WM_INPUTLANGCHANGEREQUEST


class InputGuard:
    def __init__(self):
        self.code = load_code()
        self.blocked = False
        self.unlocked_by_code = False
        self.last_attempt = 0.0     # когда в последний раз пытались что-то нажать
        self.heartbeat = time.time()
        self.ok = False
        self._shift = set()
        self._typed = ""
        self._ready = threading.Event()

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        self._ready.wait(5)
        return self.ok

    def _active(self):
        return self.blocked and time.time() - self.heartbeat < WATCHDOG_SEC

    def _feed(self, vk):
        shift = bool(self._shift)
        caps = bool(user32.GetKeyState(VK_CAPITAL) & 1)
        ch = key_to_char(vk, shift, caps)
        if not ch or not self.code:
            return
        salt, digest, length = self.code
        self._typed = (self._typed + ch)[-length:]
        if len(self._typed) == length and hmac.compare_digest(hash_code(self._typed, salt), digest):
            self._typed = ""
            self.blocked = False
            self.unlocked_by_code = True

    def _keyboard(self, n, wparam, lparam):
        if n == 0:
            k = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT))[0]
            if not k.flags & LLKHF_INJECTED:
                down = wparam in (WM_KEYDOWN, WM_SYSKEYDOWN)
                if k.vkCode in (VK_SHIFT, VK_LSHIFT, VK_RSHIFT):
                    (self._shift.add if down else self._shift.discard)(k.vkCode)
                if down and self._active():
                    self.last_attempt = time.time()
                    self._feed(k.vkCode)
                    return 1
        return user32.CallNextHookEx(None, n, wparam, lparam)

    def _mouse(self, n, wparam, lparam):
        if n == 0 and self._active():
            m = ctypes.cast(lparam, ctypes.POINTER(MSLLHOOKSTRUCT))[0]
            if not m.flags & LLMHF_INJECTED:
                self.last_attempt = time.time()
                return 1
        return user32.CallNextHookEx(None, n, wparam, lparam)

    def _run(self):
        self._kb_proc = HOOKPROC(self._keyboard)   # ссылки держим, иначе сборщик мусора удалит
        self._ms_proc = HOOKPROC(self._mouse)
        module = kernel32.GetModuleHandleW(None)
        kb = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._kb_proc, module, 0)
        ms = user32.SetWindowsHookExW(WH_MOUSE_LL, self._ms_proc, module, 0)
        self.ok = bool(kb and ms)
        self._ready.set()
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            pass
