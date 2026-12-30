[CmdletBinding()]
param(
    [switch]$Zip,
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

$initPath = Join-Path $root "renpad\__init__.py"
$initText = Get-Content -LiteralPath $initPath -Raw -Encoding UTF8
if ($initText -notmatch '__version__\s*=\s*"([^"]+)"') {
    throw "Could not read __version__ from renpad\__init__.py."
}
$version = $Matches[1]

$stageRoot = Join-Path $root "build\pyinstaller"
$stageDist = Join-Path $stageRoot "dist"
$stageWork = Join-Path $stageRoot "work"
$releaseDir = Join-Path $root "release\RenPad"

$requiredReleaseFiles = @(
    "README.md",
    "RELEASE_NOTES.md",
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "SOURCE_OFFER.md",
    "licenses\GPL-3.0.txt",
    "licenses\LGPL-3.0.txt",
    "licenses\Qt-5.15-LICENSE.txt",
    "licenses\Qt-5.15-NOTICE.txt",
    "licenses\PyQt5-NOTICE.txt",
    "licenses\PyQt5-sip-BSD-2-Clause.txt",
    "licenses\Python-3.12-LICENSE.txt",
    "licenses\PyInstaller-6.16-COPYING.txt",
    "licenses\Microsoft-VC-Runtime-NOTICE.txt",
    "licenses\README.md"
)
foreach ($relative in $requiredReleaseFiles) {
    $candidate = Join-Path $releaseDir $relative
    if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
        throw "Missing release documentation file: $relative"
    }
}

Write-Host "RenPad $version - building portable Windows package"
& $Python -m PyInstaller --version
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller is not available. Run: $Python -m pip install -r requirements-build.txt"
}

if (Test-Path -LiteralPath $stageRoot) {
    Remove-Item -LiteralPath $stageRoot -Recurse -Force
}
New-Item -ItemType Directory -Path $stageRoot -Force | Out-Null

& $Python -m PyInstaller --noconfirm --clean `
    --distpath $stageDist `
    --workpath $stageWork `
    (Join-Path $root "RenPad.spec")
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE."
}

$stagedApp = Join-Path $stageDist "RenPad"
$stagedExe = Join-Path $stagedApp "RenPad.exe"
if (-not (Test-Path -LiteralPath $stagedExe -PathType Leaf)) {
    throw "PyInstaller did not produce $stagedExe"
}

# Replace only the generated parts of release\RenPad. The README, release notes,
# licenses and notices in that folder are version-controlled and stay intact.
foreach ($generated in @("RenPad.exe", "_internal")) {
    $target = Join-Path $releaseDir $generated
    if (Test-Path -LiteralPath $target) {
        Remove-Item -LiteralPath $target -Recurse -Force
    }
}
Copy-Item -Path (Join-Path $stagedApp "*") -Destination $releaseDir -Recurse -Force

if (-not (Test-Path -LiteralPath (Join-Path $releaseDir "RenPad.exe") -PathType Leaf)) {
    throw "Failed to stage RenPad.exe into $releaseDir"
}
if (-not (Test-Path -LiteralPath (Join-Path $releaseDir "_internal") -PathType Container)) {
    throw "Failed to stage the _internal folder into $releaseDir"
}

Write-Host ""
Write-Host "Portable build is ready: $releaseDir"
Write-Host "Included: RenPad.exe, _internal\, README.md, RELEASE_NOTES.md, LICENSE,"
Write-Host "          THIRD_PARTY_NOTICES.md, SOURCE_OFFER.md and licenses\"

if ($Zip) {
    $zipPath = Join-Path $root ("release\RenPad-{0}-windows-x64.zip" -f $version)
    $zipTool = Join-Path $root "tools\make_release_zip.py"
    if (-not (Test-Path -LiteralPath $zipTool -PathType Leaf)) {
        throw "Missing ZIP helper: tools\make_release_zip.py"
    }
    & $Python $zipTool $releaseDir $zipPath
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to create the release ZIP."
    }
    Write-Host ""
    Write-Host "ZIP archive ready: $zipPath"
    Write-Host "Upload this ZIP to GitHub Releases as RenPad $version."
}
else {
    Write-Host ""
    Write-Host "Next step: archive the release\RenPad folder as RenPad-$version-windows-x64.zip"
    Write-Host "and upload that ZIP to GitHub Releases. Or run this script with -Zip."
}
