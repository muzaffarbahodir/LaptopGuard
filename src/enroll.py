"""Окно обучения лицу владельца и окно проверки узнавания (поверх панели управления)."""

import time
import tkinter as tk

import cv2
import numpy as np

import face_id

POSES = [
    "Смотрите прямо в камеру",
    "Чуть поверните голову ВЛЕВО",
    "Чуть поверните голову ВПРАВО",
    "Поверните голову ВЛЕВО сильнее",
    "Поверните голову ВПРАВО сильнее",
    "Чуть поднимите подбородок",
    "Опустите взгляд, как будто смотрите на клавиатуру",
    "Наклоните голову к плечу: влево, потом вправо",
    "Сядьте ближе к экрану",
    "Откиньтесь подальше",
]
SAMPLES_PER_POSE = 8
PREPARE_SEC = 2.5
POSE_TIMEOUT_SEC = 20
MIN_TEMPLATES = 40


class Cancelled(Exception):
    pass


class CameraWindow:
    def __init__(self, parent, title):
        self.closed = False
        self.top = tk.Toplevel(parent)
        self.top.title(title)
        self.top.configure(bg="white")
        self.top.attributes("-topmost", True)
        self.top.protocol("WM_DELETE_WINDOW", self.close)
        self.top.grab_set()
        self.title = tk.Label(self.top, font=("Segoe UI", 15, "bold"), bg="white", wraplength=640)
        self.title.pack(pady=(12, 0))
        self.text = tk.Label(self.top, font=("Segoe UI", 13), bg="white", wraplength=640, height=2)
        self.text.pack()
        self.view = tk.Label(self.top, bg="white")
        self.view.pack(padx=12)
        self.bar = tk.Canvas(self.top, height=10, bg="#e5e7eb", highlightthickness=0)
        self.bar.pack(fill="x", padx=12, pady=(8, 4))
        tk.Button(self.top, text="Отмена", font=("Segoe UI", 11), command=self.close).pack(pady=(4, 12))

    def close(self):
        self.closed = True

    def show(self, frame, title, text, color="#111827", progress=None):
        if self.closed:
            raise Cancelled
        small = cv2.resize(frame, (640, int(frame.shape[0] * 640 / frame.shape[1])))
        ok, ppm = cv2.imencode(".ppm", cv2.flip(small, 1))   # зеркально, как в зеркале
        if ok:
            self.photo = tk.PhotoImage(data=ppm.tobytes(), format="PPM")
            self.view.config(image=self.photo)
        self.title.config(text=title)
        self.text.config(text=text, fg=color)
        if progress is not None:
            w = self.bar.winfo_width()
            self.bar.delete("all")
            self.bar.create_rectangle(0, 0, int(w * progress), 10, fill="#2563eb", width=0)
        self.top.update()

    def destroy(self):
        try:
            self.top.grab_release()
            self.top.destroy()
        except tk.TclError:
            pass


def open_camera():
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not cap.isOpened():
        raise RuntimeError("Камера недоступна. Закройте Zoom, Teams и другие программы с камерой.")
    return cap


def read(cap):
    deadline = time.time() + 5
    while time.time() < deadline:
        ok, frame = cap.read()
        if ok:
            return frame
        time.sleep(0.1)
    raise RuntimeError("Камера не отдаёт кадры.")


def enroll(parent):
    """Ведёт по позам и возвращает отпечатки лица. Cancelled - окно закрыли."""
    cap = open_camera()
    win = CameraWindow(parent, "Обучение лицу владельца")
    try:
        templates = []
        total = len(POSES) * SAMPLES_PER_POSE
        for number, pose in enumerate(POSES, 1):
            title = f"Шаг {number} из {len(POSES)}: {pose}"
            start = time.time()
            while time.time() - start < PREPARE_SEC:
                win.show(read(cap), title, "Приготовьтесь...", progress=len(templates) / total)
            got, last, start = 0, 0.0, time.time()
            while got < SAMPLES_PER_POSE and time.time() - start < POSE_TIMEOUT_SEC:
                frame = read(cap)
                faces = face_id.find_faces(frame)
                note, color = "Снимаю... держите голову так", "#2563eb"
                if len(faces) > 1:
                    note, color = "В кадре должно быть только ОДНО лицо!", "#dc2626"
                elif not faces:
                    note, color = "Лицо не найдено - посмотрите в камеру", "#dc2626"
                elif faces[0][2] < 70:
                    note, color = "Слишком далеко - подвиньтесь ближе", "#dc2626"
                elif time.time() - last >= 0.25:
                    templates.append(face_id.embed(frame, faces[0]))
                    got, last = got + 1, time.time()
                win.show(frame, title, note, color, len(templates) / total)
        if len(templates) < MIN_TEMPLATES:
            raise RuntimeError(f"Получилось мало снимков ({len(templates)} из {total}). "
                               "Сядьте при хорошем свете и повторите.")
        return np.array(templates, dtype=np.float32)
    finally:
        cap.release()
        win.destroy()


def verify(parent, templates, match, seconds=30):
    """Показывает в реальном времени: свой / чужой. Возвращает (свои кадры, чужие кадры)."""
    cap = open_camera()
    win = CameraWindow(parent, "Проверка узнавания")
    own = other = 0
    try:
        start = time.time()
        while time.time() - start < seconds:
            frame = read(cap)
            present, score = face_id.look(frame, templates)
            if not present:
                verdict, color = "Лица нет", "#6b7280"
            elif score >= match:
                verdict, color = f"СВОЙ - откроет (сходство {score:.2f})", "#16a34a"
                own += 1
            else:
                verdict, color = f"ЧУЖОЙ - не откроет (сходство {score:.2f})", "#dc2626"
                other += 1
            left = int(seconds - (time.time() - start))
            win.show(frame, f"Проверка: осталось {left} с",
                     f"{verdict}\nСядьте сами, потом пусть сядет другой человек.", color,
                     (time.time() - start) / seconds)
    except Cancelled:
        pass
    finally:
        cap.release()
        win.destroy()
    return own, other
