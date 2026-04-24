$ErrorActionPreference = "Stop"

$workspace = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $workspace

$python = (Get-Command python).Source
$code = "from app import app; app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)"

Write-Host "Starting GA Network Capture Optimizer at http://127.0.0.1:5000"
& $python -c $code
