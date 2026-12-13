# Builds the standalone Windows executable for the Maktaba Jibreel Data Extract app.
#
#   powershell -ExecutionPolicy Bypass -File build_exe.ps1
#
# Output: <repository>\dist\MaktabaJibreelExtract.exe  (single file, no Python required)

$ErrorActionPreference = 'Stop'

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Split-Path -Parent (Split-Path -Parent $here)
$dist = Join-Path $repo 'dist'
$work = Join-Path $env:TEMP 'mj_pyinstaller_build'

Write-Host "Application : $here"
Write-Host "Output      : $dist"

python -m pip install --quiet --upgrade pyinstaller | Out-Null

Push-Location $here
try {
    python -m PyInstaller --noconfirm --clean --distpath $dist --workpath $work 'MaktabaJibreelExtract.spec'
} finally {
    Pop-Location
}

$exe = Join-Path $dist 'MaktabaJibreelExtract.exe'
if (-not (Test-Path $exe)) {
    throw "Build failed: $exe was not created."
}

$sizeMb = [math]::Round((Get-Item $exe).Length / 1MB, 1)
Write-Host "Built $exe ($sizeMb MB)"

$log = Join-Path $env:TEMP 'maktaba_jibreel_selftest.log'
if (Test-Path $log) { Remove-Item $log -Force }

Write-Host 'Running --selftest...'
# The app is a windowed (GUI subsystem) executable, so Start-Process -Wait is required.
$proc = Start-Process -FilePath $exe -ArgumentList '--selftest' -Wait -PassThru
if ($proc.ExitCode -ne 0) {
    throw "Self-test failed with exit code $($proc.ExitCode)"
}

if (Test-Path $log) {
    Get-Content $log
} else {
    throw 'Self-test produced no log file.'
}

# Keep the dist folder clean (the app writes settings.json next to the EXE on exit)
$selftestSettings = Join-Path $dist 'settings.json'
if (Test-Path $selftestSettings) { Remove-Item $selftestSettings -Force }

# Mirror the build to the repository root for easy access
$rootCopy = Join-Path $repo 'MaktabaJibreelExtract.exe'
Copy-Item $exe $rootCopy -Force
Write-Host "Root copy : $rootCopy"

Write-Host 'OK'
