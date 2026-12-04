[CmdletBinding()]
param(
    [string]$VCRedistPath,
    [string]$OutputFile = 'dist/standalone/Dropen3-Windows-x64.exe'
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Push-Location $root
try {
    if ($env:OS -ne 'Windows_NT') { throw 'Build requires Windows x64.' }
    $output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputFile)
    if ([IO.Path]::GetExtension($output) -ne '.exe') { throw 'Output must be an .exe file.' }
    if ((Test-Path -LiteralPath $output) -or (Test-Path -LiteralPath "$output.sha256")) { throw 'Output already exists. Move it before rebuilding.' }
    $work = Join-Path $root ('build/standalone-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $work | Out-Null
    $release = Join-Path $work 'release'
    $params = @{OutputDirectory=$release; IncludeRepairArchive=$true}
    if ($VCRedistPath) { $params.VCRedistPath = (Resolve-Path -LiteralPath $VCRedistPath).Path }
    & (Join-Path $PSScriptRoot 'build_windows.ps1') @params
    $payload = Join-Path $work 'payload.zip'
    $info = Join-Path $work 'StandaloneInfo.cs'
    py -3.12 (Join-Path $PSScriptRoot 'create_standalone_payload.py') $release $payload $info
    if ($LASTEXITCODE -ne 0) { throw 'Payload generation failed.' }
    $csc = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    $fx = Split-Path $csc -Parent
    $exe = Join-Path $work 'Dropen3.exe'
    $icon = Join-Path $root 'dropen3/assets/dropen3.ico'
    & $csc '/nologo' '/target:winexe' '/platform:x64' '/optimize+' "/out:$exe" "/win32icon:$icon" "/resource:$payload,Dropen3.Payload.zip" "/reference:$(Join-Path $fx 'System.Windows.Forms.dll')" "/reference:$(Join-Path $fx 'System.Core.dll')" "/reference:$(Join-Path $fx 'System.IO.Compression.dll')" (Join-Path $PSScriptRoot 'StandaloneLauncher.cs') $info
    if ($LASTEXITCODE -ne 0) { throw 'Standalone launcher compilation failed.' }
    $probe = Start-Process -FilePath $exe -ArgumentList '--verify-payload' -PassThru
    if (!$probe.WaitForExit(180000)) { $probe.Kill(); throw 'Embedded payload verification timed out.' }
    if ($probe.ExitCode -ne 0) { throw "Embedded payload verification failed: $($probe.ExitCode)" }
    New-Item -ItemType Directory -Path (Split-Path $output -Parent) -Force | Out-Null
    Move-Item -LiteralPath $exe -Destination $output
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $output).Hash.ToLowerInvariant()
    "$hash  $([IO.Path]::GetFileName($output))" | Set-Content -LiteralPath "$output.sha256" -Encoding ASCII
    Write-Host "Single-file release: $output"
    Write-Host 'The SHA256 sidecar is optional for end users. Validate on a clean Windows VM before distribution.'
} finally { Pop-Location }
