# publish-workshop.ps1 -- KismetForge: publish/UPDATE a Conan Exiles mod on the Steam Workshop
# from the command line via SteamCMD's workshop_build_item (no Dev Kit GUI).
#
# >>> DO THE FIRST PUBLISH IN THE DEV KIT. <<<
# The Dev Kit mints the Workshop ID and writes it into the pak's modinfo.json (steamWorkshopFileIds).
# This script can technically create a new item too (PublishedFileId 0), but a new item created here
# will NOT have that ID baked into the pak. Use the Dev Kit once, grab the WorkshopID, then use THIS
# script to automate UPDATES (re-uploading new cooks to the SAME item).
# WARNING (observed for CONAN EXILES ENHANCED): this UPLOADS fine to app 440900 and returns a Workshop
# ID, BUT the resulting item is AUTO-REMOVED by Steam ("violates guidelines, only visible to you") and
# flagged "incompatible with Enhanced" -- a raw SteamCMD upload skips the Enhanced validation/tagging the
# Dev Kit applies. So this is NOT a publish path for a public Enhanced mod; publish via the Dev Kit. Kept
# for reference / private / other-game use / updating the pak of an already-Dev-Kit-published item.
#
# AUTH (do once, interactively, so SteamCMD caches your login + Steam Guard):
#     steamcmd +login <SteamUser> +quit        # enter password + Guard code at the prompt
# After that, this script logs in with the cached session and handles NO password.
# You need steamcmd.exe for Windows (https://developer.valvesoftware.com/wiki/SteamCMD).
#
# Usage (UPDATE an existing item):
#   .\tools\publish-workshop.ps1 -SteamUser you -PublishedFileId 1234567890 `
#       -Pak .\dist\BraaibroodjieTweaks.pak -PreviewFile .\workshop\preview_250.png `
#       -Title "Braaibroodjie Enhance" -ChangeNote "v1.0.1 - tweaks" -Visibility 0
param(
  [Parameter(Mandatory=$true)][string]$SteamUser,
  [string]$PublishedFileId = "0",                       # 0 = new (prefer the Dev Kit); else the existing ID
  [Parameter(Mandatory=$true)][string]$Pak,
  [string]$PreviewFile = "",
  [string]$Title       = "",
  [string]$Description  = "",
  [ValidateSet("0","1","2")][string]$Visibility = "2",  # 0 public, 1 friends, 2 hidden (default = hidden/safe)
  [string]$ChangeNote   = "",
  [int]$AppId           = 440900,                       # Conan Exiles (client/Workshop app)
  [string]$SteamCmd     = "steamcmd"                    # path to steamcmd.exe, or just "steamcmd" if on PATH
)
Clear-Host
$ErrorActionPreference = "Stop"

if (-not (Test-Path $Pak)) { throw "pak not found: $Pak (cook it first)" }
$Pak = (Resolve-Path $Pak).Path
if ($PreviewFile) {
  if (-not (Test-Path $PreviewFile)) { throw "preview not found: $PreviewFile" }
  $PreviewFile = (Resolve-Path $PreviewFile).Path
}

# workshop_build_item uploads the ENTIRE contentfolder -> stage a clean folder containing ONLY the pak.
$stage = Join-Path $env:TEMP ("kf_ws_" + [System.IO.Path]::GetFileNameWithoutExtension($Pak))
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Path $stage | Out-Null
Copy-Item $Pak (Join-Path $stage (Split-Path $Pak -Leaf)) -Force

function Esc([string]$p) { return ($p -replace '\\','\\') }   # VDF KeyValues escapes backslashes

# Build the descriptor (.vdf). Only emit optional fields when provided.
$vdf = Join-Path $env:TEMP "kf_workshop_item.vdf"
$lines = @('"workshopitem"', '{')
$lines += '    "appid"           "' + $AppId + '"'
$lines += '    "publishedfileid" "' + $PublishedFileId + '"'
$lines += '    "contentfolder"   "' + (Esc $stage) + '"'
if ($PreviewFile) { $lines += '    "previewfile"     "' + (Esc $PreviewFile) + '"' }
$lines += '    "visibility"      "' + $Visibility + '"'
if ($Title)       { $lines += '    "title"           "' + $Title + '"' }
if ($Description) { $lines += '    "description"     "' + $Description + '"' }
if ($ChangeNote)  { $lines += '    "changenote"      "' + $ChangeNote + '"' }
$lines += '}'
Set-Content -Path $vdf -Value $lines -Encoding ASCII

Write-Host "[publish] app=$AppId  item=$PublishedFileId  visibility=$Visibility"
Write-Host "[publish] pak=$Pak"
Write-Host "[publish] contentfolder=$stage"
Write-Host "[publish] descriptor=$vdf"
if ($PublishedFileId -eq "0") {
  Write-Host "[publish] WARNING: creating a NEW item. The Dev Kit is the recommended path for first publish"
  Write-Host "[publish]          (it writes the Workshop ID into the pak's modinfo.json). Continuing in 3s..."
  Start-Sleep -Seconds 3
}
Write-Host "[publish] using cached SteamCMD login for '$SteamUser' (run 'steamcmd +login $SteamUser +quit' once first)"

& $SteamCmd +login $SteamUser +workshop_build_item $vdf +quit
$code = $LASTEXITCODE

Remove-Item $stage -Recurse -Force   # leave $vdf for inspection

if ($code -ne 0) {
  throw "steamcmd exited $code. Common causes: not logged in / Steam Guard not cached, app does not allow SteamCMD uploads, or a bad path in the .vdf ($vdf)."
}
Write-Host "[publish] OK. For a NEW item, note the PublishedFileId in the output above and reuse it for updates."
Write-Host "[publish] Then add that Workshop ID to your server's mod list (MOD_IDS) to deploy it."
