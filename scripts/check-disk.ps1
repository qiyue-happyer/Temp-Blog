# 磁盘告警 —— 媒体目录增长监控 + 磁盘占用检查（计划书 M5-4）
#
#   powershell -ExecutionPolicy Bypass -File scripts\check-disk.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\check-disk.ps1 -Threshold 80
#
# 退出码：0 = 全部正常；1 = 有分区/目录超过阈值（便于计划任务与监控判断）
# 默认阈值 85%（计划书 11 章验收条目「磁盘超 85% 有告警」）。

[CmdletBinding()]
param(
    [int]$Threshold = 85,
    [int]$MediaWarnGB = 5,
    [switch]$Quiet
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$mediaDir = Join-Path $root 'data\media'
$logDir = Join-Path $root 'data\logs'
$exitCode = 0

function Say($message, $color = 'Gray') {
    if (-not $Quiet) { Write-Host $message -ForegroundColor $color }
}

Say "=== 磁盘占用（阈值 $Threshold%）===" Cyan
$drives = Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Used -ne $null -and ($_.Used + $_.Free) -gt 0 }
foreach ($drive in $drives) {
    $total = [double]$drive.Used + [double]$drive.Free
    if ($total -le 0) { continue }
    $pct = [math]::Round(100 * [double]$drive.Used / $total, 1)
    $freeGB = [math]::Round([double]$drive.Free / 1GB, 1)
    if ($pct -ge $Threshold) {
        Say ("  [告警] {0}: 已用 {1}%（剩余 {2} GB）" -f $drive.Name, $pct, $freeGB) 'Red'
        $exitCode = 1
    }
    else {
        Say ("  [正常] {0}: 已用 {1}%（剩余 {2} GB）" -f $drive.Name, $pct, $freeGB) 'DarkGray'
    }
}

# --- 媒体目录增长 --------------------------------------------------------
Say "`n=== 媒体目录 ===" Cyan
if (Test-Path $mediaDir) {
    $files = Get-ChildItem -Path $mediaDir -Recurse -File -ErrorAction SilentlyContinue
    $bytes = ($files | Measure-Object -Property Length -Sum).Sum
    if (-not $bytes) { $bytes = 0 }
    $mediaGB = [math]::Round($bytes / 1GB, 3)
    $mediaMB = [math]::Round($bytes / 1MB, 1)
    Say ("  文件数 {0}，合计 {1} MB（{2} GB）" -f $files.Count, $mediaMB, $mediaGB) 'DarkGray'
    if ($mediaGB -ge $MediaWarnGB) {
        Say ("  [告警] 媒体目录超过 {0} GB，考虑清理 ref_count=0 的孤立图片" -f $MediaWarnGB) 'Yellow'
        $exitCode = 1
    }
}
else {
    Say "  （媒体目录尚不存在）" 'DarkGray'
}

# --- 备份轮转情况 --------------------------------------------------------
$backupDir = Join-Path $root 'backups'
if (Test-Path $backupDir) {
    $zips = @(Get-ChildItem -Path $backupDir -Filter '*.zip' -File -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending)
    Say "`n=== 备份 ===" Cyan
    Say ("  共 {0} 份，最新：{1}" -f $zips.Count,
        $(if ($zips.Count -gt 0) { $zips[0].Name } else { '无' })) 'DarkGray'
    if ($zips.Count -eq 0) {
        Say "  [告警] backups\ 里没有任何备份，先跑 scripts\backup.ps1" 'Red'
        $exitCode = 1
    }
    elseif ($zips[0].LastWriteTime -lt (Get-Date).AddDays(-2)) {
        Say ("  [告警] 最新备份已超过 2 天（{0:yyyy-MM-dd HH:mm}），检查计划任务" -f $zips[0].LastWriteTime) 'Yellow'
        $exitCode = 1
    }
}

# --- 日志目录 ------------------------------------------------------------
if (Test-Path $logDir) {
    $logBytes = (Get-ChildItem -Path $logDir -Recurse -File -ErrorAction SilentlyContinue |
            Measure-Object -Property Length -Sum).Sum
    if (-not $logBytes) { $logBytes = 0 }
    Say ("`n=== 日志目录 ===`n  合计 {0} MB" -f [math]::Round($logBytes / 1MB, 1)) 'DarkGray'
}

Say "`n=== 结论 ===" Cyan
if ($exitCode -eq 0) { Say "  一切正常。" 'Green' } else { Say "  存在告警项，见上。" 'Red' }
exit $exitCode
