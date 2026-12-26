$ErrorActionPreference="Stop"
Set-Location $PSScriptRoot
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip=Join-Path $PSScriptRoot 'build/app.zip'
if(Test-Path $zip){Remove-Item -LiteralPath $zip}
[IO.Compression.ZipFile]::CreateFromDirectory("$PSScriptRoot\dist\Xiaoling",$zip,[IO.Compression.CompressionLevel]::Fastest,$false)
& "$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /win32icon:assets/xiaoling.ico /reference:System.IO.Compression.dll /reference:System.IO.Compression.FileSystem.dll /resource:build/app.zip,app.zip /out:dist/Xiaoling-Setup.exe Installer.cs
if($LASTEXITCODE){throw 'Installer build failed'}
