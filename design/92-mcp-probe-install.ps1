# design/92 probe: register (or with -Remove, unregister) the MCP probe with
# Claude Desktop and, if its CLI is on PATH, Claude Code.
# Everything except finding uv is done by the probe itself (--install/--remove),
# which is tested off-rig; this file only locates uv and reports the exit code.
param([switch]$Remove)
$ErrorActionPreference = 'Continue'   # uv writes progress to stderr; that is not an error

$probe = Join-Path $PSScriptRoot '92-mcp-probe.py'
$uv = $null
$found = Get-Command uv -ErrorAction SilentlyContinue
if ($found) { $uv = $found.Source }
elseif (Test-Path -LiteralPath "$env:USERPROFILE\.local\bin\uv.exe") { $uv = "$env:USERPROFILE\.local\bin\uv.exe" }
if (-not $uv) { Write-Host 'STOP - uv not found. Run install.bat once, or install uv.'; exit 1 }
Write-Host "uv: $uv"

$run = @('run', '--no-project', '--python', '3.12', '--with', 'mcp==2.3.0', 'python', $probe)
if ($Remove) {
    & $uv @run --remove
    exit $LASTEXITCODE
}
# The first run downloads the mcp package; Claude Desktop then starts instantly.
& $uv @run --selftest
if ($LASTEXITCODE -ne 0) { Write-Host 'STOP - probe selftest failed (see above)'; exit 1 }
& $uv @run --install --uv $uv
exit $LASTEXITCODE
