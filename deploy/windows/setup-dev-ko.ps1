<#
.SYNOPSIS
    OpenJarvis 한국어 개발 환경 설치 스크립트 (Windows 10/11 + NVIDIA GPU).

.DESCRIPTION
    소스 체크아웃에서 개발할 사람을 위한 스크립트입니다. 일반 사용자용 설치는
    deploy/windows/install.ps1 을 쓰세요. 이 스크립트는 다음을 순서대로 합니다.

      1. Windows / winget / NVIDIA 드라이버 확인
      2. winget으로 개발 도구 설치 (이미 있으면 건너뜀)
           Git, uv, Rustup, Node.js LTS, FFmpeg, Ollama,
           Visual Studio 2022 Build Tools (C++ 워크로드)
      3. 저장소 클론 (이미 저장소 안에서 실행하면 그 폴더 사용)
      4. Rust 툴체인 설치 (rust/rust-toolchain.toml 의 버전)
      5. uv sync (dev + server + desktop + speech + Rust 확장)
      6. faster-whisper GPU용 cuBLAS / cuDNN 9 설치 + PATH 등록
      7. frontend npm install
      8. Ollama 한국어 모델 다운로드 (기본 qwen3.5:9b)
      9. ~/.openjarvis/config.toml 을 8GB VRAM용 한국어 설정으로 생성

    문서: docs/getting-started/windows-dev-ko.md

.EXAMPLE
    # PowerShell (관리자 아님)에서:
    Set-ExecutionPolicy -Scope Process Bypass
    .\deploy\windows\setup-dev-ko.ps1

.EXAMPLE
    # 중간에 실패했으면 그 단계부터 다시 실행
    .\deploy\windows\setup-dev-ko.ps1 -From 7

.EXAMPLE
    .\setup-dev-ko.ps1 -RepoDir D:\dev\OpenJarvis -Model qwen3.5:4b -SkipSpeech
#>

[CmdletBinding()]
param(
    # 클론할 위치. 저장소 안에서 실행하면 무시하고 현재 저장소를 사용합니다.
    [string] $RepoDir = (Join-Path $HOME 'dev\OpenJarvis'),
    [string] $RepoUrl = 'https://github.com/ryusiwoo0112/OpenJarvis.git',
    # Ollama 모델 태그. 8GB VRAM 권장값은 qwen3.5:9b.
    [string] $Model = 'qwen3.5:9b',
    [switch] $SkipBuildTools,   # VS Build Tools 설치 생략 (이미 있으면 자동 생략)
    [switch] $SkipSpeech,       # 음성(STT/TTS) 의존성과 CUDA 라이브러리 생략
    [switch] $SkipFrontend,     # Node / npm install 생략
    [switch] $SkipModel,        # Ollama 모델 다운로드 생략
    [switch] $SkipConfig,       # ~/.openjarvis/config.toml 생성 생략
    [switch] $ForceConfig,      # 기존 config.toml 을 백업하고 덮어씀
    # 이 단계부터 다시 시작 (1·3단계 확인은 항상 실행). 예: -From 7
    [ValidateRange(1, 9)]
    [int] $From = 1
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

function Write-Step ($msg) { Write-Host "`n==> $msg" -ForegroundColor Magenta }
function Write-Info ($msg) { Write-Host "[정보] $msg" -ForegroundColor Cyan }
function Write-Ok   ($msg) { Write-Host "[완료] $msg" -ForegroundColor Green }
function Write-Warn2($msg) { Write-Host "[주의] $msg" -ForegroundColor Yellow }
function Stop-Setup ($msg) { Write-Host "[실패] $msg" -ForegroundColor Red; throw $msg }

# winget 등으로 설치한 도구가 현재 세션에 보이도록 레지스트리 PATH를 다시 읽음.
# (REG_EXPAND_SZ 항목의 %VAR% 를 직접 펼쳐야 함 — install.ps1 과 같은 이유)
function Update-PathFromRegistry {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user    = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = [Environment]::ExpandEnvironmentVariables("$machine;$user")
    $cargoBin = Join-Path $HOME '.cargo\bin'
    if ((Test-Path $cargoBin) -and ($env:Path -notlike "*$cargoBin*")) { $env:Path = "$cargoBin;$env:Path" }
}

# -From 보다 앞 단계면 건너뜀
function Test-Skip ([int] $n) {
    if ($n -lt $From) { Write-Info "건너뜀 (-From $From)"; return $true }
    return $false
}

# 'v22.15.0' / '10.9.2' 같은 문자열을 [version] 으로
function ConvertTo-Version ([string] $s) {
    $m = [regex]::Match($s, '\d+(\.\d+){1,3}')
    if ($m.Success) { return [version]$m.Value }
    return [version]'0.0'
}

# frontend/package.json engines: node >=22.22, npm >=11.19.0 <13
$MinNode = [version]'22.22'
$MinNpm  = [version]'11.19.0'
$NpmPin  = '11.19.0'   # packageManager 필드와 같은 버전

function Test-Command ($name) { [bool](Get-Command $name -ErrorAction SilentlyContinue) }

function Install-WingetPackage {
    param([string] $Id, [string] $Command, [string[]] $ExtraArgs = @())
    if ($Command -and (Test-Command $Command)) {
        Write-Ok "$Id 이미 설치됨 ($((Get-Command $Command).Source))"
        return
    }
    Write-Info "$Id 설치 중 (winget)..."
    $wingetArgs = @('install', '--id', $Id, '-e', '--silent',
              '--accept-source-agreements', '--accept-package-agreements') + $ExtraArgs
    & winget @wingetArgs
    # -1978335189 = 이미 설치됨(APPINSTALLER_CLI_ERROR_UPDATE_NOT_APPLICABLE 계열)
    if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne -1978335189) {
        Write-Warn2 "winget install $Id 종료 코드 $LASTEXITCODE — 수동 설치가 필요할 수 있습니다."
    }
    Update-PathFromRegistry
    if ($Command -and -not (Test-Command $Command)) {
        Write-Warn2 "$Command 이 아직 PATH에 없습니다. 새 PowerShell 창을 열고 스크립트를 다시 실행하세요."
    }
}

function Test-MsvcLinker {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $vswhere)) { return $false }
    $found = & $vswhere -latest -products * `
        -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 `
        -find 'VC\Tools\MSVC\**\bin\Host*\*\link.exe' 2>$null
    return [bool]($found | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf })
}

# ---------------------------------------------------------------------------
Write-Step '1/9 시스템 확인'
# ---------------------------------------------------------------------------
if ($PSVersionTable.Platform -and $PSVersionTable.Platform -ne 'Win32NT') {
    Stop-Setup 'Windows 전용 스크립트입니다.'
}
$build = [Environment]::OSVersion.Version.Build
if ($build -lt 17763) { Stop-Setup "Windows 10 1809 이상이 필요합니다 (현재 빌드 $build)." }
Write-Ok "Windows 빌드 $build"

if (-not (Test-Command winget)) {
    Stop-Setup 'winget이 없습니다. Microsoft Store에서 "앱 설치 관리자(App Installer)"를 설치한 뒤 다시 실행하세요.'
}
Write-Ok 'winget 사용 가능'

if (Test-Command nvidia-smi) {
    $gpu = (& nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>$null | Select-Object -First 1)
    Write-Ok "GPU: $gpu"
} else {
    Write-Warn2 'nvidia-smi 를 찾지 못했습니다. NVIDIA 드라이버(Game Ready/Studio)를 최신으로 설치하세요: https://www.nvidia.com/drivers'
}

# ---------------------------------------------------------------------------
Write-Step '2/9 개발 도구 설치 (winget)'
# ---------------------------------------------------------------------------
if (-not (Test-Skip 2)) {
Install-WingetPackage -Id 'Git.Git'              -Command 'git'
Install-WingetPackage -Id 'astral-sh.uv'         -Command 'uv'
Install-WingetPackage -Id 'Rustlang.Rustup'      -Command 'rustup'
Install-WingetPackage -Id 'Ollama.Ollama'        -Command 'ollama'
if (-not $SkipFrontend) { Install-WingetPackage -Id 'OpenJS.NodeJS.LTS' -Command 'node' }
if (-not $SkipSpeech)   { Install-WingetPackage -Id 'Gyan.FFmpeg'       -Command 'ffmpeg' }

if (Test-MsvcLinker) {
    Write-Ok 'MSVC Build Tools (link.exe) 있음'
} elseif ($SkipBuildTools) {
    Write-Warn2 'MSVC Build Tools 없음 — Rust 확장 빌드가 실패합니다 (-SkipBuildTools 지정됨).'
} else {
    Write-Info 'Visual Studio 2022 Build Tools + C++ 워크로드 설치 (수 GB, UAC 창이 뜹니다)...'
    Install-WingetPackage -Id 'Microsoft.VisualStudio.2022.BuildTools' -ExtraArgs @(
        '--override', '--wait --quiet --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended')
    if (-not (Test-MsvcLinker)) {
        Stop-Setup 'Build Tools 설치 후에도 link.exe 를 찾지 못했습니다. Visual Studio Installer에서 "C++를 사용한 데스크톱 개발"을 추가하세요.'
    }
    Write-Ok 'MSVC Build Tools 설치됨'
}

} # end step 2

# Node 버전은 -From 과 관계없이 frontend 단계 전에 항상 확인합니다.
# 이미 깔려 있던 오래된 Node(예: 22.15)는 Install-WingetPackage 가 건너뛰므로 여기서 올립니다.
if ((Test-Command node) -and -not $SkipFrontend -and $From -le 7) {
    $nodeVer = ConvertTo-Version (& node --version)
    if ($nodeVer -lt $MinNode) {
        Write-Info "Node $nodeVer → 최신 LTS로 업그레이드 (frontend 요구: >= $MinNode)"
        & winget upgrade --id OpenJS.NodeJS.LTS -e --silent --accept-source-agreements --accept-package-agreements
        if ($LASTEXITCODE -ne 0) {
            # winget 으로 설치한 Node가 아니면 upgrade 가 안 되므로 설치로 시도
            & winget install --id OpenJS.NodeJS.LTS -e --silent --force --accept-source-agreements --accept-package-agreements
        }
        Update-PathFromRegistry
        $nodeVer = ConvertTo-Version (& node --version)
    }
    if ($nodeVer -lt $MinNode) {
        Write-Warn2 "Node $nodeVer 이 여전히 $MinNode 보다 낮습니다. nvm 등 다른 방법으로 설치한 Node가 PATH 앞에 있는지 확인하세요 (where.exe node)."
    } else { Write-Ok "Node $nodeVer" }
}

# ---------------------------------------------------------------------------
Write-Step '3/9 저장소 준비'
# ---------------------------------------------------------------------------
$here = (Get-Location).Path
$scriptRepo = if ($PSScriptRoot) { Resolve-Path (Join-Path $PSScriptRoot '..\..') -ErrorAction SilentlyContinue } else { $null }
if (Test-Path (Join-Path $here 'pyproject.toml')) {
    $RepoDir = $here
} elseif ($scriptRepo -and (Test-Path (Join-Path $scriptRepo 'pyproject.toml'))) {
    $RepoDir = $scriptRepo.Path
} elseif (-not (Test-Path (Join-Path $RepoDir 'pyproject.toml'))) {
    Write-Info "$RepoUrl → $RepoDir 클론"
    New-Item -ItemType Directory -Force -Path (Split-Path $RepoDir) | Out-Null
    & git clone $RepoUrl $RepoDir
    if ($LASTEXITCODE -ne 0) { Stop-Setup 'git clone 실패' }
}
Set-Location $RepoDir
# Windows에서 긴 경로(node_modules, Rust target) 문제 예방
& git config core.longpaths true
Write-Ok "저장소: $RepoDir"

# ---------------------------------------------------------------------------
Write-Step '4/9 Rust 툴체인'
# ---------------------------------------------------------------------------
if (-not (Test-Skip 4)) {
$toolchain = (Select-String -Path 'rust\rust-toolchain.toml' -Pattern 'channel\s*=\s*"([^"]+)"').Matches[0].Groups[1].Value
& rustup toolchain install $toolchain --profile minimal --component rustfmt --component clippy
if ($LASTEXITCODE -ne 0) { Stop-Setup "rustup toolchain install $toolchain 실패" }
& rustup toolchain install stable --profile minimal   # Tauri(frontend/src-tauri) 빌드용
Write-Ok "Rust $toolchain (+ stable)"
} # end step 4

# ---------------------------------------------------------------------------
Write-Step '5/9 Python 의존성 (uv sync)'
# ---------------------------------------------------------------------------
if (-not (Test-Skip 5)) {
# uv가 requires-python(>=3.11,<3.14)에 맞는 Python을 직접 받아 .venv를 만듭니다.
# 3.12를 고정하는 이유: MeloTTS 의존성(mecab-python3 등)의 Windows 휠 호환성.
$syncArgs = @('sync', '--python', '3.12', '--extra', 'dev', '--extra', 'server', '--extra', 'desktop',
              '--group', 'desktop-native')
if (-not $SkipSpeech) { $syncArgs += @('--extra', 'speech') }
& uv @syncArgs
if ($LASTEXITCODE -ne 0) { Stop-Setup 'uv sync 실패 — 위 로그를 확인하세요 (대부분 MSVC/Rust 문제).' }
& uv run jarvis --version
Write-Ok 'uv sync 완료 (.venv)'
} # end step 5

# ---------------------------------------------------------------------------
Write-Step '6/9 음성 인식 GPU 라이브러리 (cuBLAS / cuDNN 9)'
# ---------------------------------------------------------------------------
if (Test-Skip 6) {
} elseif ($SkipSpeech) {
    Write-Info '건너뜀 (-SkipSpeech)'
} else {
    # faster-whisper(CTranslate2 4.x)는 CUDA 12용 cuBLAS와 cuDNN 9 DLL이 PATH에 있어야
    # GPU를 씁니다. CUDA Toolkit 전체 대신 NVIDIA의 pip 휠을 .venv에 넣고 bin 폴더를
    # 사용자 PATH에 추가합니다. 실패해도 CPU로는 동작합니다.
    & uv pip install 'nvidia-cublas-cu12' 'nvidia-cudnn-cu12==9.*'
    $nv = Join-Path $RepoDir '.venv\Lib\site-packages\nvidia'
    $dllDirs = @('cublas\bin', 'cudnn\bin') | ForEach-Object { Join-Path $nv $_ } | Where-Object { Test-Path $_ }
    if ($dllDirs.Count -eq 2) {
        $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
        foreach ($d in $dllDirs) {
            if ($userPath -notlike "*$d*") { $userPath = "$userPath;$d" }
        }
        [Environment]::SetEnvironmentVariable('Path', $userPath, 'User')
        Update-PathFromRegistry
        Write-Ok 'cuBLAS / cuDNN DLL 경로를 사용자 PATH에 추가'
        $probe = @'
from faster_whisper import WhisperModel
import numpy as np
m = WhisperModel("tiny", device="cuda", compute_type="int8_float16")
list(m.transcribe(np.zeros(16000, dtype=np.float32), language="ko")[0])
print("FASTER_WHISPER_CUDA_OK", flush=True)
# Windows에서 CTranslate2 CUDA 객체 정리 중 프로세스가 비정상 종료 코드로 끝나는
# 경우가 있어, 결과를 찍은 뒤 정리 단계를 건너뛰고 바로 종료합니다.
import os; os._exit(0)
'@
        # PowerShell 5.1은 네이티브 인자 안의 큰따옴표를 깨뜨리므로 파일로 실행
        $probeFile = Join-Path $env:TEMP 'openjarvis-whisper-probe.py'
        [IO.File]::WriteAllText($probeFile, $probe, (New-Object Text.UTF8Encoding $false))
        $env:HF_HUB_DISABLE_SYMLINKS_WARNING = '1'
        # 종료 코드가 아니라 출력된 표시 문자열로 성공을 판단합니다.
        # (stderr 를 리디렉션하면 PS 5.1 + ErrorAction Stop 에서 예외가 나므로 잠시 Continue)
        $eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
        $probeOut = & uv run python $probeFile 2>&1 | ForEach-Object { "$_" }
        $ErrorActionPreference = $eap
        if (($probeOut -join "`n") -match 'FASTER_WHISPER_CUDA_OK') {
            Write-Ok 'faster-whisper GPU(CUDA) 동작 확인'
        } else {
            $probeOut | Select-Object -Last 15 | ForEach-Object { Write-Host "    $_" }
            Write-Warn2 'faster-whisper GPU 테스트 실패 — config에서 speech.device = "cpu" 로 쓰세요 (가이드의 문제 해결 참고).'
        }
    } else {
        Write-Warn2 'nvidia-cublas/cudnn 휠의 bin 폴더를 찾지 못했습니다. 음성 인식은 CPU로 동작합니다.'
    }
}

# ---------------------------------------------------------------------------
Write-Step '7/9 프런트엔드 (npm install)'
# ---------------------------------------------------------------------------
if (Test-Skip 7) {
} elseif ($SkipFrontend) {
    Write-Info '건너뜀 (-SkipFrontend)'
} else {
    Push-Location (Join-Path $RepoDir 'frontend')
    # frontend/.npmrc 의 engine-strict=true 때문에 npm 이 11.19 미만이면 설치가 거부됩니다.
    # Node 22에 딸린 npm 10.x 를 전역 교체(관리자 권한 필요)하는 대신, 맞는 npm 을 npx 로 실행합니다.
    $npmVer = ConvertTo-Version (& npm --version)
    if ($npmVer -ge $MinNpm -and $npmVer -lt [version]'13.0') {
        & npm install --no-audit --no-fund
    } else {
        Write-Info "npm $npmVer → npm@$NpmPin 으로 설치 (npx, 전역 변경 없음)"
        & npx --yes "npm@$NpmPin" install --no-audit --no-fund
    }
    $npmExit = $LASTEXITCODE
    Pop-Location
    if ($npmExit -ne 0) { Write-Warn2 'npm install 실패 — frontend 폴더에서 다시 실행해 보세요.' } else { Write-Ok 'frontend 의존성 설치' }
}

# ---------------------------------------------------------------------------
Write-Step "8/9 Ollama 모델 ($Model)"
# ---------------------------------------------------------------------------
if (Test-Skip 8) {
} elseif ($SkipModel) {
    Write-Info '건너뜀 (-SkipModel)'
} else {
    $up = $false
    try { Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/version' -TimeoutSec 3 | Out-Null; $up = $true } catch {}
    if (-not $up) {
        Write-Info 'Ollama 서버 시작...'
        Start-Process -FilePath 'ollama' -ArgumentList 'serve' -WindowStyle Hidden
        foreach ($i in 1..30) {
            Start-Sleep -Seconds 1
            try { Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/version' -TimeoutSec 2 | Out-Null; $up = $true; break } catch {}
        }
    }
    if (-not $up) {
        Write-Warn2 "Ollama 서버에 연결하지 못했습니다. 트레이의 Ollama를 실행한 뒤 'ollama pull $Model' 을 직접 실행하세요."
    } else {
        # 네트워크가 끊기면 pull 이 중간에 실패합니다. 받은 부분은 이어받으므로 몇 번 재시도합니다.
        $pulled = $false
        foreach ($try in 1..5) {
            & ollama pull $Model
            if ($LASTEXITCODE -eq 0) { $pulled = $true; break }
            Write-Warn2 "ollama pull 실패 ($try/5) — 10초 후 이어받기 재시도"
            Start-Sleep -Seconds 10
        }
        if ($pulled) { Write-Ok "$Model 다운로드 완료" }
        else { Write-Warn2 "ollama pull $Model 이 5번 모두 실패했습니다. 네트워크/방화벽/백신을 확인하고 'ollama pull $Model' 을 직접 실행하세요 (이어받기됨)." }
    }
}

# ---------------------------------------------------------------------------
Write-Step '9/9 한국어 설정 (~/.openjarvis/config.toml)'
# ---------------------------------------------------------------------------
$cfgDir  = Join-Path $HOME '.openjarvis'
$cfgPath = Join-Path $cfgDir 'config.toml'
if ($SkipConfig) {
    Write-Info '건너뜀 (-SkipConfig)'
} elseif ((Test-Path $cfgPath) -and -not $ForceConfig) {
    Write-Info "$cfgPath 이 이미 있어 그대로 둡니다 (덮어쓰려면 -ForceConfig)."
} else {
    New-Item -ItemType Directory -Force -Path $cfgDir | Out-Null
    if (Test-Path $cfgPath) {
        $bak = "$cfgPath.bak-$(Get-Date -Format yyyyMMddHHmmss)"
        Copy-Item $cfgPath $bak
        Write-Info "기존 설정 백업: $bak"
    }
    $config = @"
# OpenJarvis 한국어 설정 — RTX 3070 (8GB VRAM) 기준
# 생성: deploy/windows/setup-dev-ko.ps1  /  설명: docs/getting-started/windows-dev-ko.md

[engine]
default = "ollama"

[engine.ollama]
host = "http://127.0.0.1:11434"

[intelligence]
# 8GB VRAM에 전부 올라가는 한국어 성능 최상위권 모델 (Q4_K_M, 약 6.6GB).
# 더 가볍게: "qwen3.5:4b"  /  한국어 특화 초경량: EXAONE 4.0 1.2B (llama.cpp)
default_model = "$Model"

[agent]
default_agent = "simple"

# 아래 두 섹션은 한국어 프롬프트 PR(language 지침)이 병합된 뒤부터 적용됩니다.
# 그 전에는 무시될 뿐 오류는 나지 않습니다.
[system_prompt]
language = "ko"
timezone = "Asia/Seoul"

[speech]
language = "ko"
model = "large-v3-turbo"
# LLM이 VRAM을 거의 다 쓰므로 음성 인식은 CPU(int8)에서 돌립니다.
# VRAM 여유가 있으면 device = "cuda", compute_type = "int8_float16" 로 바꾸세요.
device = "cpu"
compute_type = "int8"
"@
    # UTF-8 (BOM 없음)으로 저장 — tomllib은 BOM을 허용하지 않음
    [IO.File]::WriteAllText($cfgPath, $config, (New-Object Text.UTF8Encoding $false))
    Write-Ok "설정 저장: $cfgPath"
}

Write-Host ''
Write-Ok '설치가 끝났습니다. 새 PowerShell 창에서 다음을 실행해 보세요:'
Write-Host "  cd $RepoDir"
Write-Host '  uv run jarvis doctor            # 환경 점검'
Write-Host '  uv run jarvis chat              # 한국어 대화 (터미널)'
Write-Host '  uv run jarvis gui               # 브라우저 UI (API + Vite)'
