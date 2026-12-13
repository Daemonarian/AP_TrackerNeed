from __future__ import annotations

from MultiServer import mark_raw
from worlds.tracker import UT_VERSION_TUPLE
from worlds.tracker_addons import register_function

from .utils import NeedTrackerCommandContext, NeedTrackerError

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Callable

    from BaseClasses import Item
    from NetUtils import NetworkItem, JSONMessagePart
    from worlds.tracker.TrackerClient import TrackerCommandProcessor

ADDON_NAME = "Universal Tracker - Need Addon"
ADDON_VERSION = "1.1.0"

if not UT_VERSION_TUPLE >= (0, 3, 8):
    raise ImportError(f"{ADDON_NAME} {ADDON_VERSION} is missing compatible UT")

type NeedTrackerCommand = Callable[[TrackerCommandProcessor], None]

def run_need_tracker_command(context: NeedTrackerCommandContext, command: NeedTrackerCommand) -> None:
    """Run a Need Tracker command and handle any errors that occur."""
    try:
        command(context)
    except NeedTrackerError as e:
        context.print_json([
            { "type": "color", "color": "red", "text": "[Error] " },
            *e.json_message ])

@mark_raw
def need(self: TrackerCommandProcessor, location: str = "") -> None:
    """Find the minimal set of progression items needed to reach a location. If no location is specified, instead searches for progression items that unlock go mode."""
    from .need import need
    context = NeedTrackerCommandContext(self, "need")
    run_need_tracker_command(context, lambda ctx: need(ctx, location))

@mark_raw
def why(self: TrackerCommandProcessor, location: str = "") -> None:
    """Find the minimal set of progression items that first made a location reachable."""
    from .why import why
    context = NeedTrackerCommandContext(self, "why")
    run_need_tracker_command(context, lambda ctx: why(ctx, location))

register_function("need", need)
register_function("why", why)
