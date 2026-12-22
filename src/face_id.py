"""Узнавание владельца: YuNet находит лица, SFace сравнивает их с сохранёнными отпечатками."""

import os

import cv2
import numpy as np

import paths

DETECTOR_PATH = os.path.join(paths.MODELS, "face_detection_yunet_2023mar.onnx")
RECOGNIZER_PATH = os.path.join(paths.MODELS, "face_recognition_sface_2021dec.onnx")

SCORE_THRESHOLD = 0.6   # уверенность YuNet (меньше - чаще "видит" лицо)

detector = cv2.FaceDetectorYN.create(DETECTOR_PATH, "", (320, 320), SCORE_THRESHOLD)
recognizer = cv2.FaceRecognizerSF.create(RECOGNIZER_PATH, "")


def find_faces(frame):
    detector.setInputSize((frame.shape[1], frame.shape[0]))
    _, faces = detector.detect(frame)
    return [] if faces is None else list(faces)


def embed(frame, face):
    feature = recognizer.feature(recognizer.alignCrop(frame, face)).flatten()
    return feature / np.linalg.norm(feature)


def load_owner(path=None):
    """Отпечатки владельца (N x 128) или None, если обучения не было."""
    try:
        with np.load(path or paths.OWNER_FILE, allow_pickle=False) as data:
            return data["templates"]
    except (OSError, KeyError, ValueError):
        return None


def save_owner(templates, path=None):
    os.makedirs(paths.DATA_DIR, exist_ok=True)
    with open(path or paths.OWNER_FILE, "wb") as fh:
        np.savez(fh, templates=np.asarray(templates, dtype=np.float32))


def look(frame, templates):
    """(есть ли лицо, лучшее сходство с владельцем среди всех лиц в кадре)."""
    faces = find_faces(frame)
    if not faces or templates is None:
        return bool(faces), 0.0
    return True, max(float(np.max(templates @ embed(frame, f))) for f in faces)
