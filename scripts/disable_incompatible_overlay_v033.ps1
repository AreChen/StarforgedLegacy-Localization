$ErrorActionPreference = 'Stop'

$projectRoot = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).Path
$gamePaksExpected = 'E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks'
$gamePaks = (Resolve-Path -LiteralPath $gamePaksExpected).Path
if ($gamePaks -ne $gamePaksExpected) { throw "Unexpected game Paks path: $gamePaks" }
if (Get-Process -Name 'Untitled_Space_Game*' -ErrorAction SilentlyContinue) {
    throw 'Close the game before disabling the incompatible overlay.'
}

$proofPath = Join-Path $projectRoot 'work\v22-final-verification.json'
$proof = Get-Content -Raw -LiteralPath $proofPath | ConvertFrom-Json
$names = @(
    'Untitled_Space_Game-Windows_P.pak',
    'Untitled_Space_Game-Windows_P.ucas',
    'Untitled_Space_Game-Windows_P.utoc'
)
$files = foreach ($name in $names) {
    $source = Join-Path $gamePaks $name
    if (!(Test-Path -LiteralPath $source -PathType Leaf)) { throw "Overlay file missing: $source" }
    $expected = $proof.files.$name
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $source).Hash
    if (!$expected -or $actual -ne $expected) {
        throw "Live overlay is not the verified v22 file: $name"
    }
    [pscustomobject]@{ Name = $name; Source = $source; Hash = $actual }
}

$originalFiles = Get-ChildItem -LiteralPath $gamePaks -File | Where-Object { $_.Name -notlike '*_P.*' }
$originalHashes = @{}
foreach ($file in $originalFiles) {
    $originalHashes[$file.Name] = (Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash
}

$backupRoot = Join-Path $projectRoot 'work\backups'
$backup = Join-Path $backupRoot ('disabled-v22-after-0.3.3-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
$backupRootResolved = (Resolve-Path -LiteralPath $backupRoot).Path
$backupParentResolved = (Resolve-Path -LiteralPath (Split-Path -Parent $backup)).Path
if ($backupRootResolved -ne $backupParentResolved) { throw 'Backup path escaped the approved backup root.' }
New-Item -ItemType Directory -Path $backup | Out-Null

$moved = @()
try {
    foreach ($file in $files) {
        $destination = Join-Path $backup $file.Name
        Move-Item -LiteralPath $file.Source -Destination $destination
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $destination).Hash -ne $file.Hash) {
            throw "Moved backup hash mismatch: $($file.Name)"
        }
        $moved += $file
    }
} catch {
    foreach ($file in $moved) {
        $destination = Join-Path $backup $file.Name
        if (Test-Path -LiteralPath $destination) {
            Move-Item -LiteralPath $destination -Destination $file.Source
        }
    }
    throw
}

foreach ($file in $files) {
    if (Test-Path -LiteralPath $file.Source) { throw "Overlay still live: $($file.Name)" }
}
foreach ($file in $originalFiles) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash -ne $originalHashes[$file.Name]) {
        throw "Original 0.3.3 file changed unexpectedly: $($file.Name)"
    }
}

$report = [ordered]@{
    action = 'disabled-incompatible-v22-overlay'
    reason = '0.3.3 main/global containers changed; v22 cooked 0.3.2 asset caused Bad export index 266/34 at startup'
    disabledAt = (Get-Date -Format o)
    gamePaks = $gamePaks
    backup = $backup
    files = @($files | ForEach-Object { [ordered]@{ name = $_.Name; sha256 = $_.Hash } })
    originalGameFilesUnchanged = $originalHashes.Count
    vanilla033RuntimeVerified = $false
}
$reportPath = Join-Path $projectRoot 'work\v22-disabled-after-v033.json'
$report | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 -LiteralPath $reportPath
$report | ConvertTo-Json -Depth 5
