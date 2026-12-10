"""
Button platform for the Samsung AC Local integration.

Exposes one-shot actions: start/stop auto-clean cycle, start/stop freeze wash.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, AutoCleanAction, FreezeWashAction
from .coordinator import SamsungACCoordinator
from .entity import add_supported_entities

if TYPE_CHECKING:
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .api import SamsungACClient
    from .data import SamsungACConfigEntry, SamsungACData


@dataclass(frozen=True, kw_only=True)
class SamsungACButtonDescription(ButtonEntityDescription):
    """Extended button description with Samsung-specific action."""

    method: str
    argument: Any
    # Status field that shows the unit supports this action
    status_attr: str


BUTTONS: tuple[SamsungACButtonDescription, ...] = (
    SamsungACButtonDescription(
        key="start_auto_clean",
        translation_key="start_auto_clean",
        status_attr="auto_clean_active",
        method="set_auto_clean_action",
        argument=AutoCleanAction.START,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:vacuum",
    ),
    SamsungACButtonDescription(
        key="stop_auto_clean",
        translation_key="stop_auto_clean",
        status_attr="auto_clean_active",
        method="set_auto_clean_action",
        argument=AutoCleanAction.STOP,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:stop-circle-outline",
    ),
    SamsungACButtonDescription(
        key="start_freeze_wash",
        translation_key="start_freeze_wash",
        status_attr="freeze_wash_active",
        method="set_freeze_wash_action",
        argument=FreezeWashAction.START,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:snowflake-melt",
    ),
    SamsungACButtonDescription(
        key="stop_freeze_wash",
        translation_key="stop_freeze_wash",
        status_attr="freeze_wash_active",
        method="set_freeze_wash_action",
        argument=FreezeWashAction.STOP,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:stop-circle-outline",
    ),
)


async def async_setup_entry(
    _hass: object,
    entry: SamsungACConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Samsung AC button entities."""
    data: SamsungACData = entry.runtime_data
    device_id = data.device_info.mac_wifi or data.client.host
    add_supported_entities(
        entry,
        async_add_entities,
        BUTTONS,
        lambda d: d.status_attr,
        lambda description: SamsungACButton(
            data.coordinator, data.client, description, device_id
        ),
    )


class SamsungACButton(CoordinatorEntity[SamsungACCoordinator], ButtonEntity):
    """Button entity for Samsung AC Local."""

    _attr_has_entity_name = True
    entity_description: SamsungACButtonDescription

    def __init__(
        self,
        coordinator: SamsungACCoordinator,
        client: SamsungACClient,
        description: SamsungACButtonDescription,
        device_id: str,
    ) -> None:
        """
        Initialize the button.

        Args:
            coordinator: The data update coordinator.
            client: The Samsung AC client for sending commands.
            description: Entity description defining the button type.
            device_id: Device identifier (MAC or host).

        """
        super().__init__(coordinator)
        self._client = client
        self.entity_description = description
        self._attr_unique_id = f"{device_id}_{description.key}"
        self._attr_device_info = {"identifiers": {(DOMAIN, device_id)}}

    async def async_press(self) -> None:
        """Execute the button action."""
        desc = self.entity_description
        method = getattr(self._client, desc.method)
        await self.hass.async_add_executor_job(method, desc.argument)
