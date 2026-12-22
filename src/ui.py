"""Окна программы: установщик и панель управления."""

import os
import queue
import subprocess
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

import paths
import system

BG = "#f3f4f6"
CARD = "#ffffff"
TEXT = "#111827"
MUTED = "#6b7280"
GREEN = "#16a34a"
RED = "#dc2626"
AMBER = "#d97706"
BLUE = "#2563eb"
FONT = "Segoe UI"


def style(root):
    root.configure(bg=BG)
    try:
        root.iconbitmap(default=os.path.join(paths.RES, "icon.ico"))
    except tk.TclError:
        pass
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", font=(FONT, 10), background=BG, foreground=TEXT)
    s.configure("Card.TFrame", background=CARD)
    s.configure("Card.TLabel", background=CARD)
    s.configure("Muted.TLabel", background=CARD, foreground=MUTED)
    s.configure("H.TLabel", background=CARD, font=(FONT, 11, "bold"))
    s.configure("Card.TCheckbutton", background=CARD)
    s.configure("TButton", padding=(12, 5))
    s.configure("Accent.TButton", background=BLUE, foreground="white", font=(FONT, 10, "bold"))
    s.map("Accent.TButton", background=[("active", "#1d4ed8"), ("disabled", "#93c5fd")])
    s.configure("Danger.TButton", foreground=RED)
    s.configure("TNotebook", background=BG, borderwidth=0)
    s.configure("TNotebook.Tab", padding=(16, 6), font=(FONT, 10))
    s.configure("Horizontal.TScale", background=CARD)


def card(parent, **pack):
    f = ttk.Frame(parent, style="Card.TFrame", padding=14)
    f.pack(fill="x", padx=14, pady=(10, 0), **pack)
    return f


def center(win, w, h):
    win.update_idletasks()
    x = (win.winfo_screenwidth() - w) // 2
    y = max(0, (win.winfo_screenheight() - h) // 2 - 30)
    win.geometry(f"{w}x{h}+{x}+{y}")


# ======================= установщик =======================

class Installer:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(f"Установка - {paths.TITLE}")
        style(self.root)
        self.root.resizable(False, False)
        self.q = queue.Queue()

        head = tk.Frame(self.root, bg=BLUE)
        head.pack(fill="x")
        tk.Label(head, text=paths.TITLE, bg=BLUE, fg="white", font=(FONT, 20, "bold")).pack(
            anchor="w", padx=20, pady=(16, 0))
        tk.Label(head, text=f"Установка, версия {paths.VERSION}", bg=BLUE, fg="#dbeafe",
                 font=(FONT, 11)).pack(anchor="w", padx=20, pady=(0, 14))

        c = card(self.root)
        ttk.Label(c, text="Что делает программа", style="H.TLabel").pack(anchor="w")
        for line in ("Следит через камеру, сидите ли за ноутбуком именно вы.",
                     "Вы отошли - экран гаснет, клавиатура, мышь и флешки блокируются.",
                     "Чужое лицо ноутбук не открывает. Открывает ваше лицо или аварийная фраза.",
                     "Во время удалённого подключения RustDesk флешки отключаются.",
                     "Видео никуда не отправляется: всё считается на этом ноутбуке."):
            ttk.Label(c, text="•  " + line, style="Card.TLabel", wraplength=560).pack(anchor="w", pady=1)

        c = card(self.root)
        self.desktop = tk.BooleanVar(value=True)
        ttk.Checkbutton(c, text="Ярлык на рабочем столе", variable=self.desktop,
                        style="Card.TCheckbutton").pack(anchor="w")
        if not system.rustdesk_installed():
            ttk.Label(c, text="RustDesk не найден - его можно поставить позже, в программе есть кнопка.",
                      style="Muted.TLabel").pack(anchor="w")

        self.log = tk.Text(self.root, height=7, font=("Consolas", 9), relief="flat", bg=CARD,
                           fg=TEXT, state="disabled")
        self.log.pack(fill="x", padx=14, pady=(10, 0))

        bottom = tk.Frame(self.root, bg=BG)
        bottom.pack(fill="x", padx=14, pady=14)
        self.button = ttk.Button(bottom, text="Установить", style="Accent.TButton", command=self.start)
        self.button.pack(side="right")
        ttk.Button(bottom, text="Отмена", command=self.root.destroy).pack(side="right", padx=8)
        center(self.root, 640, 600)

    def write(self, text):
        self.q.put(text)

    def pump(self):
        while not self.q.empty():
            item = self.q.get()
            if item is True:
                self.finish()
                return
            if isinstance(item, Exception):
                self.button.state(["!disabled"])
                messagebox.showerror(paths.TITLE, f"Установка не удалась:\n{item}", parent=self.root)
                continue
            self.log.configure(state="normal")
            self.log.insert("end", item + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.root.after(150, self.pump)

    def start(self):
        self.button.state(["disabled"])
        threading.Thread(target=self.work, daemon=True).start()
        self.pump()

    def work(self):
        try:
            system.install(self.write, self.desktop.get())
            self.write("Готово.")
            self.q.put(True)
        except Exception as e:     # показываем любую ошибку в окне
            self.q.put(e)

    def finish(self):
        messagebox.showinfo(paths.TITLE, "Программа установлена.\n\nСейчас откроется её окно: "
                            "задайте аварийную фразу и обучите программу своему лицу.", parent=self.root)
        subprocess.Popen([paths.INSTALLED_EXE], cwd=paths.INSTALL_DIR)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# ======================= панель управления =======================

class Row:
    """Строка проверочного списка: значок, заголовок, пояснение, кнопки."""

    def __init__(self, parent, title):
        self.frame = ttk.Frame(parent, style="Card.TFrame")
        self.frame.pack(fill="x", pady=5)
        self.icon = tk.Label(self.frame, font=(FONT, 16, "bold"), bg=CARD, width=2)
        self.icon.pack(side="left", anchor="n")
        body = ttk.Frame(self.frame, style="Card.TFrame")
        body.pack(side="left", fill="x", expand=True, padx=(6, 0))
        ttk.Label(body, text=title, style="H.TLabel").pack(anchor="w")
        self.text = ttk.Label(body, style="Muted.TLabel", wraplength=380)
        self.text.pack(anchor="w")
        self.buttons = ttk.Frame(self.frame, style="Card.TFrame")
        self.buttons.pack(side="right")

    def button(self, text, command, accent=False):
        b = ttk.Button(self.buttons, text=text, command=command,
                       style="Accent.TButton" if accent else "TButton")
        b.pack(side="left", padx=(6, 0))
        return b

    def set(self, ok, text):
        symbol, color = {True: ("✓", GREEN), False: ("✗", RED), None: ("!", AMBER)}[ok]
        self.icon.config(text=symbol, fg=color)
        self.text.config(text=text)


class Panel:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(paths.TITLE)
        style(self.root)
        self.root.minsize(700, 620)
        self.q = queue.Queue()
        self.states = {}
        self.rd = {"installed": False, "id": "", "server": ""}
        self.busy = False

        self.head = tk.Frame(self.root, bg=MUTED)
        self.head.pack(fill="x")
        left = tk.Frame(self.head, bg=MUTED)
        left.pack(side="left", padx=20, pady=14)
        self.status = tk.Label(left, text="Проверяю...", font=(FONT, 18, "bold"), fg="white", bg=MUTED)
        self.status.pack(anchor="w")
        self.substatus = tk.Label(left, text="", font=(FONT, 10), fg="white", bg=MUTED)
        self.substatus.pack(anchor="w")
        self.toggle = ttk.Button(self.head, text="...", command=self.on_toggle)
        self.toggle.pack(side="right", padx=20)

        tabs = ttk.Notebook(self.root)
        tabs.pack(fill="both", expand=True, pady=(8, 0))
        self.build_main(self.tab(tabs, "Главная"))
        self.build_settings(self.tab(tabs, "Настройки"))
        self.build_log(self.tab(tabs, "Журнал"))

        foot = tk.Frame(self.root, bg=BG)
        foot.pack(fill="x", padx=14, pady=8)
        tk.Label(foot, text=f"{paths.APP_NAME} {paths.VERSION}", bg=BG, fg=MUTED).pack(side="left")
        ttk.Button(foot, text="Удалить программу", style="Danger.TButton",
                   command=self.on_uninstall).pack(side="right")
        ttk.Button(foot, text="Папка журналов",
                   command=lambda: os.startfile(paths.DATA_DIR)).pack(side="right", padx=6)

        center(self.root, 760, 680)
        self.refresh_static()
        threading.Thread(target=self.poll_loop, daemon=True).start()
        self.root.after(200, self.pump)

    @staticmethod
    def tab(tabs, title):
        f = tk.Frame(tabs, bg=BG)
        tabs.add(f, text=title)
        return f

    # ---------- вкладки ----------

    def build_main(self, tab):
        c = card(tab)
        ttk.Label(c, text="Что должно быть сделано", style="H.TLabel").pack(anchor="w", pady=(0, 4))
        self.r_code = Row(c, "1. Аварийная фраза")
        self.b_code = self.r_code.button("Задать", self.on_code)
        self.r_face = Row(c, "2. Ваше лицо")
        self.r_face.button("Проверить", self.on_verify)
        self.b_face = self.r_face.button("Обучить", self.on_enroll)
        self.r_rd = Row(c, "3. RustDesk (удалённый доступ)")
        self.b_rd_get = self.r_rd.button("Скачать RustDesk", lambda: webbrowser.open(
            "https://github.com/rustdesk/rustdesk/releases/latest"))
        self.b_rd = self.r_rd.button("Настроить", self.on_rustdesk)
        self.r_usb = Row(c, "4. Флешки во время удалённого подключения")

        c = card(tab)
        ttk.Label(c, text="Если камера вас не узнаёт", style="H.TLabel").pack(anchor="w")
        ttk.Label(c, style="Card.TLabel", wraplength=660, text=(
            "Просто наберите аварийную фразу на клавиатуре - экран может оставаться чёрным, "
            "раскладка переключится на английскую сама. Ввод сразу разблокируется.")).pack(anchor="w")

    def build_settings(self, tab):
        cfg = paths.load_settings()
        c = card(tab)
        ttk.Label(c, text="Когда блокировать", style="H.TLabel").grid(row=0, column=0, sticky="w", columnspan=3)
        self.v_absent = tk.DoubleVar(value=cfg["absent_sec"])
        self.v_grace = tk.DoubleVar(value=cfg["grace_sec"])
        self.v_match = tk.DoubleVar(value=cfg["match"])
        self.v_usb = tk.BooleanVar(value=cfg["usb"])
        rows = [
            ("Вас нет перед камерой - блокировать через, секунд:", self.v_absent, 0.5, 30,
             "Меньше - быстрее блокирует. 1 секунда - почти мгновенно."),
            ("Камера не узнаёт лицо (повернули голову) - ждать, секунд:", self.v_grace, 1, 15,
             "Если вас блокирует, когда вы на месте и отвернулись, - увеличьте."),
        ]
        for i, (label, var, lo, hi, hint) in enumerate(rows):
            ttk.Label(c, text=label, style="Card.TLabel").grid(row=1 + 2 * i, column=0, sticky="w", pady=(10, 0))
            ttk.Spinbox(c, from_=lo, to=hi, increment=0.5, textvariable=var, width=6).grid(
                row=1 + 2 * i, column=1, sticky="w", padx=8, pady=(10, 0))
            ttk.Label(c, text=hint, style="Muted.TLabel").grid(row=2 + 2 * i, column=0, columnspan=3, sticky="w")

        c = card(tab)
        ttk.Label(c, text="Строгость узнавания лица", style="H.TLabel").pack(anchor="w")
        line = ttk.Frame(c, style="Card.TFrame")
        line.pack(fill="x", pady=4)
        ttk.Label(line, text="мягче", style="Muted.TLabel").pack(side="left")
        ttk.Scale(line, from_=0.35, to=0.6, variable=self.v_match, length=380,
                  command=lambda *_: self.show_match()).pack(side="left", padx=8)
        ttk.Label(line, text="строже", style="Muted.TLabel").pack(side="left")
        self.match_text = ttk.Label(c, style="Muted.TLabel", wraplength=660)
        self.match_text.pack(anchor="w")
        self.show_match()

        c = card(tab)
        ttk.Checkbutton(c, text="Отключать флешки, когда вас нет и во время подключения RustDesk",
                        variable=self.v_usb, style="Card.TCheckbutton").pack(anchor="w")
        ttk.Label(c, style="Muted.TLabel", text="Уже вставленная флешка продолжает работать; "
                  "блокируются только вставленные заново.").pack(anchor="w")

        bar = tk.Frame(tab, bg=BG)
        bar.pack(fill="x", padx=14, pady=12)
        ttk.Button(bar, text="Сохранить и применить", style="Accent.TButton",
                   command=self.on_save).pack(side="right")
        ttk.Button(bar, text="По умолчанию", command=self.on_defaults).pack(side="right", padx=8)

    def show_match(self):
        v = self.v_match.get()
        if v < 0.4:
            t = "Мягко: узнаёт вас легче, но выше риск, что откроет похожий человек."
        elif v <= 0.5:
            t = "Обычно (рекомендуется 0,45)."
        else:
            t = "Строго: чужих не пустит, но вас может чаще не узнавать - тогда поможет фраза."
        self.match_text.config(text=f"Сейчас {v:.2f}. {t}")

    def build_log(self, tab):
        c = card(tab, expand=True)
        c.pack_configure(fill="both", pady=(10, 10))
        ttk.Label(c, text="Последние события защиты", style="H.TLabel").pack(anchor="w")
        self.log = tk.Text(c, font=("Consolas", 9), relief="flat", bg="#f9fafb", fg=TEXT,
                           height=20, state="disabled", wrap="word")
        self.log.pack(fill="both", expand=True, pady=(6, 0))

    # ---------- состояние ----------

    def poll_loop(self):
        last_rd = 0.0
        while True:
            try:
                states = system.task_states()
                if time.time() - last_rd > 20:
                    last_rd = time.time()
                    self.q.put(("rd", {"installed": system.rustdesk_installed(), "id": system.rustdesk_id(),
                                       "server": system.rustdesk_server()}))
                self.q.put(("states", states))
                self.q.put(("log", tail(paths.PRESENCE_LOG, 40), tail(paths.WATCHER_LOG, 8)))
            except Exception:
                pass
            time.sleep(3)

    def pump(self):
        while not self.q.empty():
            item = self.q.get()
            if item[0] == "states":
                self.states = item[1]
                self.refresh_status()
            elif item[0] == "rd":
                self.rd = item[1]
                self.refresh_static()
            elif item[0] == "log":
                self.show_log(item[1], item[2])
        self.root.after(300, self.pump)

    def refresh_static(self):
        import face_id
        import input_guard
        code = input_guard.load_code()
        self.r_code.set(bool(code), "Задана. Наберите её, если камера вас не узнаёт." if code else
                        "Не задана - без неё клавиатура и мышь НЕ блокируются.")
        self.b_code.config(text="Сменить" if code else "Задать")
        face = face_id.load_owner()
        if face is None:
            self.r_face.set(False, "Не обучено - сейчас ноутбук открывает ЛЮБОЕ лицо.")
        else:
            when = time.strftime("%d.%m.%Y", time.localtime(os.path.getmtime(paths.OWNER_FILE)))
            self.r_face.set(True, f"Обучено {when}: {len(face)} снимков. Открывает только вас.")
        self.b_face.config(text="Обучить заново" if face is not None else "Обучить")

        rd = self.rd
        if not rd["installed"]:
            self.r_rd.set(None, "RustDesk не установлен. Скачайте, установите и нажмите «Настроить».")
            self.b_rd_get.pack(side="left", padx=(6, 0))
        else:
            self.b_rd_get.pack_forget()
            host = paths.load_settings()["rd_host"]
            ok = bool(rd["id"]) and (not host or rd["server"] == host)
            rid = " ".join(rd["id"][i:i + 3] for i in range(0, len(rd["id"]), 3)) or "?"
            self.r_rd.set(ok, f"Сервер {rd['server'] or 'публичный'}. ID этого ноутбука: {rid}" if ok else
                          "Нажмите «Настроить».")

    def refresh_status(self):
        st = self.states
        prot, watch = st.get(paths.TASK_PROTECT), st.get(paths.TASK_WATCH)
        if prot == "Running":
            color, text = GREEN, "Защита работает"
            sub = "Отойдёте от ноутбука - он заблокируется."
            self.toggle.config(text="Выключить защиту")
        elif prot is None:
            color, text, sub = RED, "Программа не установлена", "Запустите установщик."
            self.toggle.config(text="Включить защиту")
        else:
            color, text = RED, "Защита выключена"
            sub = "Ноутбук не блокируется, когда вы отходите."
            self.toggle.config(text="Включить защиту")
        for w in (self.head, self.status, self.substatus, self.status.master):
            w.config(bg=color)
        self.status.config(text=text)
        self.substatus.config(text=sub)

        usb = paths.load_settings()["usb"]
        if not usb:
            self.r_usb.set(None, "Выключено в настройках.")
        elif watch == "Running":
            self.r_usb.set(True, "Работает: во время подключения RustDesk флешки отключаются.")
        else:
            self.r_usb.set(False, "Слежение не запущено. Перезагрузите ноутбук или переустановите программу.")

    def show_log(self, presence, watcher):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.insert("end", "\n".join(presence[-30:]) or "Событий пока нет.")
        if watcher:
            self.log.insert("end", "\n\n--- RustDesk / флешки ---\n" + "\n".join(watcher))
        self.log.see("end")
        self.log.configure(state="disabled")

    # ---------- действия ----------

    def guarded(self, action):
        if self.busy:
            return
        self.busy = True
        self.root.config(cursor="watch")
        self.root.update()
        try:
            action()
        except Exception as e:
            messagebox.showerror(paths.TITLE, str(e), parent=self.root)
        finally:
            self.busy = False
            self.root.config(cursor="")
            self.refresh_static()

    def on_toggle(self):
        def act():
            if self.states.get(paths.TASK_PROTECT) == "Running":
                if not messagebox.askyesno(paths.TITLE, "Выключить защиту?\n\nНоутбук перестанет "
                                           "блокироваться, пока вы снова её не включите.", parent=self.root):
                    return
                system.run(["schtasks", "/Change", "/TN", paths.TASK_PROTECT, "/DISABLE"])
                system.stop_protection()
            else:
                system.run(["schtasks", "/Change", "/TN", paths.TASK_PROTECT, "/ENABLE"])
                system.start_protection()
            self.q.put(("states", system.task_states()))
        self.guarded(act)

    def with_camera(self, action):
        """Камеру держит защита: на время обучения/проверки её останавливаем."""
        was = self.states.get(paths.TASK_PROTECT) == "Running"
        if was:
            system.stop_protection()
            time.sleep(1)
        try:
            return action()
        finally:
            if was:
                system.start_protection()

    def on_enroll(self):
        import enroll
        import face_id
        if not messagebox.askokcancel(paths.TITLE, "Сейчас откроется камера.\n\n"
                                      "Сядьте перед ноутбуком ОДИН, при обычном свете, и делайте то, "
                                      "что написано в окне (около 2 минут).", parent=self.root):
            return

        def act():
            try:
                templates = self.with_camera(lambda: enroll.enroll(self.root))
            except enroll.Cancelled:
                return
            face_id.save_owner(templates)
            if self.states.get(paths.TASK_PROTECT) == "Running":
                system.restart_protection()
            if messagebox.askyesno(paths.TITLE, f"Готово: сохранено {len(templates)} снимков.\n\n"
                                   "Проверить, как программа вас узнаёт?", parent=self.root):
                self.verify(templates)
        self.guarded(act)

    def on_verify(self):
        import face_id
        templates = face_id.load_owner()
        if templates is None:
            messagebox.showinfo(paths.TITLE, "Сначала обучите программу своему лицу.", parent=self.root)
            return
        self.guarded(lambda: self.verify(templates))

    def verify(self, templates):
        import enroll
        own, other = self.with_camera(lambda: enroll.verify(self.root, templates, paths.load_settings()["match"]))
        messagebox.showinfo(paths.TITLE, f"Кадров «свой»: {own}\nКадров «чужой»: {other}\n\n"
                            "Если вас часто называет чужим - обучите заново при хорошем свете "
                            "или сделайте строгость мягче в Настройках.", parent=self.root)

    def on_code(self):
        CodeDialog(self.root, self.after_code)

    def after_code(self):
        if self.states.get(paths.TASK_PROTECT) == "Running":
            self.guarded(system.restart_protection)
        self.refresh_static()

    def on_rustdesk(self):
        RustDeskDialog(self.root, self.rd, lambda: self.q.put(("rd", {
            "installed": system.rustdesk_installed(), "id": system.rustdesk_id(),
            "server": system.rustdesk_server()})))

    def on_save(self):
        try:
            cfg = {"absent_sec": float(self.v_absent.get()), "grace_sec": float(self.v_grace.get()),
                   "match": round(float(self.v_match.get()), 2), "usb": bool(self.v_usb.get())}
        except (tk.TclError, ValueError):
            messagebox.showerror(paths.TITLE, "Проверьте числа в настройках.", parent=self.root)
            return
        if not (0.5 <= cfg["absent_sec"] <= 30 and 1 <= cfg["grace_sec"] <= 15):
            messagebox.showerror(paths.TITLE, "Секунды: блокировка 0,5-30, поворот головы 1-15.",
                                 parent=self.root)
            return

        def act():
            paths.save_settings(cfg)
            system.set_watcher(cfg["usb"])
            if self.states.get(paths.TASK_PROTECT) == "Running":
                system.restart_protection()
            messagebox.showinfo(paths.TITLE, "Настройки сохранены и применены.", parent=self.root)
        self.guarded(act)

    def on_defaults(self):
        d = paths.DEFAULTS
        self.v_absent.set(d["absent_sec"])
        self.v_grace.set(d["grace_sec"])
        self.v_match.set(d["match"])
        self.v_usb.set(d["usb"])
        self.show_match()

    def on_uninstall(self):
        if not messagebox.askyesno(paths.TITLE, "Удалить программу с этого ноутбука?\n\n"
                                   "Защита выключится, флешки включатся, аварийная фраза и "
                                   "снимки лица будут удалены.", icon="warning", parent=self.root):
            return
        system.uninstall()
        messagebox.showinfo(paths.TITLE, "Программа удалена.", parent=self.root)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def tail(path, n):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return [line.rstrip() for line in fh.readlines()[-n:]]
    except OSError:
        return []


class CodeDialog:
    def __init__(self, parent, done):
        import input_guard
        self.done = done
        self.top = tk.Toplevel(parent)
        self.top.title("Аварийная фраза")
        self.top.configure(bg=CARD)
        self.top.transient(parent)
        self.top.grab_set()
        self.top.resizable(False, False)
        f = ttk.Frame(self.top, style="Card.TFrame", padding=18)
        f.pack(fill="both")
        ttk.Label(f, style="Card.TLabel", wraplength=420, text=(
            "Фраза снимает блокировку, если камера вас не узнала. Минимум 6 символов: "
            "английские буквы, цифры, знаки. Не используйте пароль от Windows или почты.")).pack(anchor="w")
        self.a, self.b = tk.StringVar(), tk.StringVar()
        for label, var in (("Фраза:", self.a), ("Ещё раз:", self.b)):
            ttk.Label(f, text=label, style="Card.TLabel").pack(anchor="w", pady=(10, 0))
            e = ttk.Entry(f, textvariable=var, show="•", width=40, font=(FONT, 11))
            e.pack(anchor="w")
            if var is self.a:
                e.focus_set()
        self.show = tk.BooleanVar()
        ttk.Checkbutton(f, text="Показать символы", variable=self.show, style="Card.TCheckbutton",
                        command=self.toggle_show).pack(anchor="w", pady=(6, 0))
        self.entries = [w for w in f.winfo_children() if isinstance(w, ttk.Entry)]
        self.error = ttk.Label(f, style="Card.TLabel", foreground=RED)
        self.error.pack(anchor="w", pady=(6, 0))
        bar = ttk.Frame(f, style="Card.TFrame")
        bar.pack(fill="x", pady=(10, 0))
        ttk.Button(bar, text="Сохранить", style="Accent.TButton", command=self.save).pack(side="right")
        ttk.Button(bar, text="Отмена", command=self.top.destroy).pack(side="right", padx=8)
        self.top.bind("<Return>", lambda e: self.save())
        self.top.update()
        input_guard.set_english_layout()

    def toggle_show(self):
        for e in self.entries:
            e.config(show="" if self.show.get() else "•")

    def save(self):
        import input_guard
        a, b = self.a.get(), self.b.get()
        if len(a) < 6 or not (a.isascii() and a.isprintable()):
            self.error.config(text="Нужно минимум 6 символов: английские буквы, цифры, знаки.")
        elif a != b:
            self.error.config(text="Фразы не совпадают.")
        else:
            input_guard.save_code(a)
            self.top.destroy()
            messagebox.showinfo(paths.TITLE, "Фраза сохранена. Запомните её - "
                                "на диске хранится только её отпечаток, восстановить нельзя.")
            self.done()


class RustDeskDialog:
    def __init__(self, parent, rd, done):
        self.done = done
        self.top = tk.Toplevel(parent)
        self.top.title("RustDesk")
        self.top.configure(bg=CARD)
        self.top.transient(parent)
        self.top.grab_set()
        self.top.resizable(False, False)
        f = ttk.Frame(self.top, style="Card.TFrame", padding=18)
        f.pack(fill="both")
        if not rd["installed"]:
            ttk.Label(f, style="Card.TLabel", wraplength=420, text=(
                "RustDesk не установлен. Скачайте файл rustdesk-...-x86_64.exe, установите его "
                "(кнопка Install в окне RustDesk), затем снова откройте это окно.")).pack(anchor="w")
            ttk.Button(f, text="Открыть страницу загрузки", style="Accent.TButton", command=lambda: webbrowser.open(
                "https://github.com/rustdesk/rustdesk/releases/latest")).pack(anchor="w", pady=(10, 0))
            return
        cfg = paths.load_settings()
        self.host = tk.StringVar(value=cfg["rd_host"])
        self.key = tk.StringVar(value=cfg["rd_key"])
        for label, var in (("Свой сервер RustDesk (необязательно):", self.host),
                           ("Открытый ключ сервера:", self.key)):
            ttk.Label(f, style="Card.TLabel", text=label).pack(anchor="w", pady=(6, 0))
            ttk.Entry(f, textvariable=var, width=48, font=(FONT, 11)).pack(anchor="w")
        ttk.Label(f, style="Card.TLabel", wraplength=420, text=(
            "Постоянный пароль - чтобы к этому ноутбуку можно было подключиться, когда за ним никого нет. "
            "12+ символов. Оставьте пустым, чтобы не менять.")).pack(anchor="w", pady=(10, 0))
        self.pw = tk.StringVar()
        ttk.Entry(f, textvariable=self.pw, show="•", width=40, font=(FONT, 11)).pack(anchor="w", pady=(4, 0))
        self.error = ttk.Label(f, style="Card.TLabel", foreground=RED)
        self.error.pack(anchor="w", pady=(6, 0))
        bar = ttk.Frame(f, style="Card.TFrame")
        bar.pack(fill="x", pady=(10, 0))
        ttk.Button(bar, text="Применить", style="Accent.TButton", command=self.apply).pack(side="right")
        ttk.Button(bar, text="Отмена", command=self.top.destroy).pack(side="right", padx=8)

    def apply(self):
        pw = self.pw.get()
        if pw and len(pw) < 12:
            self.error.config(text="Пароль - минимум 12 символов.")
            return
        try:
            self.top.config(cursor="watch")
            self.top.update()
            paths.save_settings({"rd_host": self.host.get().strip(), "rd_key": self.key.get().strip()})
            system.rustdesk_apply(pw)
        except Exception as e:
            self.error.config(text=str(e))
            self.top.config(cursor="")
            return
        self.top.destroy()
        messagebox.showinfo(paths.TITLE, "RustDesk настроен. Через несколько секунд внизу окна "
                            "RustDesk должно появиться «Готово / Ready».")
        self.done()
