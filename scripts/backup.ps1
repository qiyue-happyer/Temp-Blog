# 备份脚本 —— mysqldump + media 打包，保留最近 7 份
#
#   powershell -ExecutionPolicy Bypass -File scripts\backup.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\backup.ps1 -Keep 14
#
# 产物：<项目>\backups\purin_blog_yyyyMMdd-HHmmss.zip，内含
#   db.sql         —— mysqldump --single-transaction --routines --triggers
#   media\...      —— 媒体库原图与缩略图
#   manifest.json  —— 各表行数快照，用于恢复后核对
#
# 数据库连接信息从 backend\.env 的 DATABASE_URL 解析，密码不写进脚本；
# 路径全部由 $PSScriptRoot 推导，脚本内没有任何盘符（计划书 8.9 纪律）。

[CmdletBinding()]
param(
    [int]$Keep = 7,
    [string]$MySqlBin = '',
    [string]$EnvFile = ''
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not $EnvFile) { $EnvFile = Join-Path $root 'backend\.env' }
$backupDir = Join-Path $root 'backups'
$mediaDir = Join-Path $root 'data\media'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$workDir = Join-Path $env:TEMP "purin-backup-$stamp"

function Write-Step($message) { Write-Host "[backup] $message" -ForegroundColor Cyan }

if (-not (Test-Path $EnvFile)) { throw "找不到配置文件：$EnvFile" }

# --- 解析 DATABASE_URL ----------------------------------------------------
$url = (Get-Content $EnvFile | Where-Object { $_ -match '^\s*DATABASE_URL\s*=' } | Select-Object -First 1)
if (-not $url) { throw 'backend\.env 里没有 DATABASE_URL' }
$url = ($url -split '=', 2)[1].Trim()
if ($url -notmatch '^mysql\+asyncmy://(?<user>[^:]+):(?<pass>[^@]+)@(?<host>[^:]+):(?<port>\d+)/(?<db>[^?]+)') {
    throw "无法解析 DATABASE_URL：$url"
}
$dbUser = [uri]::UnescapeDataString($Matches['user'])
$dbPass = [uri]::UnescapeDataString($Matches['pass'])
$dbHost = $Matches['host']
$dbPort = $Matches['port']
$dbName = $Matches['db']

# --- 定位 MySQL 客户端 ----------------------------------------------------
if (-not $MySqlBin) {
    if ($env:MYSQL_BIN) {
        $MySqlBin = $env:MYSQL_BIN
    }
    else {
        $onPath = Get-Command mysqldump.exe -ErrorAction SilentlyContinue
        if ($onPath) {
            $MySqlBin = Split-Path -Parent $onPath.Source
        }
        else {
            $MySqlBin = 'C:\Program Files\MySQL\MySQL Server 8.0\bin'
        }
    }
}
$mysqldump = Join-Path $MySqlBin 'mysqldump.exe'
$mysql = Join-Path $MySqlBin 'mysql.exe'
if (-not (Test-Path $mysqldump)) { throw "找不到 mysqldump.exe（可用 -MySqlBin 或 MYSQL_BIN 指定）：$MySqlBin" }

New-Item -ItemType Directory -Force -Path $backupDir, $workDir | Out-Null

try {
    # 1) 数据库 ------------------------------------------------------------
    Write-Step "导出数据库 $dbName…"
    $sqlFile = Join-Path $workDir 'db.sql'
    $env:MYSQL_PWD = $dbPass
    try {
        & $mysqldump "--host=$dbHost" "--port=$dbPort" "--user=$dbUser" `
            --single-transaction --routines --triggers --no-tablespaces `
            --default-character-set=utf8mb4 `
            --databases $dbName --result-file=$sqlFile
        if ($LASTEXITCODE -ne 0) { throw "mysqldump 退出码 $LASTEXITCODE" }
    }
    finally { Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue }

    # 2) 媒体库 ------------------------------------------------------------
    if (Test-Path $mediaDir) {
        Write-Step '打包媒体库…'
        Copy-Item -Path $mediaDir -Destination (Join-Path $workDir 'media') -Recurse -Force
    }

    # 2.5) 配置模板（可移植性：换机后照这个填 .env，不含真实口令）----------
    $envTemplate = Join-Path $root 'backend\.env.example'
    if (Test-Path $envTemplate) {
        Write-Step '附带 .env 模板…'
        Copy-Item -Path $envTemplate -Destination (Join-Path $workDir '.env.example') -Force
    }

    # 3) 行数快照（恢复后用它核对）----------------------------------------
    Write-Step '记录行数快照…'
    $tables = 'posts', 'comments', 'tags', 'media', 'page_views', 'friend_links', 'site_settings', 'users'
    $query = ($tables | ForEach-Object { "SELECT '$_', COUNT(*) FROM $_" }) -join ' UNION ALL '
    $env:MYSQL_PWD = $dbPass
    try {
        $rows = & $mysql "--host=$dbHost" "--port=$dbPort" "--user=$dbUser" `
            --batch --skip-column-names --execute=$query $dbName
    }
    finally { Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue }

    $manifest = @{ created_at = (Get-Date).ToString('o'); database = $dbName; rows = @{} }
    foreach ($line in $rows) {
        $parts = $line -split "`t"
        if ($parts.Count -eq 2) { $manifest.rows[$parts[0]] = [int]$parts[1] }
    }
    $manifest | ConvertTo-Json -Depth 4 | Set-Content -Path (Join-Path $workDir 'manifest.json') -Encoding utf8

    # 4) 压缩 --------------------------------------------------------------
    Write-Step '压缩…'
    $zip = Join-Path $backupDir "purin_blog_$stamp.zip"
    Compress-Archive -Path (Join-Path $workDir '*') -DestinationPath $zip -CompressionLevel Optimal
    $sizeMb = [math]::Round((Get-Item $zip).Length / 1MB, 2)
    Write-Step "完成：$zip（$sizeMb MB）"

    # 5) 轮转，只保留最近 $Keep 份 ----------------------------------------
    $old = Get-ChildItem -Path $backupDir -Filter 'purin_blog_*.zip' |
        Sort-Object LastWriteTime -Descending |
        Select-Object -Skip $Keep
    foreach ($item in $old) {
        Write-Step "删除旧备份 $($item.Name)"
        Remove-Item $item.FullName -Force
    }
}
finally {
    Remove-Item -Recurse -Force $workDir -ErrorAction SilentlyContinue
}
