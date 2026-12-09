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

Supports exact names, case-insensitive substrings, and fuzzy matching. The solver determines the minimal set(s) of additional progression items required to bring the target location into logic, identifying strict bottlenecks as well as alternative `OR` paths.

## Installation

1. Download `tracker_need.apworld` from the latest release (or zip the `tracker_need/` folder into `tracker_need.apworld`).
2. Place `tracker_need.apworld` into your Archipelago `custom_worlds/` folder alongside `tracker.apworld`.