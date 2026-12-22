"""
LaptopGuard.exe
    (без параметров)  не из Program Files - установщик, иначе панель управления
    --run             фоновая защита (запускает планировщик)
    --uninstall       удаление (из «Программы и компоненты»)
"""

import ctypes
import sys


def main():
    args = sys.argv[1:]
    if "--run" in args:
        import protection
        protection.run()
        return

    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    import paths
    import system
    from tkinter import Tk, messagebox

    if not system.is_admin() and not (not paths.FROZEN and __import__("os").environ.get("LG_DATA")):
        Tk().withdraw()
        messagebox.showerror(paths.TITLE, "Запустите программу от имени администратора.")
        return

    if "--uninstall" in args:
        root = Tk()
        root.withdraw()
        if messagebox.askyesno(paths.TITLE, "Удалить программу «Защита ноутбука»?\n\n"
                               "Защита выключится, аварийная фраза и снимки лица будут удалены.",
                               icon="warning"):
            system.uninstall()
            messagebox.showinfo(paths.TITLE, "Программа удалена.")
        return

    import ui
    if paths.FROZEN and not system.is_installed_copy():
        ui.Installer().run()
        return
    # одно окно панели за раз
    ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\LaptopGuardPanel")
    if ctypes.windll.kernel32.GetLastError() == 183:
        return
    ui.Panel().run()


if __name__ == "__main__":
    main()
