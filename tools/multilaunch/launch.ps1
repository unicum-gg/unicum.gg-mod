<#
    Start a client in one instance directory, releasing the locks first if
    another client is already up.

    The exe is the instance's own junctioned one, which is what gives this
    client its own res_mods, mods, settings, caches and game.log: measured on
    2026-12-06, the engine roots itself where the exe lives and ignores the
    working directory, so the shared exe reads the shared install whatever cwd
    it is given. See new_instance.ps1 for how the directory is built.

    WGC must be running, since that is what the client authenticates through.
    Two clients signing in on the SAME account make the server drop the first,
    so a second instance wants a second account, selected in WGC before this
    runs.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Instance,
    [string]$Game = 'C:/Games/World_of_Tanks_EU',
    [switch]$NoRelease
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path (Join-Path $Instance 'paths.xml'))) {
    throw "no paths.xml in $Instance; build it with new_instance.ps1 first"
}
$Instance = (Resolve-Path $Instance).Path

# The INSTANCE's executable, not the shared one. Measured on 2026-12-06: the
# engine takes its root from where the exe lives, not from the working
# directory, so a client started from the real install reads the real
# install's res_mods, mods and game.log however its cwd is set.
$exe = Join-Path $Instance 'win64/WorldOfTanks.exe'
if (-not (Test-Path $exe)) { throw "no client at $exe" }

# Reported rather than assumed: a client bound to the wrong worktree is the
# single most confusing failure here, and it looks exactly like a mod that
# does not load.
$found = [regex]::Match((Get-Content -LiteralPath (Join-Path $Instance 'version.xml') -Raw), 'v\.([\d.]+)')
if (-not $found.Success) { throw "cannot read the client version from $Instance/version.xml" }
$version = $found.Groups[1].Value

# The version folder the client will actually read, and no other. Taking the
# first stub found anywhere under res_mods reported a stale `2.4.0.2` one
# pointing at a different checkout, which is the most confusing thing this
# script could possibly get wrong.
$stub = Join-Path $Instance ("res_mods/" + $version + "/scripts/client/gui/mods/mod_unicum_dev.py")
Write-Output ("version " + $version)
if (Test-Path $stub) {
    $line = Select-String -LiteralPath $stub -Pattern "^SRC_ROOT = " | Select-Object -First 1
    Write-Output ("watches " + ($line.Line -replace "^SRC_ROOT = r?'", '' -replace "'$", ''))
} else {
    Write-Output "watches nothing: no stub for this version yet"
    Write-Output ("        run: python tools/install_dev.py --game " + '"' + $Instance.Replace('\', '/') + '"')
}
$stale = @(Get-ChildItem -LiteralPath (Join-Path $Instance 'res_mods') -Recurse -Filter 'mod_unicum_dev.py' -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -ne (Resolve-Path $stub -ErrorAction SilentlyContinue).Path })
foreach ($other in $stale) {
    Write-Output ("stale   ignored by the client, but delete it: " + $other.FullName)
}

$running = @(Get-Process -Name 'WorldOfTanks' -ErrorAction SilentlyContinue)
if ($running.Count -gt 0 -and -not $NoRelease) {
    Write-Output ("releasing the locks held by " + (($running | ForEach-Object { $_.Id }) -join ', '))
    & (Join-Path $PSScriptRoot 'release_locks.ps1') -Release |
        ForEach-Object { Write-Output ("  " + $_) }
} elseif ($running.Count -gt 0) {
    Write-Output 'another client is up and -NoRelease was passed; this launch will be refused by the game'
}

Write-Output ("launching with working directory " + $Instance)
Start-Process -FilePath $exe -WorkingDirectory $Instance

Write-Output ''
Write-Output ("its log, and nobody else's: " + (Join-Path $Instance 'game.log'))
