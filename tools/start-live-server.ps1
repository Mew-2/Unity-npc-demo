param(
    [string]$Model = "",
    [string]$BaseUrl = ""
)

# Local live server launcher (no secrets stored; API key is entered hidden at runtime)
# Usage: powershell -ExecutionPolicy Bypass -File tools\start-live-server.ps1
# Optional: ... -Model deepseek-flash
$ErrorActionPreference = "Stop"

$secure = Read-Host -Prompt "Enter LLM_API_KEY (input hidden)" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
}
if ([string]::IsNullOrWhiteSpace($key)) {
    Write-Host "No key entered. Exit."
    exit 1
}

$env:LLM_API_KEY = $key
if (-not $BaseUrl) { $BaseUrl = $env:LLM_BASE_URL }
if (-not $BaseUrl) { $BaseUrl = "https://api.deepseek.com/v1" }
$env:LLM_BASE_URL = $BaseUrl
if (-not $Model) { $Model = $env:LLM_MODEL }
if (-not $Model) { $Model = "deepseek-flash" }
$env:LLM_MODEL = $Model
if (-not $env:LLM_TIMEOUT) { $env:LLM_TIMEOUT = "25" }
Remove-Item Env:OFFLINE -ErrorAction SilentlyContinue

$server = Join-Path $PSScriptRoot "..\server"
Set-Location $server
Write-Host "Starting live server ($env:LLM_BASE_URL / $env:LLM_MODEL)..."
Write-Host "Check http://127.0.0.1:8000/health => offline:false. Ctrl+C to stop."
& ".\.venv\Scripts\python.exe" "app.py"
