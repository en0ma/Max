# Build with the official installed SDK, optionally test an existing license.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Cinema4D,
    [string]$SdkArchive,
    [string]$OutputDirectory = (Join-Path $env:TEMP ("omni-" + [guid]::NewGuid().ToString("N"))),
    [string]$PluginId = "1000001",
    [string]$MessageId = "1000002",
    [string]$ModuleId = "io.github.en0ma.omnibridge_probe",
    [switch]$BuildOnly,
    [switch]$ConfirmAuthorizedHost
)
$ErrorActionPreference = 'Stop'
if (-not $BuildOnly -and -not $ConfirmAuthorizedHost) { throw 'Confirm the dedicated host has an existing authorized Cinema 4D license.' }
if ($PluginId -notmatch '^[1-9][0-9]{0,8}$' -or
    $MessageId -notmatch '^[1-9][0-9]{0,8}$' -or $PluginId -eq $MessageId -or
    $ModuleId -notmatch '^[a-z][a-z0-9]*(\.[a-z][a-z0-9_]*){2,}$') { throw 'Invalid or duplicate module/plugin identifiers' }
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$app = (Resolve-Path -LiteralPath $Cinema4D).Path
$exe = Join-Path $app 'Commandline.exe'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'Commandline.exe not found' }
if (-not $SdkArchive) {
    $archive = Get-ChildItem -LiteralPath $app -Recurse -File -Filter sdk.zip | Select-Object -First 1
    if (-not $archive) { throw 'Supply an official matching SDK archive with -SdkArchive' }
    $SdkArchive = $archive.FullName
}
$zip = (Resolve-Path -LiteralPath $SdkArchive).Path
$kitRoot = Join-Path ([Environment]::GetEnvironmentVariable('ProgramFiles(x86)')) 'Windows Kits/10/Include'
$installed = @(Get-ChildItem $kitRoot -Directory | Where-Object {
    $_.Name -match '^10\.0\.\d+\.\d+$' -and (Test-Path (Join-Path $_.FullName 'um/Windows.h'))
} | Sort-Object { [version]$_.Name } -Descending)
if (-not $installed.Count) { throw 'Install Windows SDK and Visual Studio 2022 C++' }
$exact = $installed | Where-Object Name -eq '10.0.20348.0' | Select-Object -First 1
$chosen = if ($exact) { $exact.Name } else { $installed[0].Name }
if (Test-Path -LiteralPath $OutputDirectory) { throw 'OutputDirectory must be new' }
$work = (New-Item -ItemType Directory -Path $OutputDirectory).FullName
$sdk = Join-Path $work 'sdk'
Expand-Archive -LiteralPath $zip -DestinationPath $sdk
$root = Get-ChildItem $sdk -Recurse -Filter CMakePresets.json | Where-Object {
    Test-Path (Join-Path $_.DirectoryName 'frameworks/cinema.framework')
} | Select-Object -First 1
if (-not $root) { throw 'Matching Cinema 4D SDK root not found' }
$source = $root.DirectoryName
# Record the actual installed SDK framework inventory rather than infer
# missing public APIs from a misspelled build dependency.
$frameworks = @(Get-ChildItem -LiteralPath (Join-Path $source 'frameworks') -Directory | Where-Object Name -like '*.framework' | Select-Object -ExpandProperty Name | Sort-Object)
$frameworks | ConvertTo-Json | Set-Content (Join-Path $work 'sdk-frameworks.json')
Write-Host ("SDK frameworks: " + ($frameworks -join ', '))
$requiredGraphFrameworks = @('graph.framework','nodes.framework','asset.framework')
$missingGraphFrameworks = @($requiredGraphFrameworks | Where-Object { $_ -notin $frameworks })
Write-Host ("Missing graph frameworks: " + ($missingGraphFrameworks -join ', '))
$modules = Join-Path $work 'modules'
New-Item -ItemType Directory -Path $modules | Out-Null
$module = Join-Path $modules 'omnibridge_probe'
Copy-Item (Join-Path $repo 'native/cinema4d/module_template') $module -Recurse
# Generate from the reviewed Genome for every real build, and reject drift in
# the checked-in native template before staging the generated output.
Push-Location $repo
try {
    python -m binding_codegen.scene_headers --destination (Join-Path $module 'source') --check
    if ($LASTEXITCODE -ne 0) { throw 'Generated native header drift' }
    python -m binding_codegen.scene_headers --destination (Join-Path $module 'source')
    if ($LASTEXITCODE -ne 0) { throw 'Native header generation failed' }
    python -m binding_codegen.public_command_declarations --archive $zip --out (Join-Path $module 'source/omni_public_command_declarations.h')
    if ($LASTEXITCODE -ne 0) { throw 'Public command declaration generation failed' }
} finally { Pop-Location }
foreach ($file in @('source/main.cpp','project/CMakeLists.txt')) {
    $path = Join-Path $module $file
    (Get-Content $path -Raw).Replace('@PLUGIN_ID@',$PluginId).Replace('@MODULE_ID@',$ModuleId).Replace('@MESSAGE_ID@',$MessageId) | Set-Content $path
}
$build = Join-Path $work 'build'
$options = @("-DMAXON_SDK_MODULES_DIR=$modules", '-DMAXON_FILTER_UNUSED_FRAMEWORKS=ON')
Push-Location $source
try {
    $presets = Get-Content CMakePresets.json -Raw | ConvertFrom-Json
    $preset = $presets.configurePresets | Where-Object {
        -not $_.hidden -and ($_.displayName + ' ' + $_.name) -match 'Visual Studio 2022' -and
        ($_.displayName + ' ' + $_.name) -match 'x64|x86_64' -and
        ($_.displayName + ' ' + $_.name) -match 'v143|MSVC'
    } | Select-Object -First 1
    if ($preset) {
        cmake --preset $preset.name -B $build -A "x64,version=$chosen" @options
    } else {
        cmake -S $source -B $build -G 'Visual Studio 17 2022' -A "x64,version=$chosen" -T v143 @options
    }
    if ($LASTEXITCODE -ne 0) { throw 'SDK configuration failed' }
    cmake --build $build --config Release --target omnibridge_probe --parallel 2
    if ($LASTEXITCODE -ne 0) { throw 'Native build failed' }
} finally { Pop-Location }
$binary = Get-ChildItem $source,$build -Recurse -Filter 'omnibridge_probe*.xdl64' | Select-Object -First 1
if (-not $binary) { throw 'Native module not found' }
$plugins = Join-Path $work 'plugins'
New-Item -ItemType Directory -Path $plugins | Out-Null
Copy-Item $binary.Directory.FullName (Join-Path $plugins 'omnibridge_probe') -Recurse
@{
    evidence = 'local_native_build'; native_build_ok = $true
    sdk_sha256 = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash
    native_sha256 = (Get-FileHash -LiteralPath $binary.FullName -Algorithm SHA256).Hash
    windows_sdk = $chosen; sdk_frameworks = $frameworks; missing_graph_frameworks = $missingGraphFrameworks; live_requested = (-not $BuildOnly)
} | ConvertTo-Json | Set-Content (Join-Path $work 'build-summary.json')
Write-Host "Build output: $work"
if ($BuildOnly) { return }
# Native acceptance: generate the SDK-bound catalog with ordinary Python.
$index = Join-Path $work 'syntax'
$catalog = Join-Path $work 'scene-catalog.json'
Push-Location $repo
try {
    python -m pip install --disable-pip-version-check -r host/cinema4d/requirements-mcp.txt tree-sitter==0.25.2 tree-sitter-cpp==0.23.4
    if ($LASTEXITCODE -ne 0) { throw 'Tooling dependencies failed' }
    python -m research_sdk.inventory --archive $zip --out $index
    if ($LASTEXITCODE -ne 0) { throw 'SDK inventory failed' }
    python -m capability_registry.scene_catalog --index (Join-Path $index 'syntax-index.private.json') --archive $zip --out $catalog
    if ($LASTEXITCODE -ne 0) { throw 'SDK catalog failed' }
    python -m host.cinema4d.native_mcp --commandline $exe --module $plugins --catalog $catalog --archive $zip --workspace $work --confirm-authorized-host --acceptance
    if ($LASTEXITCODE -ne 0) { throw 'Native-only acceptance failed' }
} finally { Pop-Location }
