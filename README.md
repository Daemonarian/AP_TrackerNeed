# Universal Tracker - Need Addon (`tracker_need.apworld`)

An addon `.apworld` for [Universal Tracker](https://github.com/FarisTheAncient/Archipelago/releases?q=Tracker) that adds the `/need` command to diagnose out-of-logic locations and go mode.

## Usage

While connected to a slot in Universal Tracker, run `/need` or `/need <location>` to search for what items your still need in order to reach the goal or the specified location.
This can be quite useful for finding out what items for which you should hint in order to reach a location that has been hinted in your game, especially when you are unfamiliar with the game.
It should be noted that due to limitations, the `/need` command will not display all possible combinations of items, but only the smallest combinations.
However, when an item is listed as "required", you can be assured that there is no way to reach that location without finding that item.

You can also run `/why` or `/why <location>` to search for what items you recieved that made the goal or the specified location reachable.
Like for `/need`, `/why` will not display all possible combinations of items, but the first received combination of items that made the location reachable.
This can be useful for figuring out how you are expected to reach the location.

Both commands support specifying locations by full name, case-insensitive substrings, and fuzzy matching.

## Installation

1. Download `tracker_need.apworld` from the latest release (or zip the `tracker_need/` folder into `tracker_need.apworld`).
2. Place `tracker_need.apworld` into your Archipelago `custom_worlds/` folder alongside `tracker.apworld`.