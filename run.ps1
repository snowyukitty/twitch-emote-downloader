# Launch the Twitch Emote Downloader GUI.
# Uses pythonw (no console window) when available, matching the "hidden backend"
# requirement; falls back to python for first-run dependency errors.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$pyw = (Get-Command pythonw -ErrorAction SilentlyContinue)
if ($pyw) {
    Start-Process -FilePath $pyw.Source -ArgumentList "main.py"
} else {
    python main.py
}
