"""Support for scenes."""

from typing import Any, cast, override

from aiocomelit.const import SCENARIO, STATE_ON

from homeassistant.components.scene import Scene
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ObjectClassType
from .coordinator import ComelitConfigEntry, ComelitSerialBridge
from .entity import ComelitBridgeBaseEntity
from .utils import bridge_api_call, new_device_listener

# Coordinator is used to centralize the data updates
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ComelitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Comelit scenes."""

    coordinator = cast(ComelitSerialBridge, config_entry.runtime_data)

    def _add_new_entities(new_devices: list[ObjectClassType], dev_type: str) -> None:
        """Add entities for new scenes."""
        entities = [
            ComelitSceneEntity(coordinator, device, config_entry.entry_id)
            for device in coordinator.data[dev_type].values()
            if device in new_devices
        ]
        if entities:
            async_add_entities(entities)

    config_entry.async_on_unload(
        new_device_listener(coordinator, _add_new_entities, SCENARIO)
    )


class ComelitSceneEntity(ComelitBridgeBaseEntity, Scene):
    """Scene device."""

    _attr_name = None

    @bridge_api_call
    @override
    async def async_activate(self, **kwargs: Any) -> None:
        """Activate the scene."""
        await self.coordinator.api.set_device_status(
            SCENARIO, self._device.index, STATE_ON
        )
