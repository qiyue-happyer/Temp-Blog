# 查询 / 启用 / 停用单个 Windows 计划任务，供后台 API 调用。
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\manage-tasks.ps1 -Action status
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\manage-tasks.ps1 -Action enable  -Task backup
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\manage-tasks.ps1 -Action disable -Task disk-check
#
# 输出为单行 JSON，便于后端解析；退出码非 0 表示失败。

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('status', 'enable', 'disable')]
    [string]$Action,

    [ValidateSet('backup', 'disk-check', 'all')]
    [string]$Task = 'all',

    [string]$Time = '03:00'
)

$ErrorActionPreference = 'Stop'

$backupTask = 'PurinBlog-Backup'
$diskTask = 'PurinBlog-DiskCheck'
$tasks = @(
    @{ Key = 'backup'; Name = $backupTask },
    @{ Key = 'disk-check'; Name = $diskTask }
)

function Get-TaskState($name) {
    $task = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
    if (-not $task) { return 'absent' }
    return [string]$task.State
}

function Write-Json($obj) {
    $obj | ConvertTo-Json -Compress
}

switch ($Action) {
    'status' {
        $result = @()
        foreach ($item in $tasks) {
            if ($Task -ne 'all' -and $Task -ne $item.Key) { continue }
            $state = Get-TaskState $item.Name
            $result += [pscustomobject]@{
                task    = $item.Key
                name    = $item.Name
                enabled = ($state -ne 'absent' -and $state -ne 'Disabled')
                state   = $state
            }
        }
        Write-Json $result
    }
    'enable' {
        $args = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'register-tasks.ps1'), '-Quiet')
        if ($Task -eq 'backup' -or $Task -eq 'all') {
            $args += @('-Time', $Time)
        }
        else {
            $args += '-SkipBackup'
        }
        if ($Task -eq 'disk-check' -or $Task -eq 'all') {
            # keep disk check enabled (default)
        }
        else {
            $args += '-SkipDiskCheck'
        }
        & powershell.exe @args | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "register-tasks.ps1 失败，退出码 $LASTEXITCODE" }
        $result = @()
        foreach ($item in $tasks) {
            if ($Task -ne 'all' -and $Task -ne $item.Key) { continue }
            $state = Get-TaskState $item.Name
            $result += [pscustomobject]@{
                task    = $item.Key
                name    = $item.Name
                enabled = ($state -ne 'absent' -and $state -ne 'Disabled')
                state   = $state
            }
        }
        Write-Json $result
    }
    'disable' {
        foreach ($item in $tasks) {
            if ($Task -ne 'all' -and $Task -ne $item.Key) { continue }
            $existing = Get-ScheduledTask -TaskName $item.Name -ErrorAction SilentlyContinue
            if ($existing) {
                Unregister-ScheduledTask -TaskName $item.Name -Confirm:$false
            }
        }
        $result = @()
        foreach ($item in $tasks) {
            if ($Task -ne 'all' -and $Task -ne $item.Key) { continue }
            $state = Get-TaskState $item.Name
            $result += [pscustomobject]@{
                task    = $item.Key
                name    = $item.Name
                enabled = ($state -ne 'absent' -and $state -ne 'Disabled')
                state   = $state
            }
        }
        Write-Json $result
    }
}
