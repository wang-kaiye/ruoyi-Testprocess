# 一键启动 / 停止本地测试环境
# 用法：services.ps1 start|stop|restart|status [-IncludeMysql]
# 也可以直接双击 scripts\start-all.bat / stop-all.bat

[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet('start', 'stop', 'restart', 'status')]
    [string]$Action = 'status',

    # stop / restart 时是否连 MySQL80 服务一起停掉
    [switch]$IncludeMysql
)

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

$Root = Split-Path -Parent $PSScriptRoot
$Runtime = Join-Path $Root 'runtime'
New-Item -ItemType Directory -Force -Path $Runtime | Out-Null

# ---------------------------------------------------------------- 配置
$BackendPort = 8080
$FrontendPort = 1024
$RedisPort = 6379
$MysqlPort = 3306
$MysqlService = 'MySQL80'

$RedisExe = if ($env:RUOYI_REDIS_EXE) {
    $env:RUOYI_REDIS_EXE
} else {
    'D:\software\Redis-x64-3.2.100\redis-server.exe'
}

$JavaExe = if ($env:JAVA_HOME) {
    Join-Path $env:JAVA_HOME 'bin\java.exe'
} elseif (Test-Path 'D:\develop\JDK17\bin\java.exe') {
    'D:\develop\JDK17\bin\java.exe'
} else {
    'java'
}

$JarPath = Join-Path $Root 'backend\ruoyi-admin\target\ruoyi-admin.jar'
$BackendDir = Join-Path $Root 'backend'
$FrontendDir = Join-Path $Root 'frontend'

$BackendOut = Join-Path $Runtime 'backend.out.log'
$BackendErr = Join-Path $Runtime 'backend.err.log'
$FrontendOut = Join-Path $Runtime 'frontend.out.log'
$FrontendErr = Join-Path $Runtime 'frontend.err.log'
$RedisOut = Join-Path $Runtime 'redis.out.log'
$RedisErr = Join-Path $Runtime 'redis.err.log'

# ---------------------------------------------------------------- 工具函数
function Write-Step($Message) {
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Write-Ok($Message) {
    Write-Host "    [OK] $Message" -ForegroundColor Green
}

function Write-Warn($Message) {
    Write-Host "    [!] $Message" -ForegroundColor Yellow
}

function Test-Port([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
        if (-not $async.AsyncWaitHandle.WaitOne(300)) { return $false }
        $client.EndConnect($async)
        return $true
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

function Get-PortPid([int]$Port) {
    try {
        $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction Stop |
            Select-Object -First 1
        if ($conn) { return [int]$conn.OwningProcess }
    } catch {
        $line = netstat -ano | Select-String -Pattern (":$Port\s+.*LISTENING") |
            Select-Object -First 1
        if ($line -and $line.Line -match '(\d+)\s*$') { return [int]$matches[1] }
    }
    return $null
}

function Wait-Port([int]$Port, [int]$TimeoutSec) {
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-Port $Port) { return $true }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Wait-Http([string]$Url, [int]$TimeoutSec) {
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
            if ($resp.StatusCode -eq 200) { return $true }
        } catch {
            # 连接拒绝 / 超时都继续等
        }
        Start-Sleep -Milliseconds 800
    }
    return $false
}

function Stop-ByPort([int]$Port, [string]$Name, [string]$CommandPattern) {
    $processId = Get-PortPid $Port
    if (-not $processId) {
        Write-Warn "$Name 未在运行（端口 $Port 空闲）"
        return
    }

    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$processId" -ErrorAction SilentlyContinue
    if ($CommandPattern -and $proc -and $proc.CommandLine -notmatch $CommandPattern) {
        Write-Warn "端口 $Port 被其他进程占用（PID $processId），跳过：$($proc.Name)"
        return
    }

    taskkill /PID $processId /T /F 2>&1 | Out-Null
    if (Wait-Port $Port 10) {
        Write-Warn "$Name 停止失败，端口 $Port 仍在监听"
    } else {
        Write-Ok "$Name 已停止（PID $processId）"
    }
}

function Show-LogTail([string]$Path, [int]$Lines = 20) {
    if (Test-Path $Path) {
        Write-Host "---- $Path 最后 $Lines 行 ----" -ForegroundColor DarkGray
        Get-Content $Path -Tail $Lines | ForEach-Object { Write-Host $_ }
        Write-Host "--------------------------------" -ForegroundColor DarkGray
    }
}

# ---------------------------------------------------------------- MySQL
function Start-Mysql {
    $service = Get-Service -Name $MysqlService -ErrorAction SilentlyContinue
    if (-not $service) {
        Write-Warn "没有找到 MySQL 服务 $MysqlService，跳过"
        return
    }
    if ($service.Status -eq 'Running') {
        Write-Ok "MySQL 已在运行"
        return
    }
    try {
        Start-Service -Name $MysqlService
        if (Wait-Port $MysqlPort 30) {
            Write-Ok "MySQL 已启动"
        } else {
            Write-Warn "MySQL 服务已启动，但 3306 端口还没监听"
        }
    } catch {
        Write-Warn "MySQL 启动失败，可能需要管理员权限：$($_.Exception.Message)"
    }
}

function Stop-Mysql {
    $service = Get-Service -Name $MysqlService -ErrorAction SilentlyContinue
    if (-not $service -or $service.Status -ne 'Running') {
        Write-Warn "MySQL 未在运行"
        return
    }
    try {
        Stop-Service -Name $MysqlService
        Write-Ok "MySQL 已停止"
    } catch {
        Write-Warn "MySQL 停止失败，可能需要管理员权限：$($_.Exception.Message)"
    }
}

# ---------------------------------------------------------------- Redis
function Start-Redis {
    if (Test-Port $RedisPort) {
        Write-Ok "Redis 已在运行"
        return
    }
    if (-not (Test-Path $RedisExe)) {
        throw "找不到 Redis：$RedisExe`n可以设置环境变量 RUOYI_REDIS_EXE 指向 redis-server.exe"
    }
    Start-Process -FilePath $RedisExe `
        -ArgumentList '--port', "$RedisPort", '--save', '""', '--appendonly', 'no' `
        -WorkingDirectory (Split-Path $RedisExe) `
        -RedirectStandardOutput $RedisOut `
        -RedirectStandardError $RedisErr `
        -WindowStyle Hidden
    if (Wait-Port $RedisPort 10) {
        Write-Ok "Redis 已启动（$RedisPort）"
    } else {
        throw "Redis 启动后端口 $RedisPort 没有监听"
    }
}

# ---------------------------------------------------------------- 后端
function Start-Backend {
    if (Test-Port $BackendPort) {
        Write-Ok "后端已在运行（$BackendPort）"
        return
    }
    if (-not (Test-Port $MysqlPort)) {
        throw "MySQL 3306 没在监听，先启动 MySQL 再起后端"
    }
    if (-not (Test-Path $JarPath)) {
        Write-Warn "没有找到 jar，先执行 mvn package（第一次会下载依赖）"
        Push-Location $BackendDir
        try {
            & mvn -B -DskipTests package
            if ($LASTEXITCODE -ne 0) { throw "mvn package 失败，退出码 $LASTEXITCODE" }
        } finally {
            Pop-Location
        }
    }

    $javaVersion = (cmd /c "`"$JavaExe`" -version 2>&1" | Select-Object -First 1)
    if ($javaVersion -notmatch '17') {
        Write-Warn "当前 Java 不是 17：$javaVersion"
        Write-Warn "检查 JAVA_HOME 是否指向 JDK 17"
    }

    Start-Process -FilePath $JavaExe `
        -ArgumentList '-Dfile.encoding=UTF-8', '-jar', $JarPath `
        -WorkingDirectory $BackendDir `
        -RedirectStandardOutput $BackendOut `
        -RedirectStandardError $BackendErr `
        -WindowStyle Hidden

    if (Wait-Http "http://127.0.0.1:$BackendPort/getInfo" 90) {
        Write-Ok "后端已启动（$BackendPort）"
    } else {
        Show-LogTail $BackendOut 25
        throw "后端 90 秒内没有启动成功，看看上面的日志"
    }
}

# ---------------------------------------------------------------- 前端
function Start-Frontend {
    if (Test-Port $FrontendPort) {
        Write-Ok "前端已在运行（$FrontendPort）"
        return
    }
    if (-not (Test-Path $FrontendDir)) {
        throw "没有前端目录：$FrontendDir`n先执行：git clone --depth 1 https://gitee.com/ys-gitee/RuoYi-Vue3.git frontend"
    }

    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $npm) { throw "没有找到 npm，先安装 Node.js" }

    if (-not (Test-Path (Join-Path $FrontendDir 'node_modules'))) {
        Write-Warn "前端依赖没装，执行 npm install（可能要好几分钟）"
        Push-Location $FrontendDir
        try {
            & $npm.Source install --no-audit --no-fund
            if ($LASTEXITCODE -ne 0) { throw "npm install 失败，退出码 $LASTEXITCODE" }
        } finally {
            Pop-Location
        }
    }

    Start-Process -FilePath $npm.Source `
        -ArgumentList 'run', 'dev', '--', '--port', "$FrontendPort", '--strictPort', '--host', '127.0.0.1' `
        -WorkingDirectory $FrontendDir `
        -RedirectStandardOutput $FrontendOut `
        -RedirectStandardError $FrontendErr `
        -WindowStyle Hidden

    if (Wait-Http "http://127.0.0.1:$FrontendPort" 60) {
        Write-Ok "前端已启动（$FrontendPort）"
    } else {
        Show-LogTail $FrontendErr 25
        throw "前端 60 秒内没有启动成功"
    }
}

# ---------------------------------------------------------------- 动作
function Start-All {
    Write-Host "启动本地测试环境..." -ForegroundColor Cyan
    Start-Mysql
    Start-Redis
    Start-Backend
    Start-Frontend

    Write-Host ""
    Write-Host "全部启动完成：" -ForegroundColor Green
    Write-Host "  后端  http://127.0.0.1:$BackendPort"
    Write-Host "  前端  http://127.0.0.1:$FrontendPort  (admin / admin123)"
    Write-Host "  Redis 127.0.0.1:$RedisPort"
}

function Stop-All {
    Write-Host "停止本地测试环境..." -ForegroundColor Cyan
    Stop-ByPort $FrontendPort '前端' 'vite'
    Stop-ByPort $BackendPort '后端' 'ruoyi-admin\.jar'
    Stop-ByPort $RedisPort 'Redis' 'redis-server'

    # 前端 npm 父进程可能还挂着，顺手清理命令行里带 dev + 1024 的 node 进程
    Get-CimInstance Win32_Process -Filter "Name='node.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match 'vite' -and $_.CommandLine -match "$FrontendPort" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

    if ($IncludeMysql) {
        Stop-Mysql
    } else {
        Write-Host ""
        Write-Host "MySQL80 保持运行；要一起停加参数 -IncludeMysql" -ForegroundColor DarkGray
    }
}

function Show-Status {
    Write-Host ""
    Write-Host "本地测试环境状态" -ForegroundColor Cyan
    Write-Host ("{0,-8} {1,-8} {2,-8} {3}" -f '服务', '端口', '状态', 'PID')
    Write-Host ("{0,-8} {1,-8} {2,-8} {3}" -f '----', '----', '----', '---')

    $mysql = Get-Service -Name $MysqlService -ErrorAction SilentlyContinue
    if ($mysql) {
        $mysqlState = if ($mysql.Status -eq 'Running') { '运行中' } else { '已停止' }
    } else {
        $mysqlState = '未安装'
    }
    Write-Host ("{0,-8} {1,-8} {2,-8} {3}" -f 'MySQL', $MysqlPort, $mysqlState, '-')

    $checks = @(
        @{ Name = 'Redis'; Port = $RedisPort },
        @{ Name = '后端'; Port = $BackendPort },
        @{ Name = '前端'; Port = $FrontendPort }
    )
    foreach ($item in $checks) {
        $processId = Get-PortPid $item.Port
        if ($processId) {
            $proc = Get-Process -Id $processId -ErrorAction SilentlyContinue
            $name = if ($proc) { $proc.ProcessName } else { 'unknown' }
            Write-Host ("{0,-8} {1,-8} {2,-8} {3} ({4})" -f $item.Name, $item.Port, '运行中', $processId, $name)
        } else {
            Write-Host ("{0,-8} {1,-8} {2,-8} {3}" -f $item.Name, $item.Port, '已停止', '-')
        }
    }
}

switch ($Action) {
    'start' { Start-All }
    'stop' { Stop-All }
    'restart' { Stop-All; Start-Sleep -Seconds 1; Start-All }
    'status' { Show-Status }
}
