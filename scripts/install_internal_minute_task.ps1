# UCIE P10 1-minute INTERNAL dispatcher (existing hourly miner unaffected).
# Default preview only; -Install explicitly creates a new UCIE-only queue/task.
[CmdletBinding()]
param([switch]$Install, [switch]$StagePreview)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).ProviderPath.TrimEnd('\')
# Optional source portability preview ONLY. Never permits a new owner runtime
# task, Python environment, Git checkout, database or C40 tunnel cutover.
# The current D:\UCIE default/Install/Setup behavior below is unchanged.
if ($StagePreview) {
    if ($Install) { throw 'UCIE_STAGE_PREVIEW_MUTATING_ACTION_DENIED' }
    $parent = Split-Path -Path $root -Parent
    if (-not [string]::Equals((Split-Path -Path $root -Leaf), 'UCIE',
        [StringComparison]::OrdinalIgnoreCase) -or
        -not [string]::Equals((Split-Path -Path $parent -Leaf), 'UCIE_PROJECT',
        [StringComparison]::OrdinalIgnoreCase)) {
        throw 'UCIE_STAGE_PREVIEW_EXACT_HIERARCHY_REQUIRED'
    }
    foreach ($path in @($parent, $root, $PSScriptRoot)) {
        $entry = Get-Item -LiteralPath $path -Force -ErrorAction Stop
        if (-not $entry.PSIsContainer -or
            (($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) {
            throw 'UCIE_STAGE_PREVIEW_INDIRECT_PATH_DENIED'
        }
    }
    $scriptEntry = Get-Item -LiteralPath $PSCommandPath -Force -ErrorAction Stop
    if ($scriptEntry.PSIsContainer -or
        (($scriptEntry.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) {
        throw 'UCIE_STAGE_PREVIEW_INDIRECT_SCRIPT_DENIED'
    }
    Write-Output 'UCIE_STAGE_PREVIEW_ONLY_NO_SETUP_OR_TASK_MUTATION'
    Write-Output ('STAGED_CODE_ROOT=' + $root)
    Write-Output 'GIT_VENV_RUNTIME_MCP_TUNNEL_NOT_INSPECTED_OR_MODIFIED'
    Write-Output 'LIVE_ROOT_CUTOVER_AUTHORIZED=FALSE'
    return
}
if (-not [string]::Equals($root, 'D:\UCIE', [StringComparison]::OrdinalIgnoreCase)) { throw 'UCIE_P10_EXPECTED_EXACT_ROOT' }
if ((Get-Item -LiteralPath $root).Attributes -band [System.IO.FileAttributes]::ReparsePoint) { throw 'UCIE_P10_ROOT_IS_SYMLINK' }
if (-not (Test-Path -LiteralPath (Join-Path $root '.git') -PathType Container)) { throw 'UCIE_P10_CHECKOUT_MISSING' }
$py = Join-Path $root '.venv\Scripts\python.exe'
$pyWindowless = Join-Path $root '.venv\Scripts\pythonw.exe'
$module = Join-Path $root 'src\ucie_miner\runtime_pipeline.py'
$entry = Join-Path $root 'scripts\internal_minute_tick.py'
if (-not (Test-Path -LiteralPath $py -PathType Leaf) -or -not (Test-Path -LiteralPath $pyWindowless -PathType Leaf) -or -not (Test-Path -LiteralPath $module -PathType Leaf) -or -not (Test-Path -LiteralPath $entry -PathType Leaf)) { throw 'UCIE_P10_RUNTIME_FILES_MISSING' }
$version = (& $py --version 2>&1 | Out-String).Trim()
if (-not $version.StartsWith('Python 3.15')) { throw 'UCIE_P10_REQUIRES_PYTHON_315' }
$taskName = 'UCIE-Internal-Minute'
$existing = Get-ScheduledTask -TaskPath '\' -TaskName $taskName -ErrorAction SilentlyContinue
if ($null -ne $existing) { throw 'UCIE_P10_EXISTING_TASK_REFUSE_OVERWRITE' }
$identity = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
Write-Output 'P10_TASK=UCIE-Internal-Minute'
Write-Output 'FREQUENCY=PT1M'
Write-Output 'MODE=NONBLOCKING_CLAIM_AND_SPAWN'
Write-Output 'WORKER_LIMIT=3'
Write-Output 'OTHER_SCHEDULED_TASKS_MODIFIED=FALSE'
Write-Output 'PUBLIC_API_GETS_IN_P10_RUNTIME=0'
Write-Output 'RULE_AUTO_PROMOTION=FALSE'
Write-Output 'BACKGROUND_CONSOLE=DISABLED'
Write-Output 'TICK_LOG=runtime\ucie_p10_windowless_tick.jsonl'
if (-not $Install) {
    Write-Output 'PREVIEW_ONLY_NO_QUEUE_OR_TASK_CREATION'
    return
}
# Explicit install only: initialize isolated UCIE queue, do not run any public miner.
$env:PYTHONPATH = Join-Path $root 'src'
$init = & $py -B -m ucie_miner.runtime_pipeline --ucie-root $root --initialize
if ($LASTEXITCODE -ne 0) { throw 'UCIE_P10_QUEUE_INITIALIZE_FAILED_NO_TASK_CREATED' }
Write-Output $init
$action = New-ScheduledTaskAction -Execute $pyWindowless -Argument ('-B "' + $entry + '"') -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1) -RepetitionDuration (New-TimeSpan -Days 3650)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 1)
$principal = New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskPath '\' -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'UCIE P10 independent read-only minute dispatcher; hourly public miner unchanged' -ErrorAction Stop | Out-Null
Write-Output 'TASK_REGISTERED=TRUE'
Get-ScheduledTask -TaskPath '\' -TaskName $taskName | Select-Object TaskName, State
Get-ScheduledTaskInfo -TaskPath '\' -TaskName $taskName | Select-Object LastRunTime, NextRunTime, LastTaskResult
