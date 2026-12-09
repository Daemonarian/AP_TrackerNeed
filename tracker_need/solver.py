from __future__ import annotations

import difflib

from collections import Counter, deque

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from BaseClasses import CollectionRule, CollectionState, Item, Location, MultiWorld
    from worlds.tracker.TrackerClient import TrackerGameContext

MAX_BFS_EVALUATIONS = 10000
MAX_SOLUTIONS_TO_RETURN = 5

def _resolve_location(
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

def _get_uncollected_progression_pool(
    state: CollectionState,
    multiworld: MultiWorld,
    player_id: int
) -> dict[str, list[Item]]:
    """
    Find all uncollected progression items for a player.

    Args:
        state: The current collection state of tehe multiworld.
        multiworld: The generated Archipelago multiworld instance.
        player_id: The slot ID of the target player.

    Returns:
        A dictionary mapping item names to a list of Item instances
        that remain uncollected in the multiworld.
    """

    all_prog_items: dict[str, list[Item]] = {}
    for item in multiworld.get_items():
        if item.player == player_id and item.advancement and item.code is not None:
            state.prog_items
            all_prog_items.setdefault(item.name, []).append(item)

    uncollected_by_name: dict[str, list[Item]] = {}
    player_prog_counts = state.prog_items[player_id]

    for name, items in all_prog_items.items():
        already_have = player_prog_counts.get(name, 0)
        if already_have < len(items):
            uncollected_by_name[name] = items[already_have:]

    return uncollected_by_name

def _can_reach_with_items(
    base_state: CollectionState,
    can_reach: CollectionRule,
    item_pool: dict[str, list[Item]],
    counts: dict[str, int],
) -> bool:
    """
    Test if the given collection rule is satisfied by collecting the given items.

    Clones base_state, adds the specified item counts, sweeps events, and tests reachability.

    Args:
        base_state: The current collection state.
        can_reach: The collection rule to satisfy.
        item_pool: A mapping from item names to lists of progression item instances.
        counts: A mapping from item names to the number of that item to add to inventory.

    Returns:
        True if the collection rule is satisfied by collecting the specified items, false otherwise.
    """

    test_state = base_state.copy()
    for name, count in counts.items():
        items = item_pool[name]
        for i in range(count):
            test_state.collect(items[i], prevent_sweep=True)
    test_state.sweep_for_events()
    return can_reach(test_state)

def _format_item_counts(counts: dict[str, int]) -> str:
    """
    Format item counts in a human-readable fashion.

    Args:
        counts: A mapping from item names to counts.

    Returns:
        A human readable representation of counts.
    """

    parts = []
    for name in sorted(counts.keys()):
        cnt = counts[name]
        if cnt == 1:
            parts.append(name)
        else:
            parts.append(f"{cnt}x {name}")
    return ", ".join(parts) if parts else "None"

def find_minimal_items_for_location(
    ctx: TrackerGameContext,
    location_name: str = "",
) -> list[str]:
    r"""
    Find the minimal sets of items needed to reach a location or goal.

    Args:
        location_name: A location name which will be approximately matched,
            or the empty string to test for goal.

    Returns:
        A list of messages to show to the user.
    """

    tracker_core = ctx.tracker_core
    multiworld = tracker_core.multiworld
    player_id = tracker_core.player_id

    if location_name == "":
        location_name = "Goal"
        can_reach = ctx.tracker_core.multiworld.completion_condition[ctx.tracker_core.player_id]
    else:
        location, suggestions = _resolve_location(multiworld, player_id, location_name)
        if location is None:
            if len(suggestions) > 0:
                suggestions_str = ", ".join(f"'{s}'" for s in suggestions)
                return [f"Location '{location_name}' not found. Did you mean: {suggestions_str}"]
            return [f"Location '{location_name}' not found."]
        location_name = f"Location [{location.name}]"
        can_reach = location.can_reach

    base_state = ctx.updateTracker().state.copy()

    # check if already reachable in Universal Tracker's state

    if can_reach(base_state):
        return [f"{location_name} is already in-logic!"]

    # ensure it is reachable with ALL remaining progression items
    
    uncollected_item_pool = _get_uncollected_progression_pool(base_state, multiworld, player_id)
    all_counts = {name: len(items) for name, items in uncollected_item_pool.items()}
    if not _can_reach_with_items(base_state, can_reach, uncollected_item_pool, all_counts):
        return [f"{location_name} is UNREACHABLE even with all remaining progression items in the pool (check may be disabled by YAML options or locked behind an unfulfilled condition)."]

    # determine which items are mandatory

    mandatory_counts: dict[str, int] = {}
    for name, items in uncollected_item_pool.items():
        total_copies = len(items)
        test_counts = dict(all_counts)
        del test_counts[name]

        if _can_reach_with_items(base_state, can_reach, uncollected_item_pool, test_counts):
            continue
    
        # item is strictly mandatory, determine exact mandatory count

        req_copies = total_copies
        for k in range(1, total_copies):
            test_counts[name] = k
            if _can_reach_with_items(base_state, can_reach, uncollected_item_pool, test_counts):
                req_copies = k
                break
        mandatory_counts[name] = req_copies

    has_mandatory_items = sum(mandatory_counts.values()) > 0

    output_lines: list[str] = []
    if has_mandatory_items:
        output_lines.append(f"{location_name} requires: {_format_item_counts(mandatory_counts)}")

    # add all mandatory items to the base_state

    for name, count in mandatory_counts.items():
        items = uncollected_item_pool[name]
        for i in range(count):
            base_state.collect(items[i], prevent_sweep=True)

    base_state.sweep_for_events()

    # determine remaining item pool

    remaining_item_pool: dict[str, list[Item]] = {}
    for name, items in uncollected_item_pool.items():
        mandatory_count = mandatory_counts.get(name, 0)
        if mandatory_count < len(items):
            remaining_item_pool[name] = items[mandatory_count:]

    # BFS over remaining candidates

    remaining_names = sorted(remaining_item_pool.keys())
    queue: deque[Counter[str]] = deque([Counter()])
    solutions: list[Counter[str]] = []
    evaluations = 0
    found_depth: int | None = None
    while queue and evaluations < MAX_BFS_EVALUATIONS:
        current_combo = queue.popleft()
        current_depth = sum(current_combo.values())

        # check if all min-depth solutions have been found
        # assume that combos are visited in order of increasing depth

        if found_depth is not None and current_depth > found_depth:
            break

        # test if reachable with current combo

        evaluations += 1
        if _can_reach_with_items(base_state, can_reach, remaining_item_pool, current_combo):
            solutions.append(current_combo)
            if found_depth is None:
                found_depth = current_depth
            if len(solutions) >= MAX_SOLUTIONS_TO_RETURN:
                break

        # no need to evaluate next combos when a solution has already been found

        if found_depth is not None:
            continue

        # determine next combos

        last_name = max(current_combo.keys(), default=None)
        for name in remaining_names:
            # ensure each next combo is generated exactly once by only
            # adding names to the end of the list
            if last_name is not None and name < last_name:
                continue

            if current_combo[name] >= len(remaining_item_pool[name]):
                continue

            next_combo = current_combo.copy()
            next_combo[name] += 1
            
            queue.append(next_combo)

    # format BFS solutions if found

    if len(solutions) > 0:
        if len(solutions) != 1 or sum(solutions[0].values()) != 0:
            output_lines.append(f"{location_name} can be reached with one of the following combinations of items:")
            for idx, sol in enumerate(solutions, 1):
                combo = dict(Counter(mandatory_counts) + sol)
                output_lines.append(f"  Option {idx}: {_format_item_counts(combo)}")
            output_lines.append(f"Note that these options do not necessarily cover all possible combinations of items that will allow you to reach {location_name}. They are just a sample of some of the smallest sets of items that suffice.")
        return output_lines

    # graceful fallback -> Greedy Reverse-Deletion from FullState

    greedy_counts = {name: len(items) for name, items in remaining_item_pool.items()}
    for name in remaining_names:
        while greedy_counts.get(name, 0) > 0:
            greedy_counts[name] -= 1
            if greedy_counts[name] == 0:
                del greedy_counts[name]

            if not _can_reach_with_items(base_state, can_reach, remaining_item_pool, greedy_counts):
                greedy_counts[name] = greedy_counts.get(name, 0) + 1
                break

    greedy_combo = dict(Counter(mandatory_counts) + Counter(greedy_counts))
    output_lines.append(f"{location_name} is deep in logic; falling back to reverse-pruning.")
    output_lines.append(f"{location_name} can be reached with: {_format_item_counts(greedy_combo)}")
    output_lines.append(f"Note that there may be other combinations that will allow you to reach {location_name}. This is just one example.")
    return output_lines
