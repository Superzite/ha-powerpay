"""Forward newly observed PowerPay notifications to Home Assistant."""

from __future__ import annotations

import asyncio
import logging
import re
from hashlib import sha256
from html import escape
from typing import TYPE_CHECKING

from homeassistant.components import persistent_notification
from homeassistant.helpers.storage import Store

from .api import PowerPayAuthError, PowerPayConnectionError
from .const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant

    from .api import PowerPayApiClient

_LOGGER = logging.getLogger(__name__)
_RECENT_ID_LIMIT = 2000


def _notification_message(description: str) -> str:
    """Render external text as text and omit the card suffix."""
    description = " ".join(description.split())[:1000]
    description = re.sub(
        r"(ending in |slutter på |ender på )\d{4}\b",
        r"\g<1>••••",
        description,
        flags=re.IGNORECASE,
    )
    return re.sub(r"([\\`*_{}\[\]()!~#|])", r"\\\1", escape(description, quote=False))


async def async_forward_notifications(
    hass: HomeAssistant,
    entry_id: str,
    client: PowerPayApiClient,
    poll_seconds: Callable[[], float],
) -> None:
    """Check for new messages without blocking the PowerPay sensors."""
    store = Store(hass, 1, f"{DOMAIN}.notifications.{entry_id}", private=True)
    known_ids = None
    read_failed = False
    while True:
        try:
            if known_ids is None:
                known_ids = await store.async_load()
            async with asyncio.timeout(20):
                notifications = await client.async_get_notifications()
            current = {item["notification_id"]: item for item in notifications}
            if known_ids is not None:
                for notification_id in current.keys() - known_ids.keys():
                    description = current[notification_id].get("description")
                    if isinstance(description, str) and description.strip():
                        digest = sha256(notification_id.encode()).hexdigest()[:24]
                        persistent_notification.async_create(
                            hass,
                            _notification_message(description),
                            title="PowerPay",
                            notification_id=f"{DOMAIN}_{entry_id}_{digest}",
                        )
            # The first successful fetch establishes a baseline without importing old messages.
            updated_ids = dict.fromkeys([*(known_ids or {}), *current])
            updated_ids = dict.fromkeys(list(updated_ids)[-_RECENT_ID_LIMIT:])
            if updated_ids != known_ids:
                await store.async_save(updated_ids)
                known_ids = updated_ids
            if read_failed:
                _LOGGER.info("PowerPay notifications are available again")
            read_failed = False
        except (PowerPayAuthError, PowerPayConnectionError, TimeoutError, OSError) as err:
            if not read_failed:
                _LOGGER.warning("Could not check PowerPay notifications (%s)", type(err).__name__)
            read_failed = True
        await asyncio.sleep(poll_seconds())
