from __future__ import annotations

import logging

from collections import Counter

from BaseClasses import CollectionState
from MultiServer import mark_raw

from worlds.tracker import UT_VERSION_TUPLE, DeferredEntranceMode
from worlds.tracker_addons import register_function

from .utils import resolve_location, format_combo
from .solver import find_minimal_items_for_location

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from BaseClasses import Item
    from NetUtils import NetworkItem, JSONMessagePart
    from worlds.tracker.TrackerClient import TrackerCommandProcessor

ADDON_NAME = "Universal Tracker - Need Addon"
ADDON_VERSION = "1.1.0"

if not UT_VERSION_TUPLE >= (0, 3, 8):
    raise ImportError(f"{ADDON_NAME} {ADDON_VERSION} is missing compatible UT")

logger = logging.getLogger("Client")

command_color = "orange"

@mark_raw
def need(self: TrackerCommandProcessor, location: str = "") -> None:
    """Find the minimal set of progression items needed to reach a location. If no location is specified, instead searches for progression items that unlock go mode."""

    location = location.strip()

    if not self.ctx.game:
        logger.info("Not yet loaded into a game.")
        return

    struct = self.ctx.updateTracker()
    multiworld = self.ctx.tracker_core.multiworld
    player_id = self.ctx.tracker_core.player_id

    if multiworld is None or player_id is None:
        logger.info("Universal Tracker multiworld is not initialized yet.")
        return

    assert struct.state

    try:
        for message in find_minimal_items_for_location(self.ctx, location):
            logger.info(message)
    except Exception as exc:
        logger.exception("Error while running /need solver:")
        logger.error(f"Error evaluating location logic: {exc}")

@mark_raw
def why(self: TrackerCommandProcessor, location_name: str = "") -> None:
    """Find the minimal set of progression items that first made a location reachable."""

    command_message_prefix: list[JSONMessagePart] = [{ "type": "color", "color": "orange", "text": "[/why] " }]

    location_name = location_name.strip()

    if not self.ctx.game:
        self.ctx.print_json(command_message_prefix + [{ "type": "color", "color": "red", "text": "Not yet loaded into a game." }])
        return

    tracker_core = self.ctx.tracker_core
    multiworld = tracker_core.multiworld
    player = tracker_core.player_id

    location_message_parts: list[JSONMessagePart]
    if location_name == "":
        location_message_parts = [{ "type": "color", "color": "green", "text": "Goal" }]
        can_reach = multiworld.completion_condition[player]
    else:
        location, suggestions = resolve_location(multiworld, player, location_name)
        if location is None:
            self.ctx.print_json(command_message_prefix + [
                { "type": "text", "text": "Location '" },
                { "type": "color", "color": "yellow", "text": str(location_name) },
                { "type": "text", "text": "' not found."}
            ])
            if len(suggestions) > 0:
                suggestion_message_parts: list[JSONMessagePart] = []
                for suggestion in suggestions:
                    if len(suggestion_message_parts) > 0:
                        suggestion_message_parts.append({ "type": "text", "text": ", " })
                    suggestion_message_parts.append({ "type": "color", "color": "yellow", "text": str(suggestion) })
                self.ctx.print_json(command_message_prefix + [{ "type": "text", "text": "Did you mean: "}] + suggestion_message_parts)
                return
            return
        location_message_parts = [{ "type": "location_id", "text": str(location.address), "player": self.ctx.slot }]
        can_reach = location.can_reach

    # create a blank collection state

    event_locations = tuple(
        location
        for location in multiworld.get_locations(player)
        if location.address is None
    )

    base_state = CollectionState(multiworld, tracker_core.enforce_deferred_connections != DeferredEntranceMode.disabled)
    base_state.sweep_for_advancements(event_locations)

    # list all progression items recieved in order the order received

    prog_items_received: list[tuple[Item, NetworkItem]] = []
    for network_item in self.ctx.items_received:
        item_name = self.ctx.item_names.lookup_in_slot(network_item.item)
        item = multiworld.create_item(item_name, player)
        prog_items_received.append((item, network_item))

    # ensure we can reach with all recieved progression items

    state = base_state.copy()
    for item, _ in prog_items_received:
        state.collect(item, prevent_sweep=True)
    state.sweep_for_advancements(event_locations)
    if not can_reach(state):
        self.ctx.print_json(command_message_prefix + location_message_parts + [{ "type": "text", "text": " is not currently reachable." }])
        return

    # greedily remove the most recently received progression item that does not impact reachability

    for i in range(len(prog_items_received) - 1, -1, -1):
        state = base_state.copy()
        for j, (item, _) in enumerate(prog_items_received):
            if j == i:
                continue
            state.collect(item, prevent_sweep=True)
        state.sweep_for_advancements(event_locations)

        if can_reach(state):
            del prog_items_received[i]

    # output the combo

    combo = Counter(item.code for item, _ in prog_items_received)
    if sum(combo.values()) <= 0:
        self.ctx.print_json(command_message_prefix + location_message_parts + [{ "type": "text", "text": " was reachable from the beggining of the multiworld." }])
        return

    combo_message_parts: list[JSONMessagePart] = []
    for item_code, count in combo.items():
        if count <= 0:
            continue
        if len(combo_message_parts) > 0:
            combo_message_parts.append({ "type": "text", "text": ", " })
        if count > 0:
            combo_message_parts.append({ "type": "text", "text": f"{count}x " })
        item_name = self.ctx.item_names.lookup_in_slot(item_code)
        item = multiworld.create_item(item_name, player)
        combo_message_parts.append({ "type": "item_id", "text": str(item_code), "player": self.ctx.slot, "flags": item.flags })

    self.ctx.print_json(command_message_prefix + location_message_parts + [{ "type": "text", "text": " is reachable because you have: " }] + combo_message_parts)

    # also print who you have to thank for the last item received

    item, network_item = prog_items_received[-1]
    self.ctx.print_json(command_message_prefix + [
        { "type": "text", "text": "You can thank ", },
        { "type": "player_id", "text": str(network_item.player), },
        { "type": "text", "text": " for finding your ", },
        { "type": "item_id", "text": str(network_item.item), "player": self.ctx.slot, "flags": network_item.flags, },
        { "type": "text", "text": " (", },
        { "type": "location_id", "text": str(network_item.location), "player": network_item.player, },
        { "type": "text", "text": ").", },
    ])

register_function("need", need)
register_function("why", why)
