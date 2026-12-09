# Universal Tracker - Need Addon (`tracker_need.apworld`)

An addon `.apworld` for [Universal Tracker](https://github.com/FarisTheAncient/Archipelago/releases?q=Tracker) that adds the `/need` command to diagnose out-of-logic locations and go mode.

## Usage

While connected to a room in Universal Tracker, run:

```text
/need <location_name>
```

to search for the items required to reach the named location or

```text
/need
```

to search for the items required for go mode.

Supports exact names, case-insensitive substrings, and fuzzy matching. The solver makes a best-effort attempt to discover required items, as well as possible minimal combinations of items that allow for reaching the specified locations or go mode. Any items listed as "required" are definitely required regardless of whatever other items you may collect later. Any additional options presented after that do not necessarily represent all possible combinations needed in order to reach the location. Merely a sample of some of the minimal item combinations that suffice.

## Installation

1. Download `tracker_need.apworld` from the latest release (or zip the `tracker_need/` folder into `tracker_need.apworld`).
2. Place `tracker_need.apworld` into your Archipelago `custom_worlds/` folder alongside `tracker.apworld`.