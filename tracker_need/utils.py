from __future__ import annotations

import difflib

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from BaseClasses import Location, MultiWorld

type Combo = dict[str, int]

def resolve_location(
    multiworld: MultiWorld,
    player_id: int,
    query: str
) -> tuple[Location | None, list[str]]:
    """
    Finds a location by name.

    If an exact location cannot be determined, recommends suggestions for
    similar location names.

    Args:
        multiworld: The generated Archipelago multiworld instance.
        player_id: The slot ID of the target player.
        query: A location name to search for.

    Returns:
        A location if a single match could be found or None, and a list of
        location names that are close to the query.
    """

    player_locations = multiworld.get_locations(player_id)
    loc_by_name = {
        loc.name: loc for loc in player_locations if loc.address is not None
    }

    # Exact match

    if query in loc_by_name:
        return loc_by_name[query], []

    # Case-insensitive exact match

    query_lower = query.lower()
    for name, loc in loc_by_name.items():
        if name.lower() == query_lower:
            return loc, []

    # Substring Match

    substring_matches = [name for name in loc_by_name if query_lower in name.lower()]
    if len(substring_matches) == 1:
        return loc_by_name[substring_matches[0]], []
    if len(substring_matches) > 1:
        return None, substring_matches[:8]

    # Fuzzy Match

    fuzzy_matches = difflib.get_close_matches(
        query,
        list(loc_by_name.keys()),
        n=5,
        cutoff=0.45
    )

    return None, fuzzy_matches

def format_combo(combo: Combo) -> str:
    """
    Format item counts in a human-readable fashion.

    Args:
        combo: A mapping from item names to counts.

    Returns:
        A human readable representation of counts.
    """

    parts = []
    for name in sorted(combo.keys()):
        count = combo[name]
        if count <= 0:
            continue
        if count == 1:
            parts.append(name)
        else:
            parts.append(f"{count}x {name}")
    return ", ".join(parts) if parts else "None"
