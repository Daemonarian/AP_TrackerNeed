from __future__ import annotations

from collections import Counter

from .utils import resolve_location, format_combo

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Iterable

    from BaseClasses import Item
    from worlds.tracker.TrackerClient import TrackerGameContext

MAX_BFS_SEARCH_DEPTH = 5

def _iter_multisubsets(counts: Counter[str], size: int | None = None) -> Iterable[Counter[str]]:
    """
    Iterate over all sub-multisets of the multiset counts. When size is
    specified, only iterate over sub-multisets of the specified size. Otherwise
    iterates over all sub-multisets in order of size ascending.

    Args:
        counts: The multiset.
        size: The size of the sub-multisets or None for all sizes.
    """

    counts = Counter({k: v for k, v in counts.items() if v > 0})
    max_size = sum(counts.values())

    # when size is not specified, iterate over all possible sizes in
    # increasing order

    if size is None:
        for size in range(max_size + 1):
            yield from _iter_multisubsets(counts, size)
        return

    # handle the base case

    if size < 0 or max_size < size:
        return

    if size == 0:
        yield Counter()

    # pick a "first" element

    elements = sorted(counts.keys())
    for element in elements:
        # produce sub-multisubset of all elements that follow

        remaining_counts = Counter({k: v if element < k else (0 if k < element else v - 1) for k, v in counts.items()})

        # generate multisubsets from the remainder and append our chosen "first" element

        for sub_counts in _iter_multisubsets(remaining_counts, size - 1):
            sub_counts[element] += 1
            yield sub_counts

def find_minimal_items_for_location(
    ctx: TrackerGameContext,
    location_name: str = "",
) -> Iterable[str]:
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
        location, suggestions = resolve_location(multiworld, player_id, location_name)
        if location is None:
            if len(suggestions) > 0:
                suggestions_str = ", ".join(f"'{s}'" for s in suggestions)
                yield f"Location '{location_name}' not found. Did you mean: {suggestions_str}"
                return
            yield f"Location '{location_name}' not found."
            return
        location_name = f"Location [{location.name}]"
        can_reach = location.can_reach

    base_state = ctx.updateTracker().state.copy()

    # check if already reachable in Universal Tracker's state

    if can_reach(base_state):
        yield f"{location_name} is already in-logic!"
        return

    # efficient wrapper reachability tester



    # keep a cache of one item instance per item name
    _item_cache: dict[str, Item] = {}
    for item in multiworld.get_items():
        if item.player == player_id and item.code is not None and item.advancement and item.name not in _item_cache:
            _item_cache[item.name] = item

    # local event locations to sweep through for advancements when testing reachability
    _event_locations = tuple(
        loc for loc in multiworld.get_locations(player_id)
        if loc.address is None and loc.item is not None and loc.item.advancement
    )

    def can_reach_with_items(combo: dict[str, int]) -> bool:
        """Test if the target is reachable from the current state if the following items are collected."""

        state = base_state.copy()

        for name, count in combo.items():
            if count <= 0:
                continue
            item = _item_cache[name]
            for _ in range(count):
                state.collect(item, prevent_sweep=True)

        state.sweep_for_advancements(_event_locations)

        return can_reach(state)

    # ensure target is reachable with ALL remaining progression items
    
    all_items = Counter(
        item.name
        for item in multiworld.get_items()
        if item.player == player_id and item.code is not None and item.advancement
    )

    collected_items = base_state.prog_items[player_id]
    uncollected_items = all_items - collected_items
    assert all(count >= 0 for count in uncollected_items.values())

    if not can_reach_with_items(uncollected_items):
        yield f"{location_name} is UNREACHABLE even with all remaining progression items in the pool (location may be disabled by YAML options or locked behind an unfulfilled condition)."
        return

    # determine which items are mandatory

    mandatory_items: Counter[str] = Counter()
    for name, count in uncollected_items.items():
        # binary search for required count of this item
        min_count, max_count = 0, count
        while min_count < max_count:
            curr_count = (min_count + max_count) // 2
            test_items = Counter(uncollected_items)
            test_items[name] = curr_count
            if can_reach_with_items(test_items):
                max_count = curr_count
            else:
                min_count = curr_count + 1

        assert min_count == max_count
        assert 0 <= min_count and min_count <= count
        mandatory_items[name] = min_count

    mandatory_item_count = sum(mandatory_items.values())
    if mandatory_item_count > 0:
        yield f"{location_name} requires: {format_combo(mandatory_items)}"

    # add all mandatory items to the base_state

    for name, count in mandatory_items.items():
        if count <= 0:
            continue
        item = _item_cache[name]
        for _ in range(count):
            base_state.collect(item, prevent_sweep=True)

    base_state.sweep_for_advancements(_event_locations)

    collected_items = base_state.prog_items[player_id]
    uncollected_items = all_items - collected_items
    assert all(count >= 0 for count in uncollected_items.values())

    # BFS over remaining candidates

    max_combo_size = MAX_BFS_SEARCH_DEPTH
    satisfying_combos: list[Counter[str]] = []
    for combo in _iter_multisubsets(uncollected_items):
        combo_size = sum(combo.values())
        if max_combo_size < combo_size:
            break

        if not can_reach_with_items(combo):
            continue
        
        satisfying_combos.append(combo)
        max_combo_size = combo_size

    # format BFS solutions if found

    if len(satisfying_combos) > 0:
        if len(satisfying_combos) == 1 and sum(satisfying_combos[0].values()) == 0:
            yield f"{location_name} can be reached once all required items are obtained."
            return

        if mandatory_item_count > 0:
            yield f"{location_name} can be reached with the required items above plus one of the following combinations of additional items:"
        else:
            yield f"{location_name} can be reached with one of the following combinations of items:"

        for idx, combo in enumerate(satisfying_combos, 1):
            yield f"  Option {idx}: {format_combo(combo)}"

        yield f"These options may not cover all possible combinations of items that will allow you to reach {location_name}. They are only the smallest combinations that will suffice."

        return

    # graceful fallback -> Greedy Reverse-Deletion from FullState

    yield f"{location_name} is deep in logic; falling back to reverse-pruning."

    greedy_combo = Counter(uncollected_items)
    for name, count in uncollected_items.items():
        if count <= 0:
            continue
        
        while greedy_combo[name] > 0:
            greedy_combo[name] -= 1

            if not can_reach_with_items(greedy_combo):
                greedy_combo[name] += 1
                break

    if mandatory_item_count > 0:
        yield f"{location_name} can be reached with the required items above plus: {format_combo(greedy_combo)}"
    else:
        yield f"{location_name} can be reached with: {format_combo(greedy_combo)}"

    yield f"This combination may not be the only combination that will allow you to reach {location_name}. This is just one possible combination."

    return
