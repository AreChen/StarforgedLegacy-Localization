$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$gamePaks = 'E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Content\Paks'
$packageRoot = Join-Path $projectRoot 'work\package-v20'
$expectedV19 = @{
    '.pak' = 'B26CF60FFFFD06151AF87633754F0652F28B9C8854186B326507775D56577353'
    '.ucas' = 'D4AFD9B1158B4192C6BFB852CE68FFB9E669750C6DE59113CB1432F04581BEA4'
    '.utoc' = '8F6DF12034380A79AE1B87C227FB55CC3282D57EEE8FB41B64F2FE62FF80A5D3'
}
if (Get-Process -Name 'Untitled_Space_Game*' -ErrorAction SilentlyContinue) { throw 'Close the game before installing.' }
if ((Resolve-Path -LiteralPath $gamePaks).Path -ne $gamePaks) { throw 'Unexpected resolved game path.' }
$verification = Get-Content -Raw -LiteralPath (Join-Path $projectRoot 'work\v20-final-verification.json') | ConvertFrom-Json
if ($verification.export_roundtrips -ne 467 -or $verification.font_faces_unchanged -ne 9) { throw 'Missing verified build.' }
$files = foreach ($extension in @('.pak','.ucas','.utoc')) {
    $name = 'Untitled_Space_Game-Windows_P' + $extension
    $source = Join-Path $packageRoot $name
    $destination = Join-Path $gamePaks $name
    $before = (Get-FileHash -Algorithm SHA256 -LiteralPath $destination).Hash
    if ($before -ne $expectedV19[$extension]) { throw "Live file is not the verified v19 baseline: $name" }
    [pscustomobject]@{name=$name;source=$source;destination=$destination;before=$before;expected=(Get-FileHash -Algorithm SHA256 -LiteralPath $source).Hash}
}
$originalFiles = Get-ChildItem -LiteralPath $gamePaks -File | Where-Object { $_.Name -notlike '*_P.*' }
$originalHashes = @{}
foreach ($file in $originalFiles) { $originalHashes[$file.Name] = (Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash }
$backupPath = Join-Path $projectRoot ('work\backups\starborn-before-v20-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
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
    foreach ($file in $files) { Copy-Item -LiteralPath (Join-Path $backupPath $file.name) -Destination $file.destination -Force }
    throw
}
foreach ($file in $originalFiles) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash -ne $originalHashes[$file.Name]) { throw 'Original game file changed unexpectedly.' }
}
$report = [ordered]@{
    version='v20'; installedAt=(Get-Date -Format o); gamePaks=$gamePaks; backup=$backupPath
    files=@($files | ForEach-Object { [ordered]@{name=$_.name;sha256=$_.expected;previousSha256=$_.before} })
    originalGameFilesUnchanged=$originalHashes.Count; runtimeVerified=$false
}
$report | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 -LiteralPath (Join-Path $projectRoot 'work\v20-installation.json')
$report | ConvertTo-Json -Depth 5
