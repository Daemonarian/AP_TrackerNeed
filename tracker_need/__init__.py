from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from MultiServer import mark_raw
from worlds.tracker import UT_VERSION_TUPLE
from worlds.tracker_addons import register_function
from .solver import find_minimal_items_for_location

if TYPE_CHECKING:
    from worlds.tracker.TrackerClient import TrackerCommandProcessor

ADDON_NAME = "Universal Tracker - Need Addon"
ADDON_VERSION = "1.1.0"

if not UT_VERSION_TUPLE >= (0, 3, 1):
    raise ImportError(f"{ADDON_NAME} {ADDON_VERSION} is missing compatible UT")

logger = logging.getLogger("Client")

@mark_raw
def need(self: TrackerCommandProcessor, location: str = "") -> None:
    """
    Find the minimal set of progression items needed to reach a location.

    If no location is specified, instead searches for progression items that
    unlock go mode.
    """

    location = location.strip()

    if not self.ctx.game:
        logger.info("Not yet loaded into a game")
        return

    struct = self.ctx.updateTracker()
    multiworld = self.ctx.tracker_core.multiworld
    player_id = self.ctx.tracker_core.player_id

    if multiworld is None or player_id is None:
        logger.info("Universal Tracker multiworld is not initialized yet.")
        return

    assert struct.state

    try:
        messages = find_minimal_items_for_location(
            self.ctx,
            location,
        )
        for msg in messages:
            logger.info(msg)
    except Exception as exc:
        logger.exception("Error while running /need solver:")
        logger.error(f"Error evaluating location logic: {exc}")


register_function("need", need)