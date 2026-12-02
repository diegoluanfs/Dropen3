# Build a portable Windows x64 release with an independent .NET Framework launcher.
[CmdletBinding()]
param(
    [string]$VCRedistPath,
    [switch]$IncludeRepairArchive,
    [string]$OutputDirectory = 'dist/Dropen3-v1.3'
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Push-Location $root
function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE" }
}
try {
    if ($env:OS -ne 'Windows_NT') { throw 'Build must run on Windows x64.' }
    $arch = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
    if ($arch -ne 'AMD64') { throw 'This release supports native Windows x64 only.' }
    if ($VCRedistPath) { $VCRedistPath = (Resolve-Path -LiteralPath $VCRedistPath).Path }
    $output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
    $zip = Join-Path (Split-Path $output -Parent) 'Dropen3-v1.3-Windows-x64.zip'
    $repairZip = Join-Path (Split-Path $output -Parent) 'Dropen3-v1.3-Windows-x64-repair.zip'
    foreach ($target in @($output, $zip, $repairZip)) {
        if (Test-Path -LiteralPath $target) { throw "Output already exists: $target. Move it to a safe backup location before rebuilding." }
    }
    $csc = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    if (!(Test-Path -LiteralPath $csc)) { throw 'The Windows .NET Framework x64 C# compiler is unavailable.' }
    Invoke-Checked 'py' @('-3.12','-c',"import struct, sys; assert sys.platform == 'win32' and struct.calcsize('P') == 8")
    Invoke-Checked 'py' @('-3.12','-m','pip','check')
    Invoke-Checked 'py' @('-3.12','-m','pytest','-q')
    Invoke-Checked 'py' @('-3.12','-m','PyInstaller','--version')
    $work = Join-Path $root ('build/bootstrap-v1.3-' + [guid]::NewGuid().ToString('N'))
    $stage = Join-Path $work 'release'
    $bundle = Join-Path $stage 'prerequisites'
    New-Item -ItemType Directory -Path $bundle -Force | Out-Null
    $redist = Join-Path $bundle 'vc_redist.x64.exe'
    Write-Host 'Preparing Microsoft Visual C++ Redistributable (x64)...'
    if ($VCRedistPath) { Copy-Item -LiteralPath $VCRedistPath -Destination $redist }
    else {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -UseBasicParsing -Uri 'https://aka.ms/vc14/vc_redist.x64.exe' -OutFile $redist
    }
    $signature = Get-AuthenticodeSignature -LiteralPath $redist
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.GetNameInfo([System.Security.Cryptography.X509Certificates.X509NameType]::SimpleName,$false) -ne 'Microsoft Corporation') {
        throw 'Microsoft installer signature verification failed. Build stopped.'
    }
    $logoPath = Join-Path $root 'dropen3/assets/logo.png'
    if (!(Test-Path -LiteralPath $logoPath -PathType Leaf)) { throw 'Official Dropen3 logo is missing.' }
    $iconPath = Join-Path $root 'dropen3/assets/dropen3.ico'
    if (!(Test-Path -LiteralPath $iconPath -PathType Leaf)) { throw 'Official Dropen3 icon is missing.' }
    $appearancePath = Join-Path $root 'dropen3/assets/appearance.json'
    if (!(Test-Path -LiteralPath $appearancePath -PathType Leaf)) { throw 'Dropen3 appearance.json is missing.' }
    Write-Host 'Building frozen scientific application...'
    $frozen = Join-Path $work 'frozen'
    $spec = Join-Path $work 'spec'
    New-Item -ItemType Directory -Path $spec -Force | Out-Null
    Invoke-Checked 'py' @('-3.12','-m','PyInstaller','--noconfirm','--clean','--onedir','--windowed',
        '--name','Dropen3App','--paths',$root,'--distpath',$frozen,'--workpath',(Join-Path $work 'pyinstaller'), '--specpath',$spec,
        '--add-data',"${logoPath};dropen3/assets", '--add-data',"${iconPath};dropen3/assets", '--add-data',"${appearancePath};dropen3/assets", '--icon',$iconPath,
        '--collect-all','customtkinter','--collect-all','cv2','--hidden-import','PIL._tkinter_finder','--hidden-import','matplotlib.backends.backend_tkagg',
        (Join-Path $PSScriptRoot 'app_entry.py'))
    $app = Join-Path $stage 'app'
    Move-Item -LiteralPath (Join-Path $frozen 'Dropen3App') -Destination $app
    $appExe = Join-Path $app 'Dropen3App.exe'
    Write-Host 'Running frozen application smoke check...'
    $probe = Start-Process -FilePath $appExe -ArgumentList '--preflight-probe' -WorkingDirectory $app -PassThru
    if (!$probe.WaitForExit(90000)) { $probe.Kill(); throw 'Frozen application smoke check timed out.' }
    if ($probe.ExitCode -ne 0) { throw "Frozen application smoke check failed ($($probe.ExitCode)); see %LOCALAPPDATA%\Dropen3\logs\application.log" }
    $manifest = Join-Path $stage 'release-manifest.tsv'
    $repair = Join-Path $work 'repair.zip'
    $info = Join-Path $work 'BuildInfo.cs'
    Invoke-Checked 'py' @('-3.12',(Join-Path $PSScriptRoot 'create_release.py'),$app,$manifest,$repair,$info,$redist)
    $launcher = Join-Path $stage 'Dropen3.exe'
    $fx = Split-Path $csc -Parent
    Invoke-Checked $csc @('/nologo','/target:winexe','/platform:x64','/optimize+',"/out:$launcher", "/win32icon:$iconPath",
        "/reference:$(Join-Path $fx 'System.Windows.Forms.dll')", "/reference:$(Join-Path $fx 'System.Drawing.dll')",
        "/reference:$(Join-Path $fx 'System.Core.dll')", "/reference:$(Join-Path $fx 'System.IO.Compression.dll')",
        "/reference:$(Join-Path $fx 'System.IO.Compression.FileSystem.dll')", (Join-Path $PSScriptRoot 'Bootstrapper.cs'),$info)
    if ($IncludeRepairArchive) { Copy-Item -LiteralPath $repair -Destination (Join-Path $stage 'repair.zip') }
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'USER_GUIDE.txt') -Destination $stage
    New-Item -ItemType Directory -Path (Split-Path $output -Parent) -Force | Out-Null
    Move-Item -LiteralPath $stage -Destination $output
    Copy-Item -LiteralPath $repair -Destination $repairZip
    Invoke-Checked 'py' @('-3.12','-m','zipfile','-c',$zip,$output)
    Invoke-Checked 'py' @('-3.12','-m','zipfile','-t',$zip)
    Write-Host "Launcher: $(Join-Path $output 'Dropen3.exe')"
    Write-Host "Distribution: $zip"
    Write-Host "Matching recovery archive: $repairZip"
    Write-Host 'Test the launcher on a clean Windows x64 VM before distribution.'
} finally { Pop-Location }
