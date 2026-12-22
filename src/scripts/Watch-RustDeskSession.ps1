# Следит за rustdesk.exe: как только появляется "лишнее" сетевое соединение
# (не штатный heartbeat к ID-серверу на порту 21116) - считает, что идёт
# активное удалённое управление, и отключает USB-накопители.
# Как только таких соединений нет N проверок подряд - включает обратно.
#
# ВАЖНО: это эвристика, не официальный API RustDesk. Нужно проверить своими
# руками, прежде чем полагаться на неё.
#
# Запускать от администратора, постоянно, как задачу планировщика при старте системы.

param([string]$DataDir = "$env:ProgramData\LaptopGuard")

$ErrorActionPreference = "SilentlyContinue"

$heartbeatPort = 21116
$checkIntervalSec = 5
$offDebounceChecks = 3   # сколько проверок подряд без сессии, прежде чем включить USB обратно
$logFile = Join-Path $DataDir "watcher.log"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$usbScript = Join-Path $scriptDir "Set-USBStorage.ps1"

New-Item -ItemType Directory -Force -Path (Split-Path $logFile) | Out-Null

# Общие с protection.py отметки: кто сейчас требует держать USB выключенными
$sessionFlag = Join-Path (Split-Path $logFile) "session.flag"   # пишет этот скрипт
$awayFlag    = Join-Path (Split-Path $logFile) "away.flag"      # пишет фоновая защита
Remove-Item $sessionFlag -Force

function Test-Away {
    $f = Get-Item $awayFlag
    return [bool]($f -and ((Get-Date) - $f.LastWriteTime).TotalSeconds -lt 30)
}

function Log($msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $msg
    Add-Content -Path $logFile -Value $line
}

function Test-ActiveSession {
    $procs = Get-Process -Name "rustdesk*" -ErrorAction SilentlyContinue
    if (-not $procs) { return $false }
    $pids = $procs.Id

    $tcp = Get-NetTCPConnection -State Established -ErrorAction SilentlyContinue |
        Where-Object { $pids -contains $_.OwningProcess -and $_.RemotePort -ne $heartbeatPort }

    if ($tcp) { return $true }
    return $false
}

$currentlyBlocked = $false
$offStreak = 0

Log "Watcher started."

while ($true) {
    $active = Test-ActiveSession

    if ($active) {
        $offStreak = 0
        if (-not $currentlyBlocked) {
            & powershell -NoProfile -ExecutionPolicy Bypass -File $usbScript -Disable
            Log "Session detected -> USB storage disabled."
            $currentlyBlocked = $true
        }
    }
    else {
        if ($currentlyBlocked) {
            $offStreak++
            if ($offStreak -ge $offDebounceChecks) {
                Remove-Item $sessionFlag -Force
                if (Test-Away) {
                    Log "No session, but nobody at the camera -> USB storage stays disabled."
                }
                else {
                    & powershell -NoProfile -ExecutionPolicy Bypass -File $usbScript -Enable
                    Log "No session for $offDebounceChecks checks -> USB storage enabled."
                }
                $currentlyBlocked = $false
                $offStreak = 0
            }
        }
    }

    if ($currentlyBlocked) { Set-Content -Path $sessionFlag -Value "1" }

    Start-Sleep -Seconds $checkIntervalSec
}
