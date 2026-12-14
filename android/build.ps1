[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Jdk,
    [Parameter(Mandatory)] [string] $BuildTools,
    [Parameter(Mandatory)] [string] $AndroidJar,
    [Parameter(Mandatory)] [string] $Apk,
    [Parameter(Mandatory)] [string] $Keystore,
    [string] $KeyAlias = 'androiddebugkey',
    [string] $Ecj,
    [switch] $Native
)

$ErrorActionPreference = 'Stop'
$Jdk = (Resolve-Path -LiteralPath $Jdk).Path
$BuildTools = (Resolve-Path -LiteralPath $BuildTools).Path
$AndroidJar = (Resolve-Path -LiteralPath $AndroidJar).Path
$Apk = [IO.Path]::GetFullPath($Apk, $PWD.Path)
$Keystore = [IO.Path]::GetFullPath($Keystore, $PWD.Path)
$env:JAVA_HOME = $Jdk

if (!(Test-Path -LiteralPath $Keystore -PathType Leaf)) {
    throw 'Signing keystore does not exist.'
}
if (!$env:MAHYAAD_APK_STORE_PASSWORD -or !$env:MAHYAAD_APK_KEY_PASSWORD) {
    throw 'Set MAHYAAD_APK_STORE_PASSWORD and MAHYAAD_APK_KEY_PASSWORD before building.'
}

function Invoke-BuildTool([string] $Tool, [string[]] $ToolArgs) {
    & $Tool @ToolArgs
    if ($LASTEXITCODE -ne 0) { throw "Build step failed: $Tool ($LASTEXITCODE)" }
}

$work = (New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('mahyaad-apk-build-' + [guid]::NewGuid().ToString('N')))).FullName
$app = if ($Native) { Join-Path $PSScriptRoot '..\android-native\app' } else { Join-Path $PSScriptRoot 'app' }
$resources = Join-Path $work 'res'
New-Item -ItemType Directory -Path $resources | Out-Null
Copy-Item -LiteralPath (Join-Path $app 'res\values') -Destination $resources -Recurse
$drawable = (New-Item -ItemType Directory -Path (Join-Path $resources 'drawable-nodpi')).FullName
Copy-Item -LiteralPath (Join-Path $PSScriptRoot '..\frontend\public\brand\mahyaad-logo.png') -Destination (Join-Path $drawable 'mahyaad_logo.png')
if ($Native) {
    Copy-Item -LiteralPath (Join-Path $app 'res/drawable-nodpi/mahyaad_notification.png') -Destination $drawable
}
$manifest = Join-Path $app 'AndroidManifest.xml'
$compiled = Join-Path $work 'res.zip'
$unsigned = Join-Path $work 'unsigned.apk'
$aligned = Join-Path $work 'aligned.apk'
$classes = (New-Item -ItemType Directory -Path (Join-Path $work 'classes')).FullName
$dex = (New-Item -ItemType Directory -Path (Join-Path $work 'dex')).FullName
$sources = (Get-ChildItem -LiteralPath (Join-Path $app 'java') -Recurse -File -Filter '*.java').FullName

Invoke-BuildTool (Join-Path $BuildTools 'aapt2.exe') @('compile', '--dir', $resources, '-o', $compiled)
$assetArgs = @()
if ($Native) {
    $assets = (New-Item -ItemType Directory -Path (Join-Path $work 'assets')).FullName
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot '..\frontend\public\fonts\plan-pdf\IRANSans.ttf') -Destination $assets
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot '..\frontend\public\brand\messenger-paper.png') -Destination $assets
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot '../frontend/src/components/study-orbit.js') -Destination $assets
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot '../android-native/app/study-orbit.html') -Destination $assets
    $frontend = Join-Path $PSScriptRoot '..\frontend'
    $pdfPackage = Join-Path $work 'pdf-package'
    $pdfAssets = Join-Path $pdfPackage 'assets/pdf'
    Push-Location -LiteralPath $frontend
    try {
        Invoke-BuildTool (Get-Command node).Source @('node_modules/vite/bin/vite.js', 'build', '--configLoader', 'runner', '--config', 'android-pdf.config.ts', '--outDir', $pdfAssets)
        New-Item -ItemType Directory -Force "$pdfAssets/brand","$pdfAssets/fonts" | Out-Null
        Copy-Item 'public/brand/*.png' "$pdfAssets/brand" -Exclude mahyaad-logo-source.png,messenger-paper.png
        Copy-Item 'public/fonts/plan-pdf' "$pdfAssets/fonts" -Recurse
    } finally { Pop-Location }
    $assetArgs = @('-A', $assets)
}
Invoke-BuildTool (Join-Path $BuildTools 'aapt2.exe') (@('link', '-o', $unsigned, '--manifest', $manifest, '-I', $AndroidJar) + $assetArgs + @($compiled))
if ($Ecj) {
    $Ecj = (Resolve-Path -LiteralPath $Ecj).Path
    Invoke-BuildTool (Join-Path $Jdk 'bin\java.exe') (@('-jar', $Ecj, '-1.8', '-encoding', 'UTF-8', '-classpath', $AndroidJar, '-d', $classes) + $sources)
} else {
    Invoke-BuildTool (Join-Path $Jdk 'bin\javac.exe') (@('--release', '8', '-encoding', 'UTF-8', '-classpath', $AndroidJar, '-d', $classes) + $sources)
}
$classFiles = (Get-ChildItem -LiteralPath $classes -File -Recurse -Filter '*.class').FullName
Invoke-BuildTool (Join-Path $BuildTools 'd8.bat') (@('--release', '--min-api', '26', '--lib', $AndroidJar, '--output', $dex) + $classFiles)
if ($Ecj) {
    Add-Type -AssemblyName System.IO.Compression
    $archive = [System.IO.Compression.ZipFile]::Open($unsigned, [System.IO.Compression.ZipArchiveMode]::Update)
    try {
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, (Join-Path $dex 'classes.dex'), 'classes.dex') | Out-Null
        if ($Native) {
            Get-ChildItem -LiteralPath $pdfAssets -Recurse -File | ForEach-Object {
                $entry = 'assets/pdf/' + $_.FullName.Substring($pdfAssets.Length + 1).Replace('\', '/')
                [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $_.FullName, $entry) | Out-Null
            }
        }
    } finally { $archive.Dispose() }
} else {
    Invoke-BuildTool (Join-Path $Jdk 'bin\jar.exe') @('uf', $unsigned, '-C', $dex, 'classes.dex')
    if ($Native) { Invoke-BuildTool (Join-Path $Jdk 'bin\jar.exe') @('uf', $unsigned, '-C', $pdfPackage, 'assets/pdf') }
}
Invoke-BuildTool (Join-Path $BuildTools 'zipalign.exe') @('-f', '4', $unsigned, $aligned)
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Apk) | Out-Null
Invoke-BuildTool (Join-Path $BuildTools 'apksigner.bat') @(
    'sign', '--ks', $Keystore, '--ks-key-alias', $KeyAlias,
    '--ks-pass', 'env:MAHYAAD_APK_STORE_PASSWORD', '--key-pass', 'env:MAHYAAD_APK_KEY_PASSWORD',
    '--out', $Apk, $aligned
)
Invoke-BuildTool (Join-Path $BuildTools 'apksigner.bat') @('verify', '--verbose', $Apk)
Invoke-BuildTool (Join-Path $BuildTools 'aapt2.exe') @('dump', 'badging', $Apk)
Get-FileHash -LiteralPath $Apk -Algorithm SHA256
