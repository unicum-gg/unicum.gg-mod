<#
    Build a second game directory that shares the heavy data but keeps its own
    mods, settings, caches and game.log, so one agent per worktree can drive a
    client of its own.

    WHY A DIRECTORY AND NOT A SWITCH IN THE MOD. Everything the client reads
    it resolves relatively: `paths.xml` names `./res_mods/<version>`,
    `./mods/<version>` and `./res/packages/*`, the mod's settings path is the
    relative `mods/configs/unicum/settings.json`, and the engine writes
    `game.log` beside them. Measured on 2026-12-06, the root all of that hangs
    off is WHERE THE EXE LIVES, not the working directory, and a `mklink /J`
    junction is enough for the engine to root itself at the junction's path.
    So the directory IS the unit of isolation, and nothing in the mod has to
    know about any of this: `install_dev.py --game <instance>` already points
    a stub at the worktree that ran it.

    WHAT IS SHARED AND WHAT IS NOT. `res` is 97 GB, so every heavy directory
    is a junction to the real install -- `mklink /J`, which needs no
    elevation. `mods` and `res_mods` are COPIES, 276 MB together, because
    those are the two an instance has to be able to diverge in. Top-level
    files are copied; the logs are not.

    Launch with `launch.ps1`, which starts the instance's OWN exe -- reached
    through the junctioned `win64`, since the shared one would read the shared
    install -- and releases the locks that otherwise stop a second client.

    -Clean leaves out whatever third-party mods the real install has, for a
    client that runs nothing but ours.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Name,
    [string]$Game = 'C:/Games/World_of_Tanks_EU',
    [string]$Root = 'C:/Games/wot-instances',
    [switch]$Clean,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'

#: Copied, never shared: an instance exists to diverge in these two.
$Own = @('mods', 'res_mods')

#: Never worth copying: each instance writes its own from scratch.
$SkipFiles = @('game.log', 'python.log')

#: A version folder, as `mods/` and `res_mods/` name them. Anything else in
#: there -- `configs`, `_release_aside` -- is kept whatever it is called.
$VersionFolder = '^\d+(\.\d+)+'

function Get-ClientVersion {
    <#
        The version the client will actually read, from version.xml.

        Only that one folder is copied. The real install keeps five of them
        plus backups, and copying those cost more than space: an old
        `res_mods/2.4.0.2` carried a dev stub pointing at a different
        checkout, which is exactly the sort of thing that looks like a mod
        failing to load rather than a mod loading the wrong sources.
    #>
    param([string]$Path)
    $xml = Join-Path $Path 'version.xml'
    if (-not (Test-Path $xml)) { return $null }
    $found = [regex]::Match((Get-Content -LiteralPath $xml -Raw), 'v\.([\d.]+)')
    if ($found.Success) { return $found.Groups[1].Value }
    return $null
}

function Remove-Instance {
    <#
        Junctions first, with rmdir, and only then the rest.

        Remove-Item -Recurse has been known to follow a junction and delete
        what is on the other side, which here would be the 97 GB the real
        install keeps. rmdir on a reparse point removes the link alone.
    #>
    param([string]$Path)
    Get-ChildItem -LiteralPath $Path -Force -Directory |
        Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint } |
        ForEach-Object {
            Write-Verbose ("unlinking " + $_.FullName)
            & cmd.exe /c rmdir ('"' + $_.FullName + '"') | Out-Null
        }
    Remove-Item -LiteralPath $Path -Recurse -Force
}

if (-not (Test-Path (Join-Path $Game 'paths.xml'))) {
    throw "no paths.xml in $Game, so that is not a game install"
}

$version = Get-ClientVersion -Path $Game
if (-not $version) { throw "cannot read the client version from $Game/version.xml" }
Write-Output "client version $version"

$target = Join-Path $Root $Name
if (Test-Path $target) {
    if (-not $Force) {
        throw "$target already exists; pass -Force to rebuild it"
    }
    Write-Output "rebuilding $target"
    Remove-Instance -Path $target
}
New-Item -ItemType Directory -Path $target -Force | Out-Null
$target = (Resolve-Path $target).Path
Write-Output "instance $target"

$linked = 0
$copied = 0
$bytes = 0

foreach ($entry in Get-ChildItem -LiteralPath $Game -Force) {
    $destination = Join-Path $target $entry.Name

    if ($entry.PSIsContainer -and ($Own -notcontains $entry.Name)) {
        # A junction, so 97 GB is not copied and an update to the real install
        # reaches every instance at once.
        & cmd.exe /c mklink /J ('"' + $destination + '"') ('"' + $entry.FullName + '"') | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "could not link $($entry.Name)" }
        $linked++
        continue
    }

    if ($entry.PSIsContainer) {
        New-Item -ItemType Directory -Path $destination -Force | Out-Null
        if ($Clean) {
            # Still needs the one version folder: paths.xml names it, and
            # install_dev.py works out the version from the folders it finds.
            New-Item -ItemType Directory -Path (Join-Path $destination $version) -Force | Out-Null
            Write-Output ("  " + $entry.Name + ": left empty but for " + $version + " (-Clean)")
            continue
        }
        foreach ($part in Get-ChildItem -LiteralPath $entry.FullName -Force) {
            if ($part.PSIsContainer -and $part.Name -match $VersionFolder -and $part.Name -ne $version) {
                continue
            }
            $into = Join-Path $destination $part.Name
            if ($part.PSIsContainer) {
                & robocopy.exe $part.FullName $into /E /NFL /NDL /NJH /NJS /MT:8 /R:1 /W:1 | Out-Null
                # robocopy says 0 for nothing to do and 1 for files copied;
                # 8 and up are real failures.
                if ($LASTEXITCODE -ge 8) { throw "robocopy failed on $($part.Name) ($LASTEXITCODE)" }
            } else {
                Copy-Item -LiteralPath $part.FullName -Destination $into -Force
            }
        }
        $size = (Get-ChildItem -LiteralPath $destination -Recurse -File -Force |
                 Measure-Object -Sum Length)
        $bytes += $size.Sum
        Write-Output ("  " + $entry.Name + ": copied {0:N0} files, {1:N0} MB" -f $size.Count, ($size.Sum / 1MB))
        continue
    }

    if ($SkipFiles -contains $entry.Name) {
        Write-Output ("  " + $entry.Name + ": skipped, this instance writes its own")
        continue
    }
    Copy-Item -LiteralPath $entry.FullName -Destination $destination -Force
    $copied++
    $bytes += $entry.Length
}

Write-Output ("{0} directories linked, {1} directories copied, {2} files copied, {3:N0} MB on disk" -f
              $linked, $Own.Count, $copied, ($bytes / 1MB))
Write-Output ''
Write-Output 'next, from the worktree this instance is for:'
Write-Output ("  python tools/install_dev.py --game " + '"' + $target.Replace('\', '/') + '"')
Write-Output ("  powershell -NoProfile -ExecutionPolicy Bypass -File tools/multilaunch/launch.ps1 -Instance " + '"' + $target.Replace('\', '/') + '"')
