<# Usage: powershell.exe -NoProfile -File .\Test-NativeApps.ps1 -App all #>
[CmdletBinding()]
param(
    [ValidateSet('blender', 'gimp', 'inkscape', 'all')][string]$App = 'all',
    [string]$PythonExe = 'python'
)
$ErrorActionPreference = 'Stop'
& $PythonExe (Join-Path $PSScriptRoot 'tools\copilot_apps\acceptance.py') --workspace $PSScriptRoot --app $App
if ($LASTEXITCODE -ne 0) { throw "Native application acceptance failed (exit $LASTEXITCODE)." }
