from __future__ import annotations

import difflib

from typing import NamedTuple

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Iterable

    from BaseClasses import CollectionRule, Location
    from NetUtils import JSONMessagePart

    from worlds.tracker.TrackerClient import TrackerCommandProcessor, TrackerGameContext

type Combo = dict[str, int]

class NeedTrackerCommandContext:
    command_color = "orange"
    processor: TrackerCommandProcessor
    command_name: str
    def __init__(self, processor: TrackerCommandProcessor, command_name: str) -> None:
        self.processor = processor
        self.command_name = command_name
    def print_json(self, message: list[JSONMessagePart]) -> None:
        self.processor.ctx.print_json([
            { "type": "color", "color": self.command_color, "text": f"[/{self.command_name}] " },
            *message ])

class NeedTrackerError(Exception):
    """An error that occurred while running a Need Tracker command."""
    def __init__(self, *args: object) -> None:
        super().__init__(*args)
    @property
    def json_message(self) -> list[JSONMessagePart]:
        message = self.args[0] if len(self.args) == 1 else self.args
        return [{ "type": "text", "text": str(message) }]

class DisconnectedNeedTrackerError(NeedTrackerError):
    """An error that occurred while running a Need Tracker command because the client is not connected to a game."""
    def __init__(self) -> None:
        super().__init__("No game loaded. Connect to a slot and try again.")

class NotGeneratedNeedTrackerError(NeedTrackerError):
    """An error that occurred while running a Need Tracker command because the multiworld has not been generated yet."""
    def __init__(self) -> None:
        super().__init__("Local multiworld has not been generated. Perhaps there was an generation error?")

class LocationNotFoundNeedTrackerError(NeedTrackerError):
    """An error that occurred while running a Need Tracker command because a location could not be found."""
    ctx: TrackerGameContext
    query: str
    suggestions: list[Location]
    def __init__(self, ctx: TrackerGameContext, query: str, suggestions: list[Location] = []) -> None:
        super().__init__(f"Location '{query}' not found. Suggestions: {', '.join(suggestion.name for suggestion in suggestions) if suggestions else 'None'}")
        self.ctx = ctx
        self.query = query
        self.suggestions = suggestions
    @property
    def json_message(self) -> list[JSONMessagePart]:
        suggestions_packets = join_json_messages(
            separator = [{ "type": "text", "text": ", " }],
            messages = [
                [{ "type": "location_id", "player": self.ctx.slot, "text": str(suggestion.address) }]
                for suggestion in self.suggestions ])
        return [
            { "type": "text", "text": "No location found matching '" },
            { "type": "color", "color": "orange", "text": str(self.query) },
            { "type": "text", "text": "'. Did you mean: "},
            *suggestions_packets ]

class NeedTrackerCollectionRule(NamedTuple):
    """A collection rule and the human-readable name and message packets associated with it."""
    name: str
    name_packets: list[JSONMessagePart]
    rule: CollectionRule

def join_json_messages(
    separator: list[JSONMessagePart],
    messages: Iterable[list[JSONMessagePart]]
) -> list[JSONMessagePart]:
    """Joins multiple JSON message packets together with a separator between each message."""
    result: list[JSONMessagePart] = []
    first = True
    for message in messages:
        if not first:
            result.extend(separator)
        first = False
        result.extend(message)
    return result

def assert_tracker_ready(ctx: TrackerGameContext) -> None:
    """Raises a NeedTrackerDisconnectedError if the client is not connected to a game."""
    if ctx.slot is None or ctx.game is None:
        raise DisconnectedNeedTrackerError()    
    if ctx.tracker_core.multiworld is None or ctx.tracker_core.player_id is None:
        raise NotGeneratedNeedTrackerError()

def resolve_location(
    ctx: TrackerGameContext,
    query: str
) -> Location:
    """
    Finds a location by name.

    If an exact location cannot be determined, recommends suggestions for
    similar location names.

    Args:
        multiworld: The generated Archipelago multiworld instance.
        player_id: The slot ID of the target player.
        query: A location name to search for.
        logger: A function to log messages to the client. If None, no messages will be logged.

    Returns:
        A location if a single match could be found or None.
    """

    MAX_SUGGESTIONS = 8

    locations = [
        location
        for location in ctx.tracker_core.multiworld.get_locations(ctx.tracker_core.player_id)
        if location.address is not None ]

    # exact match

    for location in locations:
        if location.name == query:
            return location
    
    # case-insensitive match

    query_lower = query.lower()
    matches = [ location for location in locations if location.name.lower() == query_lower ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise LocationNotFoundNeedTrackerError(ctx, query, matches[:MAX_SUGGESTIONS])

    # substring match

    matches = [ location for location in locations if query_lower in location.name.lower() ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise LocationNotFoundNeedTrackerError(ctx, query, matches[:MAX_SUGGESTIONS])
    
    # fuzzy match

    locations_by_name = { location.name: location for location in locations }
    match_names = difflib.get_close_matches(
        query,
        list(locations_by_name.keys()),
        n = MAX_SUGGESTIONS,
        cutoff = 0.45)
    matches = [ locations_by_name[name] for name in match_names ]
    raise LocationNotFoundNeedTrackerError(ctx, query, matches)

def resolve_collection_rule(
    ctx: TrackerGameContext,
    query: str = ""
) -> NeedTrackerCollectionRule:
    """
    Finds a collection rule by name.

    If an exact collection rule cannot be determined, recommends suggestions for
    similar collection rule names.

    Args:
        ctx: The tracker game context.
        query: A collection rule name to search for.
        logger: A function to log messages to the client. If None, no messages will be logged.

    Returns:
        A NeedTrackerCollectionRule if a single match could be found or None.
    """

    assert_tracker_ready(ctx)

    query = query.strip()
    if query == "":
        return NeedTrackerCollectionRule(
            name = "Goal",
            name_packets = [{ "type": "color", "color": "green", "text": "Goal" }],
            rule = ctx.tracker_core.multiworld.completion_condition[ctx.tracker_core.player_id])

    location = resolve_location(ctx, query)
    return NeedTrackerCollectionRule(
        name = f"Location[{location.name}]",
        name_packets = [{ "type": "location_id", "text": str(location.address), "player": ctx.slot }],
        rule = location.can_reach)

def format_combo(ctx: TrackerGameContext, combo: Combo) -> list[JSONMessagePart]:
    """
    Format item counts in a human-readable fashion.

    Args:
        combo: A mapping from item names to counts.

    Returns:
        A human readable representation of counts.
    """

    parts: list[list[JSONMessagePart]] = []
    for name in sorted(combo.keys()):
        count = combo[name]
        if count <= 0:
            continue
        packets: list[JSONMessagePart] = []
        if count > 1:
            packets.append({ "type": "text", "text": f"{count}x " })
        item = ctx.tracker_core.multiworld.create_item(name, ctx.tracker_core.player_id)
        packets.append({ "type": "item_id", "player": ctx.slot, "flags": item.flags, "text": str(item.code) })
        parts.append(packets)
    return join_json_messages(
        [{ "type": "text", "text": ", " }],
        parts)
