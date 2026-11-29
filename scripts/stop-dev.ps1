# 停止本地开发环境（Vite + FastAPI + 可选 MySQL）
#
#   powershell -ExecutionPolicy Bypass -File scripts\stop-dev.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\stop-dev.ps1 -StopMySql
#
# 默认只停 API 与 Vite；MySQL 用 -StopMySql 才干净关闭（mysqladmin shutdown，
# 不强杀，避免下次启动跑 InnoDB 恢复）。

[CmdletBinding()]
param(
    [switch]$StopMySql,
    # MySQL 安装位置可按机器覆盖（同 start-dev.ps1）
    [string]$MySqlBin = $(if ($env:PURIN_MYSQL_BIN) { $env:PURIN_MYSQL_BIN } else { 'C:\Program Files\MySQL\MySQL Server 8.0\bin' })
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

function Write-Step($message) { Write-Host "[stop] $message" -ForegroundColor Cyan }

function Stop-Tree([int]$ProcessId) {
    # taskkill prints to stderr for already-dead children; keep the output quiet
    # without turning that into a terminating error.
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { taskkill /PID $ProcessId /T /F 2>&1 | Out-Null }
    catch { }
    finally { $ErrorActionPreference = $previous }
}

# --- uvicorn --------------------------------------------------------------
# uvicorn --reload forks a reloader child; kill the whole tree, otherwise the
# child keeps holding port 8000 after the parent is gone.
$api = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -like '*uvicorn*app.main*' }
if ($api) {
    # Kill only the topmost process of each tree (its parent is not part of the
    # set); taskkill /T takes the reloader child down with it.
    $ids = $api | ForEach-Object { $_.ProcessId }
    foreach ($proc in $api) {
        if ($ids -contains $proc.ParentProcessId) { continue }
        Write-Step "停止 API PID $($proc.ProcessId)"
        Stop-Tree $proc.ProcessId
    }
}
else { Write-Step 'API 未在运行' }

# --- vite / node ----------------------------------------------------------
$web = Get-CimInstance Win32_Process -Filter "Name='node.exe'" |
    Where-Object { $_.CommandLine -like '*purin-blog*' -and $_.CommandLine -like '*vite*' }
if ($web) {
    foreach ($proc in $web) {
        Write-Step "停止 Vite PID $($proc.ProcessId)"
        taskkill /PID $proc.ProcessId /T /F 2>&1 | Out-Null
    }
}
else { Write-Step 'Vite 未在运行' }

# --- MySQL ----------------------------------------------------------------
# 释放目录锁的关键：mysqld 进程会持有它工作目录的句柄。只要 mysqld 还活着，
# 它的工作目录（曾经是项目根目录）就删不掉。所以停 MySQL 之后必须确认进程
# 真的退出了，句柄才会被归还。
if ($StopMySql) {
    $mysqladmin = Join-Path $MySqlBin 'mysqladmin.exe'
    if (Test-Path $mysqladmin) {
        $envFile = Join-Path $root 'backend\.env'
        $line = Get-Content $envFile | Where-Object { $_ -match '^\s*DATABASE_URL\s*=' } | Select-Object -First 1
        if ($line) {
            $url = ($line -split '=', 2)[1].Trim()
            if ($url -match '^mysql\+asyncmy://(?<user>[^:]+):(?<pass>[^@]+)@') {
                $user = [uri]::UnescapeDataString($Matches['user'])
                $env:MYSQL_PWD = [uri]::UnescapeDataString($Matches['pass'])
                & $mysqladmin --host=127.0.0.1 --port=3306 --user=$user shutdown 2>&1 | Out-Null
                Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue
                Write-Step '已请求 MySQL 关闭'
            }
        }
    }

    # 等进程真正退出（mysqladmin shutdown 是异步的），否则目录句柄还在。
    $pidFile = Join-Path $root 'data\mysqld.pid'
    $targets = @()
    if (Test-Path $pidFile) {
        $recorded = (Get-Content $pidFile | Select-Object -First 1).Trim()
        if ($recorded -match '^\d+$') { $targets += [int]$recorded }
    }
    # 兜底：所有 mysqld 进程
    $targets += @(Get-CimInstance Win32_Process -Filter "Name='mysqld.exe'" -ErrorAction SilentlyContinue |
        ForEach-Object { $_.ProcessId })

    $targets = $targets | Sort-Object -Unique
    $deadline = (Get-Date).AddSeconds(20)
    while ((Get-Date) -lt $deadline) {
        $alive = @($targets | Where-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue })
        if (-not $alive) { break }
        Start-Sleep -Milliseconds 500
    }

    $alive = @($targets | Where-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue })
    if ($alive) {
        # 还没退出：先把工作目录挪走没有意义，只能强杀。注意 taskkill /T 会连
        # 一起带走 mysqld 的子进程（真正干活的那个）。
        foreach ($id in $alive) {
            Write-Step "MySQL PID $id 未退出，强制结束"
            Stop-Tree $id
        }
        Start-Sleep -Seconds 1
    }
    if (Test-Path $pidFile) { Remove-Item $pidFile -Force -ErrorAction SilentlyContinue }
    Write-Step 'MySQL 已停止（目录锁已释放）'
}
else {
    Write-Step '未指定 -StopMySql：MySQL 保持运行（它会一直持有自己的工作目录）'
}

Write-Step '完成'
