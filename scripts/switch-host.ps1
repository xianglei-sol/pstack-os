param(
    [string]$Targets = "antigravity-global",
    [string]$Mode = "symlink",
    [switch]$InstallAgyHooks,
    [switch]$SetEnv,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

# 薄封装：跨平台同步逻辑统一收敛到 scripts/switch_host.py
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PyScript = Join-Path $PSScriptRoot "switch_host.py"

$ArgsList = @($PyScript, "--targets", $Targets, "--mode", $Mode, "--repo-root", $RepoRoot)
if ($InstallAgyHooks) { $ArgsList += "--install-agy-hooks" }
if ($DryRun) { $ArgsList += "--dry-run" }

& python @ArgsList
$rc = $LASTEXITCODE
if ($rc -ne 0) { exit $rc }

if ($SetEnv) {
    if ($DryRun) {
        Write-Output "[DRY-RUN] set User env PSTACK_OS_HOME=$RepoRoot"
    } else {
        [Environment]::SetEnvironmentVariable("PSTACK_OS_HOME", $RepoRoot, "User")
        Write-Output "[OK] set User env PSTACK_OS_HOME=$RepoRoot (restart terminal/app to apply)"
    }
}
