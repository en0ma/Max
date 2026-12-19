$env:INSTALLER_URL = 'https://mx-app-blob-prod.maxon.net/mx-package-production/installer/windows/maxon/cinema4d/releases/2027.0.0/Cinema4D_2027_2027.0_Win.exe'
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = Join-Path $env:RUNNER_TEMP 'c4d-lab'
New-Item -ItemType Directory -Force $root | Out-Null
$exe = Join-Path $root 'installer.exe'
curl.exe --fail --location --retry 3 --output $exe $env:INSTALLER_URL
if ($LASTEXITCODE -ne 0) { throw 'Download failed' }
$sig = Get-AuthenticodeSignature $exe
if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Maxon') { throw 'Installer signature verification failed' }
$sha = (Get-FileHash $exe -Algorithm SHA256).Hash
$prefix = Join-Path $root 'app'
$p = Start-Process -FilePath $exe -ArgumentList @('--prefix', ('"' + $prefix + '"'), '--mode', 'unattended', '--unattendedmodeui', 'none') -Wait -PassThru
if ($p.ExitCode -ne 0) { throw "Installer returned $($p.ExitCode)" }
Remove-Item $exe
$hostExe = Get-ChildItem $prefix -Recurse -Filter Commandline.exe | Select-Object -First 1
if (-not $hostExe) { throw 'Commandline.exe not found' }
$sdk = Get-ChildItem $prefix -Recurse -Filter sdk.zip | Select-Object -First 1
@{
  evidence = 'installation_only'
  installer_sha256 = $sha
  commandline_file_version = $hostExe.VersionInfo.FileVersion
  commandline_present = $true
  bundled_sdk_present = [bool]$sdk
  free_gb = [math]::Round((Get-PSDrive C).Free / 1GB,2)
} | ConvertTo-Json | Set-Content install-report.json
"C4D_ROOT=$prefix" >> $env:GITHUB_ENV
"OMNI_COMMANDLINE=$($hostExe.FullName)" >> $env:GITHUB_ENV
if ($sdk) { "C4D_SDK_ARCHIVE=$($sdk.FullName)" >> $env:GITHUB_ENV }

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$exe = Join-Path $env:RUNNER_TEMP 'maxon-app.exe'
curl.exe --fail --location --retry 2 --output $exe 'https://mx-app-blob-prod.maxon.net/mx-package-production/website/windows/maxon/maxonapp/releases/2027.1.1/Maxon_App_2027.1.1_Windows.exe'
if ($LASTEXITCODE -ne 0) { throw 'Maxon App download failed' }
$sig = Get-AuthenticodeSignature $exe
if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Maxon') { throw 'Maxon App signature verification failed' }
$p = Start-Process -FilePath $exe -ArgumentList @('--mode','unattended','--unattendedmodeui','none','--do_not_execute_maxonapp','1') -Wait -PassThru
if ($p.ExitCode -ne 0) { throw 'Maxon App installation failed' }
Remove-Item $exe
if (-not (Test-Path (Join-Path $env:ProgramFiles 'Maxon/Tools/mx1.exe'))) { throw 'MX1 not found' }
