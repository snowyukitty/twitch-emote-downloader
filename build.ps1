# Build a single-file, windowed Windows .exe (no console / hidden backend).
#
# IMPORTANT: bare `pyinstaller` can resolve to a Python that lacks PySide6, which
# silently produces a broken exe (missing Qt). So we pick an interpreter that can
# actually import PySide6 and drive PyInstaller through it (`python -m PyInstaller`).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$candidates = @("python", "py -3.12", "py -3", "python3")
$py = $null
$pyArgs = @()
foreach ($c in $candidates) {
    $parts = $c.Split(" ")
    $exe = $parts[0]
    $pre = if ($parts.Count -gt 1) { @($parts[1..($parts.Count - 1)]) } else { @() }
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    & $exe @pre -c "import PySide6, PyInstaller" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $py = $exe
        $pyArgs = $pre
        break
    }
}
if (-not $py) {
    Write-Error "No Python with both PySide6 and PyInstaller found. Run: pip install -r requirements.txt pyinstaller"
    exit 1
}
Write-Host "Using interpreter: $py $($pyArgs -join ' ')"
& $py @pyArgs -c "import sys,PySide6; print('  ->', sys.executable, 'PySide6', PySide6.__version__)"

& $py @pyArgs -m PyInstaller --noconfirm --clean --windowed --onefile `
    --name TwitchEmoteDownloader `
    --icon app_icon.ico `
    --add-data "app_icon.ico;." `
    main.py

Write-Host "`nDone. Executable: dist\TwitchEmoteDownloader.exe"
