"""Support for lights."""

from typing import Any, cast, override

from aiocomelit import ComelitDeviceObject, ComelitHubApi
from aiocomelit.const import LIGHT, STATE_OFF, STATE_ON

from homeassistant.components.light import ColorMode, LightEntity, LightServiceArgument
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
    """Set up Comelit lights."""

    coordinator = cast(ComelitSerialBridge, config_entry.runtime_data)

    def _add_new_entities(new_devices: list[ObjectClassType], dev_type: str) -> None:
        """Add entities for new monitors."""
        entities = [
            ComelitLightEntity(coordinator, device, config_entry.entry_id)
            for device in coordinator.data[dev_type].values()
            if device in new_devices
        ]
        if entities:
            async_add_entities(entities)

    config_entry.async_on_unload(
        new_device_listener(coordinator, _add_new_entities, LIGHT)
    )


class ComelitLightEntity(ComelitBridgeBaseEntity, LightEntity):
    """Light device."""

    _attr_color_mode = ColorMode.ONOFF
    _attr_name = None
    _attr_supported_color_modes = {ColorMode.ONOFF}

    def __init__(
        self,
        coordinator: ComelitSerialBridge,
        device: ComelitDeviceObject,
        config_entry_entry_id: str,
    ) -> None:
        """Init light entity."""
        super().__init__(coordinator, device, config_entry_entry_id)
        if "brightness" in device.additional_val:
            self._attr_color_mode = ColorMode.BRIGHTNESS
            self._attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    @bridge_api_call
    async def _light_set_brightness(self, brightness: int) -> None:
        """Set desired light brightness."""
        await cast(ComelitHubApi, self.coordinator.api).set_light_brightness(
            self._device.index, brightness
        )
        device = self.coordinator.data[LIGHT][self._device.index]
        device.status = STATE_ON
        device.additional_val["brightness"] = brightness
        self.async_write_ha_state()

    @bridge_api_call
    async def _light_set_state(self, state: int) -> None:
        """Set desired light state."""
        await self.coordinator.api.set_device_status(LIGHT, self._device.index, state)
        self.coordinator.data[LIGHT][self._device.index].status = state
        self.async_write_ha_state()

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the light on."""
        if LightServiceArgument.BRIGHTNESS in kwargs:
            await self._light_set_brightness(kwargs[LightServiceArgument.BRIGHTNESS])
            return
        await self._light_set_state(STATE_ON)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the light off."""
        await self._light_set_state(STATE_OFF)

    @property
    @override
    def is_on(self) -> bool:
        """Return True if light is on."""
        return bool(self.coordinator.data[LIGHT][self._device.index].status == STATE_ON)

    @property
    @override
    def brightness(self) -> int | None:
        """Return the brightness of the light."""
        device = self.coordinator.data[LIGHT][self._device.index]
        return cast("int | None", device.additional_val.get("brightness"))
