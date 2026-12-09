[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$apworldName = "tracker_need"
$customWorldsDir = "C:\ProgramData\Archipelago\custom_worlds"

$apworldDir = Join-Path -Path $PSScriptRoot -ChildPath $apworldName
$targetPath = Join-Path -Path $customWorldsDir -ChildPath "${apworldName}.apworld"

Compress-Archive -Path $apworldDir -DestinationPath $targetPath -Force