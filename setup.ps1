$ErrorActionPreference="Stop"
Set-Location $PSScriptRoot
if(!(Test-Path .venv/Scripts/python.exe) -and !(Test-Path .venv/python.exe)){
 py -3.11 -m venv .venv
}
$python=if(Test-Path .venv/Scripts/python.exe){".venv/Scripts/python.exe"}else{".venv/python.exe"}
& $python -m pip install -r requirements.txt
if($LASTEXITCODE){throw "Dependency installation failed"}
New-Item -Type Directory -Force config,models |Out-Null
Get-ChildItem defaults/*.json |ForEach-Object {if(!(Test-Path "config/$($_.Name)")){Copy-Item $_.FullName config}}
if(!(Test-Path models/vosk-model-small-cn-0.22/am/final.mdl)){
 Invoke-WebRequest 'https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip' -OutFile models/small.zip
 if((Get-FileHash models/small.zip).Hash -ne '3AF8B0E7E0F835AE9D414CE5DF580237A3CFB08D586C9FBBB0F7FF29AD5B14BA'){throw "Model checksum failed"}
 Expand-Archive models/small.zip models -Force
}
