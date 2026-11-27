# 恢复脚本 —— 从 backups\purin_blog_*.zip 还原数据库与媒体库
#
#   powershell -ExecutionPolicy Bypass -File scripts\restore.ps1 -Backup backups\purin_blog_20261127-210000.zip
#   powershell -ExecutionPolicy Bypass -File scripts\restore.ps1 -Latest
#
# 安全策略：
#   * 默认只还原到 purin_blog，不做 DROP DATABASE；--force 才会先清空表。
#   * 还原完成后打印各表行数，与备份里的 manifest.json 对比。
#   * 媒体库默认还原到 data\media.restored\，避免覆盖现有文件（-ReplaceMedia 才覆盖）。

[CmdletBinding()]
param(
    [string]$Backup = '',
    [switch]$Latest,
    [switch]$Force,
    [switch]$ReplaceMedia,
    [string]$MySqlBin = '',
    [string]$EnvFile = ''
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not $EnvFile) { $EnvFile = Join-Path $root 'backend\.env' }
$backupDir = Join-Path $root 'backups'
$workDir = Join-Path $env:TEMP ("purin-restore-" + (Get-Date -Format 'yyyyMMddHHmmss'))

function Write-Step($message) { Write-Host "[restore] $message" -ForegroundColor Cyan }

if ($Latest) {
    $Backup = (Get-ChildItem -Path $backupDir -Filter 'purin_blog_*.zip' |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
}
if (-not $Backup -or -not (Test-Path $Backup)) { throw "找不到备份文件：$Backup" }

# --- 解析连接信息（与 backup.ps1 相同逻辑）--------------------------------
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

if (-not $MySqlBin) {
    if ($env:MYSQL_BIN) { $MySqlBin = $env:MYSQL_BIN }
    else {
        $onPath = Get-Command mysql.exe -ErrorAction SilentlyContinue
        if ($onPath) { $MySqlBin = Split-Path -Parent $onPath.Source }
        else { $MySqlBin = 'C:\Program Files\MySQL\MySQL Server 8.0\bin' }
    }
}
$mysql = Join-Path $MySqlBin 'mysql.exe'
if (-not (Test-Path $mysql)) { throw "找不到 mysql.exe（可用 -MySqlBin 指定）：$MySqlBin" }

New-Item -ItemType Directory -Force -Path $workDir | Out-Null
try {
    Write-Step "解压 $Backup …"
    Expand-Archive -Path $Backup -DestinationPath $workDir -Force

    if ($Force) {
        Write-Step '清空现有表（-Force）…'
        $tables = 'post_tags', 'page_views', 'comments', 'posts', 'tags', 'media', 'friend_links', 'site_settings', 'users'
        $env:MYSQL_PWD = $dbPass
        try {
            $sql = ($tables | ForEach-Object { "SET FOREIGN_KEY_CHECKS=0; TRUNCATE TABLE $_; " }) -join ''
            & $mysql "--host=$dbHost" "--port=$dbPort" "--user=$dbUser" "--execute=$sql SET FOREIGN_KEY_CHECKS=1;" $dbName
            if ($LASTEXITCODE -ne 0) { throw "清表失败，退出码 $LASTEXITCODE" }
        }
        finally { Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue }
    }

    Write-Step "导入数据库 $dbName …"
    $sqlFile = Join-Path $workDir 'db.sql'
    $env:MYSQL_PWD = $dbPass
    try {
        & $mysql "--host=$dbHost" "--port=$dbPort" "--user=$dbUser" --default-character-set=utf8mb4 `
            --execute="source $sqlFile"
        if ($LASTEXITCODE -ne 0) { throw "导入失败，退出码 $LASTEXITCODE" }
    }
    finally { Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue }

    Write-Step '核对行数…'
    $manifestFile = Join-Path $workDir 'manifest.json'
    if (Test-Path $manifestFile) {
        $manifest = Get-Content $manifestFile -Raw | ConvertFrom-Json
        $query = ($manifest.rows.PSObject.Properties | ForEach-Object { "SELECT '$($_.Name)', COUNT(*) FROM $($_.Name)" }) -join ' UNION ALL '
        $env:MYSQL_PWD = $dbPass
        try {
            $rows = & $mysql "--host=$dbHost" "--port=$dbPort" "--user=$dbUser" --batch --skip-column-names --execute=$query $dbName
        }
        finally { Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue }
        $mismatch = 0
        foreach ($line in $rows) {
            $parts = $line -split "`t"
            $expected = $manifest.rows.($parts[0])
            $actual = [int]$parts[1]
            $flag = if ($expected -eq $actual) { 'ok' } else { $mismatch++; 'MISMATCH' }
            Write-Host ("  {0,-14} expected={1,-6} actual={2,-6} {3}" -f $parts[0], $expected, $actual, $flag)
        }
        if ($mismatch -gt 0) { Write-Warning "有 $mismatch 张表行数不一致" } else { Write-Step '行数一致 ✓' }
    }

    if (Test-Path (Join-Path $workDir 'media')) {
        $target = if ($ReplaceMedia) { Join-Path $root 'data\media' } else { Join-Path $root 'data\media.restored' }
        Write-Step "还原媒体库 → $target"
        if ($ReplaceMedia -and (Test-Path $target)) { Remove-Item -Recurse -Force $target }
        New-Item -ItemType Directory -Force -Path $target | Out-Null
        Copy-Item -Path (Join-Path $workDir 'media\*') -Destination $target -Recurse -Force
    }
    Write-Step '完成'
}
finally {
    Remove-Item -Recurse -Force $workDir -ErrorAction SilentlyContinue
}
