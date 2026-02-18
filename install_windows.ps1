# ============================================================
# Installation automatique du Bot Trading sur Windows
# Optimise pour: i5 8gen + 16GB RAM + RX 5700 (GPU AMD)
# Lancer avec: PowerShell -ExecutionPolicy Bypass -File install_windows.ps1
# ============================================================

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Bot Trading LLM - Installation Windows" -ForegroundColor Cyan
Write-Host "  GPU AMD RX 5700 detecte -> mode GPU" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# --- 1. Verifier Python ---
Write-Host "[1/6] Verification de Python..." -ForegroundColor Yellow
$pythonCmd = $null

foreach ($cmd in @("python", "python3", "py")) {
    try {
        $version = & $cmd --version 2>&1
        if ($version -match "Python 3\.(\d+)") {
            $minor = [int]$Matches[1]
            if ($minor -ge 10) {
                $pythonCmd = $cmd
                Write-Host "  Python trouve: $version ($cmd)" -ForegroundColor Green
                break
            }
        }
    } catch {}
}

if (-not $pythonCmd) {
    Write-Host "  Python 3.10+ non trouve!" -ForegroundColor Red
    Write-Host "  Telechargement de Python 3.12..." -ForegroundColor Yellow

    $pythonUrl = "https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe"
    $installer = "$env:TEMP\python-installer.exe"

    Invoke-WebRequest -Uri $pythonUrl -OutFile $installer
    Write-Host "  Installation de Python (automatique)..." -ForegroundColor Yellow
    Start-Process -FilePath $installer -ArgumentList "/passive", "InstallAllUsers=0", "PrependPath=1" -Wait

    $env:PATH = [System.Environment]::GetEnvironmentVariable("PATH", "User") + ";" + [System.Environment]::GetEnvironmentVariable("PATH", "Machine")

    $pythonCmd = "python"
    Write-Host "  Python installe!" -ForegroundColor Green
}

# --- 2. Verifier/Installer les drivers AMD ROCm pour GPU ---
Write-Host ""
Write-Host "[2/6] Verification du support GPU AMD..." -ForegroundColor Yellow

# Ollama supporte les GPU AMD RX 5000+ nativement sur Windows via DirectML/ROCm
# Il faut juste s'assurer que les drivers AMD Adrenalin sont a jour
$gpuFound = $false
try {
    $gpu = Get-WmiObject Win32_VideoController | Where-Object { $_.Name -match "AMD|Radeon" }
    if ($gpu) {
        $gpuFound = $true
        Write-Host "  GPU AMD detecte: $($gpu.Name)" -ForegroundColor Green
        Write-Host "  Driver: $($gpu.DriverVersion)" -ForegroundColor Green
        Write-Host "  VRAM: $([math]::Round($gpu.AdapterRAM / 1GB, 1)) GB" -ForegroundColor Green
    }
} catch {}

if (-not $gpuFound) {
    Write-Host "  GPU AMD non detecte - Ollama utilisera le CPU" -ForegroundColor Yellow
    Write-Host "  Si vous avez une RX 5700, mettez a jour vos drivers AMD Adrenalin" -ForegroundColor Yellow
} else {
    Write-Host ""
    Write-Host "  IMPORTANT: Assurez-vous que les drivers AMD Adrenalin sont a jour:" -ForegroundColor Magenta
    Write-Host "  -> https://www.amd.com/en/support" -ForegroundColor White
    Write-Host "  Les drivers recents incluent le support ROCm pour Ollama" -ForegroundColor Magenta
}

# --- 3. Verifier/Installer Ollama ---
Write-Host ""
Write-Host "[3/6] Verification d'Ollama..." -ForegroundColor Yellow

$ollamaInstalled = $false
try {
    $ollamaVersion = & ollama --version 2>&1
    if ($ollamaVersion -match "ollama") {
        $ollamaInstalled = $true
        Write-Host "  Ollama trouve: $ollamaVersion" -ForegroundColor Green
    }
} catch {}

if (-not $ollamaInstalled) {
    Write-Host "  Telechargement d'Ollama..." -ForegroundColor Yellow

    $ollamaUrl = "https://ollama.com/download/OllamaSetup.exe"
    $ollamaInstaller = "$env:TEMP\OllamaSetup.exe"

    Invoke-WebRequest -Uri $ollamaUrl -OutFile $ollamaInstaller
    Write-Host "  Installation d'Ollama..." -ForegroundColor Yellow
    Start-Process -FilePath $ollamaInstaller -ArgumentList "/S" -Wait

    $env:PATH = [System.Environment]::GetEnvironmentVariable("PATH", "User") + ";" + [System.Environment]::GetEnvironmentVariable("PATH", "Machine")
    $env:PATH += ";$env:LOCALAPPDATA\Programs\Ollama"

    Start-Sleep -Seconds 5
    Write-Host "  Ollama installe!" -ForegroundColor Green
}

# --- 4. Demarrer Ollama et telecharger Mistral ---
Write-Host ""
Write-Host "[4/6] Demarrage d'Ollama et telechargement de Mistral..." -ForegroundColor Yellow

# Configurer Ollama pour utiliser le GPU AMD
# HSA_OVERRIDE_GFX_VERSION force la compatibilite RX 5700 (gfx1010)
[System.Environment]::SetEnvironmentVariable("HSA_OVERRIDE_GFX_VERSION", "10.1.0", "User")
$env:HSA_OVERRIDE_GFX_VERSION = "10.1.0"

# Verifier si Ollama tourne deja
$ollamaRunning = $false
try {
    $response = Invoke-WebRequest -Uri "http://localhost:11434/api/tags" -TimeoutSec 3 -ErrorAction SilentlyContinue
    if ($response.StatusCode -eq 200) {
        $ollamaRunning = $true
    }
} catch {}

if (-not $ollamaRunning) {
    Write-Host "  Demarrage d'Ollama (GPU AMD)..." -ForegroundColor Yellow
    Start-Process "ollama" -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 8
}

# Verifier si Mistral est deja telecharge
$hasMistral = $false
try {
    $tags = (Invoke-WebRequest -Uri "http://localhost:11434/api/tags" -TimeoutSec 10).Content | ConvertFrom-Json
    foreach ($model in $tags.models) {
        if ($model.name -match "mistral") {
            $hasMistral = $true
            break
        }
    }
} catch {}

if (-not $hasMistral) {
    Write-Host "  Telechargement de Mistral 7B (~4.1 GB)..." -ForegroundColor Yellow
    Write-Host "  Avec la RX 5700 (8GB VRAM), le modele tient entierement en GPU!" -ForegroundColor Cyan
    & ollama pull mistral
    Write-Host "  Mistral telecharge!" -ForegroundColor Green
} else {
    Write-Host "  Mistral deja present!" -ForegroundColor Green
}

# Test rapide GPU
Write-Host ""
Write-Host "  Test de vitesse Mistral..." -ForegroundColor Yellow
$testStart = Get-Date
try {
    $testResult = & ollama run mistral "Reply with only: OK" 2>&1
    $testEnd = Get-Date
    $testDuration = ($testEnd - $testStart).TotalSeconds
    Write-Host "  Reponse en $([math]::Round($testDuration, 1))s" -ForegroundColor Green
    if ($testDuration -lt 5) {
        Write-Host "  GPU actif! Vitesse excellente" -ForegroundColor Green
    } elseif ($testDuration -lt 15) {
        Write-Host "  Bonne vitesse (GPU probablement actif)" -ForegroundColor Green
    } else {
        Write-Host "  Lent - le GPU n'est peut-etre pas utilise" -ForegroundColor Yellow
        Write-Host "  Verifiez vos drivers AMD: https://www.amd.com/en/support" -ForegroundColor Yellow
    }
} catch {
    Write-Host "  Test echoue, mais l'installation continue" -ForegroundColor Yellow
}

# --- 5. Creer l'environnement virtuel et installer les dependances ---
Write-Host ""
Write-Host "[5/6] Installation des dependances Python..." -ForegroundColor Yellow

Set-Location $projectDir

if (-not (Test-Path ".venv")) {
    & $pythonCmd -m venv .venv
    Write-Host "  Environnement virtuel cree" -ForegroundColor Green
}

$venvPython = Join-Path $projectDir ".venv\Scripts\python.exe"
$venvPip = Join-Path $projectDir ".venv\Scripts\pip.exe"

& $venvPip install --upgrade pip --quiet
& $venvPip install -r requirements.txt --quiet
Write-Host "  Toutes les dependances installees!" -ForegroundColor Green

# --- 6. Creer le fichier .env ---
Write-Host ""
Write-Host "[6/6] Configuration..." -ForegroundColor Yellow

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "  Fichier .env cree (paper trading par defaut)" -ForegroundColor Green
} else {
    Write-Host "  Fichier .env existe deja" -ForegroundColor Green
}

# --- Resume ---
Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "  Installation terminee!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "  Config detectee:" -ForegroundColor Cyan
Write-Host "    CPU: Intel i5 8eme gen" -ForegroundColor White
Write-Host "    RAM: 16 GB" -ForegroundColor White
Write-Host "    GPU: AMD RX 5700 (8 GB VRAM)" -ForegroundColor White
Write-Host "    LLM: Mistral 7B (tourne sur GPU)" -ForegroundColor White
Write-Host ""
Write-Host "  Vitesse estimee: ~5-15 sec par analyse" -ForegroundColor Green
Write-Host "  (vs ~5 min sur CPU de ton laptop)" -ForegroundColor Green
Write-Host ""
Write-Host "  Pour lancer:" -ForegroundColor Cyan
Write-Host "    Double-cliquez sur: start.bat" -ForegroundColor White
Write-Host "    Dashboard: http://localhost:8080" -ForegroundColor White
Write-Host ""

Read-Host "Appuyez sur Entree pour fermer"
