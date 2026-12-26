# AUREN read-only Windows inventory
# Compatible with Windows PowerShell 5.1+. No installation, configuration, or system changes.
param([switch]$JsonToStdout)
$ErrorActionPreference = "SilentlyContinue"

function Get-CommandInfo([string]$Name) {
    $c = Get-Command $Name -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -eq $c) { return $null }
    return [ordered]@{ name = $Name; source = (Redact-Path $c.Source); commandType = [string]$c.CommandType }
}
function Get-LocalHttp([string]$Uri) {
    try {
        return Invoke-RestMethod -Uri $Uri -Method Get -TimeoutSec 3 -ErrorAction Stop
    } catch {
        return $null
    }
}
function Redact-Path([string]$Value) {
    if ([string]::IsNullOrWhiteSpace($Value)) { return $Value }
    $u = [Environment]::GetFolderPath("UserProfile")
    if ($u -and $Value.StartsWith($u, [StringComparison]::OrdinalIgnoreCase)) {
        return "%USERPROFILE%" + $Value.Substring($u.Length)
    }
    return $Value
}
function Get-PythonInfo([string]$PythonPath) {
    $probe = @'
import json, sys
info = {"python": sys.version.split()[0], "executable": sys.executable}
try:
    import torch
    info.update({"torch": torch.__version__, "torch_cuda": torch.version.cuda,
                 "cuda_available": bool(torch.cuda.is_available())})
except Exception as exc:
    info["torch_error"] = type(exc).__name__
print(json.dumps(info))
'@
    $job = $null
    try {
        $job = Start-Job -ScriptBlock {
            param($exe, $code)
            & $exe -I -c $code 2>$null
        } -ArgumentList $PythonPath, $probe
        if (-not (Wait-Job -Job $job -Timeout 12)) {
            Stop-Job -Job $job
            return [ordered]@{ path=(Redact-Path $PythonPath); status="TIMEOUT" }
        }
        $raw = (Receive-Job -Job $job | Out-String).Trim()
        if ([string]::IsNullOrWhiteSpace($raw)) {
            return [ordered]@{ path=(Redact-Path $PythonPath); status="NO_OUTPUT" }
        }
        $info = $raw | ConvertFrom-Json -ErrorAction Stop
        $info | Add-Member -NotePropertyName path -NotePropertyValue (Redact-Path $PythonPath)
        $info | Add-Member -NotePropertyName status -NotePropertyValue "OK"
        return $info
    } catch {
        return [ordered]@{ path=(Redact-Path $PythonPath); status="ERROR"; error=$_.Exception.GetType().Name }
    } finally {
        if ($job) { Remove-Job -Job $job -Force -ErrorAction SilentlyContinue }
    }
}

$os = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$cs = Get-CimInstance Win32_ComputerSystem
$gpu = @(Get-CimInstance Win32_VideoController | ForEach-Object {
    [ordered]@{
        name = $_.Name
        driverVersion = $_.DriverVersion
        adapterRAM_GB = if ($_.AdapterRAM) { [math]::Round(([double]$_.AdapterRAM / 1GB), 2) } else { $null }
    }
})
$disks = @(Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | ForEach-Object {
    [ordered]@{
        drive = $_.DeviceID
        sizeGB = if ($_.Size) { [math]::Round(([double]$_.Size / 1GB), 1) } else { $null }
        freeGB = if ($_.FreeSpace) { [math]::Round(([double]$_.FreeSpace / 1GB), 1) } else { $null }
    }
})
$ollamaVersion = $null
$ollamaList = $null
$ollamaCmd = Get-Command ollama -ErrorAction SilentlyContinue | Select-Object -First 1
if ($ollamaCmd) {
    $ollamaVersion = (& $ollamaCmd.Source --version 2>&1 | Out-String).Trim()
    $ollamaList = (& $ollamaCmd.Source list 2>&1 | Out-String).Trim()
}
$ollamaTags = Get-LocalHttp "http://127.0.0.1:11434/api/tags"
$ollamaPs = Get-LocalHttp "http://127.0.0.1:11434/api/ps"
$nvidiaSmi = Get-Command nvidia-smi -ErrorAction SilentlyContinue | Select-Object -First 1
$nvidiaSummary = $null
if ($nvidiaSmi) { $nvidiaSummary = (& $nvidiaSmi.Source --query-gpu=name,driver_version,memory.total,memory.used,temperature.gpu --format=csv,noheader 2>&1 | Out-String).Trim() }

$pythonCommands = @("python","py") | ForEach-Object { Get-CommandInfo $_ } | Where-Object { $_ -ne $null }
$processes = @(Get-Process | Where-Object {
    $_.ProcessName -match "ollama|comfy|python|opencode|antigravity|computer.?agent|localharness"
} | ForEach-Object {
    [ordered]@{ name = $_.ProcessName; id = $_.Id }
})
$uninstallRoots = @(
    "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*",
    "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*",
    "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*"
)
$apps = @()
foreach ($root in $uninstallRoots) {
    $apps += Get-ItemProperty $root | Where-Object {
        $_.DisplayName -match "ComfyUI|NAIA|Stability Matrix|Ollama|OpenCode|LM Studio|AnythingLLM|OpenHands|Python|Git"
    } | ForEach-Object {
        [ordered]@{ name = $_.DisplayName; version = $_.DisplayVersion; installLocation = (Redact-Path $_.InstallLocation) }
    }
}
$candidatePaths = @(
    "$env:USERPROFILE\ComfyUI",
    "$env:USERPROFILE\ComfyUI_windows_portable",
    "$env:USERPROFILE\ComfyUI_windows_portable\ComfyUI",
    "$env:USERPROFILE\Documents\ComfyUI",
    "$env:USERPROFILE\stable-diffusion-webui",
    "$env:USERPROFILE\stable-diffusion-webui-forge",
    "$env:USERPROFILE\NAIA2.0",
    "$env:USERPROFILE\NAIA",
    "$env:APPDATA\StabilityMatrix\Data\Packages\ComfyUI",
    "$env:APPDATA\StabilityMatrix\Data\Packages\Stable Diffusion WebUI Forge Neo",
    "$env:APPDATA\StabilityMatrix\Data\Packages\Stable Diffusion WebUI Forge",
    "$env:APPDATA\StabilityMatrix\Data\Packages\Stable Diffusion WebUI",
    "C:\NAIA2.0",
    "D:\NAIA2.0",
    "E:\NAIA2.0",
    "C:\ComfyUI",
    "C:\ComfyUI_windows_portable",
    "C:\ComfyUI_windows_portable\ComfyUI",
    "C:\AI\ComfyUI",
    "C:\IRIS_WORK",
    "C:\sd.webui",
    "C:\stable-diffusion-webui",
    "C:\stable-diffusion-webui-forge",
    "C:\Forge",
    "D:\ComfyUI",
    "D:\ComfyUI_windows_portable",
    "D:\AI\ComfyUI",
    "D:\sd.webui",
    "E:\ComfyUI",
    "E:\ComfyUI_windows_portable",
    "E:\AI\ComfyUI",
    "E:\sd.webui"
) | Select-Object -Unique
$foundPaths = @($candidatePaths | Where-Object { Test-Path -LiteralPath $_ -PathType Container } | ForEach-Object { Redact-Path $_ })

# Bounded, known-location discovery only. No recursive scan of entire drives.
$imageAiInstallations = @()
$modelCategories = @("Stable-diffusion","checkpoints","Lora","loras","VAE","vae","ControlNet","controlnet","ESRGAN","upscale_models","clip","text_encoders","diffusion_models","unet","embeddings","hypernetworks")
foreach ($base in ($candidatePaths | Where-Object { Test-Path -LiteralPath $_ -PathType Container } | Select-Object -Unique)) {
    $markers = @()
    if (Test-Path -LiteralPath (Join-Path $base "webui-user.bat")) { $markers += "a1111_or_forge" }
    if ((Test-Path -LiteralPath (Join-Path $base "main.py")) -and (Test-Path -LiteralPath (Join-Path $base "nodes.py"))) { $markers += "comfyui" }
    if (Test-Path -LiteralPath (Join-Path $base "NAIA_web_headless.py")) { $markers += "naia2_source" }
    if ((Test-Path -LiteralPath (Join-Path $base "NAIA.exe")) -or (Test-Path -LiteralPath (Join-Path $base "NAIA2.0.exe"))) { $markers += "naia2_portable" }
    if ($markers.Count -eq 0) { continue }

    $pythonCandidates = @(
        (Join-Path $base "venv\Scripts\python.exe"),
        (Join-Path $base ".venv\Scripts\python.exe"),
        (Join-Path $base "system\python\python.exe"),
        (Join-Path $base "python_embeded\python.exe"),
        (Join-Path $base "python_embedded\python.exe"),
        (Join-Path $base "python\python.exe"),
        (Join-Path (Split-Path $base -Parent) "python_embeded\python.exe"),
        (Join-Path (Split-Path $base -Parent) "python_embedded\python.exe")
    ) | Select-Object -Unique
    $pythonEnvs = @()
    foreach ($pythonPath in ($pythonCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -Unique)) {
        if ($pythonEnvs.Count -lt 4) { $pythonEnvs += Get-PythonInfo $pythonPath }
    }
    $modelDirectories = @()
    foreach ($category in $modelCategories) {
        $modelPath = Join-Path (Join-Path $base "models") $category
        if (Test-Path -LiteralPath $modelPath -PathType Container) {
            $modelDirectories += [ordered]@{ category=$category; path=(Redact-Path $modelPath) }
        }
    }
    $customNodesPath = Join-Path $base "custom_nodes"
    $customNodes = @()
    if (Test-Path -LiteralPath $customNodesPath -PathType Container) {
        $customNodes = @(Get-ChildItem -LiteralPath $customNodesPath -Directory | Select-Object -First 200 -ExpandProperty Name)
    }
    $imageAiInstallations += [ordered]@{
        path = (Redact-Path $base)
        markers = $markers
        pythonEnvironments = $pythonEnvs
        modelDirectories = $modelDirectories
        customNodeCount = $customNodes.Count
        customNodes = $customNodes
        extraModelPathsExists = (Test-Path -LiteralPath (Join-Path $base "extra_model_paths.yaml") -PathType Leaf)
    }
}

$sharedModelRootCandidates = @(
    "$env:APPDATA\StabilityMatrix\Models",
    "$env:APPDATA\StabilityMatrix\Data\Models",
    "$env:LOCALAPPDATA\StabilityMatrix\Models",
    "$env:LOCALAPPDATA\StabilityMatrix\Data\Models",
    "C:\StabilityMatrix\Models",
    "D:\StabilityMatrix\Models",
    "E:\StabilityMatrix\Models"
)
$sharedModelRoots = @()
foreach ($root in ($sharedModelRootCandidates | Select-Object -Unique)) {
    if (-not (Test-Path -LiteralPath $root -PathType Container)) { continue }
    $categories = @()
    foreach ($category in $modelCategories) {
        $modelPath = Join-Path $root $category
        if (Test-Path -LiteralPath $modelPath -PathType Container) {
            $categories += [ordered]@{ category=$category; path=(Redact-Path $modelPath) }
        }
    }
    $sharedModelRoots += [ordered]@{ path=(Redact-Path $root); modelDirectories=$categories }
}

$result = [ordered]@{
    reportType = "AUREN_READ_ONLY_WINDOWS_INVENTORY"
    schemaVersion = 1
    collectedAtUtc = [DateTime]::UtcNow.ToString("o")
    collectionMode = "READ_ONLY"
    windows = [ordered]@{
        caption = $os.Caption
        version = $os.Version
        build = $os.BuildNumber
        architecture = $os.OSArchitecture
        powershell = $PSVersionTable.PSVersion.ToString()
    }
    hardware = [ordered]@{
        cpu = $cpu.Name
        logicalProcessors = $cs.NumberOfLogicalProcessors
        physicalMemoryGB = [math]::Round(([double]$cs.TotalPhysicalMemory / 1GB), 1)
        gpu = $gpu
        nvidiaSmi = $nvidiaSummary
        disks = $disks
    }
    software = [ordered]@{
        ollamaCommand = [bool]$ollamaCmd
        ollamaVersion = $ollamaVersion
        ollamaList = $ollamaList
        ollamaApiTags = if ($ollamaTags) { $ollamaTags.models | ForEach-Object { [ordered]@{ name=$_.name; sizeGB=[math]::Round(([double]$_.size / 1GB),2); modified_at=$_.modified_at } } } else { $null }
        ollamaRunningModels = if ($ollamaPs) { $ollamaPs.models | ForEach-Object { [ordered]@{ name=$_.name; sizeGB=[math]::Round(([double]$_.size / 1GB),2); sizeVRAM_GB=[math]::Round(([double]$_.size_vram / 1GB),2) } } } else { $null }
        pythonCommands = $pythonCommands
        matchingInstalledApps = $apps
        matchingProcesses = $processes
        candidateDirectoriesFound = $foundPaths
    }
    imageAi = [ordered]@{
        discoveredCount = $imageAiInstallations.Count
        installations = $imageAiInstallations
        sharedModelRoots = $sharedModelRoots
        searchMethod = "bounded_known_locations"
    }
    limitations = @(
        "Read-only inventory only; no package installation or configuration changes.",
        "Image-AI discovery checks known candidate locations only; it does not recursively scan whole drives.",
        "Python/Torch probing is capped at four environments per discovered installation and 12 seconds per probe.",
        "Installed-app registry and candidate-directory checks are incomplete discovery methods, not proof of absence.",
        "No file contents, credentials, tokens, browser history, or personal documents are collected."
    )
}
$json = $result | ConvertTo-Json -Depth 10
if ($JsonToStdout) {
    [Console]::Out.WriteLine($json)
    return
}
$desktop = [Environment]::GetFolderPath("Desktop")
if ([string]::IsNullOrWhiteSpace($desktop)) { $desktop = $env:TEMP }
$outFile = Join-Path $desktop "AUREN_Windows_Inventory.json"
[System.IO.File]::WriteAllText($outFile, $json, (New-Object System.Text.UTF8Encoding($false)))
Write-Host ""
Write-Host "AUREN read-only inventory finished." -ForegroundColor Green
Write-Host "Report: $outFile"
Write-Host "No installation or system configuration was changed."
Write-Host ""
Read-Host "Press Enter to close"
