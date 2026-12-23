# Sets up Ultron on a new Windows PC: tools, packages, key file, desktop shortcut.
# Safe to run again: it never overwrites your keys or settings.
param([switch]$NoShortcut)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root

function Update-SessionPath {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
        [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + $env:Path
}
function Install-Tool($command, $id, $name) {
    if (Get-Command $command -ErrorAction SilentlyContinue) { return }
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "$name is missing. Install it, then run this again."
    }
    Write-Host "Installing $name..."
    winget install --id $id --exact --source winget
    Update-SessionPath
    if (-not (Get-Command $command -ErrorAction SilentlyContinue)) {
        throw "$name was not found after installing. Restart the PC, then run this again."
    }
}
function Assert-Ok($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed (see above)." } }

try {
    Install-Tool 'uv' 'astral-sh.uv' 'uv'
    Install-Tool 'node' 'OpenJS.NodeJS.LTS' 'Node.js'
    if ([int]((node --version) -replace '^v(\d+).*', '$1') -lt 22) {
        throw 'Node.js 22 or newer is needed. Update it from nodejs.org, then run this again.'
    }

    Write-Host "`n[1/4] Python packages (the longest step)..."
    uv sync --locked --extra desktop --extra voice --extra ultron-desktop --extra browser
    Assert-Ok 'Installing the Python packages'

    Write-Host "`n[2/4] Window packages..."
    Push-Location frontend
    npx --yes npm@11.19.0 ci
    $code = $LASTEXITCODE
    Pop-Location
    if ($code -ne 0) { throw 'Installing the window packages failed (see above).' }

    Write-Host "`n[3/4] Key file and settings..."
    $data = if ($env:OPENJARVIS_HOME) { $env:OPENJARVIS_HOME } else { Join-Path $HOME '.openjarvis' }
    New-Item -ItemType Directory -Force $data | Out-Null
    $keys = Join-Path $data 'cloud-keys.env'
    $new = -not (Test-Path -LiteralPath $keys)
    if ($new) {
        @(
            '# Private: never share this file or put it on GitHub.'
            'ULTRON_PROVIDER=nvidia'
            '# Free key from https://build.nvidia.com (starts with nvapi-)'
            'NVIDIA_API_KEY='
            '# Optional: free backup for pictures, from https://openrouter.ai (starts with sk-or-)'
            'OPENROUTER_API_KEY='
            ''
            '# Optional: Gmail address and a Google "app password" (not your normal password)'
            'GMAIL_ADDRESS='
            'GMAIL_APP_PASSWORD='
            ''
            '# Optional: local model, used when the online ones are down (needs Ollama)'
            'OMNIROUTE_LOCAL_FALLBACK=qwen3-vl:4b-instruct'
            'ULTRON_VISION_MODEL=qwen3-vl:4b-instruct'
        ) | Set-Content -LiteralPath $keys -Encoding ascii
    }
    $config = Join-Path $data 'config.toml'
    if (-not (Test-Path -LiteralPath $config)) {
        "[analytics]`r`nenabled = false" | Set-Content -LiteralPath $config -Encoding ascii
    }

    Write-Host "`n[4/4] Desktop shortcut..."
    if (-not $NoShortcut) {
        $link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Ultron.lnk'
        $s = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
        $s.TargetPath = Join-Path $root '.venv\Scripts\pythonw.exe'
        $s.Arguments = '-m ultron.ultron_desktop --open'
        $s.WorkingDirectory = $root
        $s.IconLocation = (Join-Path $root 'frontend\src-tauri\icons\icon.ico') + ',0'
        $s.Save()
    }

    Write-Host "`nDone." -ForegroundColor Green
    if ($new) {
        Write-Host 'Paste your NVIDIA key after NVIDIA_API_KEY= in the file that opens, and save it.'
        Write-Host 'Then start Ultron from the desktop shortcut.'
        if (-not $NoShortcut) { Start-Process notepad.exe -ArgumentList "`"$keys`"" }
    }
} catch {
    Write-Host "`nSetup stopped: $_" -ForegroundColor Red
    exit 1
}
