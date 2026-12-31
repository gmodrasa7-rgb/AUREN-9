# AUREN-9 read-only local compute inventory
# Windows PowerShell 5.1+ / PowerShell 7+
# No installation, configuration changes, external network requests, file writes, or uploads.
# The Ollama CLI may query the existing local daemon over loopback (localhost).
# Output contains hardware/software inventory only; review before sharing.

$ErrorActionPreference = "SilentlyContinue"

function Get-CommandVersion([string]$Name, [string]$VersionArg = "--version") {
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if (-not $cmd) { return $null }
    try {
        $line = & $cmd.Source $VersionArg 2>&1 | Select-Object -First 1
        return [string]$line
    } catch { return "PRESENT_VERSION_QUERY_FAILED" }
}

$os = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$ramTotalGB = [math]::Round($os.TotalVisibleMemorySize / 1MB, 2)
$ramFreeGB = [math]::Round($os.FreePhysicalMemory / 1MB, 2)
$disk = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'"

$gpu = @()
$nvidia = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if ($nvidia) {
    $raw = & $nvidia.Source --query-gpu=name,memory.total,memory.used,driver_version,utilization.gpu,power.draw,temperature.gpu --format=csv,noheader,nounits 2>&1
    foreach ($line in $raw) {
        $gpu += [string]$line
    }
} else {
    $gpu = @("nvidia-smi_NOT_FOUND")
}

$ollamaVersion = Get-CommandVersion "ollama" "version"
$ollamaModels = @()
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if ($ollama) {
    $modelLines = & $ollama.Source list 2>&1
    $ollamaModels = @($modelLines | ForEach-Object { [string]$_ } | Select-Object -First 30)
}

$pythonVersion = Get-CommandVersion "python" "--version"
$gitVersion = Get-CommandVersion "git" "--version"

$result = [ordered]@{
    collected_utc = (Get-Date).ToUniversalTime().ToString("o")
    collection_mode = "READ_ONLY_LOCAL_NO_EXTERNAL_NETWORK_NO_FILE_WRITE; OLLAMA_LOOPBACK_QUERY_POSSIBLE"
    os = [ordered]@{
        caption = $os.Caption
        version = $os.Version
        build = $os.BuildNumber
    }
    cpu = [ordered]@{
        name = $cpu.Name
        cores = $cpu.NumberOfCores
        logical_processors = $cpu.NumberOfLogicalProcessors
    }
    memory_gb = [ordered]@{
        total = $ramTotalGB
        free_at_collection = $ramFreeGB
    }
    c_drive_gb = [ordered]@{
        total = [math]::Round($disk.Size / 1GB, 2)
        free = [math]::Round($disk.FreeSpace / 1GB, 2)
    }
    nvidia_gpu_query_csv = $gpu
    ollama = [ordered]@{
        version = $ollamaVersion
        model_list_output = $ollamaModels
        no_cloud_enabled = [bool]($env:OLLAMA_NO_CLOUD -eq "1")
    }
    tools = [ordered]@{
        python = $pythonVersion
        git = $gitVersion
    }
    excluded = @(
        "hostname",
        "username",
        "serial_numbers",
        "IP_addresses",
        "environment_variable_values_except_OLLAMA_NO_CLOUD_boolean",
        "credentials",
        "tokens",
        "cookies",
        "personal_files",
        "chat_history"
    )
}

$result | ConvertTo-Json -Depth 6
