"""Comelit integration."""

from aiocomelit.const import BRIDGE, HUB

from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PIN,
    CONF_PORT,
    CONF_TYPE,
    CONF_USERNAME,
    Platform,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import CONF_HUB_SERIAL, CONF_VEDO_PIN, DEFAULT_PORT, DOMAIN, LOGGER
from .coordinator import (
    ComelitBaseCoordinator,
    ComelitConfigEntry,
    ComelitHub,
    ComelitSerialBridge,
    ComelitVedoSystem,
)
from .utils import async_client_session

BRIDGE_PLATFORMS = [
    Platform.CLIMATE,
    Platform.COVER,
    Platform.HUMIDIFIER,
    Platform.LIGHT,
    Platform.SENSOR,
    Platform.SWITCH,
]
BRIDGE_AND_VEDO_PLATFORMS = [
    Platform.ALARM_CONTROL_PANEL,
    Platform.BINARY_SENSOR,
    Platform.CLIMATE,
    Platform.COVER,
    Platform.HUMIDIFIER,
    Platform.LIGHT,
    Platform.SENSOR,
    Platform.SWITCH,
]
VEDO_PLATFORMS = [
    Platform.ALARM_CONTROL_PANEL,
    Platform.BINARY_SENSOR,
    Platform.SENSOR,
]
HUB_PLATFORMS = [
    Platform.CLIMATE,
    Platform.COVER,
    Platform.LIGHT,
    Platform.SCENE,
    Platform.SWITCH,
]


def _get_platforms(entry: ComelitConfigEntry) -> list[Platform]:
    """Return the platforms for the config entry device type."""
    entry_type = entry.data.get(CONF_TYPE, BRIDGE)
    if entry_type == BRIDGE:
        if entry.data.get(CONF_VEDO_PIN):
            return BRIDGE_AND_VEDO_PLATFORMS
        return BRIDGE_PLATFORMS
    if entry_type == HUB:
        return HUB_PLATFORMS
    return VEDO_PLATFORMS


async def async_setup_entry(hass: HomeAssistant, entry: ComelitConfigEntry) -> None:
    """Set up Comelit platform."""

    coordinator: ComelitBaseCoordinator

    entry_type = entry.data.get(CONF_TYPE, BRIDGE)
    if entry_type == HUB:
        coordinator = ComelitHub(
            hass,
            entry,
            entry.data[CONF_HOST],
            entry.data[CONF_PORT],
            entry.data[CONF_HUB_SERIAL],
            entry.data[CONF_USERNAME],
            entry.data[CONF_PASSWORD],
        )
    elif entry_type == BRIDGE:
        coordinator = ComelitSerialBridge(
            hass,
            entry,
            entry.data[CONF_HOST],
            entry.data.get(CONF_PORT, DEFAULT_PORT),
            entry.data[CONF_PIN],
            entry.data.get(CONF_VEDO_PIN),
            await async_client_session(hass),
        )
    else:
        coordinator = ComelitVedoSystem(
            hass,
            entry,
            entry.data[CONF_HOST],
            entry.data.get(CONF_PORT, DEFAULT_PORT),
            entry.data[CONF_PIN],
            await async_client_session(hass),
        )

    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        # The Hub keeps an MQTT connection open between polls
        if entry_type == HUB:
            await coordinator.api.logout()
        raise

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, _get_platforms(entry))


async def async_migrate_entry(
    hass: HomeAssistant, config_entry: ComelitConfigEntry
) -> None:
    """Migrate old entry."""

    if config_entry.version == 1 and config_entry.minor_version == 1:
        device_registry = dr.async_get(hass)

        @callback
        def update_unique_id(entry: er.RegistryEntry) -> dict[str, str] | None:
            if (
                entry.domain != Platform.SENSOR
                or entry.device_id is None
                or not (device_entry := device_registry.async_get(entry.device_id))
                or not any(
                    platform == DOMAIN
                    and identifier.startswith(f"{config_entry.entry_id}-zone-")
                    for platform, identifier in device_entry.identifiers
                )
            ):
                return None

            LOGGER.debug(
                "Migrating from version %s.%s",
                config_entry.version,
                config_entry.minor_version,
            )

            zone_index = entry.unique_id.removeprefix(f"{config_entry.entry_id}-")
            return {
                "new_unique_id": f"{config_entry.entry_id}-human_status-{zone_index}"
            }

        await er.async_migrate_entries(hass, config_entry.entry_id, update_unique_id)

        hass.config_entries.async_update_entry(config_entry, version=1, minor_version=2)

        LOGGER.info(
            "Migration to version %s.%s successful",
            config_entry.version,
            config_entry.minor_version,
        )


async def async_unload_entry(hass: HomeAssistant, entry: ComelitConfigEntry) -> None:
    """Unload a config entry."""

    coordinator = entry.runtime_data
    await hass.config_entries.async_unload_platforms_or_raise(
        entry, _get_platforms(entry)
    )
    await coordinator.api.logout()
