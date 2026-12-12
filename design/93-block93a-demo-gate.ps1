param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('measure','session','verify')]
    [string]$Phase,
    [string]$Out
)
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:LOCALAPPDATA 'microclaw'
$pointer = Join-Path $root '93a-gate-evidence.txt'
if (-not $Out) {
    if ($Phase -eq 'measure') {
        $Out = Join-Path $env:LOCALAPPDATA ('block93a-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    } elseif (Test-Path -LiteralPath $pointer) {
        $Out = (Get-Content -LiteralPath $pointer -Raw -Encoding UTF8).Trim()
    } else { throw 'No evidence folder recorded. Run -Phase measure first, or pass -Out.' }
}
$Out = [System.IO.Path]::GetFullPath($Out)
$active = (Get-Content -LiteralPath (Join-Path $root 'active-slot.txt') -Raw).Trim()
if ($active -notin @('a','b')) { throw 'active-slot.txt must name a or b.' }
$python = Join-Path $root "env-$active\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) { throw "Gate interpreter missing: $python" }
$program = Join-Path $PSScriptRoot '93-block93a-demo-gate.py'
$ErrorActionPreference = 'Continue'
& $python -I $program probe
$code = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
if ($code -ne 0) { exit $code }
New-Item -ItemType Directory -Force -Path $Out | Out-Null
if ($Phase -eq 'measure') { Set-Content -LiteralPath $pointer -Value $Out -Encoding UTF8 }
Write-Host "Gate interpreter: $python"
Write-Host "Evidence: $Out"
$ErrorActionPreference = 'Continue'
& $python -I $program $Phase --out $Out
$code = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
Write-Host "Evidence: $Out"
exit $code
