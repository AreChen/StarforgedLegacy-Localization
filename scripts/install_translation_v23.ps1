$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $PSScriptRoot
$gamePaks = 'E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks'
$packageRoot = Join-Path $projectRoot 'work\package-v23'
$verificationPath = Join-Path $projectRoot 'work\v23-final-verification.json'
$expectedOriginal = @{
    'global.utoc' = 'BA7791CEFA2C81275CDC0E66673DD5BC3AD69787FA7BDB03789CDFB6ADEA4F12'
    'global.ucas' = '5C30C0CBD27FE0F46A8B0C6D0A75D21DB0CBC63E61B9134641A13C17B3CEA9C4'
    'Untitled_Space_Game-Windows.utoc' = '2B225C833AC55C6AC668A24153A854BCAE9FEAEFA7D937E4DA55B5832FF446D3'
    'Untitled_Space_Game-Windows.ucas' = '63AA6ABF629ACE389F2A9256C413B55267B7E716101E8445D36C0D042A8690F1'
    'Untitled_Space_Game-Windows.pak' = '9BB44E9CE8C4F0B7F8367CA61136FC34DB51B85E730C4BE2E8C23C8AA98FD378'
}

if (Get-Process -Name 'Untitled_Space_Game*' -ErrorAction SilentlyContinue) {
    throw 'Close the game before installing.'
}
if (!(Test-Path -LiteralPath $gamePaks -PathType Container)) {
    throw "Game Paks directory not found: $gamePaks"
}
if ((Resolve-Path -LiteralPath $gamePaks).Path -ne $gamePaks) {
    throw 'Unexpected resolved game path.'
}
if (!(Test-Path -LiteralPath $verificationPath -PathType Leaf)) {
    throw 'Run verify_translation_v23.py before installing.'
}

$verification = Get-Content -Raw -LiteralPath $verificationPath | ConvertFrom-Json
if (
    $verification.gameVersion -ne '0.3.3' -or
    $verification.translationVersion -ne 'v23' -or
    $verification.assetsVerified -ne 252 -or
    $verification.stringTableEntriesVerified -ne 2107 -or
    $verification.rawEntriesApplied -ne 1933 -or
    $verification.locresEntriesVerifiedPerFile -ne 2133 -or
    $verification.unresolvedStringTableReferences -ne 0 -or
    $verification.fontFacesUnchanged -ne 9
) {
    throw 'The v23 verification report is incomplete or unexpected.'
}

$originalFiles = foreach ($name in $expectedOriginal.Keys) {
    $path = Join-Path $gamePaks $name
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Original 0.3.3 container is missing: $name"
    }
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash
    if ($hash -ne $expectedOriginal[$name]) {
        throw "Original 0.3.3 container hash mismatch: $name"
    }
    [pscustomobject]@{ Name = $name; Path = $path; Hash = $hash }
}

$files = foreach ($extension in @('.pak', '.ucas', '.utoc')) {
    $name = 'Untitled_Space_Game-Windows_P' + $extension
    $source = Join-Path $packageRoot $name
    $destination = Join-Path $gamePaks $name
    if (!(Test-Path -LiteralPath $source -PathType Leaf)) {
        throw "Verified package file is missing: $name"
    }
    $expected = $verification.files.$name
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $source).Hash -ne $expected) {
        throw "Staged package differs from the verified v23 build: $name"
    }
    $before = if (Test-Path -LiteralPath $destination -PathType Leaf) {
        (Get-FileHash -Algorithm SHA256 -LiteralPath $destination).Hash
    } else {
        $null
    }
    [pscustomobject]@{
        Name = $name
        Source = $source
        Destination = $destination
        Before = $before
        Expected = $expected
    }
}

$backupPath = $null
if (@($files | Where-Object { $_.Before }).Count -gt 0) {
    $backupPath = Join-Path $projectRoot ('work\backups\starborn-before-v23-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    New-Item -ItemType Directory -Path $backupPath | Out-Null
    foreach ($file in $files | Where-Object { $_.Before }) {
        $backupFile = Join-Path $backupPath $file.Name
        Copy-Item -LiteralPath $file.Destination -Destination $backupFile
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $backupFile).Hash -ne $file.Before) {
            throw "Backup hash mismatch: $($file.Name)"
        }
    }
}

if (Get-Process -Name 'Untitled_Space_Game*' -ErrorAction SilentlyContinue) {
    throw 'Game started during validation; installation cancelled.'
}

try {
    foreach ($file in $files) {
        Copy-Item -LiteralPath $file.Source -Destination $file.Destination -Force
    }
    foreach ($file in $files) {
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file.Destination).Hash -ne $file.Expected) {
            throw "Installed hash mismatch: $($file.Name)"
        }
    }
} catch {
    foreach ($file in $files) {
        if ($file.Before) {
            Copy-Item -LiteralPath (Join-Path $backupPath $file.Name) -Destination $file.Destination -Force
            if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file.Destination).Hash -ne $file.Before) {
                throw "Rollback hash mismatch: $($file.Name)"
            }
        } elseif (Test-Path -LiteralPath $file.Destination -PathType Leaf) {
            Remove-Item -LiteralPath $file.Destination -Force
        }
    }
    throw
}

foreach ($file in $originalFiles) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file.Path).Hash -ne $file.Hash) {
        throw "Original game file changed unexpectedly: $($file.Name)"
    }
}

$report = [ordered]@{
    gameVersion = '0.3.3'
    translationVersion = 'v23'
    installedAt = (Get-Date -Format o)
    gamePaks = $gamePaks
    backup = $backupPath
    files = @($files | ForEach-Object {
        [ordered]@{
            name = $_.Name
            sha256 = $_.Expected
            previousSha256 = $_.Before
        }
    })
    originalGameFilesVerified = $originalFiles.Count
    runtimeVerified = $false
}
$reportPath = Join-Path $projectRoot 'work\v23-installation.json'
$report | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 -LiteralPath $reportPath
$report | ConvertTo-Json -Depth 5
