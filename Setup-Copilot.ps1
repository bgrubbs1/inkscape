<# Usage: powershell.exe -NoProfile -File .\Setup-Copilot.ps1 -App blender -Configure #>
[CmdletBinding()]
param(
    [ValidateSet('blender', 'gimp', 'inkscape', 'all')][string]$App = 'all',
    [string]$Workspace,
    [string]$PythonExe = 'python',
    [string]$Baseline,
    [switch]$Configure
)
$ErrorActionPreference = 'Stop'
if (-not $Workspace) { $Workspace = $PSScriptRoot }
$arguments = @((Join-Path $PSScriptRoot 'tools\copilot_apps\configure.py'), '--workspace', $Workspace, '--app', $App)
if ($Baseline) { $arguments += @('--baseline', $Baseline) }
if ($Configure) { $arguments += '--configure' }
& $PythonExe @arguments
if ($LASTEXITCODE -ne 0) { throw "Inspection/configuration failed (exit $LASTEXITCODE)." }
