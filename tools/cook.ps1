# cook.ps1 -- KismetForge: cook & pack a Conan Exiles Enhanced mod HEADLESS via RunUAT BuildMod.
# No editor UI. The DevKit editor must be CLOSED (the cook needs exclusive asset file locks).
#
# Usage:
#   .\tools\cook.ps1 -ModName "YourMod"
#   .\tools\cook.ps1 -ModName "YourMod" -DistDir "D:\MyDev\yourmod\dist"
#
# Requires: Conan Exiles Enhanced Dev Kit installed; <DevKit>\UE4\Content\Mods\<ModName>\Local\CookInfo.ini
# must list EVERY asset to cook (see README "CookInfo.ini").
param(
  [string]$DevKit  = "C:\Program Files\Epic Games\CEUE5Devkit",
  [string]$ModName = "ExampleMod",
  [string]$DistDir = ""
)
Clear-Host
$ErrorActionPreference = "Stop"

$runuat   = Join-Path $DevKit "Engine\Build\BatchFiles\RunUAT.bat"
$uproject = Join-Path $DevKit "UE4\ConanSandbox.uproject"
if (-not (Test-Path $runuat))   { throw "RunUAT not found: $runuat (is the Dev Kit installed?)" }
if (-not (Test-Path $uproject)) { throw "ConanSandbox.uproject not found: $uproject" }

# The cook fails with file-lock errors if the editor is open.
$ed = Get-Process UnrealEditor,UnrealEditor-Cmd,UE4Editor -ErrorAction SilentlyContinue
if ($ed) { throw "Close the Dev Kit editor before cooking (it holds asset file locks)." }

Write-Host "[cook] mod=$ModName"
Write-Host "[cook] devkit=$DevKit"

# RunUAT.bat MUST be invoked from PowerShell, not Git Bash (bash mangles the spaced
# 'C:\Program Files\...' path and RunUAT dies with ''C:\Program' is not recognized').
& $runuat -NoCompile BuildMod "-Mod=$ModName" "-Project=$uproject" -Cook -Pak -Compress "-ScriptDir=$DevKit/UE4/"
if ($LASTEXITCODE -ne 0) { throw "BuildMod failed (exit $LASTEXITCODE). Read the log above." }

$pak = Join-Path $DevKit ("UE4\Saved\Mods\$ModName\Output\$ModName.pak")
if (-not (Test-Path $pak)) { throw "BUILD SUCCESSFUL was reported but no pak exists at $pak" }
$info = Get-Item $pak
Write-Host "[cook] OK -> $pak  ($($info.Length) bytes)"

if ($DistDir) {
  if (-not (Test-Path $DistDir)) { New-Item -ItemType Directory -Path $DistDir | Out-Null }
  Copy-Item $pak (Join-Path $DistDir "$ModName.pak") -Force
  Write-Host "[cook] copied -> $DistDir\$ModName.pak"
}
Write-Host "[cook] done."
