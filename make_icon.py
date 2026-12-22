"""Рисует значок программы (щит с замком) в src/icon.ico: PNG-кадры внутри ICO."""
import struct

import cv2
import numpy as np


def draw(size):
    s = size * 4                      # рисуем крупнее и уменьшаем - сглаживание
    img = np.zeros((s, s, 4), np.uint8)
    shield = np.array([[0.5, 0.06], [0.88, 0.2], [0.84, 0.58], [0.5, 0.95], [0.16, 0.58], [0.12, 0.2]]) * s
    cv2.fillPoly(img, [shield.astype(np.int32)], (235, 99, 37, 255))           # синий #2563eb (BGR)
    body = (np.array([[0.33, 0.45], [0.67, 0.75]]) * s).astype(int)
    cv2.circle(img, (s // 2, int(0.45 * s)), int(0.12 * s), (255, 255, 255, 255), int(0.05 * s))
    cv2.rectangle(img, tuple(body[0]), tuple(body[1]), (255, 255, 255, 255), -1)
    cv2.circle(img, (s // 2, int(0.58 * s)), int(0.035 * s), (235, 99, 37, 255), -1)
    return cv2.resize(img, (size, size), interpolation=cv2.INTER_AREA)


sizes = [16, 24, 32, 48, 64, 128, 256]
pngs = [cv2.imencode(".png", draw(n))[1].tobytes() for n in sizes]
header = struct.pack("<HHH", 0, 1, len(sizes))
offset = 6 + 16 * len(sizes)
entries = b""
for n, data in zip(sizes, pngs):
    entries += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(data), offset)
    offset += len(data)
with open("src/icon.ico", "wb") as fh:
    fh.write(header + entries + b"".join(pngs))
cv2.imwrite("icon_preview.png", draw(256))
print("icon.ico")
