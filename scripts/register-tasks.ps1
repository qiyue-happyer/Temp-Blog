# 注册 Windows 计划任务 —— 每日 03:00 自动备份 + 每小时磁盘巡检（计划书 M5-1 / M5-4）
#
#   powershell -ExecutionPolicy Bypass -File scripts\register-tasks.ps1          # 注册（幂等）
#   powershell -ExecutionPolicy Bypass -File scripts\register-tasks.ps1 -Remove  # 注销
#   powershell -ExecutionPolicy Bypass -File scripts\register-tasks.ps1 -Time 04:30
#
# 注册的是「当前用户」任务，不需要管理员权限；机器只在登录状态下才会跑，
# 这是本机开发/自用场景的合理取舍（计划书第 9 章：不做服务器级运维）。

[CmdletBinding()]
param(
    [string]$Time = '03:00',
    [switch]$Remove,
    [switch]$SkipDiskCheck,
    [switch]$SkipBackup,
    [switch]$Quiet
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$backupTask = 'PurinBlog-Backup'
$diskTask = 'PurinBlog-DiskCheck'

function Write-Step($message) {
    if (-not $Quiet) { Write-Host "[tasks] $message" -ForegroundColor Cyan }
}

if ($Remove) {
    $targets = @()
    if (-not $SkipBackup) { $targets += $backupTask }
    if (-not $SkipDiskCheck) { $targets += $diskTask }
    foreach ($name in $targets) {
        $existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
        if ($existing) {
            Unregister-ScheduledTask -TaskName $name -Confirm:$false
            Write-Step "已注销 $name"
        }
        else {
            Write-Step "$name 不存在，跳过"
        }
    }
    exit 0
}

$powershell = (Get-Command powershell.exe).Source

# --- 每日备份 ------------------------------------------------------------
if (-not $SkipBackup) {
    $backupArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot\backup.ps1`""
    $backupAction = New-ScheduledTaskAction -Execute $powershell -Argument $backupArgs -WorkingDirectory $root
    $backupTrigger = New-ScheduledTaskTrigger -Daily -At $Time
    $backupSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopOnIdleEnd `
        -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew

    Register-ScheduledTask -TaskName $backupTask -Action $backupAction -Trigger $backupTrigger `
        -Settings $backupSettings -Description '个人博客：每日数据库 + 媒体库备份，保留 7 份' -Force | Out-Null
    Write-Step "已注册 $backupTask（每日 $Time）"
}

# --- 每小时磁盘巡检 ------------------------------------------------------
if (-not $SkipDiskCheck) {
    $diskArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot\check-disk.ps1`""
    $diskAction = New-ScheduledTaskAction -Execute $powershell -Argument $diskArgs -WorkingDirectory $root
    $diskTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date).Date.AddMinutes(10) `
        -RepetitionInterval (New-TimeSpan -Hours 1)
    $diskSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $diskTask -Action $diskAction -Trigger $diskTrigger `
        -Settings $diskSettings -Description '个人博客：磁盘占用与媒体目录增长巡检（超 85% 告警）' -Force | Out-Null
    Write-Step "已注册 $diskTask（每小时）"
}

if (-not $Quiet) {
    Write-Step '当前已注册：'
    Get-ScheduledTask -TaskName 'PurinBlog-*' -ErrorAction SilentlyContinue |
        Select-Object TaskName, State |
        Format-Table -AutoSize |
        Out-String |
        Write-Host
}
