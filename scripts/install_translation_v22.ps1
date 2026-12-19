$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$gamePaks = 'E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks'
$packageRoot = Join-Path $projectRoot 'work\package-v22'
$expectedV21 = @{
    '.pak' = '373FE57871E10B8B7D781B6E399782BBFB6C97C91291672ECF36B32F725D09EE'
    '.ucas' = 'C185E05434EE19035BF23E6302A350785AD86330F3969B8F49FD7B60BE4E1CE4'
    '.utoc' = '19E779262EAE93FFC76BCEBAEDC00A71126AC70A00F6802D5593E9BD2587C264'
}
if (Get-Process -Name 'Untitled_Space_Game*' -ErrorAction SilentlyContinue) { throw 'Close the game before installing.' }
if ((Resolve-Path -LiteralPath $gamePaks).Path -ne $gamePaks) { throw 'Unexpected resolved game path.' }
$verification = Get-Content -Raw -LiteralPath (Join-Path $projectRoot 'work\v22-final-verification.json') | ConvertFrom-Json
if ($verification.export_roundtrips -ne 467 -or $verification.font_faces_unchanged -ne 9) { throw 'Missing verified build.' }
if (!$verification.pak_identical_to_v21 -or $verification.tooltip_keys.Count -ne 2) { throw 'Missing verified tooltip fixes.' }
$files = foreach ($extension in @('.pak','.ucas','.utoc')) {
    $name = 'Untitled_Space_Game-Windows_P' + $extension
    $source = Join-Path $packageRoot $name
    $destination = Join-Path $gamePaks $name
    $before = (Get-FileHash -Algorithm SHA256 -LiteralPath $destination).Hash
    if ($before -ne $expectedV21[$extension]) { throw "Live file is not the verified v21 baseline: $name" }
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $source).Hash -ne $verification.files.$name) { throw "Staged file differs from verified v22: $name" }
    [pscustomobject]@{name=$name;source=$source;destination=$destination;before=$before;expected=(Get-FileHash -Algorithm SHA256 -LiteralPath $source).Hash}
}
$originalFiles = Get-ChildItem -LiteralPath $gamePaks -File | Where-Object { $_.Name -notlike '*_P.*' }
$originalHashes = @{}
foreach ($file in $originalFiles) { $originalHashes[$file.Name] = (Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash }
$backupPath = Join-Path $projectRoot ('work\backups\starborn-before-v22-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $backupPath | Out-Null
foreach ($file in $files) {
    $backupFile = Join-Path $backupPath $file.name
    Copy-Item -LiteralPath $file.destination -Destination $backupFile
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $backupFile).Hash -ne $file.before) { throw 'Backup hash mismatch.' }
}
if (Get-Process -Name 'Untitled_Space_Game*' -ErrorAction SilentlyContinue) { throw 'Game started during validation; installation cancelled.' }
try {
    foreach ($file in $files) { Copy-Item -LiteralPath $file.source -Destination $file.destination -Force }
    foreach ($file in $files) {
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file.destination).Hash -ne $file.expected) { throw "Installed hash mismatch: $($file.name)" }
    }
} catch {
    foreach ($file in $files) {
        Copy-Item -LiteralPath (Join-Path $backupPath $file.name) -Destination $file.destination -Force
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file.destination).Hash -ne $file.before) { throw "Rollback hash mismatch: $($file.name)" }
    }
    throw
}
foreach ($file in $originalFiles) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash -ne $originalHashes[$file.Name]) { throw 'Original game file changed unexpectedly.' }
}
$report = [ordered]@{
    version='v22'; installedAt=(Get-Date -Format o); gamePaks=$gamePaks; backup=$backupPath
    files=@($files | ForEach-Object { [ordered]@{name=$_.name;sha256=$_.expected;previousSha256=$_.before} })
    originalGameFilesUnchanged=$originalHashes.Count; runtimeVerified=$false
}
$report | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 -LiteralPath (Join-Path $projectRoot 'work\v22-installation.json')
$report | ConvertTo-Json -Depth 5
