# Build a disposable reviewed discovery plugin; never authenticate or launch C4D.
param([Parameter(Mandatory)][string]$SdkArchive,
      [Parameter(Mandatory)][string]$BuildRoot,
      [Parameter(Mandatory)][string]$EvidenceDirectory,
      [switch]$InstallForAcceptance)
$ErrorActionPreference = 'Stop'
$build = Join-Path $BuildRoot 'build'
$project = Get-ChildItem $build -Recurse -Filter '*omnibridge_probe*.vcxproj' | Select-Object -First 1
if (-not $project) { throw 'Generated SDK project missing' }
$report = Get-Content (Join-Path $BuildRoot 'build-summary.json') -Raw | ConvertFrom-Json
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs = & $vswhere -latest -version '[17.0,18.0)' -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
$vcvars = Join-Path $vs 'VC/Auxiliary/Build/vcvars64.bat'
$envLines = cmd.exe /d /c ('call "' + $vcvars + '" ' + $report.windows_sdk + ' >nul && set')
if ($LASTEXITCODE -ne 0) { throw 'MSVC environment setup failed' }
foreach ($line in $envLines) {
    if ($line -match '^([^=]+)=(.*)$') { [Environment]::SetEnvironmentVariable($Matches[1],$Matches[2],'Process') }
}
New-Item -ItemType Directory -Force $EvidenceDirectory | Out-Null
$policy = Join-Path $EvidenceDirectory 'owner-policy.private.json'
python -m binding_codegen.discovery_acceptance --archive $SdkArchive --out $policy
if ($LASTEXITCODE -ne 0) { throw 'Acceptance SDK review failed' }
$required = @()
foreach ($row in (Get-Content $policy -Raw | ConvertFrom-Json).reviews) { $required += @('--include-signature',$row.signature) }
python -m binding_codegen.native_batch --archive $SdkArchive --build $build --project $project.FullName --out $EvidenceDirectory --limit 32 --batch-size 8 --max-attempts 64 @required
if ($LASTEXITCODE -ne 0) { throw 'Native signature batch compilation failed' }
$main = Join-Path $BuildRoot 'modules/omnibridge_probe/source/main.cpp'
$staged = Join-Path $EvidenceDirectory 'staged-exports.private.json'
python -m binding_codegen.native_link stage --archive $SdkArchive --evidence (Join-Path $EvidenceDirectory 'batch-evidence.private.json') --source $main --out $staged --owner-manifest $policy
if ($LASTEXITCODE -ne 0) { throw 'Discovery wrapper staging failed' }
cmake --build $build --config Release --target omnibridge_probe --parallel 2
if ($LASTEXITCODE -ne 0) { throw 'Disposable discovery link failed' }
$binary = Get-ChildItem (Join-Path $BuildRoot 'sdk'),$build -Recurse -Filter 'omnibridge_probe*.xdl64' | Select-Object -First 1
if (-not $binary) { throw 'Discovery link binary missing' }
python -m binding_codegen.native_link verify --staged $staged --binary $binary.FullName --out (Join-Path $EvidenceDirectory 'link-evidence.private.json')
if ($LASTEXITCODE -ne 0) { throw 'Discovery exports failed independent inspection' }
if ($InstallForAcceptance) {
    $installed = @(Get-ChildItem (Join-Path $BuildRoot 'plugins') -Recurse -Filter 'omnibridge_probe*.xdl64')
    if ($installed.Count -ne 1) { throw 'Unique acceptance plugin required' }
    Copy-Item -LiteralPath $binary.FullName -Destination $installed[0].FullName -Force
    if ((Get-FileHash $installed[0].FullName).Hash -ne (Get-FileHash $binary.FullName).Hash) { throw 'Acceptance plugin hash mismatch' }
}
