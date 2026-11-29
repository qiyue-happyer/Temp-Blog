# 启动本地开发环境（MySQL + FastAPI + Vite）
#
#   powershell -ExecutionPolicy Bypass -File scripts\start-dev.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\start-dev.ps1 -NoWeb
#
# 做什么：
#   1. 若 3306 未监听，用免提权方式拉起本机 MySQL80（datadir=D:\MySQLData）
#   2. 起 FastAPI（127.0.0.1:8000），日志写 data\uvicorn.log
#   3. 起 Vite dev server（127.0.0.1:5173），日志写 data\vite.log
#
# 不会做：改服务启动类型、动 D:\MySQLData 里的其它库、覆盖已有进程。

[CmdletBinding()]
param(
    [switch]$NoWeb,
    [string]$ApiPort = '8000',
    [string]$WebPort = '5173',
    # MySQL 安装位置可按机器覆盖（换机 / 便携包时传入，代码里不绑死盘符）
    [string]$MySqlBin = $(if ($env:PURIN_MYSQL_BIN) { $env:PURIN_MYSQL_BIN } else { 'C:\Program Files\MySQL\MySQL Server 8.0\bin' }),
    [string]$MyIni = $(if ($env:PURIN_MY_INI) { $env:PURIN_MY_INI } else { 'C:\ProgramData\MySQL\MySQL Server 8.0\my.ini' }),
    # mysqld 启动时的工作目录。必须放在项目目录之外：mysqld 会一直持有 CWD 的
    # 句柄，放在项目里会让整个仓库删不掉。留空则自动取 datadir / 系统临时目录。
    [string]$MySqlWorkDir = ''
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$dataDir = Join-Path $root 'data'
$python = Join-Path $backend '.venv\Scripts\python.exe'
$mysqld = Join-Path $MySqlBin 'mysqld.exe'

# --- mysqld 的工作目录（必须在项目之外） ------------------------------------
# mysqld 的 my.ini 里 log-error / general_log_file 常见是相对路径，会按 CWD 解析；
# 更重要的是进程会一直持有 CWD 的目录句柄。如果 CWD 落在项目根目录里，
# 这个文件夹在 MySQL 存活期间就删不掉 / 改不了名（"文件夹正在使用"）。
# 优先级：显式参数 > my.ini 里的 datadir > 系统临时目录。
function Resolve-MySqlWorkDir {
    param([string]$Requested, [string]$IniPath)

    if ($Requested) {
        if (Test-Path $Requested) { return (Resolve-Path $Requested).Path }
        New-Item -ItemType Directory -Force -Path $Requested | Out-Null
        return (Resolve-Path $Requested).Path
    }

    if ($IniPath -and (Test-Path $IniPath)) {
        $datadir = $null
        foreach ($line in Get-Content $IniPath -ErrorAction SilentlyContinue) {
            $trimmed = $line.Trim()
            if ($trimmed -match '^\s*datadir\s*=\s*(.+?)\s*$' -and $trimmed -notmatch '^\s*#') {
                $datadir = $Matches[1].Trim('"', "'")
                break
            }
        }
        if ($datadir) {
            $candidate = $datadir -replace '/', '\'
            if (-not [System.IO.Path]::IsPathRooted($candidate)) {
                $candidate = Join-Path $root $candidate
            }
            if (Test-Path $candidate) { return (Resolve-Path $candidate).Path }
        }
    }

    return $env:TEMP
}

function Write-Step($message) { Write-Host "[dev] $message" -ForegroundColor Cyan }
function Test-Port($port) {
    return [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

New-Item -ItemType Directory -Force -Path $dataDir | Out-Null

# --- 1) MySQL --------------------------------------------------------------
if (Test-Port 3306) {
    Write-Step 'MySQL 已在 3306 监听，跳过'
}
else {
    if (-not (Test-Path $mysqld)) { throw "找不到 mysqld.exe：$mysqld" }
    $workDir = Resolve-MySqlWorkDir -Requested $MySqlWorkDir -IniPath $MyIni
    Write-Step "启动 MySQL80…（工作目录 $workDir）"
    # Start-Process 默认让子进程继承调用方的当前目录，于是 mysqld 的 CWD 会变成
    # 项目根目录，并一直持有该目录的句柄 —— 之后这个文件夹就删不掉、改不了名
    # （"文件夹正在使用"）。MySQL 本身根本不需要这个目录，必须显式把工作目录
    # 指到 datadir 或系统临时目录去，把项目目录从它的视野里摘掉。
    Start-Process -FilePath $mysqld `
        -ArgumentList "--defaults-file=`"$myIni`"" `
        -WorkingDirectory $workDir `
        -WindowStyle Hidden -PassThru |
        Select-Object -ExpandProperty Id |
        ForEach-Object { Set-Content -LiteralPath (Join-Path $dataDir 'mysqld.pid') -Value $_ -Encoding ascii }
    $ready = $false
    foreach ($i in 1..40) {
        Start-Sleep -Seconds 1
        if (Test-Port 3306) { $ready = $true; break }
    }
    if (-not $ready) { throw 'MySQL 40 秒内未就绪，检查 D:\MySQLData 与服务日志' }
    Write-Step 'MySQL 就绪'
}

# --- 2) FastAPI ------------------------------------------------------------
if (Test-Port $ApiPort) {
    Write-Step "API 已在 $ApiPort 监听，跳过"
}
else {
    if (-not (Test-Path $python)) { throw "找不到 venv Python：$python（先跑 uv sync）" }
    Write-Step "启动 API → http://127.0.0.1:$ApiPort"
    Start-Process -FilePath $python `
        -ArgumentList '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', $ApiPort, '--reload' `
        -WorkingDirectory $backend -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $dataDir 'uvicorn.log') `
        -RedirectStandardError (Join-Path $dataDir 'uvicorn.err.log')

    $health = $false
    foreach ($i in 1..45) {
        Start-Sleep -Seconds 1
        try {
            # No -SkipHttpErrorCheck here: this must stay Windows PowerShell 5.1
            # compatible (that switch only exists in PowerShell 7+).
            $res = Invoke-WebRequest -Uri "http://127.0.0.1:$ApiPort/api/v1/health" -TimeoutSec 3 -UseBasicParsing
            if ($res.StatusCode -eq 200) { $health = $true; break }
        }
        catch { }
    }
    if (-not $health) { throw "API 未通过健康检查，见 data\uvicorn.err.log" }
    Write-Step 'API 就绪'
}

# --- 3) Vite ---------------------------------------------------------------
if (-not $NoWeb) {
    if (Test-Port $WebPort) {
        Write-Step "Vite 已在 $WebPort 监听，跳过"
    }
    else {
        Write-Step "启动 Vite → http://127.0.0.1:$WebPort"
        # 走 npm run dev:web（内部用 node 直接执行 node_modules/vite/bin/vite.js），
        # 不依赖全局 pnpm / corepack，换机后也不需要额外装包管理器。
        Start-Process -FilePath 'npm.cmd' `
            -ArgumentList 'run', 'dev:web', '--', '--port', $WebPort, '--host', '127.0.0.1' `
            -WorkingDirectory $root -WindowStyle Hidden `
            -RedirectStandardOutput (Join-Path $dataDir 'vite.log') `
            -RedirectStandardError (Join-Path $dataDir 'vite.err.log')
        foreach ($i in 1..30) {
            Start-Sleep -Seconds 1
            if (Test-Port $WebPort) { Write-Step 'Vite 就绪'; break }
        }
    }
}

Write-Step "完成：API http://127.0.0.1:$ApiPort  /  站点 http://127.0.0.1:$ApiPort （生产构建）或 http://127.0.0.1:$WebPort （dev）"
