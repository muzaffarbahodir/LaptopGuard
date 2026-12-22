# Third-party components

The models are not stored in this repository. `get_models.ps1` downloads them from [OpenCV Zoo](https://github.com/opencv/opencv_zoo). If you distribute a built exe, it contains them, so include their license texts.

| Component | License |
|---|---|
| [YuNet face detection](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) | MIT, (c) 2020 Shiqi Yu |
| [SFace face recognition](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) | Apache 2.0 |
| [OpenCV](https://github.com/opencv/opencv-python) | Apache 2.0 (the Python packaging is MIT) |
| [NumPy](https://github.com/numpy/numpy) | BSD 3-Clause |
| [PyInstaller](https://github.com/pyinstaller/pyinstaller) (build only) | GPL 2.0 with a bootloader exception |

RustDesk is not included. It is an optional program the user installs separately.
