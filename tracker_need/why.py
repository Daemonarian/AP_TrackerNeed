from __future__ import annotations

from collections import Counter

from BaseClasses import CollectionState
from worlds.tracker import DeferredEntranceMode

from .utils import assert_tracker_ready, format_combo, resolve_collection_rule

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from BaseClasses import Item
    from NetUtils import JSONMessagePart, NetworkItem
    from worlds.tracker.TrackerClient import TrackerCommandProcessor

    from .utils import NeedTrackerCommandContext

def why(context: NeedTrackerCommandContext, location: str = "") -> None:
    """Find the minimal set of progression items that first made a location reachable."""

    ctx = context.processor.ctx
    assert_tracker_ready(ctx)
    rule = resolve_collection_rule(ctx, location)

    # create a blank collection state

    event_locations = tuple(
        location
        for location in ctx.tracker_core.multiworld.get_locations(ctx.tracker_core.player_id)
        if location.address is None )
    base_state = CollectionState(
        ctx.tracker_core.multiworld,
        ctx.tracker_core.enforce_deferred_connections != DeferredEntranceMode.disabled)
    base_state.sweep_for_advancements(event_locations)

    # list all progression items recieved in order the order received

    prog_items_received: list[tuple[Item, NetworkItem]] = []
    for network_item in ctx.items_received:
        item_name = ctx.item_names.lookup_in_slot(network_item.item)
        item = ctx.tracker_core.multiworld.create_item(item_name, ctx.tracker_core.player_id)
        prog_items_received.append((item, network_item))

    # ensure we can reach with all recieved progression items

    state = base_state.copy()
    for item, _ in prog_items_received:
        state.collect(item, prevent_sweep=True)
    state.sweep_for_advancements(event_locations)
    if not rule.rule(state):
        context.print_json([
            *rule.name_packets,
            { "type": "text", "text": " is not currently reachable." } ])
        return

    # greedily remove the most recently received progression item that does not impact reachability

    for i in range(len(prog_items_received) - 1, -1, -1):
        state = base_state.copy()
        for j, (item, _) in enumerate(prog_items_received):
            if j == i:
                continue
            state.collect(item, prevent_sweep=True)
        state.sweep_for_advancements(event_locations)
        if rule.rule(state):
            del prog_items_received[i]

    # output the combo

    combo = Counter(item.name for item, _ in prog_items_received)
    if sum(combo.values()) <= 0:
        context.print_json([
            *rule.name_packets,
            { "type": "text", "text": " was reachable from the beggining of the multiworld." } ])
        return
    
    context.print_json([
        *rule.name_packets,
        { "type": "text", "text": " is reachable because you have: " },
        *format_combo(ctx, combo) ])

    # also show who you have to thank for the last item received

    _, network_item = prog_items_received[-1]
    context.print_json([
        { "type": "text", "text": "You can thank ", },
        { "type": "player_id", "text": str(network_item.player), },
        { "type": "text", "text": " for finding your ", },
        { "type": "item_id", "text": str(network_item.item), "player": ctx.slot, "flags": network_item.flags, },
        { "type": "text", "text": " (", },
        { "type": "location_id", "text": str(network_item.location), "player": network_item.player, },
        { "type": "text", "text": ").", },
    ])