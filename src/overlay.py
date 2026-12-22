"""
Чёрная шторка на время блокировки: движение мыши всё равно включает подсветку,
но на экране ничего не видно. Окно не попадает в захват экрана (RustDesk видит
рабочий стол) и пропускает программные клики сквозь себя.
"""
import ctypes
import ctypes.wintypes as wt
import threading
import tkinter

user32 = ctypes.WinDLL("user32")
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.GetAncestor.restype = wt.HWND
user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowDisplayAffinity.argtypes = [wt.HWND, wt.DWORD]

GWL_EXSTYLE = -20
EXSTYLE = 0x20 | 0x80000 | 0x80 | 0x08000000   # прозрачно для кликов, layered, без значка, без фокуса
WDA_EXCLUDEFROMCAPTURE = 0x11


def start(wanted):
    """wanted() -> True, пока шторка должна быть видна."""
    threading.Thread(target=_run, args=(wanted,), daemon=True).start()


def _run(wanted):
    user32.SetProcessDPIAware()
    root = tkinter.Tk()
    root.overrideredirect(True)
    root.configure(bg="black", cursor="none")
    x, y, w, h = (user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))   # все мониторы
    root.geometry(f"{w}x{h}+{x}+{y}")
    # настройки действуют только на уже созданное видимое окно: создаём его за пределами экрана
    root.geometry(f"{w}x{h}+{x + w * 2}+{y}")
    root.attributes("-alpha", 1.0)
    root.update()
    hwnd = user32.GetAncestor(root.winfo_id(), 2)
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, user32.GetWindowLongW(hwnd, GWL_EXSTYLE) | EXSTYLE)
    hidden_from_capture = bool(user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE))
    root.withdraw()
    root.geometry(f"{w}x{h}+{x}+{y}")
    shown = False

    def tick():
        nonlocal shown
        # без скрытия от захвата шторку не показываем: иначе удалённый пользователь увидит чёрный экран
        want = hidden_from_capture and wanted()
        if want != shown:
            shown = want
            if want:
                root.deiconify()
            else:
                root.withdraw()
        if shown:
            root.attributes("-topmost", True)
        root.after(100, tick)

    tick()
    root.mainloop()
