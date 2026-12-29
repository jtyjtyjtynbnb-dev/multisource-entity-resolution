[CmdletBinding()]
param(
    [int]$Port = 8001,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

try {
    $Host.UI.RawUI.WindowTitle = "多源数据关联建模软件 · 端口 $Port"
} catch {
    # Non-interactive hosts do not expose a window title.
}

function Write-Step {
    param([string]$Message)
    Write-Host "  · $Message" -ForegroundColor Cyan
}

function Write-Ok {
    param([string]$Message)
    Write-Host "  ✓ $Message" -ForegroundColor Green
}

function Fail {
    param([string]$Message)
    Write-Host ""
    Write-Host "  [启动失败] $Message" -ForegroundColor Red
    Write-Host ""
    exit 1
}

Write-Host ""
Write-Host "  多源数据关联建模软件" -ForegroundColor White
Write-Host "  本地实体关联工作台" -ForegroundColor DarkGray
Write-Host ""

Write-Step "检查 Python 环境..."
$pythonCommand = $null
$pythonPrefix = @()

$python = Get-Command python -ErrorAction SilentlyContinue
if ($python) {
    $pythonCommand = $python.Source
} else {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        $pythonCommand = $py.Source
        $pythonPrefix = @("-3")
    }
}
if (-not $pythonCommand) {
    Fail "未找到 Python。请安装 Python 3.10+，并在安装时勾选 Add Python to PATH。"
}

$versionArgs = @($pythonPrefix) + @("-c", "import sys; print(sys.version.split()[0])")
$pythonVersion = & $pythonCommand @versionArgs
if ($LASTEXITCODE -ne 0) {
    Fail "Python 无法正常运行，请检查安装。"
}
Write-Ok "Python $pythonVersion"

Write-Step "检查后端依赖..."
$importArgs = @($pythonPrefix) + @("-c", "import fastapi, uvicorn, multipart, pydantic")
& $pythonCommand @importArgs 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Step "首次运行，安装后端依赖..."
    $installArgs = @($pythonPrefix) + @("-m", "pip", "install", "-e", ".")
    & $pythonCommand @installArgs
    if ($LASTEXITCODE -ne 0) {
        Fail "后端依赖安装失败，请检查网络后重试。"
    }
}
Write-Ok "后端依赖就绪"

$distIndex = Join-Path $Root "frontend\dist\index.html"
if (-not (Test-Path $distIndex)) {
    Write-Step "未找到前端构建产物，尝试构建..."
    $packageManager = $null
    if (Get-Command pnpm -ErrorAction SilentlyContinue) {
        $packageManager = "pnpm"
    } elseif (Get-Command npm -ErrorAction SilentlyContinue) {
        $packageManager = "npm"
    }
    if (-not $packageManager) {
        Fail "请安装 Node.js 20+ 和 pnpm，然后在 frontend 目录执行 pnpm install 和 pnpm build。"
    }

    Push-Location (Join-Path $Root "frontend")
    try {
        & $packageManager install
        if ($LASTEXITCODE -ne 0) {
            throw "前端依赖安装失败。"
        }
        if ($packageManager -eq "pnpm") {
            & pnpm build
        } else {
            & npm run build
        }
        if ($LASTEXITCODE -ne 0) {
            throw "前端构建失败。"
        }
    } catch {
        Pop-Location
        Fail $_.Exception.Message
    }
    Pop-Location
}
Write-Ok "前端资源就绪"

function Test-AppHealth {
    try {
        $response = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/health" -TimeoutSec 1
        return $response.status -eq "ok"
    } catch {
        return $false
    }
}

if (Test-AppHealth) {
    Write-Ok "软件已在端口 $Port 运行"
    if (-not $NoBrowser) {
        Start-Process "http://127.0.0.1:$Port/"
    }
    Write-Host ""
    Write-Host "  访问地址：http://127.0.0.1:$Port/" -ForegroundColor White
    Write-Host "  API 文档：http://127.0.0.1:$Port/docs" -ForegroundColor DarkGray
    Write-Host ""
    Start-Sleep -Seconds 2
    exit 0
}

$listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -First 1
if ($listener) {
    Fail "端口 $Port 已被其他程序占用（PID $($listener.OwningProcess)），请关闭占用程序后重试。"
}

$openJob = $null
if (-not $NoBrowser) {
    $openJob = Start-Job -ScriptBlock {
        param([string]$Url)
        for ($i = 0; $i -lt 60; $i++) {
            try {
                $response = Invoke-RestMethod -Uri "$Url/api/health" -TimeoutSec 1
                if ($response.status -eq "ok") {
                    Start-Process $Url
                    return
                }
            } catch {
                # Server is still starting.
            }
            Start-Sleep -Milliseconds 500
        }
    } -ArgumentList "http://127.0.0.1:$Port"
}

Write-Host ""
Write-Host "  服务启动中..." -ForegroundColor Cyan
Write-Host "  访问地址：http://127.0.0.1:$Port/" -ForegroundColor White
Write-Host "  API 文档：http://127.0.0.1:$Port/docs" -ForegroundColor DarkGray
Write-Host "  按 Ctrl+C 停止服务" -ForegroundColor DarkGray
Write-Host ""

$serverArgs = @($pythonPrefix) + @(
    "-m", "uvicorn", "app.main:app",
    "--host", "127.0.0.1",
    "--port", "$Port"
)

try {
    & $pythonCommand @serverArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "  [服务异常退出] 请查看上方日志。" -ForegroundColor Red
        exit $LASTEXITCODE
    }
} finally {
    if ($openJob) {
        Stop-Job $openJob -ErrorAction SilentlyContinue | Out-Null
        Remove-Job $openJob -Force -ErrorAction SilentlyContinue | Out-Null
    }
}
