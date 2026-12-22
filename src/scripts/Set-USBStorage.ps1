# Включает/выключает USB flash-накопители (USBSTOR).
# Не трогает USB keyboard/mouse классы отдельно — если к ноуту подключена
# внешняя USB-мышь/клавиатура, они тоже могут отвалиться. Встроенные
# клавиатура/тачпад ноутбука не используют USBSTOR и не затрагиваются.
#
# Использование:
#   .\Set-USBStorage.ps1 -Disable
#   .\Set-USBStorage.ps1 -Enable
#
# Требует запуска от администратора.

param(
    [switch]$Disable,
    [switch]$Enable
)

$regPath = "HKLM:\SYSTEM\CurrentControlSet\Services\USBSTOR"

if (-not (Test-Path $regPath)) {
    Write-Error "Не найден раздел реестра USBSTOR. Скрипт запущен не от администратора?"
    exit 1
}

if ($Disable) {
    Set-ItemProperty -Path $regPath -Name "Start" -Value 4
    Write-Output "USB-накопители отключены."
}
elseif ($Enable) {
    Set-ItemProperty -Path $regPath -Name "Start" -Value 3
    Write-Output "USB-накопители включены."
}
else {
    Write-Error "Укажите -Disable или -Enable."
    exit 1
}
