# Verify a downloaded Actions module and optionally run local acceptance.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Cinema4D,
    [Parameter(Mandatory)][string]$Bundle,
    [string]$SdkArchive,
    [string]$Workspace,
    [string]$Python = 'python',
    [ValidateRange(1,1800)][int]$StartupTimeout = 600,
    [switch]$RunAcceptance,
    [switch]$IncludeRigging,
    [switch]$IncludeSkin,
    [switch]$IncludeRigControls,
    [switch]$IncludeFields,
    [switch]$IncludeRender,
    [switch]$ConfirmAuthorizedHost
)
$ErrorActionPreference = 'Stop'
if ($RunAcceptance -and -not $ConfirmAuthorizedHost) {
    throw 'Use -ConfirmAuthorizedHost for an already authorized local Commandline installation.'
}
if ($RunAcceptance -and -not $Workspace) { throw 'Supply a dedicated -Workspace for acceptance outputs.' }
if ($IncludeSkin -and -not $RunAcceptance) { throw '-IncludeSkin requires -RunAcceptance.' }
if ($IncludeRigControls -and -not $RunAcceptance) { throw '-IncludeRigControls requires -RunAcceptance.' }
if ($IncludeRigging -and -not $RunAcceptance) { throw '-IncludeRigging requires -RunAcceptance.' }
if (($IncludeFields -or $IncludeRender) -and -not $RunAcceptance) { throw '-IncludeFields and -IncludeRender require -RunAcceptance.' }
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$app = (Resolve-Path -LiteralPath $Cinema4D).Path
$exe = Join-Path $app 'Commandline.exe'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'Commandline.exe not found in -Cinema4D.' }
$bundleRoot = (Resolve-Path -LiteralPath $Bundle).Path
if (-not $SdkArchive) {
    $archives = @(Get-ChildItem -LiteralPath $app -Recurse -File -Filter sdk.zip)
    if ($archives.Count -ne 1) { throw 'Supply the exact matching local sdk.zip with -SdkArchive.' }
    $SdkArchive = $archives[0].FullName
}
$archive = (Resolve-Path -LiteralPath $SdkArchive).Path
$hostVersion = (Get-Item -LiteralPath $exe).VersionInfo.FileVersion
if (-not $hostVersion) { throw 'Cannot read Commandline.exe file version.' }
$revision = (git -C $repo rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0) { throw 'Run from a cloned Max repository.' }
Push-Location $repo
try {
    & $Python -m host.cinema4d.plugin_bundle verify --bundle $bundleRoot --archive $archive --host-version $hostVersion --source-sha $revision
    if ($LASTEXITCODE -ne 0) { throw 'Bundle preflight failed; check source revision, C4D version, SDK and file hashes.' }
    if (-not $RunAcceptance) {
        Write-Host 'Bundle verified. Add -RunAcceptance -ConfirmAuthorizedHost -Workspace to run the live suite.'
        return
    }
    if ($Workspace -match '[^\x00-\x7F]') { throw 'Workspace must use ASCII characters.' }
    if (-not (Test-Path -LiteralPath $Workspace)) {
        New-Item -ItemType Directory -Path $Workspace | Out-Null
    }
    $work = (Resolve-Path -LiteralPath $Workspace).Path
    if ($work -match '[^\x00-\x7F]') { throw 'Resolved workspace must use ASCII characters.' }
    $extra = @()
    if ($IncludeRigging) { $extra += '--rigging-acceptance' }
    if ($IncludeSkin) { $extra += '--skin-acceptance' }
    if ($IncludeRigControls) { $extra += '--rig-controls-acceptance' }
    if ($IncludeFields) { $extra += '--fields-acceptance' }
    if ($IncludeRender) { $extra += '--render-acceptance' }
    & $Python -m host.cinema4d.native_mcp --commandline $exe --module (Join-Path $bundleRoot 'module') --catalog (Join-Path $bundleRoot 'scene-catalog.json') --archive $archive --workspace $work --startup-timeout $StartupTimeout --confirm-authorized-host --acceptance @extra
    if ($LASTEXITCODE -ne 0) { throw 'Live acceptance failed. Review the generated workspace receipts.' }
    Write-Host "Live acceptance completed. Receipts and generated scenes are under $work."
} finally { Pop-Location }
