$env:PYTHONNOUSERSITE="1"
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
 $python=if(Test-Path .venv/Scripts/python.exe){".venv/Scripts/python.exe"}else{".venv/python.exe"}
& $python -m PyInstaller --noconfirm --windowed --onedir --contents-directory . --icon assets/xiaoling.ico --name Xiaoling --collect-all vosk --collect-data _sounddevice_data --hidden-import pyautogui --hidden-import pywinauto --add-data "ui_v2/icons/ant;ui_v2/icons/ant" --add-data "assets;assets" --add-data "browser_extension;browser_extension" --add-data "defaults;config" --add-data "para_runner.py;." --add-data "core/personal.py;core" --add-data "core/parser.py;core" --add-data "models/vosk-model-small-cn-0.22;models/vosk-model-small-cn-0.22" main_v2.py
if ($LASTEXITCODE) {throw 'Build failed'}
$notices=New-Item -Force -ItemType Directory dist/Xiaoling/notices
Get-ChildItem .venv/Lib/site-packages/*.dist-info -Directory | ForEach-Object {
 $dest=Join-Path $notices.FullName $_.Name
 Get-ChildItem $_.FullName -Filter 'LICENSE*' | ForEach-Object {
  New-Item -Force -ItemType Directory $dest | Out-Null
  Copy-Item -LiteralPath $_.FullName -Destination $dest -Recurse -Force
 }
}
Copy-Item THIRD_PARTY.md dist/Xiaoling

