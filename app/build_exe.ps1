# Rebuild the standalone exe:  .\build_exe.ps1
# Produces: dist\CodeStudio\CodeStudio.exe  (PyInstaller onedir, --noconsole)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

Write-Host '== PyInstaller build =='
python -m PyInstaller --noconfirm --noconsole --onedir --name CodeStudio --paths . main.py

Write-Host '== copying config/ next to the exe (program reads config/fanuc_syntax.json from cwd) =='
Copy-Item -Path 'config' -Destination 'dist\CodeStudio\config' -Recurse -Force

Write-Host '== cleaning build artifacts =='
Remove-Item -Path 'build' -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path 'CodeStudio.spec' -Force -ErrorAction SilentlyContinue

$exe = Join-Path $PSScriptRoot 'dist\CodeStudio\CodeStudio.exe'
if (Test-Path $exe) {
    $size = [math]::Round(((Get-ChildItem (Split-Path $exe) -Recurse -File | Measure-Object Length -Sum).Sum / 1MB), 1)
    Write-Host "OK: $exe  (folder $size MB)"
} else {
    Write-Host 'FAILED: exe not produced'
    exit 1
}
