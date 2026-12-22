"""Установка, задачи планировщика, состояние защиты и настройка RustDesk. Нужны права администратора."""

import base64
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import winreg
from xml.sax.saxutils import escape

import paths

NO_WINDOW = 0x08000000
UNINSTALL_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\LaptopGuard"


def run(cmd, timeout=60):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                          creationflags=NO_WINDOW, timeout=timeout)


def powershell(script, timeout=60):
    return run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], timeout)


def is_admin():
    return bool(ctypes.windll.shell32.IsUserAnAdmin())


def is_installed_copy():
    return paths.FROZEN and os.path.normcase(sys.executable) == os.path.normcase(paths.INSTALLED_EXE)


def interactive_user():
    out = powershell("(Get-CimInstance Win32_ComputerSystem).UserName").stdout.strip()
    return out or f"{os.environ.get('USERDOMAIN')}\\{os.environ.get('USERNAME')}"


# ---------------- задачи планировщика ----------------

def _task_xml(trigger, principal, command, arguments, workdir):
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>{paths.TITLE}</Description></RegistrationInfo>
  <Triggers>{trigger}</Triggers>
  <Principals><Principal id="Author">{principal}</Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <RestartOnFailure><Interval>PT1M</Interval><Count>999</Count></RestartOnFailure>
    <IdleSettings><StopOnIdleEnd>false</StopOnIdleEnd><RestartOnIdle>false</RestartOnIdle></IdleSettings>
  </Settings>
  <Actions Context="Author"><Exec>
    <Command>{escape(command)}</Command>
    <Arguments>{escape(arguments, {'"': "&quot;"})}</Arguments>
    <WorkingDirectory>{escape(workdir)}</WorkingDirectory>
  </Exec></Actions>
</Task>"""


def _register(name, xml):
    fd, path = tempfile.mkstemp(suffix=".xml")
    with os.fdopen(fd, "w", encoding="utf-16") as fh:
        fh.write(xml)
    try:
        r = run(["schtasks", "/Create", "/TN", name, "/XML", path, "/F"])
        if r.returncode != 0:
            raise RuntimeError(f"Не удалось создать задачу {name}: {r.stderr.strip() or r.stdout.strip()}")
    finally:
        os.remove(path)


def register_tasks(user):
    exe, *args = paths.self_command("--run")
    _register(paths.TASK_PROTECT, _task_xml(
        f"<LogonTrigger><Enabled>true</Enabled><UserId>{escape(user)}</UserId></LogonTrigger>",
        f"<UserId>{escape(user)}</UserId><LogonType>InteractiveToken</LogonType>"
        "<RunLevel>HighestAvailable</RunLevel>",
        exe, " ".join(f'"{a}"' for a in args), paths.DATA_DIR))
    watcher = os.path.join(paths.INSTALL_DIR, "scripts", "Watch-RustDeskSession.ps1")
    _register(paths.TASK_WATCH, _task_xml(
        "<BootTrigger><Enabled>true</Enabled></BootTrigger>",
        "<UserId>S-1-5-18</UserId><RunLevel>HighestAvailable</RunLevel>",
        "powershell.exe",
        f'-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{watcher}" -DataDir "{paths.DATA_DIR}"',
        paths.DATA_DIR))


def task_states():
    """{имя задачи: Running / Ready / Disabled / None}."""
    names = [paths.TASK_PROTECT, paths.TASK_WATCH]
    quoted = ",".join(f"'{n}'" for n in names)
    r = powershell(f"Get-ScheduledTask -TaskName {quoted} -ErrorAction SilentlyContinue | "
                   "ForEach-Object { $_.TaskName + '=' + $_.State }")
    states = dict.fromkeys(names)
    for line in r.stdout.splitlines():
        name, _, state = line.strip().partition("=")
        if name in states:
            states[name] = state
    return states


def _kill_protection():
    # процессы защиты, оставшиеся после остановки задачи
    powershell("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*--run*' -and "
               "($_.Name -eq 'LaptopGuard.exe' -or $_.CommandLine -like '*app.py*') } | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")


def stop_protection():
    run(["schtasks", "/End", "/TN", paths.TASK_PROTECT])
    time.sleep(1)
    _kill_protection()
    for flag in (paths.AWAY_FLAG,):
        try:
            os.remove(flag)
        except OSError:
            pass
    if not _flag_fresh(paths.SESSION_FLAG):
        set_usb(True)


def start_protection():
    r = run(["schtasks", "/Run", "/TN", paths.TASK_PROTECT])
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip())


def restart_protection():
    stop_protection()
    start_protection()


def set_watcher(enabled):
    run(["schtasks", "/Change", "/TN", paths.TASK_WATCH, "/ENABLE" if enabled else "/DISABLE"])
    if enabled:
        run(["schtasks", "/Run", "/TN", paths.TASK_WATCH])
    else:
        run(["schtasks", "/End", "/TN", paths.TASK_WATCH])
        set_usb(True)


def _flag_fresh(path):
    try:
        return time.time() - os.path.getmtime(path) < 30
    except OSError:
        return False


def set_usb(enable):
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\USBSTOR",
                            0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, "Start", 0, winreg.REG_DWORD, 3 if enable else 4)
    except OSError:
        pass


# ---------------- установка и удаление ----------------

def _secure_data_dir():
    os.makedirs(paths.DATA_DIR, exist_ok=True)
    # администраторы и SYSTEM - всё, пользователи - только чтение
    run(["icacls", paths.DATA_DIR, "/inheritance:r", "/grant:r", "*S-1-5-32-544:(OI)(CI)F",
         "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-545:(OI)(CI)RX", "/Q"])


def _shortcut(path, target, args=""):
    powershell(f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{path}');"
               f"$s.TargetPath='{target}';$s.Arguments='{args}';$s.IconLocation='{target},0';$s.Save()")


def _shortcut_paths():
    programs = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"),
                            r"Microsoft\Windows\Start Menu\Programs")
    desktop = os.path.join(os.environ.get("PUBLIC", r"C:\Users\Public"), "Desktop")
    return [os.path.join(programs, paths.TITLE + ".lnk"), os.path.join(desktop, paths.TITLE + ".lnk")]


def install(log, desktop_icon=True):
    if not paths.FROZEN:
        raise RuntimeError("Установка доступна только из собранного LaptopGuard.exe")
    user = interactive_user()
    log(f"Пользователь: {user}")
    states = task_states()
    if states.get(paths.TASK_PROTECT):
        log("Найдена прежняя версия - останавливаю.")
        run(["schtasks", "/End", "/TN", paths.TASK_WATCH])
        stop_protection()
    # открытое окно программы держит файл LaptopGuard.exe - закрываем
    me = os.getpid()
    powershell(f"Get-CimInstance Win32_Process -Filter \"Name='LaptopGuard.exe'\" | Where-Object {{ "
               f"$_.ProcessId -ne {me} -and $_.ProcessId -ne {os.getppid()} }} | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    time.sleep(1)

    os.makedirs(os.path.join(paths.INSTALL_DIR, "scripts"), exist_ok=True)
    for _ in range(10):
        try:
            shutil.copy2(sys.executable, paths.INSTALLED_EXE)
            break
        except PermissionError:
            time.sleep(1)
    else:
        raise RuntimeError("Не удалось заменить LaptopGuard.exe - он ещё запущен.")
    for name in os.listdir(paths.SCRIPTS):
        shutil.copy2(os.path.join(paths.SCRIPTS, name), os.path.join(paths.INSTALL_DIR, "scripts", name))
    log(f"Файлы скопированы в {paths.INSTALL_DIR}")

    _secure_data_dir()
    if not os.path.exists(paths.SETTINGS_FILE):
        paths.save_settings(paths.DEFAULTS)
    log(f"Папка данных: {paths.DATA_DIR}")

    old = paths.self_command
    paths.self_command = lambda *a: [paths.INSTALLED_EXE, *a]
    try:
        register_tasks(user)
    finally:
        paths.self_command = old
    log("Автозапуск настроен.")

    menu, desktop = _shortcut_paths()
    _shortcut(menu, paths.INSTALLED_EXE)
    if desktop_icon:
        _shortcut(desktop, paths.INSTALLED_EXE)
    with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_KEY) as key:
        for name, value in {"DisplayName": paths.TITLE, "DisplayVersion": paths.VERSION,
                            "Publisher": paths.APP_NAME, "DisplayIcon": paths.INSTALLED_EXE,
                            "InstallLocation": paths.INSTALL_DIR,
                            "UninstallString": f'"{paths.INSTALLED_EXE}" --uninstall'}.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
    log("Ярлыки созданы.")

    run(["schtasks", "/Run", "/TN", paths.TASK_WATCH])
    if paths.load_settings()["usb"] is False:
        set_watcher(False)


def uninstall(keep_data=False):
    for name in (paths.TASK_WATCH, paths.TASK_PROTECT):
        run(["schtasks", "/End", "/TN", name])
    _kill_protection()
    for name in (paths.TASK_WATCH, paths.TASK_PROTECT):
        run(["schtasks", "/Delete", "/TN", name, "/F"])
    set_usb(True)
    for link in _shortcut_paths():
        try:
            os.remove(link)
        except OSError:
            pass
    try:
        winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_KEY)
    except OSError:
        pass
    targets = [paths.INSTALL_DIR] + ([] if keep_data else [paths.DATA_DIR])
    # exe сейчас запущен - папку удалит cmd через несколько секунд после выхода
    rm = " & ".join(f'rmdir /s /q "{t}"' for t in targets)
    subprocess.Popen(f'cmd /c ping -n 4 127.0.0.1 >nul & {rm}', creationflags=NO_WINDOW,
                     cwd=os.environ.get("SystemRoot", "C:\\Windows"))


# ---------------- RustDesk ----------------

RUSTDESK_EXE = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "RustDesk", "rustdesk.exe")
RUSTDESK_CONFIGS = [
    os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                 r"ServiceProfiles\LocalService\AppData\Roaming\RustDesk\config\RustDesk2.toml"),
    os.path.join(os.environ.get("APPDATA", ""), r"RustDesk\config\RustDesk2.toml"),
]


def rustdesk_installed():
    return os.path.exists(RUSTDESK_EXE)


def rustdesk_id():
    if not rustdesk_installed():
        return ""
    try:
        out = run([RUSTDESK_EXE, "--get-id"], timeout=15).stdout.strip()
    except subprocess.TimeoutExpired:
        return ""
    return out if out.isdigit() else ""


def rustdesk_server():
    """Адрес ID-сервера из настроек RustDesk (служба или пользователь) или ''."""
    for path in RUSTDESK_CONFIGS:
        try:
            text = open(path, encoding="utf-8").read()
        except OSError:
            continue
        m = re.search(r"^custom-rendezvous-server\s*=\s*'([^']*)'", text, re.M)
        if m:
            return m.group(1)
    return ""


def rustdesk_config_string(host, key):
    """Строка «Экспорт настроек сервера» RustDesk: base64 от JSON, записанный задом наперёд."""
    data = json.dumps({"host": host, "relay": host, "api": "", "key": key}, separators=(",", ":"))
    return base64.b64encode(data.encode()).decode()[::-1]


def rustdesk_apply(password=""):
    """Прописывает свой сервер (если он задан в настройках) и постоянный пароль."""
    if not rustdesk_installed():
        raise RuntimeError("RustDesk не установлен.")
    cfg = paths.load_settings()
    if cfg["rd_host"]:
        r = run([RUSTDESK_EXE, "--config", rustdesk_config_string(cfg["rd_host"], cfg["rd_key"])], timeout=30)
        if r.returncode not in (0, None):
            raise RuntimeError(f"RustDesk не принял настройки (код {r.returncode}).")
    if password:
        r = run([RUSTDESK_EXE, "--password", password], timeout=30)
        if r.returncode not in (0, None):
            raise RuntimeError(f"RustDesk не принял пароль (код {r.returncode}).")
