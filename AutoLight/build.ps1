# AutoLight derleme: exe + kurulum dosyası (Output\AutoLight-Setup.exe) üretir. Windows + Python 3.10+ gerekir.
# OpenRGB motoru: vendor\OpenRGB klasörüne açın VEYA $env:OPENRGB_URL (zip adresi) verin.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$ver = (Select-String -Path AutoLight.py -Pattern '^APP_VERSION\s*=\s*"(.+)"').Matches[0].Groups[1].Value
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --clean --windowed --name AutoLight --hidden-import pystray._win32 `
  --collect-submodules pycaw --collect-submodules comtypes AutoLight.py
if (-not (Test-Path "vendor\OpenRGB\OpenRGB.exe")) {
  if (-not $env:OPENRGB_URL) { throw "vendor\OpenRGB\OpenRGB.exe yok. OpenRGB'yi (openrgb.org) bu klasöre açın veya OPENRGB_URL verin." }
  Invoke-WebRequest $env:OPENRGB_URL -OutFile openrgb.zip
  Expand-Archive openrgb.zip -DestinationPath vendor\_tmp -Force
  $exe = Get-ChildItem vendor\_tmp -Recurse -Filter OpenRGB.exe | Select-Object -First 1
  New-Item -ItemType Directory -Force vendor\OpenRGB | Out-Null
  Copy-Item "$($exe.DirectoryName)\*" vendor\OpenRGB -Recurse -Force
}
Copy-Item vendor\OpenRGB dist\AutoLight\OpenRGB -Recurse -Force
$iscc = @("$env:ProgramFiles(x86)\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 kurulu değil (jrsoftware.org)." }
& $iscc "/DAppVer=$ver" installer.iss
Write-Host "Hazır: Output\AutoLight-Setup.exe"
