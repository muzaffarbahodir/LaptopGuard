# Builds dist\LaptopGuard-Setup.exe (one file: installer, control panel and protection).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    python -m venv .venv
    & $py -m pip install -r requirements.txt
}
& .\get_models.ps1
& $py make_icon.py
& $py -m PyInstaller --noconfirm --clean --onefile --windowed --uac-admin `
    --name LaptopGuard --icon "$PSScriptRoot\src\icon.ico" `
    --add-data "$PSScriptRoot\src\models;models" --add-data "$PSScriptRoot\src\scripts;scripts" --add-data "$PSScriptRoot\src\icon.ico;." `
    --exclude-module matplotlib --exclude-module PIL `
    --distpath dist --workpath build --specpath build src\app.py
if ($LASTEXITCODE -ne 0) { throw "build failed" }
Copy-Item dist\LaptopGuard.exe dist\LaptopGuard-Setup.exe -Force
Get-Item dist\LaptopGuard-Setup.exe | Select-Object Name, @{n = "MB"; e = { [math]::Round($_.Length / 1MB, 1) } }
