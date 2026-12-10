[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$apworldName = "tracker_need"
$archipelagoDir = "C:\ProgramData\Archipelago"

$workspaceRootDir = Join-Path -Path $PSScriptRoot -ChildPath ".."
$apworldDir = Join-Path -Path $workspaceRootDir -ChildPath $apworldName

$launcherPath = Join-Path -Path $archipelagoDir -ChildPath "ArchipelagoLauncher.exe"
$customWorldsDir = Join-Path -Path $archipelagoDir -ChildPath "custom_worlds"
$targetPath = Join-Path -Path $customWorldsDir -ChildPath "${apworldName}.apworld"

Compress-Archive -Path $apworldDir -DestinationPath $targetPath -Force
& $launcherPath "Universal Tracker"