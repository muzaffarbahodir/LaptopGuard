# Скачивает модели распознавания лиц из OpenCV Zoo и проверяет их SHA-256.
$ErrorActionPreference = "Stop"
$dir = Join-Path $PSScriptRoot "src\models"
New-Item -ItemType Directory -Force $dir | Out-Null
$base = "https://github.com/opencv/opencv_zoo/raw/main/models"
$models = @(
    @{ path = "face_detection_yunet/face_detection_yunet_2023mar.onnx"; sha = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4" },
    @{ path = "face_recognition_sface/face_recognition_sface_2021dec.onnx"; sha = "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79" }
)
foreach ($m in $models) {
    $file = Join-Path $dir (Split-Path $m.path -Leaf)
    if ((Test-Path $file) -and (Get-FileHash $file).Hash -eq $m.sha) { continue }
    Write-Host "Скачиваю $($m.path)"
    $ProgressPreference = "SilentlyContinue"
    Invoke-WebRequest "$base/$($m.path)" -OutFile $file -UseBasicParsing
    if ((Get-FileHash $file).Hash -ne $m.sha) {
        Remove-Item $file
        throw "Контрольная сумма не совпала: $($m.path)"
    }
}
