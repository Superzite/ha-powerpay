"""Adjust the notification polling interval per PowerPay account."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.const import EntityCategory, UnitOfTime

from .const import DOMAIN
from .entity import PowerPayAccountEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import PowerPayConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PowerPayConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the interval control as part of setup for every account."""
    async_add_entities([hass.data[DOMAIN][entry.entry_id]["notification_interval"]])


class PowerPayNotificationInterval(PowerPayAccountEntity, RestoreNumber):
    """Minutes between checks for new PowerPay notifications."""

    _attr_translation_key = "notification_interval"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 1
    _attr_native_max_value = 60
    _attr_native_step = 1
    _attr_native_value: float = 5
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, entry_id: str) -> None:
        """Use the account's stable entity ID."""
        super().__init__(coordinator, entry_id, "notification_interval")

    @property
    def available(self) -> bool:
        """Keep this local setting available if PowerPay stops responding."""
        return True

    async def async_added_to_hass(self) -> None:
        """Restore the previous interval when loading the account."""
        await super().async_added_to_hass()
        if (last := await self.async_get_last_number_data()) is not None:
            value = last.native_value
            if value is not None and self.native_min_value <= value <= self.native_max_value:
                self._attr_native_value = value

    async def async_set_native_value(self, value: float) -> None:
        """Change the local polling interval without reloading PowerPay."""
        self._attr_native_value = value
        self.async_write_ha_state()

    def poll_seconds(self) -> float:
        """Read the current setting before sleeping between requests."""
        return self._attr_native_value * 60
