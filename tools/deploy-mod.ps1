# deploy-mod.ps1 -- KismetForge: deploy a cooked mod pak to a dedicated server AND the local
# Steam client. Clients MUST have the SAME pak (matching md5) as the server or they are kicked at
# PreLogin ("mod mismatch"). Uses OpenSSH (ssh/scp must be on PATH).
#
# Edit the CONFIG defaults below (or pass them as params). NEVER hardcode server IPs/keys you do
# not want committed -- prefer an ssh alias in ~/.ssh/config and keep this generic.
#
# Usage:
#   .\tools\deploy-mod.ps1 -Pak "D:\MyDev\yourmod\dist\YourMod.pak" -ServerSsh myserver
param(
  [string]$Pak        = "D:\MyDev\projects\kismetforge\dist\ExampleMod.pak",
  [string]$ServerSsh  = "myserver",                                    # ssh alias OR user@host
  [string]$ServerMods = "/home/conan/Conan-Server/ConanSandbox/Mods",  # server Mods dir
  [string]$Service    = "conan-server",                                # systemd unit name
  [string]$ServerUser = "conan",                                       # OS user that owns the game files
  [string]$ClientMods = "C:\Program Files (x86)\Steam\steamapps\common\Conan Exiles\ConanSandbox\Mods"
)
Clear-Host
$ErrorActionPreference = "Stop"
if (-not (Test-Path $Pak)) { throw "pak not found: $Pak (cook it first)" }
$name = Split-Path $Pak -Leaf

$localMd5 = ((certutil -hashfile $Pak MD5)[1]).Trim()
Write-Host "[deploy] $name  md5=$localMd5"

# 1) Local Steam client copy -- the client must match the server pak exactly.
if (Test-Path $ClientMods) {
  Copy-Item $Pak (Join-Path $ClientMods $name) -Force
  Write-Host "[deploy] client updated: $ClientMods\$name"
  Write-Host "[deploy] (restart the Conan CLIENT fully -- it caches pak hashes in memory)"
} else {
  Write-Host "[deploy] client Mods dir not found, skipping client copy: $ClientMods"
}

# 2) Server: scp to /tmp, install as the game user, restart the service.
scp -q $Pak "${ServerSsh}:/tmp/$name"
if ($LASTEXITCODE -ne 0) { throw "scp failed" }

$remote = @"
set -e
cp /tmp/$name '$ServerMods/$name'
chown ${ServerUser}:${ServerUser} '$ServerMods/$name'
chmod 664 '$ServerMods/$name'
echo -n 'server md5: '; md5sum '$ServerMods/$name'
rm -f /tmp/$name
systemctl restart $Service
echo restart-issued
"@
$remote | ssh $ServerSsh 'bash -s'
if ($LASTEXITCODE -ne 0) { throw "remote install/restart failed" }

Write-Host "[deploy] done. Now verify on the server:"
Write-Host "  ssh $ServerSsh `"ss -ulnp | grep :7777`"          # game port listening"
Write-Host "  ssh $ServerSsh `"grep -i 'EntryCount\|too old\|failed mounting' <ConanSandbox.log>`""
