[CmdletBinding()]
param([Parameter(Mandatory)][string]$RepoRoot)
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) { throw 'Use PowerShell 7.' }
$repo = (Resolve-Path -LiteralPath $RepoRoot).Path
$sourceRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if ($repo -eq $sourceRoot) { throw 'The snapshot must be extracted separately from the existing repository.' }
if (!(Test-Path -LiteralPath (Join-Path $repo '.git')) -or !(Test-Path -LiteralPath (Join-Path $repo 'MASTER_SPEC.md'))) { throw 'Expected an existing NocTyraX Git repository.' }
$manifest = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'consolidated-manifest.json') | ConvertFrom-Json
if ($manifest.format -ne 1) { throw 'Unsupported manifest.' }
function Get-ContentHash([string]$Path, [string]$Kind) {
    if ($Kind -eq 'binary') { return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
    if ($Kind -ne 'text') { throw 'Unsupported file kind.' }
    $text = [IO.File]::ReadAllText($Path).Replace("`r`n", "`n")
    return [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($text))).ToLowerInvariant()
}
function Assert-NoLinks([string]$Root, [string]$Relative) {
    $cursor = $Root
    foreach ($part in $Relative.Split('/')) {
        $cursor = Join-Path $cursor $part
        if (Test-Path -LiteralPath $cursor) {
            $item = Get-Item -Force -LiteralPath $cursor
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing linked path: $cursor" }
        }
    }
}
$pending = @()
$conflicts = @()
foreach ($entry in $manifest.files) {
    if ($entry.path -notmatch '^[A-Za-z0-9_.()/\-\[\]]+$' -or $entry.path.StartsWith('/') -or ($entry.path.Split('/') -contains '..')) { throw 'Unsafe path.' }
    Assert-NoLinks $repo $entry.path
    Assert-NoLinks $sourceRoot $entry.path
    $target = Join-Path $repo $entry.path
    $source = Join-Path $sourceRoot $entry.path
    if ((Get-ContentHash $source $entry.kind) -ne $entry.after) { throw "Invalid snapshot file: $($entry.path)" }
    $actual = $null
    if (Test-Path -LiteralPath $target) { $actual = Get-ContentHash $target $entry.kind }
    if ($actual -eq $entry.after) { continue }
    if ($entry.accepted -notcontains $actual) { $conflicts += $entry.path; continue }
    $pending += [pscustomobject]@{ Target = $target; Source = $source; Relative = $entry.path }
}
if ($conflicts.Count) {
    $conflicts | ForEach-Object { Write-Host "Local change: $_" }
    throw 'Local modifications detected. No files written. Reconcile these files before merging.'
}
foreach ($item in $pending) {
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($item.Target)) | Out-Null
    [IO.File]::Copy($item.Source, $item.Target, $true)
    Write-Host "Updated $($item.Relative)"
}
Write-Host "Merged $($pending.Count) files. Existing .env, Git history, dependencies and volumes were not targeted."
