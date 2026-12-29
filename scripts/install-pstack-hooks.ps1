param(
    [Parameter(Mandatory = $true)]
    [string]$RepoPath,
    [switch]$InstallHook,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

# 薄封装：跨平台 pre-commit 安装逻辑统一收敛到 scripts/install_pstack_hooks.py
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PyScript = Join-Path $PSScriptRoot "install_pstack_hooks.py"

$ArgsList = @($PyScript, "--repo-path", $RepoPath, "--pstack-root", $RepoRoot)
if ($InstallHook) { $ArgsList += "--install-hook" }
if ($DryRun) { $ArgsList += "--dry-run" }

& python @ArgsList
exit $LASTEXITCODE
